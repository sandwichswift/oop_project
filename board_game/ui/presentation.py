"""两个客户端共用的状态与计分文案。"""

from ..game import ReplayPosition
from ..model import AccountProfile, GameView, Participant, Phase, Stone

GAME_NAMES = {"gomoku": "五子棋", "go": "围棋", "othello": "黑白棋"}


PLAYER_NAMES = {
    Participant.HUMAN: "玩家",
    Participant.AI1: "一级 AI",
    Participant.AI2: "二级 AI",
}


def players_text(view: GameView) -> str:
    labels = (
        account_text(account) if role is Participant.HUMAN else PLAYER_NAMES[role]
        for role, account in zip((view.players.black, view.players.white), view.accounts, strict=True)
    )
    black, white = labels
    return f"黑方 {black} · 白方 {white}"


def account_text(profile: AccountProfile | None) -> str:
    if profile is None:
        return "游客"
    return f"{profile.username}（{profile.games} 局 {profile.wins} 胜）"


def replay_text(position: ReplayPosition) -> str:
    event = position.event
    if isinstance(event, tuple):
        row, col = event
        action = f"落子 {row + 1},{col + 1}"
    else:
        action = {None: "开局", "pass": "虚着", "resign": "认输", "undo": "悔棋"}[event]
    return f"回放 {position.index}/{position.total} · {action}"


def status_text(view: GameView) -> str:
    if view.phase is Phase.DRAW:
        return "平局"
    if view.phase is Phase.WON:
        winner = "黑方" if view.winner is Stone.BLACK else "白方"
        return f"{winner}获胜" if view.resigned is None else f"{winner}获胜（对方认输）"
    current = "黑方行棋" if view.turn is Stone.BLACK else "白方行棋"
    if view.skipped is not None:
        skipped = "黑方" if view.skipped is Stone.BLACK else "白方"
        return f"{skipped}无合法步，自动弃权。{current}"
    return current


def score_text(view: GameView) -> str:
    if view.game_type == "othello":
        black = sum(row.count(Stone.BLACK) for row in view.cells)
        white = sum(row.count(Stone.WHITE) for row in view.cells)
        return f"黑 {black} 子　白 {white} 子"
    score = view.score
    if score is None:
        return ""
    return (
        f"黑 {score.black_total:g} = {score.black_stones} 子 + {score.black_area} 空\n"
        f"白 {score.white_total:g} = {score.white_stones} 子 + {score.white_area} 空"
        f" + 贴目 {score.komi:g}　中立 {score.neutral} 点"
    )
