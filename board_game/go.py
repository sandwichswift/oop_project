"""保留早期围棋模块的导入路径，实现位于 rules.py。"""

from .rules import Cell, GoRules, Point, Position

__all__ = ["Cell", "GoRules", "Point", "Position"]
