from pathlib import Path

import pytest

from pycore.security import Role, SecurityError, SecurityManager


def test_password_hashing_sessions_and_acl_audit(tmp_path: Path) -> None:
    security = SecurityManager(tmp_path / "security.sqlite3")
    security.create_user("reader", "correct horse battery", Role.STANDARD)
    row = security._db.execute(
        "SELECT salt, password_hash FROM users WHERE username = 'reader'"
    ).fetchone()
    assert b"correct horse battery" not in row["password_hash"]
    with pytest.raises(SecurityError, match="Invalid"):
        security.authenticate("reader", "wrong password value")

    security.grant("reader", "file:read", "/guide")
    session = security.authenticate("reader", "correct horse battery")
    assert security.authorize(session.token, "file:read", "/guide")
    assert not security.authorize(session.token, "file:write", "/guide")
    assert security.audit_events()[0].action == "file:write"
    security.logout(session.token)
    with pytest.raises(SecurityError, match="expired"):
        security.session(session.token)
    security.close()
