"""围棋落子、全盘同形禁着与面积计分。"""

from collections.abc import Iterator

from .model import Board, GoScore, Stone
from .rules import GameRules, RuleResult

Point = tuple[int, int]
Cell = Stone | None
Position = tuple[tuple[Cell, ...], ...]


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
