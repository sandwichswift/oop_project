---
title: 棋类对战平台
subtitle: 面向对象程序设计大作业最终设计文档
lang: zh-CN
---

## 1 交付与运行

项目以第一阶段发布标签 `stage1-final` 为基线，第二阶段开发记录位于 `stage2` 分支，交付标签为 `stage2-final`。交付包含可运行代码、测试、本文和桌面实机演示视频。[GitHub 仓库](https://github.com/sandwichswift/oop_project) · [第一阶段归档](stage1-design.md) · [清华网盘演示视频](https://cloud.tsinghua.edu.cn/f/26652e1622214443a24b/)

在仓库根目录运行以下命令。验收环境为 Windows、Python 3.13 和 Tk 8.6，程序使用 Python 标准库。

```text
python -m board_game
python -m board_game --cli
python -m unittest discover -s tests -v
```

### 桌面版

选择棋种后开局。五子棋和围棋在交叉点落子，黑白棋在方格内落子。黑白棋可为双方分别选择玩家、一级 AI、二级 AI。账户按钮用于注册、登录和退出，下局开始时绑定所选身份。保存会同时写入当前局面及录像。打开录像后可用上一步、下一步和退出回放。

### 控制台

面向玩家的行列从 1 开始。围棋在虚着前通过行棋提除死子。常见操作如下。

| 指令 | 用途 |
| --- | --- |
| `new gomoku 15`、`new go 19`、`new othello 8` | 新建本地双人棋局 |
| `new othello 8 human ai2`、`new othello 8 ai2 ai1` | 指定黑白双方角色，支持 `human`、`ai1`、`ai2` |
| `move 3 4`、`pass`、`undo`、`resign`、`restart` | 落子、围棋虚着、悔棋、认输、重开 |
| `register black 用户名`、`login white 用户名`、`logout white` | 账户操作，登录和注册在下一提示输入密码 |
| `step`、`auto on`、`auto off` | AI 单步、开始和暂停自动行棋 |
| `save "棋局.json"`、`load "棋局.json"` | 保存或恢复对局 |
| `replay "棋局.json"`、`prev`、`next`、`live` | 打开录像、前后导航、返回原对局 |
| `status`、`help on`、`help off`、`quit` | 查看状态、控制提示和退出 |

账户库默认位于用户目录的 `.board-game-platform/accounts.sqlite3`，可用 `--accounts-file` 指定其他本地文件，便于隔离演示数据或测试记录。

## 2 需求与规则

| 需求 | 实现与验收入口 |
| --- | --- |
| 五子棋 | 自由五子棋，任一方连成五子或以上获胜，满盘无五连判平。支持 8×8 至 19×19 |
| 围棋 | 上下左右连通计算棋块与气，提去无气对方棋块后检查自杀及全盘同形。双方连续虚着或下一方无合法步时按面积计分，白贴 7.5 目 |
| 黑白棋 | 固定 8×8，从中央四子开局。合法步须在至少一个方向夹住对方棋子，同一步翻转全部被夹棋子。单方无步自动弃权，双方无步或满盘按子数结算 |
| 两级 AI 与对战方式 | 黑白棋支持玩家–玩家、玩家–AI、AI–AI，双方独立选择角色。一级随机选择合法落点，二级评估角位、对手行动力和后期子差 |
| 局面管理 | 三种棋共用重开、认输、存读档和每局三次悔棋。撤回一手会同时恢复提子、翻子及其自动弃权结果 |
| 录像 | 保存有效棋谱和全部已接受事件，从开局逐步重现提子、翻转、虚着、弃权、悔棋与终局。回放与活动对局隔离 |
| 账户与战绩 | 黑白席位可独立注册或登录，对局显示游客、AI 等级或账户名及场次、胜场。终局采用本地事务结算，录像关联账户 ID |
| 兼容性 | 继续读取 v1、v2 棋谱，旧文件可回看其中仍保留的有效操作。五子棋、围棋和两个入口通过原有 21 项回归测试 |

围棋按盘上本方棋子与单色包围空点之和计算面积，混合边界空域计中立。面积算法及课程中的行棋约定见[第一阶段围棋设计](w2-design.md)。

## 3 总体架构与设计模式

客户端通过同一控制器发出动作并接收不可变的 `GameView`。控制器负责对局生命周期、文件读写、当前账户和回放。规则与 AI 使用相同的合法步计算，AI 选点结果提交时仍由正式规则校验。

| 采用的模式 | 代码位置与作用 |
| --- | --- |
| 简单工厂 | `GameFactory.create()` 按棋种装配 `Board`、`GameRules` 和 `GameSession`，重放与开局共用初始化逻辑 |
| 策略模式 | 三种规则实现 `GameRules`。黑白棋 AI 的 `RandomAi` 和 `HeuristicAi` 共享输入输出形式，各自选择合法点 |
| 外观模式 | `GameController` 为 GUI 和控制台统一暴露对局、账户、持久化和录像操作 |
| 不变模式 | `GameView`、`GameRecord`、`AiTurn`、`ActionResult` 等冻结数据类传递只读状态。盘面使用元组 |
| 命令模式的函数形式 | 控制台命令表把指令和参数数量映射到执行函数，统一解析参数与展示结果 |
| 仓库模式 | `GameRepository` 封装 JSON 读写与版本校验，`AccountStore` 封装本地账户与战绩事务 |

棋盘、规则、对局和持久化遵循单一职责。界面只持有控制器及其结果，体现迪米特法则。规则策略以默认初始化行为兼容五子棋和围棋。新增黑白棋后，两者沿用既有接口。中文注释集中说明翻子判定、回放恢复、统计事务和 GUI 调度。

### 核心类与规则 UML

```mermaid
classDiagram
    direction TB
    class GameRules {
        <<abstract>>
        +allows_pass
        +setup(board)
        +play(board, row, col, stone) RuleResult
        +pass_turn(board, stone) RuleResult
    }
    class GomokuRules {
        +play(board, row, col, stone)
        -_count(board, row, col, dr, dc, stone)
    }
    class GoRules {
        -_positions
        -_passes
        +play(board, row, col, stone)
        +pass_turn(board, stone)
        +score(position)
    }
    class OthelloRules {
        +SIZE
        +DIRECTIONS
        +setup(board)
        +legal_moves(position, stone)
        +play(board, row, col, stone)
        -_flips(position, row, col, stone)
    }
    class Board {
        -_size
        -_cells
        -_occupied
        +contains(row, col)
        +place(row, col, stone)
        +remove(row, col)
        +flip(row, col)
        +snapshot()
    }
    GameRules <|-- GomokuRules
    GameRules <|-- GoRules
    GameRules <|-- OthelloRules
    GameRules ..> Board
```

### 对局与交付 UML

```mermaid
classDiagram
    direction TB
    class GameController {
        -_session
        -_seats
        -_revision
        -_frames
        +new_game(game_type, size, players)
        +sign_in(side, username, password)
        +play_ai(turn, row, col)
        +save(filename)
        +load(filename)
        +open_replay(filename)
        +step_replay(direction)
        +close_replay()
    }
    class GameSession {
        -_board
        -_rules
        -_actions
        -_events
        -_turn
        -_phase
        +accounts
        +play(row, col)
        +pass_turn()
        +resign()
        +view() GameView
        +record() GameRecord
    }
    class GameFactory {
        -_rules
        +create(game_type, size)
        +replay(record)
        +recording(record)
        +undo(session)
    }
    class GameRepository {
        +VERSION
        +AI_VERSION
        +REPLAY_VERSION
        +save(filename, record)
        +load(filename) GameRecord
    }
    class AccountStore {
        -_path
        +register(username, password)
        +login(username, password)
        +profiles(accounts)
        +begin(match_id, accounts)
        +check_resume(match_id, accounts)
        +settle(match_id, accounts, winner)
    }
    GameController --> AccountStore
    GameController --> GameRepository
    GameController --> GameFactory
    GameController o-- GameSession
    GameFactory ..> GameSession
```

### 客户端、AI 与值对象

| 类 | 关键属性 | 关键方法和使用关系 |
| --- | --- | --- |
| `AiTurn` | `revision`、`view` | 控制器生成只读计算输入。重开、读档、悔棋、进入或退出回放时产生新版本 |
| `RandomAi`、`HeuristicAi` | 二级含角位和邻位评分表 | `choose(position, stone, rng)` 返回一个合法点。二级逐候选落子估分，以合法点和翻转集合模拟结果 |
| `GameWindow`、`BoardCanvas` | 角色选择、账户按钮、回放游标、AI 任务、棋盘尺寸 | 窗口渲染 `ActionResult`，画布计算点击对应格点。后台只计算 AI，Tk 主线程负责正式落子和刷新 |
| `Console` | 命令表、输入输出流、自动行棋开关 | `run()` 派发命令。控制台以相同控制器运行 AI、账户及回放 |
| `Players`、`Participant` | 黑白角色、玩家与两级 AI | `at(stone)` 查询角色，`all_ai` 控制初始调度行为 |
| `GameView`、`ActionResult` | 棋盘、轮次、终局、自动弃权、比分、双方资料、回放位置 | 客户端展示当前状态，不复制业务逻辑 |
| `GameRecord`、`ReplayPosition` | 对局 ID、账户 ID、有效操作、事件序列、悔棋次数、帧游标 | 用于保存、重放和显示当前位置 |
| `RuleResult`、`GoScore`、`AccountProfile` | 胜负、弃权方、围棋计分、账户名与场次 | 规则返回结果，账户库返回当前战绩 |

### 存档和回放时序

```mermaid
sequenceDiagram
    actor User as 用户
    participant UI as 客户端
    participant Control as GameController
    participant Store as GameRepository
    participant Factory as GameFactory
    User->>UI: 打开录像
    UI->>Control: open_replay(path)
    Control->>Store: 解析并校验存档
    Store-->>Control: GameRecord
    Control->>Factory: 重放全部事件并校验终点
    Factory-->>Control: 只读盘面序列
    Control-->>UI: 返回开局帧
    User->>UI: 上一步或下一步
    UI->>Control: step_replay(direction)
    Control-->>UI: 返回对应帧
    User->>UI: 退出回放
    UI->>Control: close_replay()
    Control-->>UI: 恢复活动对局视图
```

## 4 关键实现与边界

**黑白棋与 AI。** `OthelloRules.legal_moves()` 对空格扫描八方向，只有对手棋段以本色封闭才产生翻转。落子后先找对手可走步，再检查本方可走步，决定轮换、自动弃权或终局。一级等概率随机选点。二级优先角位、压低对手行动力，并在后盘增加子差权重。桌面版用单个工作线程选点和主线程提交，控制器用局面版本丢弃重开、读档或悔棋前发出的 AI 结果。

**录像。** v1 为双人有效棋谱，v2 增加黑白角色，v3 增加稳定对局编号、账户编号和事件序列。有效棋谱保留当前分支，录像包含后来撤回的原落子和悔棋事件。翻转、提子和自动弃权由规则重建。加载验证字段、版本和每步合法性，再比对录像终点与有效棋谱，验证通过才替换活动对局。保存采用同目录临时文件和原子替换。只读回放缓存帧，空间随事件数和棋盘大小增长。

**账户。** 登录凭据使用随机盐和 scrypt 摘要。身份在开局时绑定，之后的登录切换用于下局。游客及 AI 不计账户战绩，登录者赢棋增加一局一胜，输棋或平局增加一局。账户对局结束后，在一笔 SQLite 事务里标记已结算并更新双方。回放和已结算文件的读取不会再次计数。重新接续含账户的未结束旧进度须使用本地原账户；已结算的旧进度可使用回放。录像中的账户编号关联本机账户库。

## 5 测试与验收

在 Windows、Python 3.13、Tk 8.6 上运行完整测试集，共 **39 项通过**，含第一阶段 21 项，黑白棋 6 项，AI 6 项和账户、回放 6 项。

| 输入或操作 | 实际结果 |
| --- | --- |
| 第一阶段完整测试集 | 五子棋四方向胜负、围棋提子与劫、终局、GUI 边界和旧存档均通过 |
| 8×8 开局；中心落一子同翻八方向；单方失去合法步 | 开局黑白各 2 子，合法开局点 4 个；八向用例 17 个黑子；无步一侧自动弃权 |
| 玩家代替 AI 手动落子；AI 计算时重开或载入 | 人为代下被拒绝，旧计算结果被丢弃 |
| 控制台配置人机两种执色和 AI–AI 单步后连续运行 | 人机模式正确等待人类输入，AI–AI 走到终局 |
| 两个已打开的同 ID 账户对局并发认输 | 黑方 1 局 1 胜、白方 1 局 0 胜，仅结算一次 |
| 平局重复提交；登录后将一侧设为 AI | 平局仅加场次；AI 席位不绑定账号 |
| 围棋提子后悔棋，再次提子并两次虚着 | 回放原提子帧无白子、悔棋帧白子恢复、最后一帧和实际终局相同 |
| v1、v2 存档及篡改 v3 事件的样本 | 两种旧格式可读和回放；事件终点不一致的文档被拒绝，当前棋局保留 |
| 桌面注册、保存、打开录像、上一步／下一步 | 表单返回成功，录像步数与棋盘同步，回放期间保存和落子被阻止 |

固定种子 0–99，二级 AI 分别执黑、执白各与一级对战 100 局。

| 二级执色 | 胜 | 负 | 平 | 胜率 |
| --- | ---: | ---: | ---: | ---: |
| 黑 | 99 | 1 | 0 | 99% |
| 白 | 99 | 0 | 1 | 99% |
| 合计 | 198 | 1 | 1 | 99% |

验收阈值为总胜率至少 70%，两种执色各至少 60%。平局计入对局数，固定种子复现命令见[项目说明](../README.md)。

## 6 演示与课程交付

视频时长 1 分 22 秒，连续记录实际桌面窗口，覆盖两侧账户注册、黑白棋落子翻转、悔棋和战绩、保存与回放、人机与 AI 对 AI、五子棋和围棋。演示使用隔离的本地账户库和临时棋谱。

课程提交时使用最终代码对应的 Git 标签、完整设计文档及不超过 5 分钟的演示视频。[仓库](https://github.com/sandwichswift/oop_project) · [清华网盘演示视频](https://cloud.tsinghua.edu.cn/f/26652e1622214443a24b/)
