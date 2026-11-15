from abc import ABC, abstractmethod

from .model import Board, Phase, Stone


class GameRules(ABC):
    @abstractmethod
    def play(self, board: Board, row: int, col: int, stone: Stone) -> Phase:
        """Apply a valid move or raise ValueError without changing the board."""


class GomokuRules(GameRules):
    def play(self, board: Board, row: int, col: int, stone: Stone) -> Phase:
        if not board.contains(row, col):
            raise ValueError("落子坐标超出棋盘。")
        board.place(row, col, stone)

        for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
            forward = self._count(board, row, col, dr, dc, stone)
            backward = self._count(board, row, col, -dr, -dc, stone)
            if 1 + forward + backward >= 5:
                return Phase.WON
        return Phase.DRAW if board.full else Phase.PLAYING

    @staticmethod
    def _count(board: Board, row: int, col: int, dr: int, dc: int, stone: Stone) -> int:
        count = 0
        row, col = row + dr, col + dc
        while board.contains(row, col) and board.at(row, col) is stone:
            count += 1
            row, col = row + dr, col + dc
        return count

