from dataclasses import dataclass

from .model import Board, GameView, Phase, Stone
from .rules import GameRules, GomokuRules


class GameSession:
    def __init__(self, game_type: str, board: Board, rules: GameRules):
        self._game_type = game_type
        self._board = board
        self._rules = rules
        self._turn: Stone | None = Stone.BLACK
        self._phase = Phase.PLAYING
        self._winner: Stone | None = None

    def play(self, row: int, col: int) -> None:
        stone = self._turn
        if stone is None:
            raise ValueError("对局已结束，请开新局。")
        self._phase = self._rules.play(self._board, row, col, stone)
        self._winner = stone if self._phase is Phase.WON else None
        self._turn = stone.opponent() if self._phase is Phase.PLAYING else None

    def view(self) -> GameView:
        return GameView(
            self._game_type, self._board.snapshot(), self._turn, self._phase, self._winner
        )


class GameFactory:
    def __init__(self) -> None:
        self._rules = {"gomoku": GomokuRules()}

    def create(self, game_type: str, size: int) -> GameSession:
        if game_type not in self._rules:
            raise ValueError("当前版本支持五子棋。")
        return GameSession(game_type, Board(size), self._rules[game_type])


@dataclass(frozen=True)
class ActionResult:
    ok: bool
    message: str
    view: GameView | None


class GameController:
    def __init__(self, factory: GameFactory):
        self._factory = factory
        self._session: GameSession | None = None

    def new_game(self, game_type: str, size: int) -> ActionResult:
        if self._session is not None and self._session.view().phase is Phase.PLAYING:
            return self._result(False, "对局进行中，请使用重开。")
        return self._start(game_type, size, "新局已开始。")

    def restart(self) -> ActionResult:
        if self._session is None:
            return self._result(False, "请先开局。")
        view = self._session.view()
        return self._start(view.game_type, view.size, "对局已重开。")

    def play(self, row: int, col: int) -> ActionResult:
        if self._session is None:
            return self._result(False, "请先开局。")
        try:
            self._session.play(row, col)
        except ValueError as error:
            return self._result(False, str(error))
        return self._result(True, "落子成功。")

    def _start(self, game_type: str, size: int, message: str) -> ActionResult:
        try:
            self._session = self._factory.create(game_type, size)
        except ValueError as error:
            return self._result(False, str(error))
        return self._result(True, message)

    def _result(self, ok: bool, message: str) -> ActionResult:
        return ActionResult(ok, message, self._session.view() if self._session else None)

