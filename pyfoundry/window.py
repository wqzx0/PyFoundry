"""Main window and navigation for PyFoundry."""
import sys
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QPropertyAnimation, QTimer, QUrl, Qt
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QFileDialog, QFrame,
                               QGraphicsOpacityEffect, QHBoxLayout, QLineEdit, QListWidget,
                               QListWidgetItem, QMessageBox, QStackedWidget, QVBoxLayout, QWidget)

from . import __version__
from .design import button, icon
from .process import Runner
from .project import Project, interpreter_path
from .storage import Storage
from .widgets import Console, Inputs, card, label, row


class Window(QWidget):
    def __init__(self, storage=None):
        super().__init__()
        self.setWindowTitle("PyFoundry")
        self.setMinimumSize(980, 710)
        self.resize(1160, 830)
        self.project_path = None
        self.closing = False
        self.last_folder = None
        self.version = ""
        self.runner = Runner(self)
        self.runner.finished.connect(self.finished)
        self.runner.phase.connect(self.set_status)
        self.timer = QTimer(self, interval=200)
        self.timer.timeout.connect(self.tick)
        try:
            self.storage = storage or Storage()
        except (OSError, ValueError, KeyError, TypeError) as error:
            QMessageBox.warning(self, "Local data", f"Could not read local preferences. {error}")
            self.storage = None
        prefs = self.storage.preferences if self.storage else {}
        self.python = prefs.get("python", sys.executable)
        self.default_python = self.python
        self.pages = QStackedWidget()
        self.nav = QButtonGroup(self)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.sidebar())
        layout.addWidget(self.pages)
        self.pages.addWidget(self.builder())
        self.pages.addWidget(self.history_page())
        self.pages.addWidget(self.settings_page(prefs))
        self.runner.line.connect(self.write_log)
        self.nav.button(0).setChecked(True)
        self.inputs.changed.connect(self.refresh)
        self.refresh()
        self.update_history()
        self.effect = QGraphicsOpacityEffect(self.pages)
        self.effect.setOpacity(1)
        self.pages.setGraphicsEffect(self.effect)
        self.fade = QPropertyAnimation(self.effect, b"opacity", self)
        self.fade.setDuration(150)
        self.fade.setStartValue(0.7)
        self.fade.setEndValue(1.0)
        self.fade.finished.connect(lambda: self.effect.setEnabled(False))
        self.effect.setEnabled(False)
        for shortcut, action in (("Ctrl+O", self.load_project), ("Ctrl+S", self.save_project),
                                 ("Ctrl+N", self.new_project), ("Ctrl+Return", self.build)):
            QShortcut(QKeySequence(shortcut), self, activated=action)
        if self.python == sys.executable:
            self.check()

    def sidebar(self):
        frame = QFrame()
        frame.setObjectName("sidebar")
        frame.setFixedWidth(188)
        box = QVBoxLayout(frame)
        box.setContentsMargins(16, 26, 16, 22)
        box.setSpacing(7)
        logo = label("")
        logo.setPixmap(icon("brand", "#FFFFFF").pixmap(26, 26))
        box.addLayout(row(logo, label("PyFoundry", "brand"), None))
        box.addSpacing(31)
        for index, name in enumerate(("Builder", "History", "Settings")):
            item = button(name, lambda checked, i=index: self.navigate(i),
                          ("build", "history", "settings")[index], "nav")
            item.setCheckable(True)
            self.nav.addButton(item, index)
            box.addWidget(item)
        box.addStretch()
        self.sidebar_version = label("PyInstaller", "muted")
        self.sidebar_version.setWordWrap(True)
        box.addWidget(self.sidebar_version)
        box.addSpacing(5)
        box.addWidget(label(f"PyFoundry  {__version__}", "muted"))
        return frame

    def navigate(self, index):
        self.nav.button(index).setChecked(True)
        if self.pages.currentIndex() != index:
            self.pages.setCurrentIndex(index)
            self.fade.stop()
            self.effect.setEnabled(True)
            self.fade.start()

    @staticmethod
    def page(title, *actions):
        widget = QWidget()
        box = QVBoxLayout(widget)
        box.setContentsMargins(28, 22, 28, 24)
        box.setSpacing(14)
        box.addLayout(row(label(title, "title"), None, *actions))
        return widget, box

    def builder(self):
        self.actions = [button("New", self.new_project, "plus"), button("Open", self.load_project, "folder"),
                        button("Save", self.save_project, "save")]
        widget, box = self.page("Builder", *self.actions)
        self.inputs = Inputs()
        box.addWidget(self.inputs)
        self.command = QLineEdit()
        self.command.setReadOnly(True)
        self.command.setObjectName("command")
        self.command.setPlaceholderText("Select an entry point to preview the command")
        self.copy = button("Copy command", self.copy_command, "copy")
        box.addLayout(row(self.command, self.copy))
        frame, console_box = card()
        self.status = label("Ready", "heading")
        self.clock = label("00:00", "mono")
        self.console = Console()
        console_box.addLayout(row(label("Build console", "heading"), None, self.clock,
                                  button("Clear", self.console.clear)))
        console_box.addWidget(self.console)
        box.addWidget(frame, 1)
        self.open_output = button("Open output", lambda: self.open_folder(self.last_folder), "folder")
        self.open_output.hide()
        self.cancel = button("Cancel", self.runner.cancel, "stop")
        self.cancel.hide()
        self.start = button("Build executable", self.build, "play", "primary")
        box.addLayout(row(self.status, None, self.open_output, self.cancel, self.start))
        return widget

    def history_page(self):
        widget, box = self.page("History", button("Clear history", self.clear_history))
        self.history = QListWidget()
        self.history.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.history.currentRowChanged.connect(self.history_selected)
        self.history.itemDoubleClicked.connect(lambda _: self.open_history())
        self.history_detail = label("", "muted")
        self.history_detail.setWordWrap(True)
        self.history_detail.setMaximumHeight(100)
        self.history_open = button("Open output", self.open_history, "folder")
        self.history_open.setEnabled(False)
        box.addWidget(self.history, 1)
        box.addWidget(self.history_detail)
        box.addLayout(row(None, self.history_open))
        return widget

    def settings_page(self, prefs):
        widget, box = self.page("Settings")
        environment, layout = card("Python environment")
        self.path = QLineEdit(self.python)
        self.path.setPlaceholderText("Path to python.exe or a virtual environment")
        self.path.editingFinished.connect(self.change_python)
        layout.addWidget(label("Select a trusted interpreter. Checking or installing runs this Python executable.", "muted"))
        self.environment_buttons = [button("Python", self.pick_python, "file"),
                                    button("Virtual environment", self.pick_env, "folder")]
        layout.addLayout(row(self.path, *self.environment_buttons))
        self.detection = label("Version unchecked", "muted")
        self.detection.setWordWrap(True)
        self.check_button = button("Check version", self.check)
        self.install_button = button("Install PyInstaller", self.install)
        layout.addLayout(row(self.detection, None, self.check_button, self.install_button))
        box.addWidget(environment)
        options, prefs_box = card("After building")
        self.auto_open = QCheckBox("Open the output folder after a successful build")
        self.auto_open.setChecked(bool(prefs.get("auto_open", False)))
        self.auto_open.toggled.connect(self.persist)
        prefs_box.addWidget(self.auto_open)
        box.addWidget(options)
        self.settings_console = Console()
        self.settings_console.setPlaceholderText("Environment checks and installation output")
        box.addWidget(self.settings_console, 1)
        self.settings_cancel = button("Cancel", self.runner.cancel, "stop")
        self.settings_cancel.hide()
        box.addLayout(row(None, self.settings_cancel))
        return widget

    def write_log(self, line):
        if self.runner.operation in ("Install", "Check"):
            self.settings_console.write(line)
        else:
            self.console.write(line)

    def persist(self):
        if self.storage:
            self.storage.preferences = {"python": self.default_python, "auto_open": self.auto_open.isChecked()}
            try:
                self.storage.save()
            except OSError as error:
                self.alert(error)

    def set_status(self, message):
        self.status.setText(self.status.fontMetrics().elidedText(message, Qt.TextElideMode.ElideRight, 390))
        self.status.setToolTip(message)

    def refresh(self):
        try:
            command = self.inputs.project(self.python).preview()
            message = "Ready"
        except (OSError, ValueError) as error:
            command = ""
            message = str(error) if self.inputs.drop.script else "Select a script"
        self.command.setText(command)
        self.command.setCursorPosition(0)
        self.copy.setEnabled(bool(command))
        self.start.setEnabled(bool(command) and not self.runner.operation)
        if not self.runner.operation:
            self.set_status(message)

    def copy_command(self):
        QApplication.clipboard().setText(self.command.text())
        self.set_status("Command copied")

    def alert(self, error):
        QMessageBox.warning(self, "PyFoundry", str(error))

    def confirm(self, message):
        return QMessageBox.question(self, "PyFoundry", message, QMessageBox.StandardButton.Yes |
                                    QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes

    def new_project(self):
        if not self.runner.operation:
            self.project_path = None
            self.path.setText(self.default_python)
            self.change_python(save=False)
            self.inputs.set_project(Project(python=self.python))
            self.refresh()

    def load_project(self):
        if self.runner.operation:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Open project", "", "PyFoundry (*.pyfoundry.json)")
        if not path:
            return
        try:
            project = Project.load(Path(path))
            self.project_path = Path(path)
            self.path.setText(project.python)
            self.change_python(save=False)
            self.inputs.set_project(project)
            self.navigate(0)
            self.refresh()
        except (OSError, ValueError) as error:
            self.alert(error)

    def save_project(self):
        if self.runner.operation:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save project", str(self.project_path or "project.pyfoundry.json"),
                                              "PyFoundry (*.pyfoundry.json)")
        if path:
            try:
                self.inputs.project(self.python).save(Path(path))
                self.project_path = Path(path)
                self.set_status("Project saved")
            except OSError as error:
                self.alert(error)

    def change_python(self, save=True):
        if self.path.text() != self.python:
            self.python = self.path.text()
            self.version = ""
            self.sidebar_version.setText("PyInstaller  ·  Unchecked")
            self.detection.setText("Version unchecked")
            self.refresh()
            if save:
                self.default_python = self.python
                self.persist()

    def pick_python(self):
        value, _ = QFileDialog.getOpenFileName(self, "Python interpreter", "", "Python (python*.exe)")
        if value:
            self.path.setText(value)
            self.change_python()
            self.check()

    def pick_env(self):
        value = QFileDialog.getExistingDirectory(self, "Virtual environment")
        if value:
            self.path.setText(value)
            self.change_python()
            self.check()

    def check(self):
        self.change_python()
        try:
            self.runner.check(self.python)
            self.detection.setText("Checking version…")
            self.busy(True)
        except (OSError, ValueError) as error:
            self.detection.setText(str(error))

    def install(self):
        self.change_python()
        try:
            path = interpreter_path(self.python)
            if self.confirm(f"Install PyInstaller with pip in this environment?\n\n{path}"):
                self.runner.install(self.python)
                self.detection.setText("Installing PyInstaller…")
                self.busy(True)
        except (OSError, ValueError) as error:
            self.alert(error)

    def busy(self, active):
        for item in [*self.actions, self.inputs, self.path, self.check_button, self.install_button]:
            item.setEnabled(not active)
        for item in self.environment_buttons:
            item.setEnabled(not active)
        self.settings_cancel.setVisible(active)
        self.cancel.setVisible(active and self.runner.operation == "Build")
        self.start.setEnabled(not active and bool(self.command.text()))
        if active and self.runner.operation == "Build":
            self.timer.start()
        else:
            self.timer.stop()

    def build(self):
        if self.runner.operation:
            return
        self.navigate(0)
        project = self.inputs.project(self.python)
        try:
            project.validate()
            if not self.version and not self.confirm(f"Run PyInstaller with this interpreter?\n\n{project.python}"):
                return
            replace = project.target.exists()
            if replace and not self.confirm(f"Replace the existing output and its contents?\n\n{project.target}"):
                return
            self.console.clear()
            self.open_output.hide()
            self.last_folder = None
            self.runner.build(project, replace)
            self.active_project = project
            self.set_status("Building")
            self.busy(True)
            self.tick()
        except (OSError, ValueError) as error:
            self.alert(error)

    def tick(self):
        seconds = int(time.monotonic() - self.runner.started)
        self.clock.setText(f"{seconds // 60:02d}:{seconds % 60:02d}")

    def finished(self, operation, success, message):
        self.busy(False)
        if self.closing:
            QTimer.singleShot(0, self.close)
        if operation == "Check":
            self.version = message if success else ""
            self.detection.setText(f"PyInstaller {message}" if success else message)
            self.sidebar_version.setText(f"PyInstaller  {message}" if success else "PyInstaller  ·  Unavailable")
            if not success:
                self.settings_console.write(message)
            self.refresh()
        elif operation == "Install":
            self.detection.setText(message)
            self.settings_console.write(message)
            if success and not self.closing:
                self.check()
        else:
            self.tick()
            state = "Success" if success else "Cancelled" if self.runner.cancelled else "Failed"
            self.console.write(f"{state}  ·  {message}")
            self.set_status(f"{state}  ·  {self.active_project.name}" if success else message)
            if success:
                self.last_folder = Path(message).parent
                self.open_output.show()
            if self.storage:
                entry = {"time": datetime.now().strftime("%Y-%m-%d %H:%M"), "state": state,
                         "name": self.active_project.name, "elapsed": self.clock.text(), "details": message,
                         "folder": str(self.last_folder or "")}
                self.storage.history.insert(0, entry)
                self.persist()
                self.update_history()
            if success and self.auto_open.isChecked() and not self.closing:
                self.open_folder(self.last_folder)

    def update_history(self):
        self.history.clear()
        for entry in self.storage.history if self.storage else []:
            item = QListWidgetItem(f"{entry['time']}    {entry['state']}    {entry['name']}    {entry['elapsed']}")
            item.setData(Qt.ItemDataRole.UserRole, entry)
            self.history.addItem(item)
        if self.history.count():
            self.history.setCurrentRow(0)
        else:
            self.history_detail.setText("Completed builds will appear here.")

    def history_selected(self, index):
        entry = self.history.item(index).data(Qt.ItemDataRole.UserRole) if index >= 0 else {}
        self.history_detail.setText(entry.get("details", ""))
        self.history_open.setEnabled(bool(entry.get("folder")))

    def clear_history(self):
        if self.storage and self.storage.history and self.confirm("Clear all build history?"):
            self.storage.history.clear()
            self.persist()
            self.update_history()

    def open_history(self):
        item = self.history.currentItem()
        if item and (path := item.data(Qt.ItemDataRole.UserRole)["folder"]):
            self.open_folder(Path(path))

    def open_folder(self, path):
        if not path or not path.is_dir() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.alert("The output folder is unavailable.")

    def closeEvent(self, event):
        if self.runner.operation:
            event.ignore()
            if self.confirm("Cancel the active operation and quit?"):
                self.closing = True
                self.runner.cancel()
        else:
            event.accept()
