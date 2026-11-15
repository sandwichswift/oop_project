"""装配棋种策略、维护当前对局，并向客户端返回统一的操作结果。"""

from dataclasses import dataclass

from .model import Board, GameView, Phase, Stone
from .rules import GameRules, GomokuRules


class GameSession:
    """持有单局的棋盘和规则策略，统一管理轮次与终局状态。"""

    def __init__(self, game_type: str, board: Board, rules: GameRules):
        self._game_type = game_type
        self._board = board
        self._rules = rules
        self._turn: Stone | None = Stone.BLACK
        self._phase = Phase.PLAYING
        self._winner: Stone | None = None

    def play(self, row: int, col: int) -> None:
        """提交当前玩家的一手棋。规则校验成功后才更新对局状态。"""
        stone = self._turn
        if stone is None:
            raise ValueError("对局已结束，请开新局。")
        self._phase = self._rules.play(self._board, row, col, stone)
        # 胜方是完成终局落子的玩家。平局和胜局都清空行棋方。
        self._winner = stone if self._phase is Phase.WON else None
        self._turn = stone.opponent() if self._phase is Phase.PLAYING else None

    def view(self) -> GameView:
        """创建某一时刻的对局快照，供界面显示和测试断言使用。"""
        return GameView(
            self._game_type, self._board.snapshot(), self._turn, self._phase, self._winner
        )


class GameFactory:
    """按棋种选择规则，并为每局创建独立的棋盘和会话。"""

    def __init__(self) -> None:
        # 五子棋规则实例本身没有对局状态，同一工厂创建的棋局可复用它。
        self._rules = {"gomoku": GomokuRules()}

    def create(self, game_type: str, size: int) -> GameSession:
        if game_type not in self._rules:
            raise ValueError("当前版本支持五子棋。")
        return GameSession(game_type, Board(size), self._rules[game_type])


@dataclass(frozen=True)
class ActionResult:
    """客户端操作的成功标志、显示消息和当前快照。未开局时快照为空。"""

    ok: bool
    message: str
    view: GameView | None


class GameController:
    """客户端的统一入口，将可预期的操作错误转换为可显示的反馈。"""

    def __init__(self, factory: GameFactory):
        self._factory = factory
        self._session: GameSession | None = None

    def new_game(self, game_type: str, size: int) -> ActionResult:
        """在未开局或已终局时按指定棋种和尺寸开局。"""
        if self._session is not None and self._session.view().phase is Phase.PLAYING:
            return self._result(False, "对局进行中，请使用重开。")
        return self._start(game_type, size, "新局已开始。")

    def restart(self) -> ActionResult:
        """沿用当前对局的棋种和尺寸，将棋盘与行棋方恢复为开局状态。"""
        if self._session is None:
            return self._result(False, "请先开局。")
        view = self._session.view()
        return self._start(view.game_type, view.size, "对局已重开。")

    def play(self, row: int, col: int) -> ActionResult:
        """提交落子，并把越界、占位或终局等业务错误返回给客户端。"""
        if self._session is None:
            return self._result(False, "请先开局。")
        try:
            self._session.play(row, col)
        except ValueError as error:
            return self._result(False, str(error))
        return self._result(True, "落子成功。")

    def _start(self, game_type: str, size: int, message: str) -> ActionResult:
        try:
            # 工厂成功建局后才替换会话，尺寸或棋种校验失败时仍可查看原局。
            self._session = self._factory.create(game_type, size)
        except ValueError as error:
            return self._result(False, str(error))
        return self._result(True, message)

    def _result(self, ok: bool, message: str) -> ActionResult:
        return ActionResult(ok, message, self._session.view() if self._session else None)
