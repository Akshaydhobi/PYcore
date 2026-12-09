"""User accounts, password verification, sessions, and access-control audit."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
import time
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from pycore.errors import PyCoreError


class SecurityError(PyCoreError):
    """Raised when authentication or authorization fails."""


class Role(StrEnum):
    ADMIN = "admin"
    STANDARD = "standard"


@dataclass(frozen=True)
class Session:
    token: str
    username: str
    role: Role
    created_at: float


@dataclass(frozen=True)
class AuditEvent:
    username: str
    action: str
    resource: str
    allowed: bool
    timestamp: float


class SecurityManager:
    """Persist salted password hashes and ACL grants; keep sessions in memory."""

    _ITERATIONS = 600_000

    def __init__(self, database_path: Path | str = ":memory:") -> None:
        if str(database_path) != ":memory:":
            Path(database_path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(database_path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                salt BLOB NOT NULL,
                password_hash BLOB NOT NULL,
                role TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS grants (
                username TEXT NOT NULL REFERENCES users(username) ON DELETE CASCADE,
                action TEXT NOT NULL,
                resource TEXT NOT NULL,
                PRIMARY KEY (username, action, resource)
            );
            CREATE TABLE IF NOT EXISTS audit (
                id INTEGER PRIMARY KEY,
                username TEXT NOT NULL,
                action TEXT NOT NULL,
                resource TEXT NOT NULL,
                allowed INTEGER NOT NULL,
                timestamp REAL NOT NULL
            );
            """
        )
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.commit()
        self._sessions: dict[str, Session] = {}

    @property
    def user_count(self) -> int:
        return int(self._db.execute("SELECT COUNT(*) FROM users").fetchone()[0])

    def create_user(self, username: str, password: str, role: Role = Role.STANDARD) -> None:
        if not username or username.strip() != username:
            raise ValueError("Username must be non-empty and contain no outer whitespace.")
        if len(password) < 12:
            raise ValueError("Password must contain at least 12 characters.")
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, self._ITERATIONS
        )
        try:
            self._db.execute(
                "INSERT INTO users (username, salt, password_hash, role) VALUES (?, ?, ?, ?)",
                (username, salt, digest, role.value),
            )
            self._db.commit()
        except sqlite3.IntegrityError as error:
            raise SecurityError(f"User already exists: {username}") from error

    def authenticate(self, username: str, password: str) -> Session:
        row = self._db.execute(
            "SELECT salt, password_hash, role FROM users WHERE username = ?", (username,)
        ).fetchone()
        if row is None:
            self._record(username, "authenticate", "session", False)
            raise SecurityError("Invalid username or password.")
        candidate = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), row["salt"], self._ITERATIONS
        )
        if not hmac.compare_digest(candidate, row["password_hash"]):
            self._record(username, "authenticate", "session", False)
            raise SecurityError("Invalid username or password.")
        session = Session(
            token=secrets.token_urlsafe(32),
            username=username,
            role=Role(row["role"]),
            created_at=time.time(),
        )
        self._sessions[session.token] = session
        self._record(username, "authenticate", "session", True)
        return session

    def logout(self, token: str) -> None:
        session = self.session(token)
        self._sessions.pop(token)
        self._record(session.username, "logout", "session", True)

    def session(self, token: str) -> Session:
        try:
            return self._sessions[token]
        except KeyError as error:
            raise SecurityError("Unknown or expired session.") from error

    def grant(self, username: str, action: str, resource: str) -> None:
        if not action or not resource:
            raise ValueError("Action and resource are required.")
        try:
            self._db.execute(
                "INSERT OR IGNORE INTO grants (username, action, resource) VALUES (?, ?, ?)",
                (username, action, resource),
            )
            self._db.commit()
        except sqlite3.IntegrityError as error:
            raise SecurityError(f"Unknown user: {username}") from error

    def revoke(self, username: str, action: str, resource: str) -> None:
        self._db.execute(
            "DELETE FROM grants WHERE username = ? AND action = ? AND resource = ?",
            (username, action, resource),
        )
        self._db.commit()

    def authorize(self, token: str, action: str, resource: str) -> bool:
        session = self.session(token)
        allowed = session.role is Role.ADMIN or self._db.execute(
            """
            SELECT 1 FROM grants
            WHERE username = ? AND action = ? AND resource IN (?, '*')
            LIMIT 1
            """,
            (session.username, action, resource),
        ).fetchone() is not None
        self._record(session.username, action, resource, allowed)
        return allowed

    def require(self, token: str, action: str, resource: str) -> Session:
        session = self.session(token)
        if not self.authorize(token, action, resource):
            raise SecurityError(
                f"User {session.username!r} is not permitted to {action} {resource!r}."
            )
        return session

    def audit_events(self, limit: int = 100) -> tuple[AuditEvent, ...]:
        if limit < 1:
            raise ValueError("Audit limit must be positive.")
        rows = self._db.execute(
            "SELECT username, action, resource, allowed, timestamp FROM audit "
            "ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return tuple(
            AuditEvent(row["username"], row["action"], row["resource"], bool(row["allowed"]), row["timestamp"])
            for row in rows
        )

    def close(self) -> None:
        self._sessions.clear()
        self._db.close()

    def _record(self, username: str, action: str, resource: str, allowed: bool) -> None:
        self._db.execute(
            "INSERT INTO audit (username, action, resource, allowed, timestamp) "
            "VALUES (?, ?, ?, ?, ?)",
            (username, action, resource, int(allowed), time.time()),
        )
        self._db.commit()
