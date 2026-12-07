"""覆盖黑白棋规则、阶段一存档兼容和双客户端接入。"""

from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
import unittest

from board_game.game import GameController
from board_game.model import Board, Phase, Stone
from board_game.rules import OthelloRules
from board_game.session import GameFactory
from board_game.ui.console import Console
from board_game.ui.desktop import GameWindow


class OthelloTest(unittest.TestCase):
    def setUp(self):
        self.game = GameController(GameFactory())

    def test_opening_invalid_moves_and_restart(self):
        self.assertFalse(self.game.new_game("othello", 9).ok)
        initial = self.game.new_game("othello", 8).view
        self.assertIs(initial.cells[3][3], Stone.WHITE)
        self.assertIs(initial.cells[3][4], Stone.BLACK)
        self.assertEqual(set(OthelloRules.legal_moves(initial.cells, Stone.BLACK)),
                         {(2, 3), (3, 2), (4, 5), (5, 4)})
        for point in ((3, 3), (0, 0), (8, 0)):
            rejected = self.game.play(*point)
            self.assertFalse(rejected.ok)
            self.assertEqual(rejected.view, initial)
        self.assertFalse(self.game.pass_turn().ok)
        move = self.game.play(2, 3)
        self.assertTrue(move.ok)
        self.assertIs(move.view.cells[3][3], Stone.BLACK)
        self.assertIs(move.view.turn, Stone.WHITE)
        self.assertEqual(self.game.restart().view, initial)

    def test_one_move_flips_eight_directions(self):
        board = Board(8)
        for dr, dc in OthelloRules.DIRECTIONS:
            board.place(3 + dr, 3 + dc, Stone.WHITE)
            board.place(3 + 2 * dr, 3 + 2 * dc, Stone.BLACK)
        result = OthelloRules().play(board, 3, 3, Stone.BLACK)
        self.assertIs(result.winner, Stone.BLACK)
        self.assertEqual(sum(row.count(Stone.BLACK) for row in board.snapshot()), 17)
        self.assertFalse(board.full)

    def test_forced_pass_then_full_board_win(self):
        board = Board(8)
        for row in range(8):
            for col in range(8):
                if (row, col) not in {(0, 0), (7, 7)}:
                    stone = Stone.WHITE if (row, col) in {(0, 1), (7, 6)} else Stone.BLACK
                    board.place(row, col, stone)
        rules = OthelloRules()
        self.assertIs(rules.play(board, 0, 0, Stone.BLACK).skipped, Stone.WHITE)
        self.assertIs(rules.play(board, 7, 7, Stone.BLACK).winner, Stone.BLACK)
        self.assertTrue(board.full)

    def test_undo_and_saved_game_recreate_starting_disks(self):
        with TemporaryDirectory() as directory:
            filename = Path(directory) / "局面.json"
            initial = self.game.new_game("othello", 8).view
            saved = self.game.play(2, 3).view
            self.assertTrue(self.game.save(filename).ok)
            self.assertEqual(self.game.undo().view.cells, initial.cells)
            self.assertEqual(self.game.load(filename).view, saved)

            # 直接读入第一阶段格式的围棋棋谱，校验虚着和轮次。
            filename.write_text(
                '{"version":1,"game":"go","size":8,"undo_used":0,"actions":[[0,0],"pass"]}',
                encoding="utf-8",
            )
            legacy = self.game.load(filename).view
            self.assertEqual(legacy.game_type, "go")
            self.assertIs(legacy.cells[0][0], Stone.BLACK)
            self.assertIs(legacy.turn, Stone.BLACK)

    def test_console_opens_othello_and_reports_disk_count(self):
        source = StringIO("new othello 8\nmove 3 4\nresign\nquit\n")
        output = StringIO()
        Console(self.game, source, output).run()
        self.assertIn("黑白棋 8×8", output.getvalue())
        self.assertIn("黑 4 子　白 1 子", output.getvalue())
        self.assertIn("黑方获胜（对方认输）", output.getvalue())

    def test_gui_cell_click_flips_a_disk(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        window = GameWindow(root, self.game)
        window._game.set("黑白棋")
        window._start()
        root.update()
        self.assertEqual(window._size.get(), "8")
        self.assertEqual(len(window.board.find_withtag("grid")), 18)
        self.assertEqual(len(window.board.find_withtag("stone")), 4)
        x = round(24 + 3.5 * window.board._step)
        y = round(24 + 2.5 * window.board._step)
        window.board.event_generate("<Button-1>", x=x, y=y)
        root.update()
        self.assertEqual(len(window.board.find_withtag("stone")), 5)
        self.assertIn("黑 4 子", window._score.get())
