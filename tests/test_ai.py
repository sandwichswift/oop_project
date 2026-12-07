"""验证 AI 策略、两种自动对战模式和重新载入后的调度。"""

from collections import Counter
from io import StringIO
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep
import tkinter as tk
import unittest
from unittest.mock import patch

from board_game.ai import choose_move
from board_game.game import GameController
from board_game.model import Participant, Phase, Players, Stone
from board_game.session import GameFactory
from board_game.ui.console import Console
from board_game.ui.desktop import GameWindow


def benchmark(samples: int = 100) -> dict[Stone, Counter]:
    """复用控制器对弈，二级 AI 分别执黑和白，各使用同一组种子。"""
    results = {}
    for stronger in (Stone.BLACK, Stone.WHITE):
        black_ai = Participant.AI2 if stronger is Stone.BLACK else Participant.AI1
        white_ai = Participant.AI2 if stronger is Stone.WHITE else Participant.AI1
        counts = Counter(win=0, loss=0, draw=0)
        for seed in range(samples):
            controller = GameController(GameFactory())
            rng = {Stone.BLACK: Random(2 * seed), Stone.WHITE: Random(2 * seed + 1)}
            result = controller.new_game("othello", 8, Players(black_ai, white_ai))
            while (turn := controller.ai_turn()) is not None:
                result = controller.play_ai(turn, *choose_move(turn, rng[turn.view.turn]))
                if not result.ok:
                    raise AssertionError(result.message)
                if result.view.skipped is not None:
                    if result.view.turn is not result.view.skipped.opponent():
                        raise AssertionError("自动弃权后应由另一方继续行棋。")
            if result.view.phase is Phase.PLAYING:
                raise AssertionError("AI 对局未能走到终局。")
            if result.view.winner is None:
                counts["draw"] += 1
            elif result.view.winner is stronger:
                counts["win"] += 1
            else:
                counts["loss"] += 1
        results[stronger] = counts
    return results


class AiTest(unittest.TestCase):
    def setUp(self):
        self.game = GameController(GameFactory())

    def test_ai_selection_is_valid_and_players_cannot_move_for_ai(self):
        self.assertFalse(self.game.new_game("go", 8, Players(Participant.AI1)).ok)
        players = Players(Participant.AI2, Participant.HUMAN)
        opening = self.game.new_game("othello", 8, players).view
        self.assertEqual(self.game.play(2, 3).view, opening)
        self.assertFalse(self.game.resign().ok)
        turn = self.game.ai_turn()
        self.assertFalse(self.game.play_ai(turn, 0, 0).ok)
        valid = self.game.play_ai(turn, *choose_move(turn, Random(0)))
        self.assertTrue(valid.ok)
        self.assertIs(valid.view.turn, Stone.WHITE)
        self.assertIsNone(self.game.ai_turn())

    def test_load_restart_and_undo_invalidate_ai_and_preserve_roles(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "AI 棋局.json"
            players = Players(Participant.AI1, Participant.AI2)
            opening = self.game.new_game("othello", 8, players).view
            request = self.game.ai_turn()
            self.assertTrue(self.game.save(path).ok)
            self.assertEqual(self.game.restart().view, opening)
            self.assertFalse(self.game.play_ai(request, 2, 3).ok)
            request = self.game.ai_turn()
            self.assertEqual(self.game.load(path).view, opening)
            self.assertFalse(self.game.play_ai(request, 2, 3).ok)
            self.assertTrue(self.game.play_ai(self.game.ai_turn(), 2, 3).ok)
            white_request = self.game.ai_turn()
            undo = self.game.undo()
            self.assertEqual(undo.view.cells, opening.cells)
            self.assertEqual(undo.view.players, players)
            self.assertFalse(self.game.play_ai(white_request, 2, 2).ok)

            content = path.read_text(encoding="utf-8").replace('"ai1"', '"未知"')
            path.write_text(content, encoding="utf-8")
            failure = self.game.load(path)
            self.assertFalse(failure.ok)
            self.assertEqual(failure.view, undo.view)

    def test_console_human_vs_ai_uses_black_or_white(self):
        for roles, move in (("ai1 human", ""), ("human ai2", "move 3 4\n")):
            with self.subTest(roles=roles):
                game = GameController(GameFactory())
                output = StringIO()
                commands = StringIO(f"new othello 8 {roles}\n{move}status\nquit\n")
                Console(game, commands, output).run()
                self.assertIn("AI 落子成功", output.getvalue())
                self.assertIsNone(game.ai_turn())

    def test_console_ai_vs_ai_can_step_then_run_to_terminal(self):
        output = StringIO()
        source = StringIO("new othello 8 ai1 ai2\nstep\nauto on\nstatus\nquit\n")
        Console(self.game, source, output).run()
        result = output.getvalue()
        self.assertLess(result.index("AI 落子成功"), result.index("AI 自动行棋已启用"))
        self.assertIsNot(self.game.status().view.phase, Phase.PLAYING)

    def test_gui_pause_restart_and_discard_pending_ai_move(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        started, release = Event(), Event()

        def delayed(turn):
            started.set()
            release.wait(timeout=3)
            return choose_move(turn, Random(0))

        def pump_until(predicate):
            deadline = monotonic() + 2
            while not predicate() and monotonic() < deadline:
                root.update()
                sleep(.01)
            self.assertTrue(predicate())

        with patch("board_game.ui.desktop.choose_move", side_effect=delayed):
            window = GameWindow(root, self.game)
            window._game.set("黑白棋")
            window._black_role.set("一级 AI")
            window._white_role.set("二级 AI")
            window._start()
            try:
                pump_until(started.is_set)
                window._restart()
                window._toggle_ai()
                release.set()
                pump_until(window._ai_job[1].done)
                self.assertEqual(len(window.board.find_withtag("stone")), 4)
                window._toggle_ai()
                pump_until(lambda: len(window.board.find_withtag("stone")) == 5)
                self.assertIn("二级 AI", window._players_text.get())
            finally:
                release.set()

    def test_level_two_stably_beats_level_one(self):
        results = benchmark()
        for stone, counts in results.items():
            with self.subTest(stone=stone):
                self.assertEqual(sum(counts.values()), 100)
                self.assertGreaterEqual(counts["win"], 60, counts)
        self.assertGreaterEqual(sum(counts["win"] for counts in results.values()), 140)
