# 棋类对战平台

面向对象程序设计大作业第一阶段。本地双人五子棋和围棋支持 8×8 至 19×19 棋盘。两种客户端共用同一套规则，支持重开、悔棋、认输、保存、读取与提示开关。围棋可以虚着，终局显示计分明细。

## 启动

在仓库根目录运行下列命令。验证环境为 Windows、Python 3.13.9 和 Tk 8.6.15，运行只需 Python 标准库。

```powershell
python -m board_game
python -m board_game --cli
```

第一条命令打开桌面窗口。选择棋种与尺寸后点「开局」，点击棋盘交叉点落子。「重开」沿用当前对局的棋种与尺寸，清空棋盘并重置悔棋计数。

第二条命令进入控制台。控制台行列从 1 开始，例如 `new gomoku 15`、`move 1 1`、`save "我的棋局.json"`。输入 `help on` 显示命令，输入 `quit` 退出。

## 文件结构

| 位置 | 内容 |
| --- | --- |
| `board_game/__main__.py` | 桌面和控制台的启动入口 |
| `board_game/model.py` | 棋盘、枚举、局面快照、计分与棋谱 |
| `board_game/rules.py` | 共用规则接口、五子棋规则和围棋规则 |
| `board_game/session.py`、`game.py` | 对局会话、棋谱重放和共用控制器 |
| `board_game/storage.py` | JSON 棋谱解析和文件写入 |
| `board_game/ui/` | Tkinter 界面、控制台及共用显示文本 |
| `tests/`、`docs/` | 自动化测试、设计文档和演示 |

## 测试与交付

Tkinter 测试需要可创建桌面窗口的会话。

```powershell
python -m unittest discover -s tests -v
```

- [第一阶段设计文档（详细 UML 类图、课程设计模式与验收记录）](docs/stage1-design.md) · [PDF 版](docs/stage1-design.pdf)
- [第一阶段演示视频](docs/demo/stage1.mp4)
- [W1 设计记录](docs/w1-design.md) · [W2 设计记录](docs/w2-design.md)
