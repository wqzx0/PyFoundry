"""Builder inputs, drag target and live console."""
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (QButtonGroup, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QPlainTextEdit, QVBoxLayout, QWidget)

from .design import button, icon
from .project import Project


def label(text, style=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(style)
    return widget


def row(*items):
    layout = QHBoxLayout()
    layout.setSpacing(8)
    for item in items:
        if item is None:
            layout.addStretch()
        elif isinstance(item, QWidget):
            layout.addWidget(item)
        else:
            layout.addLayout(item)
    return layout


def card(title=""):
    frame = QFrame()
    frame.setObjectName("card")
    box = QVBoxLayout(frame)
    box.setContentsMargins(16, 14, 16, 14)
    box.setSpacing(10)
    if title:
        box.addWidget(label(title, "heading"))
    return frame, box


class DropArea(QFrame):
    selected = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("drop")
        self.setAcceptDrops(True)
        self.setMinimumHeight(82)
        box = QHBoxLayout(self)
        box.setContentsMargins(18, 12, 18, 12)
        box.setSpacing(14)
        self.symbol = label("")
        box.addWidget(self.symbol)
        details = QVBoxLayout()
        details.setSpacing(3)
        self.title = label("", "heading")
        self.path = label("", "muted")
        self.path.setMinimumWidth(0)
        details.addWidget(self.title)
        details.addWidget(self.path)
        box.addLayout(details, 1)
        box.addWidget(button("Browse", self.browse, "folder"))
        self.set_script("")

    def set_script(self, path):
        self.script = path
        self.symbol.setPixmap(icon("file" if path else "upload").pixmap(26, 26))
        self.title.setText(Path(path).name if path else "Drop a Python script here")
        self.path.setToolTip(path)
        self.update_path()

    def update_path(self):
        value = self.script or "Choose the entry point for your application  ·  .py or .pyw"
        self.path.setText(self.path.fontMetrics().elidedText(value, Qt.TextElideMode.ElideMiddle,
                                                             max(180, self.path.width())))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_path()

    def browse(self):
        value, _ = QFileDialog.getOpenFileName(self, "Select entry point", self.script,
                                               "Python scripts (*.py *.pyw)")
        if value:
            self.selected.emit(value)

    def highlight(self, enabled):
        self.setProperty("active", enabled)
        self.style().unpolish(self)
        self.style().polish(self)

    @staticmethod
    def file(event):
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile():
            path = Path(urls[0].toLocalFile())
            if path.suffix.lower() in {".py", ".pyw"} and path.is_file():
                return str(path)
        return ""

    def dragEnterEvent(self, event):
        if self.file(event):
            self.highlight(True)
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self.highlight(False)

    def dropEvent(self, event):
        self.highlight(False)
        path = self.file(event)
        if path:
            self.selected.emit(path)
            event.acceptProposedAction()


class Choice(QWidget):
    changed = Signal()

    def __init__(self, left, right):
        super().__init__()
        self.group = QButtonGroup(self)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        for index, name in enumerate((left, right)):
            item = button(name, lambda: self.changed.emit(), style="segment")
            item.setCheckable(True)
            self.group.addButton(item, index)
            layout.addWidget(item)
        self.set_value(True)

    def set_value(self, value):
        self.group.button(0 if value else 1).setChecked(True)

    def value(self):
        return self.group.checkedId() == 0


class Inputs(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(14)
        self.drop = DropArea()
        self.drop.selected.connect(self.select)
        grid.addWidget(self.drop, 0, 0, 1, 2)
        options, left = card("Build configuration")
        extras, right = card("Dependencies")
        grid.addWidget(options, 1, 0)
        grid.addWidget(extras, 1, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self.name = QLineEdit()
        self.name.setPlaceholderText("Executable name")
        self.name.setMaxLength(120)
        self.icon = QLineEdit()
        self.icon.setPlaceholderText("Default icon")
        self.output = QLineEdit()
        self.output.setPlaceholderText("Output directory")
        self.mode = Choice("Onefile", "Onedir")
        self.window = Choice("Console", "Windowed")
        fields = QGridLayout()
        fields.setHorizontalSpacing(14)
        fields.setVerticalSpacing(9)
        fields.addWidget(label("Name", "muted"), 0, 0)
        fields.addLayout(row(self.name, label(".exe", "muted")), 0, 1)
        fields.addWidget(label("Icon", "muted"), 1, 0)
        fields.addLayout(row(self.icon, button("Browse", self.pick_icon, "file")), 1, 1)
        fields.addWidget(label("Output", "muted"), 2, 0)
        fields.addLayout(row(self.output, button("Browse", self.pick_output, "folder")), 2, 1)
        fields.addWidget(label("Bundle", "muted"), 3, 0)
        fields.addWidget(self.mode, 3, 1)
        fields.addWidget(label("Interface", "muted"), 4, 0)
        fields.addWidget(self.window, 4, 1)
        left.addLayout(fields)
        for item in (self.name, self.icon, self.output):
            item.textChanged.connect(lambda: self.changed.emit())
        self.mode.changed.connect(self.changed.emit)
        self.window.changed.connect(self.changed.emit)
        self.files = QListWidget()
        self.imports = QListWidget()
        self.module = QLineEdit()
        self.module.setPlaceholderText("Hidden import  ·  package.module")
        self.module.returnPressed.connect(self.add_module)
        right.addLayout(row(label("Additional assets", "muted"), None,
                            button("Files", self.pick_files, "plus"), button("Folder", self.pick_folder, "plus")))
        right.addLayout(self.list_row(self.files))
        right.addLayout(row(self.module, button("Add", self.add_module, "plus")))
        right.addLayout(self.list_row(self.imports))
        self.set_project(Project())

    def list_row(self, items):
        items.setMinimumHeight(48)
        items.setMaximumHeight(67)
        items.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        items.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        items.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        remove = button("", lambda: self.remove(items), "close")
        remove.setToolTip("Remove selected entries")
        remove.setAccessibleName("Remove selected entries")
        remove.setEnabled(False)
        items.itemSelectionChanged.connect(lambda: remove.setEnabled(bool(items.selectedItems())))
        return row(items, remove)

    def remove(self, items):
        for item in items.selectedItems():
            items.takeItem(items.row(item))
        self.changed.emit()

    def add(self, items, values):
        current = self.values(items)
        for value in values:
            if value and value not in current:
                items.addItem(value)
                items.item(items.count() - 1).setToolTip(value)
                current.append(value)
        self.changed.emit()

    def add_module(self):
        self.add(self.imports, [self.module.text().strip()])
        self.module.clear()

    def pick_files(self):
        self.add(self.files, QFileDialog.getOpenFileNames(self, "Additional files")[0])

    def pick_folder(self):
        self.add(self.files, [QFileDialog.getExistingDirectory(self, "Additional folder")])

    def pick_icon(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose icon", "", "Windows icons (*.ico)")
        if path:
            self.icon.setText(path)

    def pick_output(self):
        path = QFileDialog.getExistingDirectory(self, "Output directory", self.output.text())
        if path:
            self.output.setText(path)

    def select(self, path):
        old = self.drop.script
        self.drop.set_script(path)
        if not self.name.text() or self.name.text() == Path(old).stem:
            self.name.setText(Path(path).stem)
        if not self.output.text() or self.output.text() == str(Path(old).parent / "dist"):
            self.output.setText(str(Path(path).parent / "dist"))
        self.changed.emit()

    def set_project(self, project):
        self.drop.set_script(project.script)
        self.name.setText(project.name)
        self.output.setText(project.output)
        self.icon.setText(project.icon)
        self.mode.set_value(project.onefile)
        self.window.set_value(project.console)
        self.module.clear()
        for items, values in ((self.files, project.files), (self.imports, project.imports)):
            items.clear()
            self.add(items, values)

    @staticmethod
    def values(items):
        return [items.item(i).text() for i in range(items.count())]

    def project(self, python):
        return Project(self.drop.script, self.name.text(), self.icon.text(), self.output.text(), python,
                       self.mode.value(), self.window.value(), self.values(self.files), self.values(self.imports))


class Console(QPlainTextEdit):
    def __init__(self):
        super().__init__()
        self.setReadOnly(True)
        self.setMaximumBlockCount(4000)
        self.setMinimumHeight(88)
        self.setPlaceholderText("Build output will appear here.")

    def write(self, text):
        color = "#D4D4D8"
        for key, shade in (("error", "#FDA4AF"), ("warning", "#FCD34D"), ("completed", "#86EFAC"),
                           ("success", "#86EFAC"), ("info", "#A1A1AA")):
            if key in text.lower():
                color = shade
                break
        bar = self.verticalScrollBar()
        follow = bar.value() == bar.maximum()
        cursor = QTextCursor(self.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        if not self.document().isEmpty():
            cursor.insertBlock()
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color))
        cursor.insertText(text, fmt)
        if follow:
            bar.setValue(bar.maximum())
