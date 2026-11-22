"""验证悔棋、认输、存档以及两个客户端的第一阶段操作。"""

from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
import unittest
from unittest.mock import patch

from board_game.game import GameController
from board_game.model import Phase, Stone
from board_game.session import GameFactory
from board_game.ui.console import Console
from board_game.ui.desktop import GameWindow


class StageOneTest(unittest.TestCase):
    def setUp(self):
        self.game = GameController(GameFactory())
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "当前 棋局.json"

    def play(self, *points):
        for point in points:
            result = self.game.play(*point)
            self.assertTrue(result.ok, result.message)

    def test_undo_limit_and_restart(self):
        self.assertFalse(self.game.undo().ok)
        empty = self.game.new_game("gomoku", 8).view
        self.assertFalse(self.game.undo().ok)
        for remaining in (2, 1, 0):
            self.play((0, 0))
            self.assertFalse(self.game.play(0, 0).ok)
            undo = self.game.undo()
            self.assertTrue(undo.ok)
            self.assertEqual(undo.view.cells, empty.cells)
            self.assertIs(undo.view.turn, Stone.BLACK)
            self.assertEqual(undo.view.undo_remaining, remaining)

        self.play((0, 0))
        rejected = self.game.undo()
        self.assertFalse(rejected.ok)
        self.assertIn("上限", rejected.message)
        self.assertIs(rejected.view.cells[0][0], Stone.BLACK)
        self.assertEqual(self.game.restart().view, empty)

    def test_undo_capture_then_pass_restores_both(self):
        self.game.new_game("go", 8)
        self.play((0, 1), (0, 0))
        self.assertTrue(self.game.pass_turn().ok)
        self.play((7, 7), (1, 0))
        self.assertIsNone(self.game.status().view.cells[0][0])
        undo = self.game.undo()
        self.assertTrue(undo.ok)
        self.assertIs(undo.view.cells[0][0], Stone.WHITE)
        self.assertIs(undo.view.turn, Stone.BLACK)

        # 先撤回白棋，再撤回黑棋虚着，确认随后一次虚着不会误判为第二次。
        self.assertTrue(self.game.undo().ok)
        undo = self.game.undo()
        self.assertTrue(undo.ok)
        first = self.game.pass_turn().view
        self.assertIs(first.phase, Phase.PLAYING)
        self.assertIs(first.turn, Stone.WHITE)

    def test_resignation_and_terminal_save_round_trip(self):
        for game_type in ("go", "gomoku"):
            with self.subTest(game_type=game_type):
                self.game.new_game(game_type, 8)
                self.play((0, 0))
                final = self.game.resign().view
                self.assertIs(final.phase, Phase.WON)
                self.assertIs(final.winner, Stone.BLACK)
                self.assertIs(final.resigned, Stone.WHITE)
                self.assertIsNone(final.score)
                self.assertFalse(self.game.play(2, 2).ok)
                self.assertFalse(self.game.undo().ok)
                self.assertTrue(self.game.save(self.path).ok)
                self.game.restart()
                self.assertEqual(self.game.load(self.path).view, final)

    def test_save_replays_turn_pass_undo_and_ko_history(self):
        self.game.new_game("go", 8)
        self.play((1, 0), (1, 1), (2, 1), (0, 2), (0, 1), (2, 2))
        self.assertTrue(self.game.pass_turn().ok)
        self.play((1, 3), (1, 2), (7, 7))
        self.assertTrue(self.game.undo().ok)
        self.assertTrue(self.game.pass_turn().ok)
        original = self.game.status().view
        self.assertTrue(self.game.save(self.path).ok)
        self.assertTrue(self.game.restart().ok)
        restored = self.game.load(self.path)
        self.assertTrue(restored.ok)
        self.assertEqual(restored.view, original)
        self.assertEqual(restored.view.undo_remaining, 2)
        self.assertIs(self.game.pass_turn().view.phase, Phase.WON)

        # 另存上一手为打劫提子时的局面，读档后仍拒绝立即回提。
        self.assertTrue(self.game.load(self.path).ok)
        self.assertTrue(self.game.undo().ok)
        self.assertTrue(self.game.save(self.path).ok)
        self.assertTrue(self.game.load(self.path).ok)
        self.assertIn("重复", self.game.play(1, 1).message)

    def test_read_validation_and_failed_save_keep_existing_data(self):
        self.game.new_game("gomoku", 8)
        self.play((0, 0))
        original = self.game.status().view
        self.assertFalse(self.game.load(self.path).ok)
        self.assertTrue(self.game.save(self.path).ok)
        saved = self.path.read_bytes()
        with patch.object(Path, "replace", side_effect=PermissionError("只读目标")):
            failed = self.game.save(self.path)
            self.assertFalse(failed.ok)
        self.assertEqual(self.path.read_bytes(), saved)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        self.assertFalse(self.game.save(self.path.parent / "无目录" / "棋局.json").ok)

        record = json.loads(saved)
        for bad in (
            b"\xff",
            b"{",
            b"{}",
            json.dumps(record | {"version": 2}),
            json.dumps(record | {"size": True}),
            json.dumps(record | {"undo_used": 4}),
            json.dumps(record | {"actions": [[False, 1]]}),
            json.dumps(record | {"actions": [[0, 0], [0, 0]]}),
            json.dumps(record | {"actions": ["resign", [1, 1]]}),
            json.dumps(record | {"actions": ["pass"]}),
        ):
            with self.subTest(bad=bad):
                self.path.write_bytes(bad if isinstance(bad, bytes) else bad.encode("utf-8"))
                result = self.game.load(self.path)
                self.assertFalse(result.ok)
                self.assertEqual(result.view, original)

    def test_console_commands_and_quoted_windows_path(self):
        commands = StringIO(
            'bad\nnew go 7\nnew go 8\nmove 1 1\nmove 1 1\nmove x 1\n'
            'undo\nhelp off\nstatus\nhelp on\n'
            f'save "{self.path}"\nrestart\nload "{self.path}"\n'
            'pass\npass\nnew gomoku 8\nresign\nquit\n'
        )
        output = StringIO()
        Console(self.game, commands, output).run()
        result = output.getvalue()
        for message in (
            "未知命令", "8 至 19", "已有棋子", "须为整数", "已悔棋一步",
            "操作提示已隐藏", "操作提示已显示", "已保存棋局", "已读取棋局",
            "白 7.5", "白方获胜（对方认输）", "已退出",
        ):
            self.assertIn(message, result)
        hidden = result.split("操作提示已隐藏", 1)[1].split("操作提示已显示", 1)[0]
        self.assertNotIn("输入 help off", hidden)
        self.assertTrue(self.path.is_file())

    def test_gui_buttons_and_file_dialogs(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        window = GameWindow(root, self.game)
        window._size.set("8")
        window._start()
        root.update()
        window.board.event_generate("<Button-1>", x=24, y=24)
        root.update()
        undo, resign, save = window._game_buttons
        with patch("board_game.ui.desktop.filedialog.asksaveasfilename", return_value=str(self.path)):
            save.invoke()
        self.assertTrue(self.path.is_file())
        undo.invoke()
        self.assertEqual(len(window.board.find_withtag("stone")), 0)
        with patch("board_game.ui.desktop.filedialog.askopenfilename", return_value=""):
            window._load()
        self.assertEqual(window._feedback.get(), "已取消读取。")
        with patch("board_game.ui.desktop.filedialog.askopenfilename", return_value=str(self.path)):
            window._load()
        self.assertEqual(len(window.board.find_withtag("stone")), 1)
        resign.invoke()
        self.assertEqual(window._status.get(), "黑方获胜（对方认输）")
        self.assertTrue(undo.instate(["disabled"]))
