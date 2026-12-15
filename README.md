# 棋类对战平台

面向对象程序设计大作业第二阶段。五子棋和围棋支持 8×8 至 19×19 棋盘，黑白棋使用固定 8×8 棋盘。两种客户端共用规则和控制器，支持重开、悔棋、认输、存读档与提示开关。围棋可以虚着，黑白棋由系统自动处理无合法步时的弃权。

## 启动

在仓库根目录运行下列命令。验证环境为 Windows、Python 3.13.9 和 Tk 8.6.15，运行只需 Python 标准库。

```powershell
python -m board_game
python -m board_game --cli
```

第一条命令打开桌面窗口。选择棋种与尺寸后点「开局」，点击棋盘交叉点落子。「重开」沿用棋种、尺寸和双方角色，恢复该棋种的开局盘面及悔棋次数。

第二条命令进入控制台。控制台行列从 1 开始，例如 `new gomoku 15`、`move 1 1`、`save "我的棋局.json"`。输入 `help on` 显示命令，输入 `quit` 退出。

## 黑白棋 AI 对战

在桌面版选择「黑白棋」，分别把黑方和白方设为「玩家」「一级 AI」或「二级 AI」，再点击开局。点击「暂停 AI」可停止自动走棋。若悔棋后的轮次属于 AI，可点击「继续 AI」恢复。

控制台按黑方、白方的顺序指定 `human`、`ai1` 或 `ai2`。不传角色参数时默认为本地双人。人机对战中 AI 会自动响应。AI–AI 开局后可用 `step` 单步，或用 `auto on` 连续运行。连续运行时按 Ctrl+C 暂停。

```text
new othello 8
new othello 8 human ai2
new othello 8 ai1 ai2
```

## 账户和回放

桌面版通过「黑方账户」「白方账户」分别注册或登录，开局时确定本局身份，结算后显示场次和胜场。保存文件同时包含棋谱与录像，可用「打开录像」查看前后步骤。

控制台用 `register black 用户名` 或 `login white 用户名` 登录，密码按下一条提示输入。输入 `replay "棋局.json"` 打开只读回放，用 `next`、`prev` 切换，`live` 返回原对局。账户库默认位于用户目录的 `.board-game-platform/accounts.sqlite3`，可通过 `--accounts-file` 指定。

## 文件结构

| 位置 | 内容 |
| --- | --- |
| `board_game/__main__.py` | 桌面和控制台的启动入口 |
| `board_game/model.py` | 棋盘、枚举、局面快照、计分与棋谱 |
| `board_game/rules.py` | 共用规则接口及五子棋、围棋、黑白棋策略 |
| `board_game/ai.py` | 黑白棋合法步随机策略、局面评分策略和只读计算请求 |
| `board_game/session.py`、`game.py` | 对局会话、棋谱重放和共用控制器 |
| `board_game/storage.py` | 兼容 v1–v3 的 JSON 棋谱与录像读写 |
| `board_game/accounts.py` | 本地 SQLite 账户库、认证与结算 |
| `board_game/ui/` | Tkinter 界面、控制台及共用显示文本 |
| `tests/`、`docs/` | 自动化测试、设计文档和演示 |

## 测试与交付

Tkinter 测试需要可创建桌面窗口的会话。

```powershell
python -m unittest discover -s tests -v
```

## W4 验证与约定

固定种子 0–99，二级分别执黑、执白各与一级对战 100 局。每对种子为两个执色分别初始化随机源，平局计入局数。

| 二级 AI 执色 | 胜 | 负 | 平 | 胜率 |
| --- | ---: | ---: | ---: | ---: |
| 黑 | 99 | 1 | 0 | 99% |
| 白 | 99 | 0 | 1 | 99% |
| 合计 | 198 | 1 | 1 | 99% |

从仓库根目录复现统计。

```powershell
python -c "import sys; sys.path.insert(0, 'tests'); from test_ai import benchmark; print(benchmark())"
```

`GameFactory` 负责装配规则和初始盘面。`OthelloRules` 在合法落子后告知会话是否跳过对方。AI 两级复用同一合法步生成器，控制器用局面版本拒绝在重开、读档或悔棋后失效的结果。GUI 的 AI 选点在工作线程执行，落子与渲染由 Tk 主线程处理。

v3 保存黑白角色、对局及账户编号、有效棋谱和录像事件。v1、v2 存档可以继续读取与回放。两侧战绩按对局 ID 去重，回放期间的操作只改变观看位置。完整测试集包含 39 项用例。

- [最终设计文档 Markdown](docs/final-design.md) · [PDF](docs/final-design.pdf) · [清华网盘演示视频（1 分 22 秒）](https://cloud.tsinghua.edu.cn/f/26652e1622214443a24b/)
- [第一阶段设计文档（详细 UML 类图、课程设计模式与验收记录）](docs/stage1-design.md) · [PDF 版](docs/stage1-design.pdf)
- [第一阶段演示视频](docs/demo/stage1.mp4)
- [W1 设计记录](docs/w1-design.md) · [W2 设计记录](docs/w2-design.md)
