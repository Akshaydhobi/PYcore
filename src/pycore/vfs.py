"""Persistent, isolated virtual file system backed by SQLite blobs."""

from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from pycore.errors import PyCoreError
from pycore.security import Role


class FileSystemError(PyCoreError):
    """Raised for invalid paths and virtual filesystem operations."""


@dataclass(frozen=True)
class FileMetadata:
    path: str
    is_directory: bool
    size_bytes: int
    owner: str
    created_at: float
    modified_at: float
    permissions: dict[str, tuple[str, ...]]


class VirtualFileSystem:
    """Store virtual files only in a SQLite database below the chosen data root."""

    def __init__(self, data_dir: Path, capacity_bytes: int = 64 * 1024 * 1024) -> None:
        if capacity_bytes < 1:
            raise ValueError("Virtual disk capacity must be positive.")
        self._root = data_dir.resolve()
        self._root.mkdir(parents=True, exist_ok=True)
        self.capacity_bytes = capacity_bytes
        self._db = sqlite3.connect(str(self._root / "pycore-vfs.sqlite3"))
        self._db.row_factory = sqlite3.Row
        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS entries (
                path TEXT PRIMARY KEY,
                is_directory INTEGER NOT NULL,
                content BLOB NOT NULL,
                owner TEXT NOT NULL,
                created_at REAL NOT NULL,
                modified_at REAL NOT NULL,
                permissions TEXT NOT NULL
            )
            """
        )
        self._db.execute(
            "INSERT OR IGNORE INTO entries VALUES "
            "('/', 1, X'', 'system', ?, ?, '{\"standard\": [\"read\"]}')",
            (time.time(), time.time()),
        )
        self._db.commit()

    @property
    def root(self) -> Path:
        return self._root

    def normalize(self, path: str) -> str:
        if not isinstance(path, str) or not path or "\x00" in path or "\\" in path:
            raise FileSystemError("Virtual paths must be non-empty POSIX paths.")
        parts = path.split("/")
        if any(part == ".." for part in parts):
            raise FileSystemError("Parent traversal is not allowed in virtual paths.")
        normalized = str(PurePosixPath("/" + path.lstrip("/")))
        return normalized if normalized != "." else "/"

    def mkdir(self, path: str, owner: str = "system") -> None:
        normalized = self.normalize(path)
        if normalized == "/":
            raise FileSystemError("Root directory already exists.")
        self._require_parent(normalized)
        self._insert(normalized, True, b"", owner)

    def create_file(
        self,
        path: str,
        content: bytes = b"",
        owner: str = "system",
        permissions: dict[str, tuple[str, ...]] | None = None,
    ) -> None:
        normalized = self.normalize(path)
        if normalized == "/":
            raise FileSystemError("Cannot create a file at the root path.")
        if not isinstance(content, bytes):
            raise TypeError("Virtual file content must be bytes.")
        self._require_parent(normalized)
        self._check_capacity(len(content))
        self._insert(normalized, False, content, owner, permissions)

    def read_file(self, path: str, actor: str = "system", role: Role = Role.ADMIN) -> bytes:
        row = self._entry(path)
        if row["is_directory"]:
            raise FileSystemError("Cannot read a directory as a file.")
        self._check_permission(row, actor, role, "read")
        return bytes(row["content"])

    def write_file(self, path: str, content: bytes, actor: str = "system", role: Role = Role.ADMIN) -> None:
        normalized = self.normalize(path)
        row = self._entry(normalized)
        if row["is_directory"]:
            raise FileSystemError("Cannot write file content to a directory.")
        self._check_permission(row, actor, role, "write")
        if not isinstance(content, bytes):
            raise TypeError("Virtual file content must be bytes.")
        current_size = self._db.execute(
            "SELECT COALESCE(SUM(length(content)), 0) AS total FROM entries WHERE is_directory = 0"
        ).fetchone()["total"]
        if current_size - len(row["content"]) + len(content) > self.capacity_bytes:
            raise FileSystemError("Virtual disk capacity exceeded.")
        self._db.execute(
            "UPDATE entries SET content = ?, modified_at = ? WHERE path = ?",
            (content, time.time(), normalized),
        )
        self._db.commit()

    def delete(self, path: str, actor: str = "system", role: Role = Role.ADMIN) -> None:
        normalized = self.normalize(path)
        if normalized == "/":
            raise FileSystemError("Cannot delete the virtual root.")
        row = self._entry(normalized)
        self._check_permission(row, actor, role, "delete")
        if row["is_directory"] and self._db.execute(
            "SELECT 1 FROM entries WHERE substr(path, 1, length(?) + 1) = ? || '/' LIMIT 1",
            (normalized, normalized),
        ).fetchone():
            raise FileSystemError("Directory must be empty before deletion.")
        self._db.execute("DELETE FROM entries WHERE path = ?", (normalized,))
        self._db.commit()

    def rename(self, old_path: str, new_path: str, actor: str = "system", role: Role = Role.ADMIN) -> None:
        old = self.normalize(old_path)
        new = self.normalize(new_path)
        if old == "/" or new == "/":
            raise FileSystemError("Cannot rename the virtual root.")
        if new.startswith(old.rstrip("/") + "/"):
            raise FileSystemError("Cannot move a directory inside itself.")
        row = self._entry(old)
        self._check_permission(row, actor, role, "write")
        self._require_parent(new)
        if self._exists(new):
            raise FileSystemError(f"Destination already exists: {new}")
        descendants = self._db.execute(
            "SELECT path FROM entries WHERE substr(path, 1, length(?) + 1) = ? || '/' "
            "ORDER BY length(path)",
            (old, old),
        ).fetchall()
        moves = [(old, new)] + [
            (item["path"], new + item["path"][len(old) :]) for item in descendants
        ]
        self._db.execute("BEGIN")
        try:
            for source, destination in reversed(moves):
                self._db.execute(
                    "UPDATE entries SET path = ?, modified_at = ? WHERE path = ?",
                    (destination, time.time(), source),
                )
            self._db.commit()
        except sqlite3.Error:
            self._db.rollback()
            raise

    def list_directory(
        self, path: str = "/", actor: str = "system", role: Role = Role.ADMIN
    ) -> tuple[FileMetadata, ...]:
        normalized = self.normalize(path)
        directory = self._entry(normalized)
        if not directory["is_directory"]:
            raise FileSystemError("Path is not a directory.")
        self._check_permission(directory, actor, role, "read")
        rows = self._db.execute(
            "SELECT * FROM entries WHERE path != '/' AND "
            "(CASE WHEN ? = '/' THEN substr(path, 1, 1) = '/' "
            "ELSE substr(path, 1, length(?) + 1) = ? || '/' END) "
            "ORDER BY path",
            (normalized, normalized, normalized),
        ).fetchall()
        direct = []
        for row in rows:
            remainder = row["path"][1:] if normalized == "/" else row["path"][len(normalized) + 1 :]
            if "/" not in remainder:
                self._check_permission(row, actor, role, "read")
                direct.append(self._metadata(row))
        return tuple(direct)

    def metadata(self, path: str) -> FileMetadata:
        return self._metadata(self._entry(path))

    def set_permissions(
        self, path: str, permissions: dict[str, tuple[str, ...]], actor: str, role: Role
    ) -> None:
        normalized = self.normalize(path)
        row = self._entry(normalized)
        self._check_permission(row, actor, role, "permissions")
        allowed_actions = {"read", "write", "delete", "permissions"}
        if any(
            not isinstance(user_role, str)
            or any(action not in allowed_actions for action in actions)
            for user_role, actions in permissions.items()
        ):
            raise ValueError("Permissions contain an unsupported action.")
        self._db.execute(
            "UPDATE entries SET permissions = ?, modified_at = ? WHERE path = ?",
            (json.dumps({key: list(value) for key, value in permissions.items()}), time.time(), normalized),
        )
        self._db.commit()

    def close(self) -> None:
        self._db.close()

    def _insert(
        self,
        path: str,
        is_directory: bool,
        content: bytes,
        owner: str,
        permissions: dict[str, tuple[str, ...]] | None = None,
    ) -> None:
        if self._exists(path):
            raise FileSystemError(f"Virtual path already exists: {path}")
        used = self._db.execute(
            "SELECT COALESCE(SUM(length(content)), 0) AS total FROM entries WHERE is_directory = 0"
        ).fetchone()["total"]
        if used + len(content) > self.capacity_bytes:
            raise FileSystemError("Virtual disk capacity exceeded.")
        now = time.time()
        encoded = json.dumps({key: list(value) for key, value in (permissions or {}).items()})
        self._db.execute(
            "INSERT INTO entries VALUES (?, ?, ?, ?, ?, ?, ?)",
            (path, int(is_directory), content, owner, now, now, encoded),
        )
        self._db.commit()

    def _entry(self, path: str) -> sqlite3.Row:
        normalized = self.normalize(path)
        row = self._db.execute("SELECT * FROM entries WHERE path = ?", (normalized,)).fetchone()
        if row is None:
            raise FileSystemError(f"Virtual path does not exist: {normalized}")
        return row

    def _require_parent(self, path: str) -> None:
        parent = str(PurePosixPath(path).parent)
        row = self._db.execute(
            "SELECT is_directory FROM entries WHERE path = ?", (parent,)
        ).fetchone()
        if row is None or not row["is_directory"]:
            raise FileSystemError(f"Parent directory does not exist: {parent}")

    def _exists(self, path: str) -> bool:
        return self._db.execute(
            "SELECT 1 FROM entries WHERE path = ?", (path,)
        ).fetchone() is not None

    def _check_capacity(self, added_bytes: int) -> None:
        used = self._db.execute(
            "SELECT COALESCE(SUM(length(content)), 0) AS total FROM entries WHERE is_directory = 0"
        ).fetchone()["total"]
        if used + added_bytes > self.capacity_bytes:
            raise FileSystemError("Virtual disk capacity exceeded.")

    @staticmethod
    def _check_permission(row: sqlite3.Row, actor: str, role: Role, action: str) -> None:
        if role is Role.ADMIN or actor == row["owner"]:
            return
        permissions = json.loads(row["permissions"])
        if action not in permissions.get(role.value, []):
            raise FileSystemError(f"Permission denied: {action} {row['path']}")

    @staticmethod
    def _metadata(row: sqlite3.Row) -> FileMetadata:
        permissions = {
            key: tuple(value) for key, value in json.loads(row["permissions"]).items()
        }
        return FileMetadata(
            row["path"],
            bool(row["is_directory"]),
            len(row["content"]),
            row["owner"],
            row["created_at"],
            row["modified_at"],
            permissions,
        )
