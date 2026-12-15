"""定义棋盘、行棋状态和供客户端读取的对局快照。"""

from dataclasses import dataclass
from enum import Enum
from typing import Literal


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
        # 落子与提子时更新占用数，判断满盘时可以直接比较棋盘容量。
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

    def remove(self, row: int, col: int) -> None:
        """取走一个已被提掉的棋子，同时维护棋盘占用数。"""
        if self.at(row, col) is None:
            raise ValueError("该位置没有棋子。")
        self._cells[row][col] = None
        self._occupied -= 1

    def flip(self, row: int, col: int) -> None:
        """翻转已占用格点的棋色，占用数量保持不变。"""
        stone = self.at(row, col)
        if stone is None:
            raise ValueError("不能翻转空位。")
        self._cells[row][col] = stone.opponent()

    def snapshot(self) -> tuple[tuple[Stone | None, ...], ...]:
        """将各行复制成不可变元组，让已发出的局面独立于后续落子。"""
        return tuple(tuple(row) for row in self._cells)


@dataclass(frozen=True)
class GoScore:
    """围棋双方盘上棋子、围住的空点、中立点和白贴目。"""

    black_stones: int
    white_stones: int
    black_area: int
    white_area: int
    neutral: int
    komi: float = 7.5

    @property
    def black_total(self) -> int:
        return self.black_stones + self.black_area

    @property
    def white_total(self) -> float:
        return self.white_stones + self.white_area + self.komi


class Participant(Enum):
    """对局一侧的行动来源，登录身份单独与执棋方关联。"""

    HUMAN = "human"
    AI1 = "ai1"
    AI2 = "ai2"


@dataclass(frozen=True)
class Players:
    black: Participant = Participant.HUMAN
    white: Participant = Participant.HUMAN

    def at(self, stone: Stone) -> Participant:
        return self.black if stone is Stone.BLACK else self.white

    @property
    def all_ai(self) -> bool:
        return self.black is not Participant.HUMAN and self.white is not Participant.HUMAN


@dataclass(frozen=True)
class AccountProfile:
    id: str
    username: str
    games: int
    wins: int


AccountIds = tuple[str | None, str | None]


# 双方共享次数。每次成功撤销一手才扣除次数，重开后重置。
UNDO_LIMIT = 3


@dataclass(frozen=True)
class GameView:
    """一次操作后的只读局面。终局时 turn 为空，有胜方时才设置 winner。"""

    game_type: str
    cells: tuple[tuple[Stone | None, ...], ...]
    turn: Stone | None
    phase: Phase
    winner: Stone | None
    allows_pass: bool = False
    score: GoScore | None = None
    resigned: Stone | None = None
    undo_remaining: int = UNDO_LIMIT
    skipped: Stone | None = None
    players: Players = Players()

    accounts: tuple[AccountProfile | None, AccountProfile | None] = (None, None)

    @property
    def size(self) -> int:
        return len(self.cells)


Action = tuple[int, int] | Literal["pass", "resign"]
GameEvent = Action | Literal["undo"]


@dataclass(frozen=True)
class GameRecord:
    """从棋种规定的初始盘面出发的有效棋谱。"""

    game_type: str
    size: int
    actions: tuple[Action, ...]
    undo_used: int = 0
    players: Players = Players()
    match_id: str | None = None
    accounts: AccountIds = (None, None)
    events: tuple[GameEvent, ...] | None = None
