"""接受键盘命令并输出棋盘的控制台客户端。"""

from getpass import getpass
import shlex
import sys
from typing import TextIO

from ..ai import choose_move
from ..game import ActionResult, GameController
from ..model import GameView, Participant, Players, Stone
from .presentation import GAME_NAMES, players_text, replay_text, score_text, status_text


class Console:
    """先构造命令表，再将输入交给控制器和视图组件。"""

    HELP = (
        '命令：new <gomoku|go|othello> <尺寸>（黑白棋固定 8），restart，move <行> <列>，pass（围棋），'
        'undo，resign，save "<路径>"，load "<路径>"，status，help on/off，quit。'
        ' 行列从 1 开始。围棋虚着前请在行棋中提去死子。\n'
        'AI 对战：new othello 8 <黑方角色> <白方角色>，角色为 human、ai1 或 ai2。'
        ' step 单步，auto on/off 开始或暂停自动行棋，Ctrl+C 暂停连续 AI。\n'
        '账户：register/login <black|white> <用户名>，logout <black|white>。\n'
        '回放：replay "<路径>"，prev，next，live 退出回放。'
    )

    def __init__(self, controller: GameController, source: TextIO, output: TextIO):
        self._controller = controller
        self._auto_ai = False
        self._source = source
        self._output = output
        self._help_visible = True
        self._commands = {
            "new": ((2, 4), self._new_game),
            "restart": (0, lambda: self._prepare_match(controller.restart())),
            "move": (2, lambda row, col: controller.play(int(row) - 1, int(col) - 1)),
            "pass": (0, controller.pass_turn),
            "undo": (0, self._undo),
            "resign": (0, controller.resign),
            "save": (1, controller.save),
            "load": (1, lambda path: self._prepare_match(controller.load(path))),
            "step": (0, self._step_ai),
            "auto": (1, self._set_auto),
            "status": (0, controller.status),
            "register": (2, lambda side, user: self._authenticate(side, user, register=True)),
            "login": (2, self._authenticate),
            "logout": (1, self._logout),
            "replay": (1, controller.open_replay),
            "prev": (0, lambda: controller.step_replay(-1)),
            "next": (0, lambda: controller.step_replay(1)),
            "live": (0, controller.close_replay),
            "help": (1, self._toggle_help),
        }

    def run(self) -> None:
        self._write("棋类对战平台。")
        self._write(self.HELP)
        while True:
            self._run_ai()
            print("> ", end="", file=self._output, flush=True)
            try:
                line = self._source.readline()
            except KeyboardInterrupt:
                line = ""
            if not line or not self._handle(line):
                self._write("已退出。")
                return

    def _handle(self, line: str) -> bool:
        try:
            # 支持带引号的路径，并原样保留 Windows 路径中的反斜杠。
            lexer = shlex.shlex(line, posix=True)
            lexer.whitespace_split = True
            lexer.commenters = ""
            lexer.escape = ""
            tokens = list(lexer)
        except ValueError:
            self._write("错误：请为路径补齐引号。")
            return True

        if not tokens:
            self._write("错误：请输入命令。")
            return True

        command, *arguments = tokens
        command = command.lower()
        if command == "quit" and not arguments:
            return False
        entry = self._commands.get(command)
        if entry is None:
            self._write("错误：未知命令或 quit 带有参数。")
            return True
        count, execute = entry
        accepted = count if isinstance(count, tuple) else (count,)
        if len(arguments) not in accepted:
            counts = " 或 ".join(map(str, accepted))
            self._write(f"错误：{command} 需要 {counts} 个参数。")
            return True
        try:
            result = execute(*arguments)
        except ValueError:
            self._write("错误：尺寸和坐标须为整数。")
            return True
        self._display(result)
        return True

    def _authenticate(self, side: str, user: str, *, register: bool = False) -> ActionResult:
        try:
            seat = Stone(side.lower())
        except ValueError:
            return ActionResult(False, "席位须为 black 或 white。", None)
        try:
            if self._source is sys.stdin and self._source.isatty():
                password = getpass("密码：")
            else:
                self._write("密码：")
                password = self._source.readline().rstrip("\r\n")
        except (EOFError, KeyboardInterrupt):
            return ActionResult(False, "已取消密码输入。", None)
        return self._controller.sign_in(seat, user, password, register=register)

    def _logout(self, side: str) -> ActionResult:
        try:
            seat = Stone(side.lower())
        except ValueError:
            return ActionResult(False, "席位须为 black 或 white。", None)
        return self._controller.sign_out(seat)

    def _new_game(
        self, game: str, size: str, black: str = "human", white: str = "human",
    ) -> ActionResult:
        try:
            players = Players(Participant(black.lower()), Participant(white.lower()))
        except ValueError:
            return ActionResult(False, "执棋角色须为 human、ai1 或 ai2。", None)
        return self._prepare_match(self._controller.new_game(game.lower(), int(size), players))

    def _prepare_match(self, result: ActionResult) -> ActionResult:
        if result.ok and result.view is not None:
            # 人机对战默认自动响应；纯 AI 对战先留在命令提示符，便于单步观看。
            self._auto_ai = not result.view.players.all_ai
        return result

    def _undo(self) -> ActionResult:
        result = self._controller.undo()
        if result.ok and self._controller.ai_turn() is not None:
            self._auto_ai = False
            return ActionResult(True, result.message + "输入 step 或 auto on 继续 AI。", result.view)
        return result

    def _step_ai(self) -> ActionResult:
        turn = self._controller.ai_turn()
        if turn is None:
            return ActionResult(False, "当前没有等待行动的 AI。", None)
        return self._controller.play_ai(turn, *choose_move(turn))

    def _set_auto(self, mode: str) -> ActionResult:
        if mode not in ("on", "off"):
            return ActionResult(False, "请输入 auto on 或 auto off。", None)
        self._auto_ai = mode == "on"
        return ActionResult(True, "AI 自动行棋已启用。" if self._auto_ai else "AI 已暂停。", None)

    def _run_ai(self) -> None:
        try:
            while self._auto_ai and self._controller.ai_turn() is not None:
                result = self._step_ai()
                self._display(result)
                if not result.ok:
                    self._auto_ai = False
        except KeyboardInterrupt:
            self._auto_ai = False
            self._write("AI 已暂停，可输入 auto on 继续。")

    def _toggle_help(self, mode: str) -> ActionResult:
        if mode not in ("on", "off"):
            return ActionResult(False, "请输入 help on 或 help off。", None)
        self._help_visible = mode == "on"
        if self._help_visible:
            self._write(self.HELP)
        return ActionResult(True, "操作提示已" + ("显示。" if self._help_visible else "隐藏。"), None)

    def _display(self, result: ActionResult) -> None:
        self._write(result.message if result.ok else f"错误：{result.message}")
        if result.ok and result.view is not None:
            if result.replay is not None:
                self._write(replay_text(result.replay))
            self._display_board(result.view)
            if self._help_visible:
                self._write("输入 help off 隐藏提示，help on 查看命令。")

    def _display_board(self, view: GameView) -> None:
        self._write(
            f"{GAME_NAMES[view.game_type]} {view.size}×{view.size}  "
            f"{status_text(view)}  剩余悔棋 {view.undo_remaining} 次"
        )
        self._write(players_text(view))
        self._write("   " + " ".join(f"{col:2}" for col in range(1, view.size + 1)))
        glyphs = {Stone.BLACK: "X", Stone.WHITE: "O", None: "."}
        for row, cells in enumerate(view.cells, start=1):
            self._write(f"{row:2} " + " ".join(f"{glyphs[cell]:>2}" for cell in cells))
        self._write("X 黑棋  O 白棋  . 空位")
        score = score_text(view)
        if score:
            self._write(score)

    def _write(self, message: str) -> None:
        print(message, file=self._output)
