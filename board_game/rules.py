"""定义棋种共用的落子接口和五子棋规则。"""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from .model import Board, GoScore, Stone


@dataclass(frozen=True)
class RuleResult:
    """棋种规则产生的胜负或计分结果。空结果表示继续对局。"""

    winner: Stone | None = None
    draw: bool = False
    score: GoScore | None = None


class GameRules(ABC):
    """规则策略接口，由对局传入当前棋盘、坐标和行棋方。"""

    allows_pass = False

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
