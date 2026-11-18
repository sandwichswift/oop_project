# 棋类对战平台

W2 可运行版本提供本地双人五子棋和围棋。选择棋种和 8×8 至 19×19 棋盘后点击「开局」，黑方先行，双方在同一棋盘上点击交叉点落子。「重开」沿用当前棋局的棋种与尺寸。围棋可以虚着，终局显示面积计分明细。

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

- [W1 需求清单、架构和验收记录](docs/w1-design.md)
- [W2 围棋规则、共用接口和验收记录](docs/w2-design.md)
