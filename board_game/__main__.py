import tkinter as tk

from .game import GameController, GameFactory
from .gui import GameWindow


def main() -> None:
    root = tk.Tk()
    GameWindow(root, GameController(GameFactory()))
    root.mainloop()


if __name__ == "__main__":
    main()

