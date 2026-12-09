from pathlib import Path

import pytest

from pycore.security import Role
from pycore.vfs import FileSystemError, VirtualFileSystem


def test_virtual_file_operations_persist_inside_controlled_root(tmp_path: Path) -> None:
    root = tmp_path / "volume"
    filesystem = VirtualFileSystem(root, capacity_bytes=16)
    filesystem.mkdir("/notes")
    filesystem.create_file("/notes/idea.txt", b"seed", owner="alice")
    filesystem.write_file("/notes/idea.txt", b"updated", actor="alice")
    assert filesystem.read_file("/notes/idea.txt", actor="alice") == b"updated"
    filesystem.rename("/notes/idea.txt", "/notes/result.txt", actor="alice")
    assert filesystem.metadata("/notes/result.txt").size_bytes == 7
    filesystem.close()

    reopened = VirtualFileSystem(root, capacity_bytes=16)
    assert reopened.read_file("/notes/result.txt", actor="alice") == b"updated"
    assert (root / "pycore-vfs.sqlite3").is_file()
    reopened.close()


def test_virtual_filesystem_rejects_traversal_and_capacity_overflow(tmp_path: Path) -> None:
    filesystem = VirtualFileSystem(tmp_path / "volume", capacity_bytes=4)
    with pytest.raises(FileSystemError, match="traversal"):
        filesystem.create_file("../outside", b"x")
    filesystem.create_file("/small", b"1234")
    with pytest.raises(FileSystemError, match="capacity"):
        filesystem.write_file("/small", b"12345")
    filesystem.close()


def test_virtual_file_permissions_are_enforced(tmp_path: Path) -> None:
    filesystem = VirtualFileSystem(tmp_path / "volume")
    filesystem.create_file(
        "/private",
        b"secret",
        owner="alice",
        permissions={"standard": ("read",)},
    )
    with pytest.raises(FileSystemError, match="Permission denied"):
        filesystem.write_file("/private", b"changed", actor="bob", role=Role.STANDARD)
    assert filesystem.read_file("/private", actor="bob", role=Role.STANDARD) == b"secret"
    filesystem.close()
