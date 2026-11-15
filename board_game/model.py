"""定义棋盘、行棋状态和供客户端读取的对局快照。"""

from dataclasses import dataclass
from enum import Enum


class Stone(Enum):
    """棋子的颜色，同时用于标识当前行棋方。"""

    BLACK = "black"
    WHITE = "white"

    def opponent(self) -> "Stone":
        return Stone.WHITE if self is Stone.BLACK else Stone.BLACK


class Phase(Enum):
    """已开局的状态，可为进行中、分出胜负或平局。"""

    PLAYING = "playing"
    WON = "won"
    DRAW = "draw"


class Board:
    """维护方形棋盘。行、列都从零开始，空位以 None 表示。"""

    def __init__(self, size: int):
        # 只接受整数尺寸，避免布尔值作为整数混入坐标或尺寸约定。
        if type(size) is not int or not 8 <= size <= 19:
            raise ValueError("棋盘大小必须是 8 至 19 的整数。")
        self._size = size
        self._cells: list[list[Stone | None]] = [[None] * size for _ in range(size)]
        # 随落子维护占用数，判断满盘时可以直接比较棋盘容量。
        self._occupied = 0

    @property
    def size(self) -> int:
        return self._size

    @property
    def full(self) -> bool:
        return self._occupied == self.size ** 2

    def contains(self, row: int, col: int) -> bool:
        """检查坐标类型和边界，防止负索引访问棋盘另一端。"""
        return (
            type(row) is int and type(col) is int
            and 0 <= row < self.size and 0 <= col < self.size
        )

    def at(self, row: int, col: int) -> Stone | None:
        if not self.contains(row, col):
            raise IndexError("落子坐标超出棋盘。")
        return self._cells[row][col]

    def place(self, row: int, col: int, stone: Stone) -> None:
        """向空交叉点放置棋子，校验通过后才修改格点和占用数。"""
        if self.at(row, col) is not None:
            raise ValueError("该位置已有棋子。")
        self._cells[row][col] = stone
        self._occupied += 1

    def snapshot(self) -> tuple[tuple[Stone | None, ...], ...]:
        """将各行复制成不可变元组，让已发出的局面独立于后续落子。"""
        return tuple(tuple(row) for row in self._cells)


@dataclass(frozen=True)
class GameView:
    """一次操作后的只读局面。终局时 turn 为空，有胜方时才设置 winner。"""

    game_type: str
    cells: tuple[tuple[Stone | None, ...], ...]
    turn: Stone | None
    phase: Phase
    winner: Stone | None

    @property
    def size(self) -> int:
        return len(self.cells)
