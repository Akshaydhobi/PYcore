"""PySide6 spatial workspace for the PyCore OS simulator."""

from __future__ import annotations

import sys
from pathlib import Path

try:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (
        QApplication,
        QButtonGroup,
        QFrame,
        QFormLayout,
        QGridLayout,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QListWidget,
        QMainWindow,
        QMessageBox,
        QPushButton,
        QProgressBar,
        QDialog,
        QStackedWidget,
        QVBoxLayout,
        QWidget,
    )
except ImportError as error:
    raise RuntimeError(
        "The PyCore desktop requires the optional PySide6 dependency. "
        "Install it with: python -m pip install -e '.[desktop]'"
    ) from error

from pycore.hardware.models import HardwareConfig
from pycore.security import Role, SecurityError, Session
from pycore.system import SystemRuntime


_STYLE = """
QMainWindow, QWidget { background: #101a2d; color: #edf2ff; font-family: Segoe UI; }
QLabel#eyebrow { color: #78e6d2; letter-spacing: 2px; font-size: 11px; }
QLabel#title { font-size: 28px; font-weight: 600; }
QFrame#tile { background: #192741; border: 1px solid #2b3d5d; border-radius: 14px; }
QPushButton { background: #243653; color: #edf2ff; border: 0; border-radius: 9px; padding: 10px 14px; }
QPushButton:hover { background: #315174; }
QPushButton:checked { background: #176f70; }
QLineEdit { background: #192741; border: 1px solid #385072; border-radius: 8px; padding: 9px; color: #edf2ff; }
QListWidget { background: #142139; border: 0; }
QProgressBar { background: #263650; border: 0; border-radius: 5px; text-align: center; }
QProgressBar::chunk { background: #40d9c2; border-radius: 5px; }
"""


class LoginPanel(QWidget):
    """First-run administrator setup or credential-based login."""

    def __init__(self, runtime: SystemRuntime, on_login) -> None:
        super().__init__()
        self._runtime = runtime
        self._on_login = on_login
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = QLabel("Enter your workspace")
        title.setObjectName("title")
        layout.addWidget(title)
        self._username = QLineEdit()
        self._username.setPlaceholderText("Username")
        self._password = QLineEdit()
        self._password.setPlaceholderText("Password (12+ characters)")
        self._password.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addWidget(self._username)
        layout.addWidget(self._password)
        self._submit = QPushButton()
        layout.addWidget(self._submit)
        self._status = QLabel()
        layout.addWidget(self._status)
        self._submit.clicked.connect(self._authenticate)
        self._update_first_run_state()

    def _update_first_run_state(self) -> None:
        self._first_run = self._runtime.security.user_count == 0
        self._submit.setText("Create administrator" if self._first_run else "Unlock workspace")

    def _authenticate(self) -> None:
        username = self._username.text().strip()
        password = self._password.text()
        try:
            if self._first_run:
                self._runtime.create_initial_admin(username, password)
                self._first_run = False
            session = self._runtime.security.authenticate(username, password)
        except (ValueError, SecurityError) as error:
            self._status.setText(str(error))
            return
        self._status.clear()
        self._on_login(session)


class SpatialDesktop(QMainWindow):
    """A space-oriented dashboard with contextual launcher and live simulator state."""

    def __init__(self, runtime: SystemRuntime) -> None:
        super().__init__()
        self._runtime = runtime
        self._session_token: str | None = None
        self._session_role: Role | None = None
        self.setWindowTitle("PyCore OS — Spatial Workspace")
        self.resize(1240, 800)
        self.setStyleSheet(_STYLE)
        self._stack = QStackedWidget()
        self.setCentralWidget(self._stack)
        self._login = LoginPanel(runtime, self._open_workspace)
        self._stack.addWidget(self._login)
        self._workspace = QWidget()
        self._build_workspace()
        self._stack.addWidget(self._workspace)
        self._stack.setCurrentWidget(self._login)

    def _build_workspace(self) -> None:
        root = QVBoxLayout(self._workspace)
        header = QHBoxLayout()
        identity = QVBoxLayout()
        eyebrow = QLabel("PYCORE / SPATIAL SYSTEM")
        eyebrow.setObjectName("eyebrow")
        title = QLabel("Your system, in context")
        title.setObjectName("title")
        identity.addWidget(eyebrow)
        identity.addWidget(title)
        header.addLayout(identity)
        header.addStretch()
        self._workspace_label = QLabel("Orbit 01")
        header.addWidget(self._workspace_label)
        root.addLayout(header)

        nav = QHBoxLayout()
        workspace_group = QButtonGroup(self._workspace)
        workspace_group.setExclusive(True)
        for label in ("Orbit 01", "Orbit 02", "Orbit 03"):
            button = QPushButton(label)
            button.setCheckable(True)
            workspace_group.addButton(button)
            if label == "Orbit 01":
                button.setChecked(True)
            button.clicked.connect(lambda checked=False, name=label: self._select_workspace(name))
            nav.addWidget(button)
        nav.addStretch()
        self._launcher = QLineEdit()
        self._launcher.setPlaceholderText("Find a system tool…")
        self._launcher.textChanged.connect(self._filter_launcher)
        nav.addWidget(self._launcher, 1)
        root.addLayout(nav)

        grid = QGridLayout()
        grid.setSpacing(14)
        grid.addWidget(self._tile("Resource field", self._resource_panel()), 0, 0)
        grid.addWidget(self._tile("Process intelligence", self._process_panel()), 0, 1)
        grid.addWidget(self._tile("Knowledge space", self._storage_panel()), 1, 0)
        grid.addWidget(self._tile("Contextual launcher", self._launcher_panel()), 1, 1)
        root.addLayout(grid, 1)

    def _resource_panel(self) -> QWidget:
        content = QWidget()
        layout = QVBoxLayout(content)
        self._cpu_label = QLabel("Virtual CPU · waiting for access")
        self._cpu_cycles = QLabel("Simulated cycles: —")
        self._ram_label = QLabel("Virtual RAM capacity: —")
        layout.addWidget(self._cpu_label)
        layout.addWidget(self._cpu_cycles)
        layout.addWidget(self._ram_label)
        self._ram_bar = QProgressBar()
        self._ram_bar.setRange(0, 100)
        layout.addWidget(self._ram_bar)
        self._clock_label = QLabel("Logical clock: —")
        layout.addWidget(self._clock_label)
        return content

    def _process_panel(self) -> QWidget:
        content = QWidget()
        layout = QVBoxLayout(content)
        self._process_list = QListWidget()
        layout.addWidget(self._process_list)
        self._create_process_button = QPushButton("Create simulated process")
        self._create_process_button.clicked.connect(self._create_process)
        layout.addWidget(self._create_process_button)
        return content

    def _storage_panel(self) -> QWidget:
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.addWidget(QLabel("A private, knowledge-oriented virtual volume"))
        self._file_count = QLabel("0 entries in the virtual root")
        layout.addWidget(self._file_count)
        refresh = QPushButton("Inspect virtual volume")
        refresh.clicked.connect(self._refresh_storage)
        layout.addWidget(refresh)
        return content

    def _launcher_panel(self) -> QWidget:
        content = QWidget()
        layout = QVBoxLayout(content)
        self._tool_list = QListWidget()
        self._tool_list.addItems(
            ["Process intelligence", "Resource field", "Knowledge space", "System control"]
        )
        self._tool_list.itemActivated.connect(self._open_tool)
        layout.addWidget(self._tool_list)
        return content

    @staticmethod
    def _tile(title: str, content: QWidget) -> QFrame:
        frame = QFrame()
        frame.setObjectName("tile")
        layout = QVBoxLayout(frame)
        label = QLabel(title)
        label.setObjectName("eyebrow")
        layout.addWidget(label)
        layout.addWidget(content)
        return frame

    def _open_workspace(self, session) -> None:
        self._session_token = session.token
        self._session_role = session.role
        self._stack.setCurrentWidget(self._workspace)
        self._refresh_processes()
        self._refresh_storage()
        self._refresh_system()

    def _create_process(self) -> None:
        if self._session_token is None or self._session_role is not Role.ADMIN:
            return
        number = len(self._runtime.processes.list_processes()) + 1
        self._runtime.api.create_process(self._session_token, f"workspace-task-{number}", 5)
        self._refresh_processes()

    def _refresh_processes(self) -> None:
        if self._session_token is None:
            return
        self._process_list.clear()
        self._create_process_button.setVisible(self._session_role is Role.ADMIN)
        try:
            processes = self._runtime.api.list_processes(self._session_token)
        except SecurityError:
            self._process_list.addItem("Process view is restricted by your access policy.")
            return
        for process in processes:
            self._process_list.addItem(
                f"PID {process.pid:03d}  ·  {process.name}  ·  {process.state.value}"
            )

    def _refresh_storage(self) -> None:
        if self._session_token is None:
            return
        try:
            entries = self._runtime.api.list_directory(self._session_token, "/")
        except SecurityError:
            self._file_count.setText("Virtual volume is restricted by your access policy")
            return
        self._file_count.setText(f"{len(entries)} entries in the virtual root")

    def _refresh_system(self) -> None:
        if self._session_token is None:
            return
        try:
            state = self._runtime.api.inspect_system(self._session_token)
        except SecurityError:
            self._cpu_label.setText("Virtual hardware is restricted by your access policy")
            return
        cpu = state["cpu"]
        ram = state["ram"]
        self._cpu_label.setText(
            f"Virtual CPU · {cpu['cores']} cores / {cpu['frequency_mhz']} MHz"
        )
        self._cpu_cycles.setText(f"Simulated cycles: {cpu['cycles']}")
        self._ram_label.setText(f"Virtual RAM · {ram['capacity_bytes']:,} bytes")
        self._ram_bar.setValue(
            int(ram["allocated_bytes"] / ram["capacity_bytes"] * 100)
        )
        self._clock_label.setText(f"Logical clock: {state['clock_ticks']} ticks")

    def _select_workspace(self, name: str) -> None:
        self._workspace_label.setText(name)

    def _filter_launcher(self, text: str) -> None:
        term = text.casefold()
        for index in range(self._tool_list.count()):
            item = self._tool_list.item(index)
            item.setHidden(term not in item.text().casefold())

    def _open_tool(self, item) -> None:
        if item.text() == "System control":
            self._create_user_dialog()
            return
        QMessageBox.information(self, "Workspace tool", f"{item.text()} is part of this workspace.")

    def _create_user_dialog(self) -> None:
        if self._session_token is None or self._session_role is not Role.ADMIN:
            QMessageBox.warning(self, "Access restricted", "Administrator access is required.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Add a workspace user")
        form = QFormLayout(dialog)
        username = QLineEdit()
        password = QLineEdit()
        password.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Username", username)
        form.addRow("Password (12+ characters)", password)
        create = QPushButton("Create standard account")
        form.addRow(create)

        def create_account() -> None:
            try:
                self._runtime.api.create_user(
                    self._session_token or "",
                    username.text().strip(),
                    password.text(),
                    Role.STANDARD,
                )
            except (SecurityError, ValueError) as error:
                QMessageBox.warning(dialog, "Account not created", str(error))
                return
            dialog.accept()

        create.clicked.connect(create_account)
        dialog.exec()


def run_desktop(data_dir: Path) -> int:
    """Start the optional graphical desktop."""
    app = QApplication.instance() or QApplication(sys.argv)
    runtime = SystemRuntime(data_dir, HardwareConfig())
    window = SpatialDesktop(runtime)
    window.show()
    try:
        return app.exec()
    finally:
        runtime.close()
