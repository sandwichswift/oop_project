"""用真实 Tk 窗口验证棋盘绘制、坐标映射和鼠标事件。"""

import tkinter as tk
import unittest

from board_game.game import GameController
from board_game.session import GameFactory
from board_game.ui.desktop import GameWindow


class GuiTest(unittest.TestCase):
    def test_live_canvas_for_every_board_size(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        # 每个尺寸使用独立的子窗口和对局，避免绘制对象或轮次影响下一用例。
        for size in range(8, 20):
            with self.subTest(size=size):
                panel = tk.Toplevel(root)
                game = GameController(GameFactory())
                window = GameWindow(panel, game)
                window._size.set(str(size))
                window._start()
                # 先处理布局事件，让画布可接收接下来生成的鼠标事件。
                root.update()
                board = window.board
                # N 条横线和 N 条竖线构成 N×N 个交叉点。
                self.assertEqual(len(board.find_withtag("grid")), 2 * size)
                self.assertEqual(board.position_at(24, 24), (0, 0))
                self.assertEqual(board.position_at(436, 436), (size - 1, size - 1))
                self.assertIsNone(board.position_at(0, 0))

                # 左上、右下交叉点各下一子，画布边角的无效点击不增加棋子。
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

    def test_go_selector_capture_and_pass_button(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        window = GameWindow(root, GameController(GameFactory()))
        self.assertTrue(window._pass_button.instate(["disabled"]))
        window._game.set("围棋")
        window._size.set("8")
        window._start()
        root.update()
        self.assertTrue(window._pass_button.instate(["!disabled"]))
        # 在 8 线棋盘用真实鼠标事件提掉角上的白棋。
        for x, y in ((83, 24), (24, 24), (24, 83)):
            window.board.event_generate("<Button-1>", x=x, y=y)
        root.update()
        self.assertEqual(len(window.board.find_withtag("stone")), 2)
        window._pass_button.invoke()
        window._pass_button.invoke()
        self.assertEqual(window._status.get(), "黑方获胜")
        self.assertIn("黑 64", window._score.get())
        self.assertIn("白 7.5", window._score.get())
        self.assertTrue(window._pass_button.instate(["disabled"]))
