import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from pycore.desktop.app import SpatialDesktop
from pycore.system import SystemRuntime


def test_spatial_desktop_can_create_and_login_in_offscreen_mode(
    tmp_path: Path,
) -> None:
    app = QApplication.instance() or QApplication([])
    runtime = SystemRuntime(tmp_path / "desktop")
    window = SpatialDesktop(runtime)

    window._login._username.setText("admin")
    window._login._password.setText("strong admin password")
    window._login._submit.click()

    assert window._stack.currentWidget() is window._workspace
    assert window._session_role is not None
    assert window.windowTitle() == "PyCore OS — Spatial Workspace"

    window.close()
    runtime.close()
