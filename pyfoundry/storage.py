"""Local application preferences and bounded build history."""
import json
from pathlib import Path

from PySide6.QtCore import QIODevice, QSaveFile, QStandardPaths


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    file = QSaveFile(str(path))
    content = json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8")
    if not file.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(file.errorString())
    if file.write(content) != len(content) or not file.commit():
        raise OSError(file.errorString())


class Storage:
    def __init__(self, directory=None):
        self.root = directory or Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
        self.path = self.root / "state.json"
        self.preferences = {}
        self.history = []
        if self.path.is_file():
            state = json.loads(self.path.read_text(encoding="utf-8"))
            self.preferences = state["preferences"]
            self.history = state["history"]
            if not isinstance(self.preferences, dict) or not isinstance(self.history, list):
                raise ValueError("Invalid local preferences.")
            if not isinstance(self.preferences.get("python", ""), str):
                raise ValueError("Invalid Python path.")
            keys = ("time", "state", "name", "elapsed", "details", "folder")
            if any(not isinstance(item, dict) or not all(isinstance(item.get(k), str) for k in keys)
                   for item in self.history):
                raise ValueError("Invalid build history.")

    def save(self):
        write_json(self.path, {"preferences": self.preferences, "history": self.history[:100]})
