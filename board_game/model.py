from dataclasses import dataclass
from enum import Enum


class Stone(Enum):
    BLACK = "black"
    WHITE = "white"

    def opponent(self) -> "Stone":
        return Stone.WHITE if self is Stone.BLACK else Stone.BLACK


class Phase(Enum):
    PLAYING = "playing"
    WON = "won"
    DRAW = "draw"


class Board:
    def __init__(self, size: int):
        if type(size) is not int or not 8 <= size <= 19:
            raise ValueError("棋盘大小必须是 8 至 19 的整数。")
        self._size = size
        self._cells: list[list[Stone | None]] = [[None] * size for _ in range(size)]
        self._occupied = 0

    @property
    def size(self) -> int:
        return self._size

    @property
    def full(self) -> bool:
        return self._occupied == self.size ** 2

    def contains(self, row: int, col: int) -> bool:
        return (
            type(row) is int and type(col) is int
            and 0 <= row < self.size and 0 <= col < self.size
        )

    def at(self, row: int, col: int) -> Stone | None:
        if not self.contains(row, col):
            raise IndexError("落子坐标超出棋盘。")
        return self._cells[row][col]

    def place(self, row: int, col: int, stone: Stone) -> None:
        if self.at(row, col) is not None:
            raise ValueError("该位置已有棋子。")
        self._cells[row][col] = stone
        self._occupied += 1

    def snapshot(self) -> tuple[tuple[Stone | None, ...], ...]:
        return tuple(tuple(row) for row in self._cells)


@dataclass(frozen=True)
class GameView:
    game_type: str
    cells: tuple[tuple[Stone | None, ...], ...]
    turn: Stone | None
    phase: Phase
    winner: Stone | None

    @property
    def size(self) -> int:
        return len(self.cells)

