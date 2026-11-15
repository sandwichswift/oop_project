# 棋类对战平台

W1 可运行版本提供本地双人五子棋。黑方先行，双方共用同一棋盘。可以选择 8×8 至 19×19 棋盘，开局后点击交叉点落子，使用「重开」清空当前棋盘。

## 运行

在仓库根目录运行以下命令。验证环境为 Windows、Python 3.13.9 和 Tk 8.6.15，程序使用 Python 标准库。

```powershell
python -m board_game
```

## 测试与设计

Tkinter 测试需要可创建桌面窗口的会话。

```powershell
python -m unittest discover -s tests -v
```

[W1 需求清单、架构和验收记录](docs/w1-design.md)跟踪课程第一阶段的要求与后续工作。

