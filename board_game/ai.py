"""黑白棋的两级 AI，仅读取控制器交给它的盘面。"""

from dataclasses import dataclass
from random import Random

from .model import GameView, Participant, Stone
from .rules import OthelloRules, Point, Position


@dataclass(frozen=True)
class AiTurn:
    """将只读局面与控制器发出的当前版本凭据绑定。"""

    revision: object
    view: GameView


class RandomAi:
    """在全部合法步中均匀随机选一步。"""

    def choose(self, position: Position, stone: Stone, rng: Random) -> Point:
        moves = tuple(OthelloRules.legal_moves(position, stone))
        return rng.choice(moves)


class HeuristicAi:
    """用角位、对手行动力和后期子差评估每个合法候选。"""

    _CORNERS = (
        ((0, 0), ((0, 1), (1, 0), (1, 1))),
        ((0, 7), ((0, 6), (1, 7), (1, 6))),
        ((7, 0), ((7, 1), (6, 0), (6, 1))),
        ((7, 7), ((7, 6), (6, 7), (6, 6))),
    )

    def choose(self, position: Position, stone: Stone, rng: Random) -> Point:
        scored = []
        for point, flips in OthelloRules.legal_moves(position, stone).items():
            cells = [list(row) for row in position]
            for row, col in (point, *flips):
                cells[row][col] = stone
            after = tuple(tuple(row) for row in cells)
            scored.append((point, self._score(after, point, stone)))
        best = max(score for _, score in scored)
        return rng.choice([point for point, score in scored if score == best])

    def _score(self, position: Position, point: Point, stone: Stone) -> int:
        opponent = stone.opponent()
        opponent_moves = OthelloRules.legal_moves(position, opponent)
        difference = sum(row.count(stone) - row.count(opponent) for row in position)
        if not opponent_moves and not OthelloRules.legal_moves(position, stone):
            # 可立即结束时优先确保胜负，避免被静态局面分数盖过。
            return (10_000 if difference > 0 else -10_000 if difference < 0 else 0) + difference

        value = -8 * len(opponent_moves)
        for (row, col), adjacent in self._CORNERS:
            corner = position[row][col]
            if corner is stone:
                value += 120
            elif corner is opponent:
                value -= 120
            elif point in adjacent:
                value -= 32

        empty = sum(row.count(None) for row in position)
        if empty <= 14:
            value += 3 * difference
        return value


def choose_move(turn: AiTurn, rng: Random | None = None) -> Point:
    """计算一步，最终合法性由调用方提交给同一控制器检查。"""
    stone = turn.view.turn
    if stone is None:
        raise ValueError("对局已经结束。")
    player = turn.view.players.at(stone)
    strategies = {Participant.AI1: RandomAi, Participant.AI2: HeuristicAi}
    if player not in strategies:
        raise ValueError("当前轮次属于玩家。")
    return strategies[player]().choose(turn.view.cells, stone, rng if rng is not None else Random())
