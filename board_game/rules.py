"""定义共用规则接口、五子棋与围棋的规则策略。"""

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass

from .model import Board, GoScore, Stone

Point = tuple[int, int]
Cell = Stone | None
Position = tuple[tuple[Cell, ...], ...]


@dataclass(frozen=True)
class RuleResult:
    """棋种规则产生的胜负或计分结果。空结果表示继续对局。"""

    winner: Stone | None = None
    draw: bool = False
    score: GoScore | None = None
    skipped: Stone | None = None


class GameRules(ABC):
    """规则策略接口，由对局传入当前棋盘、坐标和行棋方。"""

    allows_pass = False

    def setup(self, board: Board) -> None:
        """按棋种设置初始盘面，默认使用空棋盘。"""

    def pass_turn(self, board: Board, stone: Stone) -> RuleResult:
        raise ValueError("当前棋种不支持虚着。")

    @abstractmethod
    def play(self, board: Board, row: int, col: int, stone: Stone) -> RuleResult:
        """应用合法落子并返回对局状态。非法落子抛出 ValueError，棋盘保持原样。"""


class GomokuRules(GameRules):
    """实现自由五子棋，任一方连成至少五子即获胜。"""

    def play(self, board: Board, row: int, col: int, stone: Stone) -> RuleResult:
        if not board.contains(row, col):
            raise ValueError("落子坐标超出棋盘。")
        # 棋盘负责拒绝重复占位。成功落子后，新连线必经过本次落点。
        board.place(row, col, stone)

        # 四组行列步长分别对应横、竖、左上到右下、右上到左下。
        # 从落点向两端数同色连子，再补计落点本身。
        for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
            forward = self._count(board, row, col, dr, dc, stone)
            backward = self._count(board, row, col, -dr, -dc, stone)
            if 1 + forward + backward >= 5:
                return RuleResult(winner=stone)
        # 最后一手也可能形成五连，因此先判胜再判满盘平局。
        return RuleResult(draw=board.full)

    @staticmethod
    def _count(board: Board, row: int, col: int, dr: int, dc: int, stone: Stone) -> int:
        # 先移到落点的相邻位置，遇到边界、空位或异色棋子即停止。
        count = 0
        row, col = row + dr, col + dc
        while board.contains(row, col) and board.at(row, col) is stone:
            count += 1
            row, col = row + dr, col + dc
        return count


class OthelloRules(GameRules):
    """固定 8×8 黑白棋，落子须夹住至少一个对方棋子。"""

    SIZE = 8
    DIRECTIONS = (
        (-1, -1), (-1, 0), (-1, 1), (0, -1),
        (0, 1), (1, -1), (1, 0), (1, 1),
    )

    def setup(self, board: Board) -> None:
        if board.size != self.SIZE:
            raise ValueError("黑白棋使用 8×8 棋盘。")
        board.place(3, 3, Stone.WHITE)
        board.place(4, 4, Stone.WHITE)
        board.place(3, 4, Stone.BLACK)
        board.place(4, 3, Stone.BLACK)

    @classmethod
    def legal_moves(cls, position: Position, stone: Stone) -> dict[Point, tuple[Point, ...]]:
        """从只读盘面计算合法落点和各自的翻子集合。"""
        moves = {}
        for row, cells in enumerate(position):
            for col, cell in enumerate(cells):
                if cell is None and (flips := cls._flips(position, row, col, stone)):
                    moves[row, col] = flips
        return moves

    @classmethod
    def _flips(cls, position: Position, row: int, col: int, stone: Stone) -> tuple[Point, ...]:
        opponent = stone.opponent()
        captured: list[Point] = []
        for dr, dc in cls.DIRECTIONS:
            r, c = row + dr, col + dc
            line: list[Point] = []
            while 0 <= r < len(position) and 0 <= c < len(position):
                cell = position[r][c]
                if cell is not opponent:
                    # 只有连续对方棋子的另一端接到己方棋子，才翻转整段。
                    if cell is stone:
                        captured.extend(line)
                    break
                line.append((r, c))
                r, c = r + dr, c + dc
        return tuple(captured)

    def play(self, board: Board, row: int, col: int, stone: Stone) -> RuleResult:
        if not board.contains(row, col):
            raise ValueError("落子坐标超出棋盘。")
        if board.at(row, col) is not None:
            raise ValueError("该位置已有棋子。")
        captured = self._flips(board.snapshot(), row, col, stone)
        if not captured:
            raise ValueError("黑白棋落子必须夹住至少一枚对方棋子。")

        board.place(row, col, stone)
        for r, c in captured:
            board.flip(r, c)

        position = board.snapshot()
        opponent = stone.opponent()
        if self.legal_moves(position, opponent):
            return RuleResult()
        if self.legal_moves(position, stone):
            return RuleResult(skipped=opponent)

        black = sum(line.count(Stone.BLACK) for line in position)
        white = sum(line.count(Stone.WHITE) for line in position)
        if black == white:
            return RuleResult(draw=True)
        return RuleResult(winner=Stone.BLACK if black > white else Stone.WHITE)


def _neighbors(size: int, point: Point) -> Iterator[Point]:
    row, col = point
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        r, c = row + dr, col + dc
        if 0 <= r < size and 0 <= c < size:
            yield r, c


def _region(
    cells: Position | list[list[Cell]], start: Point
) -> tuple[set[Point], set[Cell]]:
    """用迭代 DFS 返回同类连通区域及与它相邻的其他颜色（含空点）。"""
    row, col = start
    color = cells[row][col]
    region = {start}
    boundary: set[Cell] = set()
    pending = [start]
    while pending:
        for r, c in _neighbors(len(cells), pending.pop()):
            neighbor = cells[r][c]
            if neighbor is not color:
                boundary.add(neighbor)
            elif (r, c) not in region:
                region.add((r, c))
                pending.append((r, c))
    return region, boundary


class GoRules(GameRules):
    """每局单独持有历史盘面和连续虚着数，重开时由工厂重新创建。"""

    allows_pass = True

    def __init__(self) -> None:
        self._positions: set[Position] = set()
        self._passes = 0

    def play(self, board: Board, row: int, col: int, stone: Stone) -> RuleResult:
        if not board.contains(row, col):
            raise ValueError("落子坐标超出棋盘。")
        if board.at(row, col) is not None:
            raise ValueError("该位置已有棋子。")

        before = board.snapshot()
        after, captured = self._trial(before, (row, col), stone)
        # 试下在临时棋盘进行。自杀或全盘同形时，棋盘与虚着历史均保持原样。
        board.place(row, col, stone)
        for r, c in captured:
            board.remove(r, c)
        self._positions.update((before, after))
        self._passes = 0
        return self._after_turn(after, stone.opponent())

    def pass_turn(self, board: Board, stone: Stone) -> RuleResult:
        self._passes += 1
        position = board.snapshot()
        if self._passes == 2:
            return self._settle(position)
        return self._after_turn(position, stone.opponent())

    def _trial(
        self, before: Position, point: Point, stone: Stone
    ) -> tuple[Position, set[Point]]:
        """在已确认是空交叉点的位置试下，返回新局面与被提棋子的坐标。"""
        row, col = point
        cells = [list(line) for line in before]
        cells[row][col] = stone
        checked: set[Point] = set()
        captured: set[Point] = set()
        for r, c in _neighbors(len(cells), point):
            if cells[r][c] is not stone.opponent() or (r, c) in checked:
                continue
            group, boundary = _region(cells, (r, c))
            checked.update(group)
            if None not in boundary:
                captured.update(group)

        # 先提尽无气的对方棋块，再检查己方。提子腾出的空位可能就是本方的气。
        for r, c in captured:
            cells[r][c] = None
        _, boundary = _region(cells, point)
        if None not in boundary:
            raise ValueError("禁着：落子后己方棋块无气。")

        after = tuple(tuple(line) for line in cells)
        if after in self._positions:
            raise ValueError("禁着：落子会重复先前的全盘局面。")
        return after, captured

    def _after_turn(self, position: Position, next_player: Stone) -> RuleResult:
        # 复用试下校验。找到一个可下点即停止，整盘无合法落点时结算。
        for row, cells in enumerate(position):
            for col, cell in enumerate(cells):
                if cell is None:
                    try:
                        self._trial(position, (row, col), next_player)
                    except ValueError:
                        continue
                    return RuleResult()
        return self._settle(position)

    def _settle(self, position: Position) -> RuleResult:
        score = self.score(position)
        black, white = score.black_total, score.white_total
        if black == white:
            return RuleResult(draw=True, score=score)
        winner = Stone.BLACK if black > white else Stone.WHITE
        return RuleResult(winner=winner, score=score)

    @staticmethod
    def score(position: Position) -> GoScore:
        """按盘上棋子与单色包围的空域计算面积，混合边界和无边界空域为中立。"""
        black_stones = white_stones = black_area = white_area = neutral = 0
        visited: set[Point] = set()
        for row, cells in enumerate(position):
            for col, cell in enumerate(cells):
                if cell is Stone.BLACK:
                    black_stones += 1
                elif cell is Stone.WHITE:
                    white_stones += 1
                elif (row, col) not in visited:
                    region, boundary = _region(position, (row, col))
                    visited.update(region)
                    if boundary == {Stone.BLACK}:
                        black_area += len(region)
                    elif boundary == {Stone.WHITE}:
                        white_area += len(region)
                    else:
                        neutral += len(region)
        return GoScore(black_stones, white_stones, black_area, white_area, neutral)
