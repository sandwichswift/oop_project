"""两个客户端共用的状态与计分文案。"""

from ..model import GameView, Phase, Stone

GAME_NAMES = {"gomoku": "五子棋", "go": "围棋"}


def status_text(view: GameView) -> str:
    if view.phase is Phase.DRAW:
        return "平局"
    if view.phase is Phase.WON:
        winner = "黑方" if view.winner is Stone.BLACK else "白方"
        return f"{winner}获胜" if view.resigned is None else f"{winner}获胜（对方认输）"
    return "黑方行棋" if view.turn is Stone.BLACK else "白方行棋"


def score_text(view: GameView) -> str:
    score = view.score
    if score is None:
        return ""
    return (
        f"黑 {score.black_total:g} = {score.black_stones} 子 + {score.black_area} 空\n"
        f"白 {score.white_total:g} = {score.white_stones} 子 + {score.white_area} 空"
        f" + 贴目 {score.komi:g}　中立 {score.neutral} 点"
    )
