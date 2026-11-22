"""启动桌面窗口或控制台客户端。"""

import argparse
import sys

from .game import GameController
from .session import GameFactory


def main() -> None:
    parser = argparse.ArgumentParser(description="本地双人棋类对战平台")
    parser.add_argument("--cli", action="store_true", help="使用键盘命令进行对局")
    options = parser.parse_args()
    controller = GameController(GameFactory())
    if options.cli:
        from .ui.console import Console

        Console(controller, sys.stdin, sys.stdout).run()
    else:
        import tkinter as tk

        from .ui.desktop import GameWindow

        root = tk.Tk()
        GameWindow(root, controller)
        root.mainloop()


if __name__ == "__main__":
    main()
