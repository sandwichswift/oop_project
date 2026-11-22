"""使用可复现的围棋局面验证提子、禁着、虚着和结算。"""

import unittest

from board_game.game import GameController
from board_game.model import Board, GoScore, Phase, Stone
from board_game.rules import GoRules
from board_game.session import GameFactory, GameSession


class GoTest(unittest.TestCase):
    def setUp(self):
        self.game = GameController(GameFactory())
        self.assertTrue(self.game.new_game("go", 8).ok)

    def play_all(self, *moves):
        for row, col in moves:
            result = self.game.play(row, col)
            self.assertTrue(result.ok, result.message)
        return result.view

    def test_corner_capture_creates_a_liberty(self):
        # 白棋先占角点。黑棋封住两口气后提走它。
        view = self.play_all((0, 1), (0, 0), (1, 0))
        self.assertIsNone(view.cells[0][0])
        self.assertIs(view.cells[1][0], Stone.BLACK)
        attempt = self.game.play(0, 0)
        self.assertFalse(attempt.ok)
        self.assertIn("无气", attempt.message)
        self.assertEqual(attempt.view, view)

        # 两个相邻白子夹住角点，黑棋落在角点时可先提两子，再取得这两口气。
        self.game.restart()
        view = self.play_all((0, 2), (0, 1), (2, 0), (1, 0), (1, 1), (7, 7), (0, 0))
        self.assertIs(view.cells[0][0], Stone.BLACK)
        self.assertIsNone(view.cells[0][1])
        self.assertIsNone(view.cells[1][0])

    def test_capture_connected_group_on_edge(self):
        view = self.play_all((0, 2), (0, 0), (1, 0), (0, 1), (1, 1))
        self.assertIsNone(view.cells[0][0])
        self.assertIsNone(view.cells[0][1])
        self.assertIs(view.turn, Stone.WHITE)

    def test_invalid_moves_and_immediate_ko_recapture(self):
        view = self.play_all((1, 0), (1, 1), (2, 1), (0, 2), (0, 1), (2, 2))
        self.assertTrue(self.game.pass_turn().ok)
        view = self.play_all((1, 3), (1, 2))
        self.assertIsNone(view.cells[1][1])

        for point, message in (((1, 1), "重复"), ((1, 2), "已有"), ((8, 0), "超出")):
            with self.subTest(point=point):
                result = self.game.play(*point)
                self.assertFalse(result.ok)
                self.assertIn(message, result.message)
                self.assertEqual(result.view, view)

        # 双方在别处落子后，回提形成与历史不同的全盘图样。
        view = self.play_all((7, 7), (7, 6), (1, 1))
        self.assertIsNone(view.cells[1][2])
        self.assertIs(view.cells[1][1], Stone.WHITE)

    def test_pass_sequence_scoring_and_terminal_rejections(self):
        first = self.game.pass_turn()
        self.assertTrue(first.ok)
        self.assertIs(first.view.turn, Stone.WHITE)
        self.assertIsNone(first.view.score)

        # 虚着后的有效落子清零；此前的虚着不能与下一次虚着连算。
        self.play_all((7, 7), (0, 0))
        first = self.game.pass_turn()
        self.assertIs(first.view.phase, Phase.PLAYING)
        invalid = self.game.play(0, 0)
        self.assertFalse(invalid.ok)
        self.assertEqual(invalid.view, first.view)

        final = self.game.pass_turn().view
        self.assertEqual(final.score, GoScore(1, 1, 0, 0, 62))
        self.assertEqual((final.score.black_total, final.score.white_total), (1, 8.5))
        self.assertIs(final.winner, Stone.WHITE)
        self.assertIs(final.phase, Phase.WON)
        self.assertIsNone(final.turn)
        self.assertEqual(self.game.pass_turn().view, final)
        self.assertFalse(self.game.play(1, 1).ok)

        self.assertTrue(self.game.new_game("gomoku", 8).ok)
        self.assertFalse(self.game.pass_turn().ok)

    def test_single_color_empty_regions_and_neutral_area(self):
        board = Board(8)
        for point in ((0, 1), (1, 0)):
            board.place(*point, Stone.BLACK)
        for point in ((7, 6), (6, 7)):
            board.place(*point, Stone.WHITE)
        self.assertEqual(GoRules.score(board.snapshot()), GoScore(2, 2, 1, 1, 58))
        self.assertEqual(GoRules.score(Board(8).snapshot()), GoScore(0, 0, 0, 0, 64))

    def test_no_legal_placement_ends_nonfull_game(self):
        # 三个分离的黑眼。黑填一眼后还有两眼，白下任一空点都无法提黑且无气。
        board = Board(8)
        eyes = {(2, 2), (2, 5), (5, 2)}
        for r in range(8):
            for c in range(8):
                if (r, c) not in eyes:
                    board.place(r, c, Stone.BLACK)
        session = GameSession("go", board, GoRules())
        session.play(2, 2)
        view = session.view()
        self.assertIs(view.phase, Phase.WON)
        self.assertIs(view.winner, Stone.BLACK)
        self.assertEqual(view.score, GoScore(62, 0, 2, 0, 0))

    def test_restart_and_separate_games_reset_rule_history(self):
        factory = GameFactory()
        a = factory.create("go", 8)
        b = factory.create("go", 8)
        a.play(3, 3)
        b.play(3, 3)
        a.pass_turn()
        b.pass_turn()
        self.assertIs(b.view().phase, Phase.PLAYING)

        self.play_all((3, 3))
        self.assertTrue(self.game.pass_turn().ok)
        restart = self.game.restart().view
        self.assertEqual(restart.game_type, "go")
        self.assertIs(restart.turn, Stone.BLACK)
        self.assertIsNone(restart.cells[3][3])
        self.assertTrue(self.game.play(3, 3).ok)
        self.assertIs(self.game.pass_turn().view.phase, Phase.PLAYING)
