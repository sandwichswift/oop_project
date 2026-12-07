"""接受键盘命令并输出棋盘的控制台客户端。"""

import shlex
from typing import TextIO

from ..game import ActionResult, GameController
from ..model import GameView, Stone
from .presentation import GAME_NAMES, score_text, status_text


class Console:
    """先构造命令表，再将输入交给控制器和视图组件。"""

    HELP = (
        '命令：new <gomoku|go|othello> <尺寸>（黑白棋固定 8），restart，move <行> <列>，pass（围棋），'
        'undo，resign，save "<路径>"，load "<路径>"，status，help on/off，quit。'
        ' 行列从 1 开始。围棋虚着前请在行棋中提去死子。'
    )

    def __init__(self, controller: GameController, source: TextIO, output: TextIO):
        self._source = source
        self._output = output
        self._help_visible = True
        self._commands = {
            "new": (2, lambda game, size: controller.new_game(game.lower(), int(size))),
            "restart": (0, controller.restart),
            "move": (2, lambda row, col: controller.play(int(row) - 1, int(col) - 1)),
            "pass": (0, controller.pass_turn),
            "undo": (0, controller.undo),
            "resign": (0, controller.resign),
            "save": (1, controller.save),
            "load": (1, controller.load),
            "status": (0, controller.status),
            "help": (1, self._toggle_help),
        }

    def run(self) -> None:
        self._write("棋类对战平台。")
        self._write(self.HELP)
        while True:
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
        if len(arguments) != count:
            self._write(f"错误：{command} 需要 {count} 个参数。")
            return True
        try:
            result = execute(*arguments)
        except ValueError:
            self._write("错误：尺寸和坐标须为整数。")
            return True
        self._display(result)
        return True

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
            self._display_board(result.view)
            if self._help_visible:
                self._write("输入 help off 隐藏提示，help on 查看命令。")

    def _display_board(self, view: GameView) -> None:
        self._write(
            f"{GAME_NAMES[view.game_type]} {view.size}×{view.size}  "
            f"{status_text(view)}  剩余悔棋 {view.undo_remaining} 次"
        )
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
