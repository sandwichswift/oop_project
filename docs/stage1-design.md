# 棋类对战平台第一阶段设计文档

## 交付信息

- [GitHub 代码仓库](https://github.com/sandwichswift/oop_project)
- 第一阶段本地 Git 标签为 `stage1-final`。
- [第一阶段演示视频 MP4](demo/stage1.mp4)。清华网盘分享链接待上传后填写。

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

## 架构与设计模式

**分层与依赖。** 控制台和桌面窗口读取用户输入，向 `GameController` 发送操作，并渲染返回的 `GameView`。控制器协调对局会话与存档。棋盘和规则策略独立于 Tkinter 与控制台输入输出，客户端只读取不可变快照。

**策略与工厂。** `GameRules` 统一落子和虚着接口。五子棋和围棋分别返回 `RuleResult`，会话据此更新轮次、胜方或平局。开局时 `GameFactory` 装配棋盘、会话和对应策略。围棋每局持有独立的盘面历史，避免串局。

**命令分发与界面组装。** 控制台先登记命令、参数个数和调用入口，再将解析后的参数交给控制器。桌面界面按事先划分的开局栏、操作栏、棋盘、状态、反馈和帮助组件组装。两个客户端共用胜负和计分文本，棋盘表现各自适配输入方式。

**棋谱重放。** `GameSession` 只记录校验通过的动作。悔棋移除末手并递增已用次数，工厂用剩余棋谱重建局面。加载同样使用重放逻辑，能恢复围棋提子、劫和虚着，并拒绝占位、越界或终局后继续行动的棋谱。棋谱只保存每手动作，重放时间随手数增长。

详细类图列出全部项目类的属性、方法签名和相互关系，并逐项对应设计模式与工程实践。[详细 UML 类图与设计模式](architecture.md)

### 核心类和方法

| 类或模块 | 关键接口 | 职责 |
| --- | --- | --- |
| `Board` | `contains`、`place`、`remove`、`snapshot` | 维护棋盘、占用计数和范围校验 |
| `GameRules` | `play`、`pass_turn` | 定义棋种策略。五子棋搜索四个轴向，围棋用迭代 DFS 查找棋块和计分空域 |
| `GameSession` | `play`、`pass_turn`、`resign`、`view`、`record` | 管理一次对局的行棋方、终局、比分和有效棋谱 |
| `GameFactory` | `create`、`replay` | 装配对局并按规则重建棋谱 |
| `GameController` | `new_game`、`restart`、`play`、`pass_turn`、`undo`、`resign`、`save`、`load`、`status` | 为两个客户端返回统一的结果快照和反馈 |
| `GameRepository` | `save`、`load` | 校验并读写版本化棋谱，使用同目录临时文件替换目标文件 |
| `Console`、`GameWindow`、`BoardCanvas` | `run`、界面动作回调、`render`、`position_at` | 解析命令或鼠标操作，刷新文本或图形棋盘 |

### UML 类图

```mermaid
classDiagram
    Console --> GameController
    GameWindow *-- BoardCanvas
    GameWindow --> GameController
    GameController --> GameRepository
    GameController --> GameFactory
    GameController o-- GameSession
    GameFactory ..> GameSession
    GameSession *-- Board
    GameSession --> GameRules
    GameRules <|-- GomokuRules
    GameRules <|-- GoRules
    GameSession ..> GameRecord
    GameSession ..> GameView
    GameController ..> ActionResult
    ActionResult --> GameView
```

### UML 读档时序图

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
