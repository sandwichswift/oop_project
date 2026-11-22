"""读写版本化的 UTF-8 JSON 棋谱，文件操作失败时保留原存档。"""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .model import GameRecord, UNDO_LIMIT


class GameRepository:
    """将棋谱与本局已使用的悔棋次数保存为独立文件。"""

    VERSION = 1

    def save(self, filename: str | Path, record: GameRecord) -> None:
        path = Path(filename)
        payload = {
            "version": self.VERSION,
            "game": record.game_type,
            "size": record.size,
            "undo_used": record.undo_used,
            "actions": record.actions,
        }
        temporary = None
        try:
            # 同目录临时文件写完并关闭后再替换目标，避免中途中断留下半份存档。
            with NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=path.parent,
                prefix=".棋局-", suffix=".tmp", delete=False,
            ) as stream:
                temporary = Path(stream.name)
                json.dump(payload, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            temporary.replace(path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def load(self, filename: str | Path) -> GameRecord:
        # 棋谱仅存基础类型，读取时先验证结构，再由后端逐手校验是否合法。
        try:
            payload = json.loads(Path(filename).read_text(encoding="utf-8"))
        except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
            raise ValueError("文件不是有效的 UTF-8 JSON 存档。") from error

        if not isinstance(payload, dict) or payload.keys() != {
            "version", "game", "size", "undo_used", "actions"
        }:
            raise ValueError("存档字段不完整或不符合格式。")
        if type(payload["version"]) is not int or payload["version"] != self.VERSION:
            raise ValueError("不支持此存档版本。")

        game, size = payload["game"], payload["size"]
        used, actions = payload["undo_used"], payload["actions"]
        if type(game) is not str or type(size) is not int or not isinstance(actions, list):
            raise ValueError("棋种、尺寸或行棋记录格式无效。")
        if type(used) is not int or not 0 <= used <= UNDO_LIMIT:
            raise ValueError("存档的悔棋计数无效。")

        moves = []
        for index, action in enumerate(actions, start=1):
            if action in ("pass", "resign"):
                moves.append(action)
            elif (
                isinstance(action, list) and len(action) == 2
                and all(type(coordinate) is int for coordinate in action)
            ):
                moves.append(tuple(action))
            else:
                raise ValueError(f"第 {index} 手的记录格式无效。")
        return GameRecord(game, size, tuple(moves), used)
