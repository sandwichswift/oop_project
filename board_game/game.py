"""统一协调对局和存读档，并把操作结果交给客户端。"""

from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from .ai import AiTurn
from .model import GameView, Phase, Players, UNDO_LIMIT
from .session import GameFactory, GameSession
from .storage import GameRepository


@dataclass(frozen=True)
class ActionResult:
    """客户端操作的成功标志、显示消息和当前快照。未开局时快照为空。"""

    ok: bool
    message: str
    view: GameView | None


class GameController:
    """为 GUI 和控制台提供相同的对局操作和错误反馈。"""

    def __init__(self, factory: GameFactory, repository: GameRepository | None = None):
        self._factory = factory
        self._repository = repository if repository is not None else GameRepository()
        self._session: GameSession | None = None
        self._revision = object()

    def new_game(
        self, game_type: str, size: int, players: Players = Players(),
    ) -> ActionResult:
        """在未开局或已终局时按指定棋种和尺寸开局。"""
        if self._session is not None and self._session.phase is Phase.PLAYING:
            return self._result(False, "对局进行中，请使用重开。")
        return self._start(game_type, size, players, "新局已开始。")

    def restart(self) -> ActionResult:
        """沿用当前棋种和尺寸开启新局，清空棋谱和悔棋计数。"""
        if self._session is None:
            return self._result(False, "请先开局。")
        record = self._session.record()
        return self._start(record.game_type, record.size, record.players, "对局已重开。")

    def play(self, row: int, col: int) -> ActionResult:
        if self._session is not None and self._session.is_ai_turn:
            return self._result(False, "当前轮到 AI 行棋。")
        return self._apply(lambda session: session.play(row, col), "落子成功。")

    def ai_turn(self) -> AiTurn | None:
        """取得当前 AI 的只读输入，供客户端在对局之外计算。"""
        if self._session is None or not self._session.is_ai_turn:
            return None
        return AiTurn(self._revision, self._session.view())

    def play_ai(self, turn: AiTurn, row: int, col: int) -> ActionResult:
        """仅接受当前版本的 AI 结果，继续使用普通落子的规则校验。"""
        if self._session is None or not self._session.is_ai_turn or turn.revision is not self._revision:
            return self._result(False, "AI 局面已变化，此步已失效。")
        return self._apply(lambda session: session.play(row, col), "AI 落子成功。")

    def pass_turn(self) -> ActionResult:
        return self._apply(GameSession.pass_turn, "虚着成功。")

    def resign(self) -> ActionResult:
        if self._session is not None and self._session.is_ai_turn:
            return self._result(False, "请在玩家自己的轮次认输。")
        return self._apply(GameSession.resign, "当前行棋方已认输。")

    def undo(self) -> ActionResult:
        """移除最后一手落子或虚着，通过重放恢复规则内部的历史。"""
        if self._session is None:
            return self._result(False, "请先开局。")
        if self._session.phase is not Phase.PLAYING:
            return self._result(False, "对局已结束，不能悔棋。")
        record = self._session.record()
        if not record.actions:
            return self._result(False, "没有可撤销的落子或虚着。")
        if record.undo_used >= UNDO_LIMIT:
            return self._result(False, f"本局已达到 {UNDO_LIMIT} 次悔棋上限。")
        previous = replace(record, actions=record.actions[:-1], undo_used=record.undo_used + 1)
        self._session = self._factory.replay(previous)
        self._revision = object()
        return self._result(True, "已悔棋一步。")

    def save(self, filename: str | Path) -> ActionResult:
        if self._session is None:
            return self._result(False, "请先开局。")
        try:
            self._repository.save(filename, self._session.record())
        except (OSError, ValueError) as error:
            return self._result(False, f"保存失败：{error}")
        return self._result(True, "已保存棋局。")

    def load(self, filename: str | Path) -> ActionResult:
        try:
            record = self._repository.load(filename)
            # 文件与每一手都校验通过后才替换当前对局。
            session = self._factory.replay(record)
        except (OSError, ValueError) as error:
            return self._result(False, f"读取失败：{error}")
        self._session = session
        self._revision = object()
        return self._result(True, "已读取棋局。")

    def status(self) -> ActionResult:
        return self._result(True, "当前棋局。" if self._session else "尚未开局。")

    def _apply(self, operation: Callable[[GameSession], None], message: str) -> ActionResult:
        if self._session is None:
            return self._result(False, "请先开局。")
        try:
            operation(self._session)
        except ValueError as error:
            return self._result(False, str(error))
        self._revision = object()
        return self._result(True, message)

    def _start(self, game_type: str, size: int, players: Players, message: str) -> ActionResult:
        try:
            self._session = self._factory.create(game_type, size, players=players)
        except ValueError as error:
            return self._result(False, str(error))
        self._revision = object()
        return self._result(True, message)

    def _result(self, ok: bool, message: str) -> ActionResult:
        return ActionResult(ok, message, self._session.view() if self._session else None)
