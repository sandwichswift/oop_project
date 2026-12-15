"""本地账户库，登录凭据与对局成绩保存在 SQLite 文件中。"""

from collections.abc import Iterator
from contextlib import closing, contextmanager
from hashlib import scrypt
from hmac import compare_digest
from pathlib import Path
from secrets import token_bytes
import sqlite3
from uuid import uuid4

from .model import AccountIds, AccountProfile, Stone


class AccountStore:
    def __init__(self, path: Path):
        self._path = path

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self._path)) as connection:
                connection.execute("PRAGMA foreign_keys = ON")
                connection.executescript("""
                    CREATE TABLE IF NOT EXISTS accounts (
                        id TEXT PRIMARY KEY, username TEXT NOT NULL UNIQUE,
                        salt BLOB NOT NULL, digest BLOB NOT NULL,
                        games INTEGER NOT NULL DEFAULT 0, wins INTEGER NOT NULL DEFAULT 0
                    );
                    CREATE TABLE IF NOT EXISTS matches (
                        id TEXT PRIMARY KEY,
                        black TEXT REFERENCES accounts(id),
                        white TEXT REFERENCES accounts(id),
                        settled INTEGER NOT NULL DEFAULT 0
                    );
                """)
                with connection:
                    yield connection
        except sqlite3.Error as error:
            raise OSError("本地账户库读写失败。") from error

    @staticmethod
    def _digest(password: str, salt: bytes) -> bytes:
        return scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)

    def register(self, username: str, password: str) -> AccountProfile:
        username = username.strip()
        if not 1 <= len(username) <= 20 or not all(c.isalnum() or c in "_-" for c in username):
            raise ValueError("用户名须为 1–20 个字母、数字、下划线或连字符。")
        if not 1 <= len(password) <= 128:
            raise ValueError("密码长度须为 1–128 个字符。")
        account = AccountProfile(uuid4().hex, username, 0, 0)
        salt = token_bytes(16)
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO accounts (id, username, salt, digest) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(username) DO NOTHING",
                (account.id, username, salt, self._digest(password, salt)),
            )
            if cursor.rowcount == 0:
                raise ValueError("用户名已注册。")
        return account

    def login(self, username: str, password: str) -> AccountProfile:
        if not 1 <= len(password) <= 128:
            raise ValueError("用户名或密码错误。")
        with self._connect() as connection:
            record = connection.execute(
                "SELECT id, username, games, wins, salt, digest FROM accounts WHERE username = ?",
                (username.strip(),),
            ).fetchone()
        if record is None or not compare_digest(self._digest(password, record[4]), record[5]):
            raise ValueError("用户名或密码错误。")
        return AccountProfile(*record[:4])

    def profiles(self, accounts: AccountIds) -> tuple[AccountProfile | None, AccountProfile | None]:
        if accounts == (None, None) or not self._path.exists():
            return None, None
        with self._connect() as connection:
            records = connection.execute(
                "SELECT id, username, games, wins FROM accounts WHERE id IN (?, ?)",
                accounts,
            )
            profiles = {record[0]: AccountProfile(*record) for record in records}
        black, white = accounts
        return profiles.get(black), profiles.get(white)

    def begin(self, match_id: str, accounts: AccountIds) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO matches (id, black, white) VALUES (?, ?, ?)", (match_id, *accounts),
            )

    def check_resume(self, match_id: str, accounts: AccountIds) -> None:
        if not self._path.exists():
            raise ValueError("本地没有该对局的账户记录，请使用回放观看。")
        with self._connect() as connection:
            row = connection.execute(
                "SELECT black, white, settled FROM matches WHERE id = ?", (match_id,),
            ).fetchone()
        if row is None or row[:2] != accounts:
            raise ValueError("本地没有该对局的账户记录，请使用回放观看。")
        if row[2]:
            raise ValueError("这局已结算，请使用回放观看旧局面。")

    def settle(self, match_id: str, accounts: AccountIds, winner: Stone | None) -> None:
        """先锁定符合身份的待结算记录，再在同一事务内更新两侧。"""
        with self._connect() as connection:
            matched = connection.execute(
                "UPDATE matches SET settled = 1 "
                "WHERE id = ? AND black IS ? AND white IS ? AND settled = 0",
                (match_id, *accounts),
            )
            if not matched.rowcount:
                previous = connection.execute(
                    "SELECT 1 FROM matches WHERE id = ? AND black IS ? AND white IS ? AND settled = 1",
                    (match_id, *accounts),
                ).fetchone()
                if previous is None:
                    raise ValueError("找不到该对局的结算记录。")
                return
            for side, account in zip((Stone.BLACK, Stone.WHITE), accounts, strict=True):
                if account is not None:
                    connection.execute(
                        "UPDATE accounts SET games = games + 1, wins = wins + ? WHERE id = ?",
                        (int(side is winner), account),
                    )
