import unittest

from board_game.game import GameController, GameFactory
from board_game.model import Phase, Stone


class GomokuTest(unittest.TestCase):
    def setUp(self):
        self.game = GameController(GameFactory())

    def test_board_size_and_new_game_errors(self):
        for size in range(8, 20):
            with self.subTest(size=size):
                result = GameController(GameFactory()).new_game("gomoku", size)
                self.assertTrue(result.ok)
                self.assertEqual(result.view.size, size)

        for size in (-1, 7, 20, "8", 8.5, True):
            with self.subTest(size=size):
                result = self.game.new_game("gomoku", size)
                self.assertFalse(result.ok)
                self.assertIsNone(result.view)
        self.assertFalse(self.game.new_game("go", 8).ok)

    def test_turns_and_invalid_moves(self):
        self.assertFalse(self.game.play(0, 0).ok)
        self.assertFalse(self.game.restart().ok)
        start = self.game.new_game("gomoku", 8).view
        self.assertIs(start.turn, Stone.BLACK)
        after = self.game.play(0, 0).view
        self.assertIs(after.turn, Stone.WHITE)
        self.assertIs(after.cells[0][0], Stone.BLACK)

        for position in ((0, 0), (-1, 0), (8, 7), (0, 8), (0, "1")):
            with self.subTest(position=position):
                result = self.game.play(*position)
                self.assertFalse(result.ok)
                self.assertEqual(result.view, after)
        self.assertIs(self.game.play(7, 7).view.turn, Stone.BLACK)

    def test_restart(self):
        self.game.new_game("gomoku", 19)
        self.game.play(18, 18)
        self.assertFalse(self.game.new_game("gomoku", 8).ok)
        result = self.game.restart()
        self.assertTrue(result.ok)
        self.assertEqual(result.view.size, 19)
        self.assertIsNone(result.view.cells[18][18])
        self.assertIs(result.view.turn, Stone.BLACK)

    def test_four_win_directions_and_terminal_move(self):
        spare = [(7, 0), (7, 2), (7, 4), (7, 6)]
        for dr, dc, offset in ((0, 1, 0), (1, 0, 0), (1, 1, 0), (1, -1, 4)):
            with self.subTest(direction=(dr, dc)):
                game = GameController(GameFactory())
                game.new_game("gomoku", 8)
                line = [(i * dr, offset + i * dc) for i in (0, 1, 3, 4, 2)]
                for black, white in zip(line[:4], spare, strict=True):
                    self.assertTrue(game.play(*black).ok)
                    self.assertTrue(game.play(*white).ok)
                win = game.play(*line[-1]).view
                self.assertIs(win.phase, Phase.WON)
                self.assertIs(win.winner, Stone.BLACK)
                self.assertIsNone(win.turn)
                rejected = game.play(6, 7)
                self.assertFalse(rejected.ok)
                self.assertEqual(rejected.view, win)
                self.assertTrue(game.new_game("gomoku", 8).ok)

    def test_full_board_draw(self):
        self.game.new_game("gomoku", 8)
        black, white = [], []
        for row in range(8):
            for col in range(8):
                group = black if (row + col // 2) % 2 == 0 else white
                group.append((row, col))
        for black_move, white_move in zip(black, white, strict=True):
            self.assertIs(self.game.play(*black_move).view.phase, Phase.PLAYING)
            result = self.game.play(*white_move)
            self.assertTrue(result.ok)
        self.assertIs(result.view.phase, Phase.DRAW)
        self.assertIsNone(result.view.winner)
        self.assertFalse(self.game.play(0, 0).ok)

