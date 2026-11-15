import tkinter as tk
import unittest

from board_game.game import GameController, GameFactory
from board_game.gui import GameWindow


class GuiTest(unittest.TestCase):
    def test_live_canvas_for_every_board_size(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        for size in range(8, 20):
            with self.subTest(size=size):
                panel = tk.Toplevel(root)
                game = GameController(GameFactory())
                window = GameWindow(panel, game)
                window._size.set(str(size))
                window._start()
                root.update()
                board = window.board
                self.assertEqual(len(board.find_withtag("grid")), 2 * size)
                self.assertEqual(board.position_at(24, 24), (0, 0))
                self.assertEqual(board.position_at(436, 436), (size - 1, size - 1))
                self.assertIsNone(board.position_at(0, 0))

                board.event_generate("<Button-1>", x=24, y=24)
                board.event_generate("<Button-1>", x=436, y=436)
                board.event_generate("<Button-1>", x=0, y=0)
                root.update()
                stones = board.find_withtag("stone")
                self.assertEqual(len(stones), 2)
                self.assertEqual(board.itemcget(stones[0], "fill"), "#242424")
                self.assertEqual(board.itemcget(stones[1], "fill"), "#fffdf5")
                self.assertEqual(window._status.get(), "黑方行棋")
                panel.destroy()

