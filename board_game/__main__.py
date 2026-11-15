"""通过 python -m board_game 启动桌面客户端。"""

import tkinter as tk

from .game import GameController, GameFactory
from .gui import GameWindow


def main() -> None:
    """装配规则工厂、对局控制器和主窗口，再进入 Tkinter 事件循环。"""
    root = tk.Tk()
    GameWindow(root, GameController(GameFactory()))
    root.mainloop()


if __name__ == "__main__":
    main()
