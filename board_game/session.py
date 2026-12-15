"""对局状态、棋种工厂和棋谱重放。"""

from dataclasses import replace
from uuid import uuid4

from .model import (
    AccountIds, Action, Board, GameEvent, GameRecord, GameView, GoScore, Participant,
    Phase, Players, Stone, UNDO_LIMIT,
)
from .rules import GameRules, GoRules, GomokuRules, OthelloRules, RuleResult


class GameSession:
    """持有单局的棋盘和规则策略，统一管理轮次与终局状态。"""

    def __init__(
        self, game_type: str, board: Board, rules: GameRules,
        undo_used: int = 0, players: Players = Players(), *,
        match_id: str | None = None, accounts: AccountIds = (None, None),
    ):
        self._game_type = game_type
        self._board = board
        rules.setup(board)
        self._rules = rules
        self._undo_used = undo_used
        self._players = players
        self._match_id = match_id if match_id is not None else uuid4().hex
        self.accounts = accounts
        self._actions: list[Action] = []
        self._events: list[GameEvent] = []
        self._resigned: Stone | None = None
        self._turn: Stone | None = Stone.BLACK
        self._phase = Phase.PLAYING
        self._winner: Stone | None = None
        self._score: GoScore | None = None
        self._skipped: Stone | None = None

    @property
    def phase(self) -> Phase:
        return self._phase

    @property
    def is_ai_turn(self) -> bool:
        return self._turn is not None and self._players.at(self._turn) is not Participant.HUMAN

    def play(self, row: int, col: int) -> None:
        """提交当前玩家的一手棋。规则校验成功后才更新对局状态。"""
        stone = self._require_turn()
        self._finish_turn(self._rules.play(self._board, row, col, stone), stone)
        self._record_action((row, col))

    def pass_turn(self) -> None:
        """向当前棋种提交虚着，沿用落子后的轮次和终局更新流程。"""
        stone = self._require_turn()
        self._finish_turn(self._rules.pass_turn(self._board, stone), stone)
        self._record_action("pass")

    def resign(self) -> None:
        """当前行棋方认输，对方立即获胜。"""
        stone = self._require_turn()
        self._finish_turn(RuleResult(winner=stone.opponent()), stone)
        self._resigned = stone
        self._record_action("resign")

    def _record_action(self, action: Action) -> None:
        self._actions.append(action)
        self._events.append(action)

    def _require_turn(self) -> Stone:
        if self._turn is None:
            raise ValueError("对局已结束，请开新局。")
        return self._turn

    def _finish_turn(self, result: RuleResult, stone: Stone) -> None:
        # 胜方由规则返回，围棋的结算结果可能与最后行动的一方不同。
        self._score = result.score
        self._winner = result.winner
        self._skipped = result.skipped
        if self._winner is not None:
            self._phase = Phase.WON
        elif result.draw:
            self._phase = Phase.DRAW
        # 当对方无合法步而本方仍可走时，自动跳过对方并保留本方轮次。
        self._turn = None
        if self._phase is Phase.PLAYING:
            self._turn = stone if result.skipped is not None else stone.opponent()

    def view(self) -> GameView:
        """创建某一时刻的对局快照，供界面显示和测试断言使用。"""
        return GameView(
            self._game_type, self._board.snapshot(), self._turn, self._phase,
            self._winner, self._rules.allows_pass, self._score, self._resigned,
            UNDO_LIMIT - self._undo_used, self._skipped, self._players,
        )

    def record(self) -> GameRecord:
        """生成不可变棋谱，供存档与悔棋共用。"""
        return GameRecord(
            self._game_type, self._board.size, tuple(self._actions), self._undo_used, self._players,
            self._match_id, self.accounts, tuple(self._events),
        )


class GameFactory:
    """按棋种选择规则，并为每局创建独立的棋盘和会话。"""

    def __init__(self) -> None:
        # 登记规则构造器，每局独占围棋的重复局面和虚着记录。
        self._rules = {"gomoku": GomokuRules, "go": GoRules, "othello": OthelloRules}

    def create(
        self, game_type: str, size: int, *, undo_used: int = 0, players: Players = Players(),
        match_id: str | None = None, accounts: AccountIds = (None, None),
    ) -> GameSession:
        if game_type not in self._rules:
            raise ValueError("未知棋种，请选择五子棋、围棋或黑白棋。")
        if game_type != "othello" and players != Players():
            raise ValueError("目前 AI 对战支持黑白棋。")
        if accounts[0] is not None and accounts[0] == accounts[1]:
            raise ValueError("同一账户不能同时执黑与执白。")
        if any(account is not None and role is not Participant.HUMAN
               for account, role in zip(accounts, (players.black, players.white), strict=True)):
            raise ValueError("AI 席位不能绑定玩家账户。")
        return GameSession(
            game_type, Board(size), self._rules[game_type](), undo_used, players,
            match_id=match_id, accounts=accounts,
        )

    def replay(self, record: GameRecord) -> GameSession:
        """验证有效棋谱与录像，并返回最后一步的独立对局。"""
        return self._restore(record)

    def recording(self, record: GameRecord) -> tuple[tuple[GameEvent | None, GameView], ...]:
        """按操作顺序保留只读快照，第一帧为该棋种的初始盘面。"""
        frames = []
        self._restore(record, frames)
        return tuple(frames)

    def undo(self, session: GameSession) -> GameSession:
        record = session.record()
        if session.phase is not Phase.PLAYING:
            raise ValueError("对局已结束，不能悔棋。")
        if not record.actions:
            raise ValueError("没有可撤销的落子或虚着。")
        if record.undo_used >= UNDO_LIMIT:
            raise ValueError(f"本局已达到 {UNDO_LIMIT} 次悔棋上限。")
        previous = replace(record, actions=record.actions[:-1], undo_used=record.undo_used + 1, events=None)
        restored = self._restore(previous)
        restored._events = [*record.events, "undo"]
        return restored

    def _restore(
        self, record: GameRecord, frames: list[tuple[GameEvent | None, GameView]] | None = None,
    ) -> GameSession:
        events = record.actions if record.events is None else record.events
        initial_undos = record.undo_used - events.count("undo")
        if not 0 <= initial_undos <= UNDO_LIMIT:
            raise ValueError("录像的悔棋计数与存档不一致。")
        session = self.create(
            record.game_type, record.size, undo_used=initial_undos, players=record.players,
            match_id=record.match_id, accounts=record.accounts,
        )
        if frames is not None:
            frames.append((None, session.view()))
        for index, event in enumerate(events, start=1):
            try:
                if event == "undo":
                    session = self.undo(session)
                elif event == "pass":
                    session.pass_turn()
                elif event == "resign":
                    if session.is_ai_turn:
                        raise ValueError("不能替 AI 认输。")
                    session.resign()
                else:
                    session.play(*event)
            except ValueError as error:
                raise ValueError(f"第 {index} 步录像无效：{error}") from error
            if frames is not None:
                frames.append((event, session.view()))
        if session.record().actions != record.actions:
            raise ValueError("录像终点与存档棋谱不一致。")
        return session
