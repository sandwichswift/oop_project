"""两个客户端共用的对局、账户、存档和只读回放入口。"""

from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from .accounts import AccountStore
from .ai import AiTurn
from .model import AccountIds, AccountProfile, GameEvent, GameView, Participant, Phase, Players, Stone
from .session import GameFactory, GameSession
from .storage import GameRepository


@dataclass(frozen=True)
class ReplayPosition:
    index: int
    total: int
    event: GameEvent | None


@dataclass(frozen=True)
class ActionResult:
    """操作状态、反馈及当前显示的盘面。"""

    ok: bool
    message: str
    view: GameView | None
    replay: ReplayPosition | None = None


class GameController:
    """协调对局和存储。回放拥有独立快照，查看过程不改变正在进行的对局。"""

    def __init__(
        self, factory: GameFactory, repository: GameRepository | None = None,
        accounts: AccountStore | None = None,
    ):
        self._factory = factory
        self._repository = repository if repository is not None else GameRepository()
        self._accounts = accounts if accounts is not None else AccountStore(
            Path.home() / ".board-game-platform" / "accounts.sqlite3",
        )
        self._seats: dict[Stone, AccountProfile] = {}
        self._session: GameSession | None = None
        self._revision = object()
        self._pending_stats = False
        self._frames: tuple[tuple[GameEvent | None, GameView], ...] = ()
        self._frame_index = 0

    def seat_account(self, side: Stone) -> AccountProfile | None:
        return self._seats.get(side)

    def sign_in(self, side: Stone, username: str, password: str, *, register: bool = False) -> ActionResult:
        try:
            other = self._seats.get(side.opponent())
            if other is not None and other.username == username.strip():
                raise ValueError("同一账户不能同时执黑与执白。")
            authenticate = self._accounts.register if register else self._accounts.login
            self._seats[side] = authenticate(username, password)
        except (OSError, ValueError) as error:
            return self._result(False, str(error))
        return self._result(True, "已注册并登录，将在下一局使用。" if register else "已登录，将在下一局使用。")

    def sign_out(self, side: Stone) -> ActionResult:
        self._seats.pop(side, None)
        return self._result(True, "该席位将在下一局以游客身份参加。")

    def new_game(self, game_type: str, size: int, players: Players = Players()) -> ActionResult:
        if self._frames:
            return self._readonly()
        if self._session is not None and self._session.phase is Phase.PLAYING:
            return self._result(False, "对局进行中，请使用重开。")
        return self._start(game_type, size, players, "新局已开始。")

    def restart(self) -> ActionResult:
        if self._frames:
            return self._readonly()
        if self._session is None:
            return self._result(False, "请先开局。")
        record = self._session.record()
        return self._start(record.game_type, record.size, record.players, "对局已重开。")

    def play(self, row: int, col: int) -> ActionResult:
        if self._frames:
            return self._readonly()
        if self._session is not None and self._session.is_ai_turn:
            return self._result(False, "当前轮到 AI 行棋。")
        return self._apply(lambda session: session.play(row, col), "落子成功。")

    def ai_turn(self) -> AiTurn | None:
        if self._frames or self._session is None or not self._session.is_ai_turn:
            return None
        return AiTurn(self._revision, self._session.view())

    def play_ai(self, turn: AiTurn, row: int, col: int) -> ActionResult:
        if self._frames or self._session is None or not self._session.is_ai_turn or turn.revision is not self._revision:
            return self._result(False, "AI 局面已变化，此步已失效。")
        return self._apply(lambda session: session.play(row, col), "AI 落子成功。")

    def pass_turn(self) -> ActionResult:
        return self._apply(GameSession.pass_turn, "虚着成功。")

    def resign(self) -> ActionResult:
        if self._frames:
            return self._readonly()
        if self._session is not None and self._session.is_ai_turn:
            return self._result(False, "请在玩家自己的轮次认输。")
        return self._apply(GameSession.resign, "当前行棋方已认输。")

    def undo(self) -> ActionResult:
        if self._frames:
            return self._readonly()
        if self._session is None:
            return self._result(False, "请先开局。")
        try:
            self._session = self._factory.undo(self._session)
        except ValueError as error:
            return self._result(False, str(error))
        self._revision = object()
        return self._result(True, "已悔棋一步。")

    def save(self, filename: str | Path) -> ActionResult:
        if self._frames:
            return self._readonly()
        if self._session is None:
            return self._result(False, "请先开局。")
        try:
            self._settle()
            self._repository.save(filename, self._session.record())
        except (OSError, ValueError) as error:
            return self._result(False, f"保存失败：{error}")
        return self._result(True, "已保存棋局和录像。")

    def load(self, filename: str | Path) -> ActionResult:
        try:
            record = self._repository.load(filename)
            session = self._factory.replay(record)
            if record.accounts != (None, None) and session.phase is Phase.PLAYING:
                expected = self._account_ids(record.players)
                if any(account is not None and account != signed_in
                       for account, signed_in in zip(record.accounts, expected, strict=True)):
                    raise ValueError("请在原座位登录录像关联的账号后继续对弈。")
                self._accounts.check_resume(record.match_id, record.accounts)
            self._settle()
        except (OSError, ValueError) as error:
            return self._result(False, f"读取失败：{error}")
        self._session = session
        self._frames = ()
        self._revision = object()
        return self._result(True, "已读取棋局。")

    def open_replay(self, filename: str | Path) -> ActionResult:
        try:
            record = self._repository.load(filename)
            frames = self._factory.recording(record)
        except (OSError, ValueError) as error:
            return self._result(False, f"打开录像失败：{error}")
        message = "已打开只读回放。"
        try:
            profiles = self._accounts.profiles(record.accounts)
        except OSError as error:
            profiles = (None, None)
            message += f" {error}"
        self._frames = tuple((event, replace(view, accounts=profiles)) for event, view in frames)
        self._frame_index = 0
        self._revision = object()
        return self._result(True, message)

    def step_replay(self, direction: int) -> ActionResult:
        if not self._frames:
            return self._result(False, "请先打开录像。")
        next_index = self._frame_index + direction
        if not 0 <= next_index < len(self._frames):
            return self._result(False, "已到录像边界。")
        self._frame_index = next_index
        return self._result(True, "已切换回放步骤。")

    def close_replay(self) -> ActionResult:
        if not self._frames:
            return self._result(False, "当前没有正在观看的录像。")
        self._frames = ()
        self._revision = object()
        return self._result(True, "已退出回放。")

    def status(self) -> ActionResult:
        if self._frames:
            return self._result(True, "当前回放。")
        try:
            self._settle()
        except (OSError, ValueError) as error:
            return self._result(False, f"战绩保存失败：{error}")
        return self._result(True, "当前棋局。" if self._session else "尚未开局。")

    def _apply(self, operation: Callable[[GameSession], None], message: str) -> ActionResult:
        if self._frames:
            return self._readonly()
        if self._session is None:
            return self._result(False, "请先开局。")
        try:
            operation(self._session)
        except ValueError as error:
            return self._result(False, str(error))
        self._revision = object()
        if self._session.phase is not Phase.PLAYING and self._session.accounts != (None, None):
            self._pending_stats = True
            try:
                self._settle()
            except (OSError, ValueError) as error:
                message += f" 战绩待保存：{error} 保存棋局或查看状态可重试。"
        return self._result(True, message)

    def _settle(self) -> None:
        if self._pending_stats:
            record = self._session.record()
            self._accounts.settle(record.match_id, record.accounts, self._session.view().winner)
            self._pending_stats = False

    def _account_ids(self, players: Players) -> AccountIds:
        black = self._seats.get(Stone.BLACK) if players.black is Participant.HUMAN else None
        white = self._seats.get(Stone.WHITE) if players.white is Participant.HUMAN else None
        return black.id if black else None, white.id if white else None

    def _start(self, game_type: str, size: int, players: Players, message: str) -> ActionResult:
        try:
            self._settle()
            accounts = self._account_ids(players)
            session = self._factory.create(game_type, size, players=players, accounts=accounts)
            if accounts != (None, None):
                self._accounts.begin(session.record().match_id, accounts)
        except (OSError, ValueError) as error:
            return self._result(False, str(error))
        self._session = session
        self._revision = object()
        return self._result(True, message)

    def _readonly(self) -> ActionResult:
        return self._result(False, "回放为只读，请先退出回放。")

    def _result(self, ok: bool, message: str) -> ActionResult:
        if self._frames:
            event, view = self._frames[self._frame_index]
            return ActionResult(ok, message, view, ReplayPosition(self._frame_index, len(self._frames) - 1, event))
        if self._session is None:
            return ActionResult(ok, message, None)
        view = self._session.view()
        try:
            view = replace(view, accounts=self._accounts.profiles(self._session.accounts))
        except OSError as error:
            message += f" {error}"
        return ActionResult(ok, message, view)
