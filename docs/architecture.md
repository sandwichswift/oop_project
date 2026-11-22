# 第一阶段详细类图与设计模式

本文对应第一阶段代码，覆盖棋盘模型、棋种规则、对局与持久化、桌面与控制台，以及自动化测试。业务需求、读档时序与验收结果见[第一阶段设计文档](stage1-design.md)。

类图中 `+` 表示公开成员，`-` 表示项目内部成员。Python 以下划线约定内部可见性。只读属性和类属性以字段展示，构造器与代码中显式声明的方法以操作展示。冻结数据类的构造器由 `dataclass` 根据所列字段生成。图中 `Optional<T>` 表示允许 `None`，`Point` 是行列整数二元组，`Cell` 是棋色或空位，`Position` 是不可变二维棋盘。辅助签名在对应图下说明。[Mermaid 类图语法](https://mermaid.js.org/syntax/classDiagram.html)

## 棋盘与枚举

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

## 局面、棋谱与计分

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

## 棋种规则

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

## 对局、控制器与持久化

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

## 桌面与控制台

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

## 测试类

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

## 代码采用的设计模式

| 模式 | 对应实现 | 作用与边界 |
| --- | --- | --- |
| 策略（Strategy） | `rules.py` 的 `GameRules`、`GomokuRules`、`GoRules` | `GameSession` 把落子和虚着委托给当前策略，通过统一结果更新状态。围棋的打劫历史由围棋实例持有 |
| 简单工厂（Simple Factory） | `session.py` 的 `GameFactory.create()` | 用棋种标识找到规则构造器，为每局装配独立棋盘、规则和会话。棋谱重放沿用同一创建入口 |
| 外观（Facade） | `game.py` 的 `GameController` | 两种客户端以相同接口开局、落子、悔棋和存读档，统一接收 `ActionResult`。控制器协调规则、会话和仓库 |
| 命令分发 | `ui/console.py` 的 `Console._commands` 与 `_handle()` | 用参数数量和绑定方法或函数表示命令。属于命令模式的轻量用法，棋谱则单独保存成功执行的落子、虚着和认输 |
| 仓库（Repository） | `storage.py` 的 `GameRepository` | 以 `GameRecord` 为读写边界，把 JSON 格式与文件替换封装在持久化层。行棋是否合法由重放验证 |

## 工程实践与取舍

| 实践 | 代码位置与效果 |
| --- | --- |
| 分层与依赖注入 | `__main__.py` 装配两种客户端与控制器。控制器由构造器接收工厂和可选的仓库，业务代码可独立运行和测试 |
| 不可变快照与行棋重放 | `GameView` 是展示用快照。`GameRecord` 记录有效操作，悔棋通过移去最后一手重放，存档读入也走同一路径。代价是恢复时间随棋谱长度和规则检查成本增长 |
| 校验后提交 | `GoRules._trial()` 先在临时盘面验证自杀、提子和全盘重复。`GameController.load()` 先读入、再重放，成功后才替换当前会话 |
| 版本化与原子替换 | `GameRepository` 检查版本、字段和类型。写档时先写入同目录临时文件，刷新并关闭后再替换目标 |
| 界面事件回调与组件组合 | Tkinter 将鼠标和按钮事件转成动作。窗口组合棋盘画布、工具栏和提示区域，并按操作结果刷新展示 |
| 自动化回归 | 用例覆盖两类规则、终局拒绝、围棋历史恢复、保存失败及相同操作在两个客户端的结果。控制台使用可注入的输入输出流，测试能核对实际反馈 |

日常开发从 `board_game.rules` 导入两种规则，从 `board_game.session` 导入会话和工厂。旧的 `board_game.go` 和 `board_game.gui` 路径保留兼容导入，分别指向规则模块和桌面界面模块。
