"""验收账户持久化、独立回放和存档兼容性。"""

from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Thread
import tkinter as tk
import unittest
from unittest.mock import patch

from board_game.accounts import AccountStore
from board_game.game import GameController
from board_game.model import Participant, Phase, Players, Stone
from board_game.session import GameFactory
from board_game.ui.console import Console
from board_game.ui.desktop import GameWindow


class RecordingTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        directory = Path(folder.name)
        self.database = directory / "账户.sqlite3"
        self.path = directory / "比赛 录像.json"
        self.store = AccountStore(self.database)
        self.game = GameController(GameFactory(), accounts=self.store)

    def test_two_accounts_resume_and_settle_only_once(self):
        self.assertTrue(self.game.sign_in(Stone.BLACK, "松柏", "fixture-one", register=True).ok)
        self.assertTrue(self.game.sign_in(Stone.WHITE, "白鹭", "fixture-two", register=True).ok)
        game = self.game
        self.assertTrue(game.new_game("gomoku", 8).ok)
        self.assertTrue(game.play(0, 0).ok)
        self.assertTrue(game.save(self.path).ok)
        saved = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(saved["version"], 3)
        self.assertEqual(saved["accounts"], [
            game.seat_account(Stone.BLACK).id, game.seat_account(Stone.WHITE).id,
        ])
        self.assertNotIn("fixture-", self.path.read_text(encoding="utf-8"))

        other = GameController(GameFactory(), accounts=AccountStore(self.database))
        self.assertFalse(other.load(self.path).ok)
        self.assertFalse(other.sign_in(Stone.BLACK, "松柏", "bad").ok)
        self.assertTrue(other.sign_in(Stone.BLACK, "松柏", "fixture-one").ok)
        self.assertFalse(other.sign_in(Stone.WHITE, "松柏", "fixture-one").ok)
        self.assertTrue(other.sign_in(Stone.WHITE, "白鹭", "fixture-two").ok)
        self.assertTrue(other.load(self.path).ok)

        # 两份已打开的进度同时结束，只有第一次对局结算记入账户。
        outcomes = []
        gate = Barrier(2)
        def finish(controller):
            gate.wait(timeout=3)
            outcomes.append(controller.resign())
        threads = [Thread(target=finish, args=(controller,)) for controller in (game, other)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=4)
        self.assertEqual(len(outcomes), 2)
        self.assertTrue(all(result.ok for result in outcomes))
        black, white = other.status().view.accounts
        self.assertEqual((black.games, black.wins, white.games, white.wins), (1, 1, 1, 0))
        self.assertFalse(other.load(self.path).ok)
        self.assertTrue(other.open_replay(self.path).ok)
        self.assertTrue(other.step_replay(1).ok)
        self.assertTrue(other.close_replay().ok)
        self.assertEqual(self.store.login("松柏", "fixture-one").games, 1)
        self.assertTrue(other.save(self.path).ok)
        self.assertTrue(other.load(self.path).ok)
        self.assertEqual(self.store.login("松柏", "fixture-one").games, 1)
        self.assertNotIn(b"fixture-one", self.database.read_bytes())

    def test_draw_counts_game_and_excludes_ai(self):
        black = self.store.register("晨光", "fixture")
        white = self.store.register("日落", "fixture")
        ids = (black.id, white.id)
        self.store.begin("draw-fixture", ids)
        self.store.settle("draw-fixture", ids, None)
        self.store.settle("draw-fixture", ids, None)
        profiles = self.store.profiles(ids)
        self.assertEqual([(p.games, p.wins) for p in profiles], [(1, 0), (1, 0)])

        game = self.game
        game.sign_in(Stone.BLACK, "晨光", "fixture")
        game.sign_in(Stone.WHITE, "日落", "fixture")
        start = game.new_game("othello", 8, Players(Participant.HUMAN, Participant.AI2))
        self.assertEqual(start.view.accounts[0].username, "晨光")
        self.assertIsNone(start.view.accounts[1])
        final = game.resign()
        self.assertEqual((final.view.accounts[0].games, final.view.accounts[0].wins), (2, 0))
        self.assertEqual(self.store.login("日落", "fixture").games, 1)

    def test_replay_preserves_capture_undo_and_live_match(self):
        game = self.game
        self.assertTrue(game.new_game("go", 8).ok)
        for position in ((0, 1), (0, 0), (1, 0)):
            self.assertTrue(game.play(*position).ok)
        self.assertTrue(game.undo().ok)
        self.assertTrue(game.play(1, 0).ok)
        self.assertTrue(game.pass_turn().ok)
        self.assertTrue(game.pass_turn().ok)
        terminal = game.status().view
        self.assertIsNot(terminal.phase, Phase.PLAYING)
        self.assertTrue(game.save(self.path).ok)
        self.assertTrue(game.new_game("othello", 8, Players(Participant.AI1)).ok)
        request = game.ai_turn()
        self.assertTrue(game.open_replay(self.path).ok)
        self.assertIsNone(game.ai_turn())
        self.assertFalse(game.play_ai(request, 2, 3).ok)
        self.assertFalse(game.undo().ok)
        self.assertFalse(game.save(self.path).ok)
        frames = [game.step_replay(1) for _ in range(7)]
        self.assertIsNone(frames[2].view.cells[0][0])
        self.assertEqual(frames[3].replay.event, "undo")
        self.assertIs(frames[3].view.cells[0][0], Stone.WHITE)
        self.assertEqual(frames[-1].view, terminal)
        self.assertEqual(game.step_replay(-1).replay.index, 6)
        self.assertEqual(game.close_replay().view.game_type, "othello")
        self.assertFalse(game.play_ai(request, 2, 3).ok)

    def test_legacy_recordings_and_inconsistent_v3(self):
        for version, data in (
            (1, {"game": "gomoku", "actions": [[0, 0]]}),
            (2, {"game": "othello", "actions": [[2, 3]], "players": ["ai1", "human"]}),
        ):
            record = {"version": version, "size": 8, "undo_used": 1, **data}
            self.path.write_text(json.dumps(record), encoding="utf-8")
            self.assertTrue(self.game.load(self.path).ok)
            self.assertEqual(self.game.open_replay(self.path).replay.total, 1)
            self.assertTrue(self.game.close_replay().ok)
        previous = self.game.status().view
        self.assertTrue(self.game.save(self.path).ok)
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        payload["events"] = []
        self.path.write_text(json.dumps(payload), encoding="utf-8")
        self.assertFalse(self.game.load(self.path).ok)
        self.assertFalse(self.game.open_replay(self.path).ok)
        self.assertEqual(self.game.status().view, previous)

    def test_console_end_to_end(self):
        source = StringIO(
            'register black 青松\nfixture\nnew gomoku 8\nmove 1 1\nresign\n'
            f'save "{self.path}"\nreplay "{self.path}"\nnext\nprev\nmove 2 2\nlive\nquit\n'
        )
        output = StringIO()
        Console(self.game, source, output).run()
        logs = output.getvalue()
        self.assertIn("青松（1 局 1 胜）", logs)
        self.assertIn("回放 1/2 · 落子 1,1", logs)
        self.assertIn("回放为只读", logs)
        self.assertNotIn("fixture", logs)

    def test_desktop_account_form_and_replay_buttons(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        window = GameWindow(root, self.game)
        window._account_dialog(Stone.BLACK)
        root.update()
        dialog = next(widget for widget in root.winfo_children() if isinstance(widget, tk.Toplevel))
        panel, = dialog.winfo_children()
        entries = [widget for widget in panel.winfo_children() if widget.winfo_class() == "TEntry"]
        entries[0].insert(0, "黑方测试")
        entries[1].insert(0, "fixture")
        next(widget for widget in panel.winfo_children()
             if widget.winfo_class() == "TButton" and widget.cget("text") == "注册").invoke()
        self.assertIn("黑方测试", window._seats_text.get())
        window._start_button.invoke()
        window._play((0, 0))
        with patch("board_game.ui.desktop.filedialog.asksaveasfilename", return_value=str(self.path)):
            window._game_buttons[2].invoke()
        with patch("board_game.ui.desktop.filedialog.askopenfilename", return_value=str(self.path)):
            window._open_replay()
        previous, following, close = window._playback_buttons
        self.assertTrue(previous.instate(["disabled"]))
        self.assertTrue(window._game_buttons[2].instate(["disabled"]))
        following.invoke()
        self.assertIn("回放 1/1", window._replay_text.get())
        self.assertEqual(len(window.board.find_withtag("stone")), 1)
        close.invoke()
        self.assertEqual(window._replay_text.get(), "")
