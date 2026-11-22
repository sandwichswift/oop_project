# 棋类对战平台第一阶段设计文档

## 交付信息

- [GitHub 代码仓库](https://github.com/sandwichswift/oop_project)
- 第一阶段本地 Git 标签为 `stage1-final`。
- [第一阶段演示视频 MP4](https://cloud.tsinghua.edu.cn/f/fc71ea7ae7d5466996fe/)。

## 需求和实现

本项目实现本地双人五子棋和围棋。控制台通过键盘输入指令，分别用 `X`、`O` 和 `.` 表示黑棋、白棋和空位。Tkinter 客户端绘制棋盘与黑白棋子，通过交叉点、按钮和文件对话框完成操作。两种客户端都显示棋局状态和操作反馈，操作提示可隐藏或恢复。

| 需求 | 实现约定 |
| --- | --- |
| 开局与重开 | 黑先白后，双方交替。棋盘为 8×8 至 19×19。可在未开始或终局后选择棋种与尺寸开局，进行中可按当前设置重开 |
| 五子棋终局 | 横、竖或对角线上连成至少五子即获胜。满盘且无五连时平局 |
| 围棋行棋 | 按上下左右的连通块计算气，先提无气的对方棋块，再判本方禁着。禁止自杀与重复本局任一完整盘面，允许虚着 |
| 围棋终局 | 连续两次虚着，或轮到的一方没有合法落点时，自动进行面积计分。双方分别统计己方盘上棋子和单色包围的空点，白贴 7.5 目。混合边界和无色边界的空域记为中立。死子由双方在虚着前实际提除 |
| 悔棋与认输 | 每局双方共享三次悔棋，每次撤销一手有效落子或虚着；终局后禁止悔棋。当前行棋方认输时立即判对方获胜 |
| 存读档 | 可将当前棋局保存到指定 JSON。读档校验所有字段并逐手重放，成功后覆盖当前棋局。恢复盘面、轮次、悔棋次数以及围棋的重复局面记录和连续虚着数 |
| 异常反馈 | 客户端处理无效命令、参数和点击。后端检查尺寸、落子、对局阶段、悔棋次数和文件操作，失败时报告原因 |

围棋的计分公式源自 [Tromp–Taylor 面积计分规则](https://tromp.github.io/go.html)，贴目、禁自杀和无合法落点的处理为本项目的具体约定。[W2 围棋规则和复杂度](w2-design.md)

## 总体架构

控制台和桌面窗口读取用户输入，向 `GameController` 发送操作，并渲染返回的 `GameView`。控制器协调对局会话及存档。棋盘和规则策略独立于 Tkinter 与控制台输入输出，客户端只读取不可变快照。

## 项目采用的设计模式

| 模式 | 在项目中的实现 |
| --- | --- |
| 工厂模式（简单工厂） | `GameFactory.create()` 按棋种标识选择规则构造器，装配棋盘、规则和会话。`replay()` 沿用同一创建入口 |
| 策略模式 | `GameSession` 通过 `GameRules` 调用 `GomokuRules` 或 `GoRules`。各策略负责合法性与胜负判定，统一返回 `RuleResult` |
| 外观模式 | `GameController` 向控制台和 Tkinter 暴露同一套操作，将会话、规则和存档结果整理成 `ActionResult` |
| 不变模式 | `GameView`、`GameRecord`、`GoScore`、`RuleResult` 和 `ActionResult` 使用冻结数据类。盘面和操作序列用元组传递 |
| 命令模式（函数形式） | `Console._commands` 将命令名映射到参数数量与可调用对象，`_handle()` 统一派发。棋谱另行记录成功的落子、虚着和认输 |
| 仓库模式（Repository） | `GameRepository` 以 `GameRecord` 为读写边界，封装 JSON 格式与文件替换。行棋是否合法由 `GameFactory.replay()` 校验 |

### 面向对象原则

| 原则或主题 | 项目中的体现 |
| --- | --- |
| 封装与单一职责 | `Board` 管理格点和计数，`GameRules` 管理棋种算法，`GameSession` 管理轮次和终局，`GameRepository` 管理文件 |
| 多态与开闭原则 | 会话依赖 `GameRules` 的共用行为。增加同类棋种可通过新规则实现和工厂注册扩展，已有棋种的判定算法保持独立 |
| 迪米特法则 | 客户端通过控制器获取 `GameView`，例如 `BoardCanvas.render()` 从快照读取格点，避免深入会话或规则对象取得棋盘 |
| 有状态与无状态 | `Board`、`GameSession` 和 `GoRules` 持有每局状态，`GomokuRules` 依据传入的盘面判定结果，`GameRepository` 按传入文件路径和棋谱完成操作 |

### 工程实践

| 实践 | 代码位置与效果 |
| --- | --- |
| 分层与依赖注入 | `__main__.py` 装配客户端和控制器。控制器由构造器接收工厂和可选仓库，业务代码可独立测试 |
| 棋谱重放 | 存档和悔棋共用重放逻辑，可恢复围棋提子、打劫历史和连续虚着计数。恢复时间随手数和规则检查成本增长 |
| 校验后提交 | `GoRules._trial()` 先在临时盘面验证落子。控制器读档时先校验并重放整份棋谱，成功后替换当前会话 |
| 版本化与原子替换 | `GameRepository` 检查版本、字段和类型。写档时先写入同目录临时文件，刷新并关闭后再替换目标 |
| 自动化回归 | 用例覆盖两类规则、终局拒绝、围棋历史恢复、保存失败及客户端操作。测试通过可注入的控制台输入输出流验证反馈 |

日常开发从 `board_game.rules` 导入两种规则，从 `board_game.session` 导入会话及工厂。`board_game.go` 和 `board_game.gui` 提供兼容导入。

## 详细 UML 类图

类图中 `+` 表示公开成员，`-` 表示项目内部成员。Python 以下划线约定内部可见性。只读属性和类属性以字段展示，构造器与代码中显式声明的方法以操作展示。冻结数据类的构造器由 `dataclass` 根据所列字段生成。图中 `Optional<T>` 表示允许 `None`，`Point` 是行列整数二元组，`Cell` 是棋色或空位，`Position` 是不可变二维棋盘。辅助签名在对应图下说明。[Mermaid 类图语法](https://mermaid.js.org/syntax/classDiagram.html)

### 棋盘与枚举

```mermaid
classDiagram
    direction LR
    class Board {
        -int _size
        -CellGrid _cells
        -int _occupied
        +int size
        +bool full
        +__init__(size: int)
        +contains(row: int, col: int) bool
        +at(row: int, col: int) Cell
        +place(row: int, col: int, stone: Stone) None
        +remove(row: int, col: int) None
        +snapshot() Position
    }
    class Stone {
        <<enumeration>>
        BLACK
        WHITE
        +opponent() Stone
    }
    class Phase {
        <<enumeration>>
        PLAYING
        WON
        DRAW
    }

    Board ..> Stone : 格点棋色
```

`Board` 维护可变的 `CellGrid`（`list[list[Cell]]`），尺寸为 8 到 19，内部行列从零开始。`place()` 和 `remove()` 同步修改格点和占用数，因此 `full` 可直接由计数判断。`snapshot()` 把每行复制成元组，先前返回的盘面可独立读取。枚举 `Stone` 表示黑白双方，`Phase` 表示已创建棋局的三个阶段。

### 局面、棋谱与计分

```mermaid
classDiagram
    direction LR
    class GameView {
        +str game_type
        +Position cells
        +Optional~Stone~ turn
        +Phase phase
        +Optional~Stone~ winner
        +bool allows_pass
        +Optional~GoScore~ score
        +Optional~Stone~ resigned
        +int undo_remaining
        +int size
    }
    class GameRecord {
        +str game_type
        +int size
        +tuple~Action~ actions
        +int undo_used
    }
    class GoScore {
        +int black_stones
        +int white_stones
        +int black_area
        +int white_area
        +int neutral
        +float komi
        +int black_total
        +float white_total
    }

    GameView ..> Phase : 对局阶段
    GameView ..> Stone : 棋色与行棋方
    GameView --> "0..1" GoScore : 围棋计分明细
```

`GameView.size` 由棋盘长度计算。终局的 `turn` 为 `None`，仅认输时填充 `resigned`。`GameRecord.actions` 是不可变元组，其中 `Action` 为落子坐标、`"pass"` 或 `"resign"`。`GoScore` 的 `black_area` 和 `white_area` 分别表示归属双方的空点数。总分加上盘上棋子，白方再加默认 7.5 目贴目。

### 棋种规则

```mermaid
classDiagram
    direction TB
    class GameRules {
        <<abstract>>
        +bool allows_pass$
        +play(board: Board, row: int, col: int, stone: Stone) RuleResult*
        +pass_turn(board: Board, stone: Stone) RuleResult
    }
    class GomokuRules {
        +play(board: Board, row: int, col: int, stone: Stone) RuleResult
        -_count(board: Board, row: int, col: int, dr: int, dc: int, stone: Stone) int$
    }
    class GoRules {
        +bool allows_pass$
        -set~Position~ _positions
        -int _passes
        +__init__()
        +play(board: Board, row: int, col: int, stone: Stone) RuleResult
        +pass_turn(board: Board, stone: Stone) RuleResult
        +score(position: Position) GoScore$
        -_trial(before: Position, point: Point, stone: Stone) TrialResult
        -_after_turn(position: Position, next_player: Stone) RuleResult
        -_settle(position: Position) RuleResult
    }
    class RuleResult {
        +Optional~Stone~ winner
        +bool draw
        +Optional~GoScore~ score
    }

    GameRules <|-- GomokuRules
    GameRules <|-- GoRules
    GameRules ..> Board : 修改合法落子
    GameRules ..> RuleResult : 返回结果
    RuleResult --> "0..1" GoScore : 计分
```

`GameRules` 的默认实现拒绝虚着，`GoRules` 覆盖对应类属性和方法。`GomokuRules` 从落点沿四条轴线计数，无独立棋局状态。`GoRules` 私有维护历史盘面和连续虚着次数，`_trial()` 返回新局面与被提点集合（图中的 `TrialResult`，即 `tuple[Position, set[Point]]`）。`rules.py` 的模块函数 `_neighbors()` 枚举相邻交叉点，`_region()` 用迭代 DFS 搜索棋块或空域，供试下和计分共用。`RuleResult` 三个字段分别默认为 `None`、`False`、`None`，默认值表示继续对局。

### 对局、控制器与持久化

```mermaid
classDiagram
    direction LR
    class GameSession {
        -str _game_type
        -Board _board
        -GameRules _rules
        -int _undo_used
        -list~Action~ _actions
        -Optional~Stone~ _resigned
        -Optional~Stone~ _turn
        -Phase _phase
        -Optional~Stone~ _winner
        -Optional~GoScore~ _score
        +Phase phase
        +__init__(game_type: str, board: Board, rules: GameRules, undo_used: int)
        +play(row: int, col: int) None
        +pass_turn() None
        +resign() None
        +view() GameView
        +record() GameRecord
        -_require_turn() Stone
        -_finish_turn(result: RuleResult, stone: Stone) None
    }
    class GameFactory {
        -RuleRegistry _rules
        +__init__()
        +create(game_type: str, size: int, undo_used: int) GameSession
        +replay(record: GameRecord) GameSession
    }
    class GameController {
        -GameFactory _factory
        -GameRepository _repository
        -Optional~GameSession~ _session
        +__init__(factory: GameFactory, repository: Optional~GameRepository~)
        +new_game(game_type: str, size: int) ActionResult
        +restart() ActionResult
        +play(row: int, col: int) ActionResult
        +pass_turn() ActionResult
        +resign() ActionResult
        +undo() ActionResult
        +save(filename: FilePath) ActionResult
        +load(filename: FilePath) ActionResult
        +status() ActionResult
        -_apply(operation: SessionOperation, message: str) ActionResult
        -_start(game_type: str, size: int, message: str) ActionResult
        -_result(ok: bool, message: str) ActionResult
    }
    class ActionResult {
        +bool ok
        +str message
        +Optional~GameView~ view
    }
    class GameRepository {
        +int VERSION$
        +save(filename: FilePath, record: GameRecord) None
        +load(filename: FilePath) GameRecord
    }

    GameController --> GameFactory
    GameController --> GameRepository
    GameController --> "0..1" GameSession : 当前对局
    GameController ..> ActionResult : 返回
    GameFactory ..> GameSession : 创建与重放
    GameSession *-- Board
    GameSession --> GameRules
    GameSession ..> GameRecord : 生成棋谱
    ActionResult --> "0..1" GameView
    GameRepository ..> GameRecord : 读写
```

`RuleRegistry` 对应由棋种字符串到规则类的映射。`FilePath` 表示字符串或 `pathlib.Path`，`SessionOperation` 是接受一个 `GameSession` 且无返回值的可调用对象。`GameFactory.create()` 的 `undo_used` 是默认值为 0 的仅限关键字参数。`GameController` 可接收仓库对象，缺省时创建 `GameRepository`。控制器完成整份棋谱的重放后才替换当前会话。

### 桌面与控制台

```mermaid
classDiagram
    direction LR
    class TkCanvas["tk.Canvas"]
    class BoardCanvas {
        -int _extent
        -int _margin
        -int _size
        -MoveCallback _on_move
        -float _step
        +__init__(parent: tk.Misc, on_move: MoveCallback)
        +position_at(x: int, y: int) Optional~Point~
        +render(view: GameView) None
        -_click(event: tk.Event) None
    }
    class GameWindow {
        -TkWindow _root
        -GameController _controller
        -tk.StringVar _details
        -tk.StringVar _size
        -tk.StringVar _game
        -GameTypeMap _game_types
        -tk.StringVar _score
        -tk.StringVar _status
        -tk.StringVar _feedback
        -tk.BooleanVar _show_help
        -ttk.Button _pass_button
        -list~ttk.Button~ _game_buttons
        -ttk.Label _help
        +BoardCanvas board
        +__init__(root: TkWindow, controller: GameController)
        -_build(root: TkWindow) None
        -_toggle_help() None
        -_start() None
        -_restart() None
        -_pass() None
        -_undo() None
        -_resign() None
        -_save() None
        -_load() None
        -_play(position: Optional~Point~) None
        -_render(result: ActionResult) None
    }
    class Console {
        +str HELP$
        -TextIO _source
        -TextIO _output
        -bool _help_visible
        -CommandTable _commands
        +__init__(controller: GameController, source: TextIO, output: TextIO)
        +run() None
        -_handle(line: str) bool
        -_toggle_help(mode: str) ActionResult
        -_display(result: ActionResult) None
        -_display_board(view: GameView) None
        -_write(message: str) None
    }

    TkCanvas <|-- BoardCanvas
    GameWindow *-- BoardCanvas
    GameWindow --> GameController
    Console --> GameController : 命令回调
    BoardCanvas ..> GameView : 重绘
```

`MoveCallback` 接收行列坐标或 `None`。`TkWindow` 表示 `tk.Tk` 或 `tk.Toplevel`。`GameTypeMap` 将界面中文名称映射到棋种标识。`CommandTable` 将命令名映射到参数数量和处理函数。`presentation.py` 提供两个客户端共用的 `status_text()` 和 `score_text()`，绘图、终端输入和业务校验各自保留在负责的模块。

### 测试类

```mermaid
classDiagram
    direction TB
    class TestCase["unittest.TestCase"]
    class GomokuTest {
        +GameController game
        +setUp()
        +test_board_size_and_new_game_errors()
        +test_turns_and_invalid_moves()
        +test_restart()
        +test_four_win_directions_and_terminal_move()
        +test_full_board_draw()
    }
    class GoTest {
        +GameController game
        +setUp()
        +play_all(moves) GameView
        +test_corner_capture_creates_a_liberty()
        +test_capture_connected_group_on_edge()
        +test_invalid_moves_and_immediate_ko_recapture()
        +test_pass_sequence_scoring_and_terminal_rejections()
        +test_single_color_empty_regions_and_neutral_area()
        +test_no_legal_placement_ends_nonfull_game()
        +test_restart_and_separate_games_reset_rule_history()
    }
    class GuiTest {
        +test_live_canvas_for_every_board_size()
        +test_go_selector_capture_and_pass_button()
    }
    class StageOneTest {
        +GameController game
        +Path path
        +setUp()
        +play(points) None
        +test_undo_limit_and_restart()
        +test_undo_capture_then_pass_restores_both()
        +test_resignation_and_terminal_save_round_trip()
        +test_save_replays_turn_pass_undo_and_ko_history()
        +test_read_validation_and_failed_save_keep_existing_data()
        +test_console_commands_and_quoted_windows_path()
        +test_gui_buttons_and_file_dialogs()
    }

    TestCase <|-- GomokuTest
    TestCase <|-- GoTest
    TestCase <|-- GuiTest
    TestCase <|-- StageOneTest
```

`play_all()` 和测试类中的 `play()` 均可接收多个坐标参数。测试通过统一控制器运行大部分场景，并以真实 Tk 窗口测试鼠标和绘制。文件对话框由测试替换为预设路径。

## UML 读档时序图

```mermaid
sequenceDiagram
    actor Player as 玩家
    participant UI as 客户端
    participant Controller as GameController
    participant Repo as GameRepository
    participant Factory as GameFactory
    Player->>UI: 选择文件或输入 load
    UI->>Controller: load(path)
    Controller->>Repo: 读取并校验 JSON
    Repo-->>Controller: 返回棋谱或文件错误
    opt JSON 校验通过
        Controller->>Factory: 重放每手棋
        Factory-->>Controller: 返回新会话或行棋错误
    end
    alt 全部校验通过
        Controller->>Controller: 替换当前会话
        Controller-->>UI: 返回成功消息与新局面
    else 校验失败
        Controller-->>UI: 返回错误消息与当前局面
    end
```

## 存档格式

版本 1 为 UTF-8 JSON。客户端内部行列从 0 开始。`actions` 按时间顺序存储 `[行, 列]`、`"pass"` 或 `"resign"`。终局、轮次、棋盘和计分由棋谱按版本对应的规则重建。下例是黑方在 8×8 围棋首行首列落子，白方随后虚着。

```json
{
  "version": 1,
  "game": "go",
  "size": 8,
  "undo_used": 0,
  "actions": [[0, 0], "pass"]
}
```

## 验收结果

在 Windows、Python 3.13.9 和 Tk 8.6.15 上运行 `python -m unittest discover -s tests -v`，共 21 项测试通过。GUI 棋盘测试覆盖 8×8 到 19×19 的全部 12 种尺寸。

| 测试输入或操作 | 实际结果 |
| --- | --- |
| 五子棋横、竖、两条对角线成五，另用双色交替局面填满 8×8 棋盘 | 四个方向均判胜，满盘无五连判平，终局拒绝落子 |
| 围棋角部提单子、边上提两枚相连棋子、同一手提两块 | 移除对应棋子，提子所腾出的气即时可用 |
| 重复占位、越界、自杀、立即回提劫 | 返回相应错误，盘面和行棋方保持原状 |
| 围棋双方各一子后连续虚着；黑填第三个眼后白方无合法落点 | 分别自动判白胜和黑胜。连续虚着样例计为黑 1、白 8.5、中立 62 点 |
| 棋盘落子后悔棋、围棋提子后悔棋、围棋虚着后悔棋 | 均恢复到上一手，提掉的白子重新出现，轮次与虚着顺序正确 |
| 无历史时悔棋，三次成功悔棋后再申请，重开后查看计数 | 无历史和超限均有反馈，重开恢复三次 |
| 两棋种行棋方认输后尝试落子或悔棋 | 对方立即获胜，终局后的请求被拒绝 |
| 保存到带空格和中文的路径，重开后载入 | 恢复盘面、行棋方、悔棋次数、围棋劫和连续虚着记录 |
| 损坏文件、无效版本、不可写目标、虚着出现在五子棋棋谱中 | 均返回读写失败，保留内存棋局；替换失败时保留原文件 |
| 控制台执行开局、重开、落子、虚着、悔棋、认输、保存、读取、帮助和退出 | 每条命令输出反馈，非法命令和非整数参数有提示 |
| Tkinter 实际窗口点击棋盘并操作悔棋、保存、读取和认输 | 棋子和终局状态同步刷新，取消读取有反馈。测试为原生文件对话框提供预设路径 |
