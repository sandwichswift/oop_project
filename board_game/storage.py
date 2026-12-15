"""读写版本化的 UTF-8 JSON 棋谱，文件操作失败时保留原存档。"""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import UUID

from .model import GameRecord, Participant, Players, UNDO_LIMIT


class GameRepository:
    """将棋谱与本局已使用的悔棋次数保存为独立文件。"""

    VERSION = 1
    AI_VERSION = 2
    REPLAY_VERSION = 3

    def save(self, filename: str | Path, record: GameRecord) -> None:
        path = Path(filename)
        payload = {
            "version": self.VERSION,
            "game": record.game_type,
            "size": record.size,
            "undo_used": record.undo_used,
            "actions": record.actions,
        }
        if record.match_id is not None:
            payload.update(
                version=self.REPLAY_VERSION, match_id=record.match_id,
                accounts=record.accounts, events=record.events,
                players=[record.players.black.value, record.players.white.value],
            )
        elif record.players != Players():
            payload["version"] = self.AI_VERSION
            payload["players"] = [record.players.black.value, record.players.white.value]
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

        if not isinstance(payload, dict):
            raise ValueError("存档字段不完整或不符合格式。")
        version = payload.get("version")
        if type(version) is not int or version not in (self.VERSION, self.AI_VERSION, self.REPLAY_VERSION):
            raise ValueError("不支持此存档版本。")

        fields = {"version", "game", "size", "undo_used", "actions"}
        if version >= self.AI_VERSION:
            fields.add("players")
        if version == self.REPLAY_VERSION:
            fields.update(("match_id", "accounts", "events"))
        if payload.keys() != fields:
            raise ValueError("存档字段不完整或不符合格式。")
        players = Players()
        if version >= self.AI_VERSION:
            roles = payload["players"]
            if not isinstance(roles, list) or len(roles) != 2:
                raise ValueError("存档的执棋角色无效。")
            try:
                players = Players(Participant(roles[0]), Participant(roles[1]))
            except ValueError as error:
                raise ValueError("存档的执棋角色无效。") from error

        game, size = payload["game"], payload["size"]
        used, actions = payload["undo_used"], payload["actions"]
        if type(game) is not str or type(size) is not int or not isinstance(actions, list):
            raise ValueError("棋种、尺寸或行棋记录格式无效。")
        if type(used) is not int or not 0 <= used <= UNDO_LIMIT:
            raise ValueError("存档的悔棋计数无效。")

        moves = self._read_events(actions, allow_undo=False)
        if version != self.REPLAY_VERSION:
            return GameRecord(game, size, moves, used, players)

        match_id = self._read_id(payload["match_id"])
        account_ids = payload["accounts"]
        events = payload["events"]
        if not isinstance(account_ids, list) or len(account_ids) != 2 or not isinstance(events, list):
            raise ValueError("存档的账户关联或录像格式无效。")
        black, white = (None if item is None else self._read_id(item) for item in account_ids)
        return GameRecord(
            game, size, moves, used, players, match_id,
            (black, white), self._read_events(events, allow_undo=True),
        )

    @staticmethod
    def _read_id(value: object) -> str:
        if type(value) is not str or len(value) != 32:
            raise ValueError("存档的对局或账户编号无效。")
        try:
            if UUID(hex=value).hex == value:
                return value
        except ValueError:
            pass
        raise ValueError("存档的对局或账户编号无效。")

    @staticmethod
    def _read_events(actions: list, *, allow_undo: bool) -> tuple:
        moves = []
        for index, action in enumerate(actions, start=1):
            if action in ("pass", "resign") or (allow_undo and action == "undo"):
                moves.append(action)
            elif (
                isinstance(action, list) and len(action) == 2
                and all(type(coordinate) is int for coordinate in action)
            ):
                moves.append(tuple(action))
            else:
                raise ValueError(f"第 {index} 手的记录格式无效。")
        return tuple(moves)
