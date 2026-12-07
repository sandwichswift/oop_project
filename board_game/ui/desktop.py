"""构建 Tkinter 窗口，将鼠标与按钮事件转换为控制器操作。"""

import tkinter as tk
from tkinter import filedialog, ttk

from ..game import ActionResult, GameController
from ..model import GameView, Phase, Stone
from .presentation import GAME_NAMES, score_text, status_text


class BoardCanvas(tk.Canvas):
    """根据快照绘制棋盘和棋子，并把鼠标位置转换为棋盘行列。"""

    def __init__(self, parent: tk.Misc, on_move):
        self._extent = 460
        self._margin = 24
        super().__init__(
            parent, width=self._extent, height=self._extent,
            background="#e8bc7b", highlightthickness=0,
        )
        # 零表示尚未绘制棋盘，此时鼠标点击没有可映射的落点。
        self._size = 0
        self._cell_mode = False
        self._on_move = on_move
        self.bind("<Button-1>", self._click)

    @property
    def _step(self) -> float:
        # 黑白棋按方格布局，五子棋和围棋按交叉点布局。
        intervals = self._size if self._cell_mode else self._size - 1
        return (self._extent - 2 * self._margin) / intervals

    def position_at(self, x: int, y: int) -> tuple[int, int] | None:
        """将画布像素映射到最近的交叉点，点击未命中时返回 None。"""
        if not self._size:
            return None
        # 先减去画布留白，再用线距换算。横向像素对应列，纵向像素对应行。
        col = (x - self._margin) / self._step
        row = (y - self._margin) / self._step
        if self._cell_mode:
            if 0 <= row < self._size and 0 <= col < self._size:
                return int(row), int(col)
            return None
        target_row, target_col = round(row), round(col)
        # 两个方向都须落在线距的 40% 以内，避免点在格子中间时误落子。
        if (
            0 <= target_row < self._size and 0 <= target_col < self._size
            and abs(row - target_row) <= 0.4 and abs(col - target_col) <= 0.4
        ):
            return target_row, target_col
        return None

    def _click(self, event: tk.Event) -> None:
        position = self.position_at(event.x, event.y)
        self._on_move(position)

    def render(self, view: GameView) -> None:
        """用最新快照重绘整个棋盘，开局、重开和落子共用此流程。"""
        self._size = view.size
        self._cell_mode = view.game_type == "othello"
        self.configure(background="#357653" if self._cell_mode else "#e8bc7b")
        self.delete("all")
        start, end = self._margin, self._extent - self._margin
        for index in range(view.size + self._cell_mode):
            point = start + index * self._step
            self.create_line(start, point, end, point, fill="#644b32", tags="grid")
            self.create_line(point, start, point, end, fill="#644b32", tags="grid")

        # 棋子半径随线距缩放，使相邻棋子在不同尺寸下都留有间隙。
        radius = 0.4 * self._step
        center = 0.5 if self._cell_mode else 0.0
        for row, cells in enumerate(view.cells):
            for col, stone in enumerate(cells):
                if stone is None:
                    continue
                x = start + (col + center) * self._step
                y = start + (row + center) * self._step
                color = "#242424" if stone is Stone.BLACK else "#fffdf5"
                self.create_oval(
                    x - radius, y - radius, x + radius, y + radius,
                    fill=color, outline="#453a2d", tags="stone",
                )


class GameWindow:
    """组织窗口组件、转发用户操作，并展示控制器返回的局面和消息。"""

    def __init__(self, root: tk.Tk | tk.Toplevel, controller: GameController):
        self._root = root
        self._controller = controller
        self._details = tk.StringVar(root, "")
        self._size = tk.StringVar(root, "15")
        self._game = tk.StringVar(root, "五子棋")
        self._game_types = {name: key for key, name in GAME_NAMES.items()}
        self._score = tk.StringVar(root, "")
        self._status = tk.StringVar(root, "尚未开局")
        self._feedback = tk.StringVar(root, "请选择棋种和棋盘大小，然后开局。")
        self._show_help = tk.BooleanVar(root, True)
        root.title("棋类对战平台")
        root.resizable(False, False)
        self._build(root)

    def _build(self, root: tk.Tk | tk.Toplevel) -> None:
        """依次构造工具栏、棋盘、对局状态、操作反馈和帮助提示。"""
        panel = ttk.Frame(root, padding=16)
        panel.grid()
        toolbar = ttk.Frame(panel)
        toolbar.grid(sticky="ew", pady=(0, 10))
        game_picker = ttk.Combobox(
            toolbar, textvariable=self._game, values=tuple(self._game_types),
            state="readonly", width=6,
        )
        game_picker.pack(side="left")
        game_picker.bind("<<ComboboxSelected>>", self._sync_size)
        ttk.Label(toolbar, text="尺寸").pack(side="left", padx=(8, 4))
        self._size_picker = ttk.Combobox(
            toolbar, textvariable=self._size, values=tuple(range(8, 20)),
            state="readonly", width=4,
        )
        self._size_picker.pack(side="left")
        ttk.Button(toolbar, text="开局", command=self._start).pack(side="left", padx=6)
        ttk.Button(toolbar, text="重开", command=self._restart).pack(side="left")
        self._pass_button = ttk.Button(
            toolbar, text="虚着", command=self._pass, state="disabled",
        )
        self._pass_button.pack(side="left", padx=6)
        ttk.Checkbutton(
            toolbar, text="操作提示", variable=self._show_help, command=self._toggle_help,
        ).pack(side="right")

        actions = ttk.Frame(panel)
        actions.grid(row=1, sticky="ew", pady=(0, 8))
        self._game_buttons = []
        for label, command in (("悔棋", self._undo), ("认输", self._resign), ("保存", self._save)):
            button = ttk.Button(actions, text=label, command=command, state="disabled")
            button.pack(side="left", padx=(0, 6))
            self._game_buttons.append(button)
        ttk.Button(actions, text="读取", command=self._load).pack(side="left")
        ttk.Label(actions, textvariable=self._details).pack(side="right")

        self.board = BoardCanvas(panel, self._play)
        self.board.grid(row=2)
        ttk.Label(panel, textvariable=self._status).grid(row=3, sticky="w", pady=(10, 0))
        ttk.Label(panel, textvariable=self._feedback, wraplength=460).grid(row=4, sticky="w")
        self._help = ttk.Label(panel, text="点击棋盘交叉点落子，黑方先行。")
        self._help.grid(row=5, sticky="w")
        ttk.Label(panel, textvariable=self._score).grid(row=6, sticky="w")

    def _toggle_help(self) -> None:
        if self._show_help.get():
            self._help.grid()
        else:
            # 隐藏组件时保留原有布局参数，重新显示时仍位于原来的行。
            self._help.grid_remove()

    def _sync_size(self, event: tk.Event | None = None) -> None:
        othello = self._game_types[self._game.get()] == "othello"
        self._size_picker["state"] = "disabled" if othello else "readonly"
        if othello:
            self._size.set("8")

    def _start(self) -> None:
        self._sync_size()
        game_type = self._game_types[self._game.get()]
        self._render(self._controller.new_game(game_type, int(self._size.get())))

    def _restart(self) -> None:
        self._render(self._controller.restart())

    def _pass(self) -> None:
        self._render(self._controller.pass_turn())

    def _undo(self) -> None:
        self._render(self._controller.undo())

    def _resign(self) -> None:
        self._render(self._controller.resign())

    def _save(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self._root, title="保存棋局", defaultextension=".json",
            filetypes=[("棋局（JSON）", "*.json"), ("所有文件", "*.*")],
        )
        if path:
            self._render(self._controller.save(path))
        else:
            self._feedback.set("已取消保存。")

    def _load(self) -> None:
        path = filedialog.askopenfilename(
            parent=self._root, title="读取棋局",
            filetypes=[("棋局（JSON）", "*.json"), ("所有文件", "*.*")],
        )
        if path:
            result = self._controller.load(path)
            if result.ok and result.view is not None:
                self._game.set(GAME_NAMES[result.view.game_type])
                self._size.set(str(result.view.size))
                self._sync_size()
            self._render(result)
        else:
            self._feedback.set("已取消读取。")

    def _play(self, position: tuple[int, int] | None) -> None:
        # 点击未映射到交叉点属于界面输入问题，在此直接给出反馈。
        if position is None:
            self._feedback.set("请在开局后点击棋盘上的落点。")
            return
        self._render(self._controller.play(*position))

    def _render(self, result: ActionResult) -> None:
        """每次操作都展示反馈，成功时根据返回的局面更新棋盘和状态栏。"""
        self._feedback.set(result.message)
        view = result.view
        if not result.ok or view is None:
            return
        self.board.render(view)
        self._pass_button["state"] = (
            "normal" if view.allows_pass and view.phase is Phase.PLAYING else "disabled"
        )
        self._help["text"] = (
            "点击方格落子，无合法步时自动弃权。" if view.game_type == "othello"
            else "点击交叉点落子。围棋双方虚着前请在行棋中提去死子。"
            if view.allows_pass else "点击棋盘交叉点落子，黑方先行。"
        )
        undo, resign, save = self._game_buttons
        active = view.phase is Phase.PLAYING
        undo["state"] = "normal" if active else "disabled"
        resign["state"] = "normal" if active else "disabled"
        save["state"] = "normal"
        self._details.set(f"{GAME_NAMES[view.game_type]} · 悔棋余 {view.undo_remaining} 次")
        self._score.set(score_text(view))
        self._status.set(status_text(view))
