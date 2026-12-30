"""Offline checks plus real Windows packaging in temporary directories."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from pyfoundry.design import theme
from pyfoundry.process import Runner, publish
from pyfoundry.project import Project, interpreter_path
from pyfoundry.storage import Storage
from pyfoundry.window import Window

app = QApplication.instance() or QApplication([])
theme(app)


class FoundryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.script = self.root / "sample entry.py"
        self.marker = self.root / "executed"
        self.script.write_text(f"from pathlib import Path\nPath({str(self.marker)!r}).touch()\n", encoding="utf-8")
        self.project = Project(str(self.script), "My App", output=str(self.root / "output dir"))

    def wait(self, runner, action, cancel=False):
        result = []
        loop = QEventLoop()

        def done(*args):
            result.append(args)
            loop.quit()

        runner.finished.connect(done)
        action()
        if cancel:
            QTimer.singleShot(100, runner.cancel)
        if not result:
            QTimer.singleShot(90000, loop.quit)
            loop.exec()
        runner.finished.disconnect(done)
        self.assertTrue(result, "Process timed out")
        return result[0]

    def test_project_round_trip(self):
        path = self.root / "my.pyfoundry.json"
        self.project.imports = ["json.decoder"]
        self.project.save(path)
        self.assertEqual(Project.load(path), self.project)
        path.write_text('{"version":1,"python":false}')
        with self.assertRaises(ValueError):
            Project.load(path)
        self.assertFalse(self.marker.exists())

    def test_arguments_and_validation(self):
        self.project.console = self.project.onefile = False
        self.project.imports = ["json.decoder"]
        args = self.project.arguments()
        self.assertIn("--windowed", args)
        self.assertIn("--onedir", args)
        self.assertEqual(args[-1], str(self.script))
        self.assertIn('"My App"', self.project.preview())
        for name in ("..", "CON", "a/b", "foo.exe", "name?"):
            self.project.name = name
            with self.assertRaises(ValueError):
                self.project.validate()
        self.project.name = "Valid"
        self.project.files = [str(self.root)]
        with self.assertRaises(ValueError):
            self.project.validate()
        self.project.files = []
        self.project.imports = ["pkg;thing"]
        with self.assertRaises(ValueError):
            self.project.validate()
        self.assertFalse(self.marker.exists())

    def test_venv(self):
        env = Path(sys.executable).parent.parent
        self.assertEqual(interpreter_path(str(env)), Path(sys.executable))
        with self.assertRaises(ValueError):
            interpreter_path(str(self.root))

    def test_preserve_existing(self):
        source = self.root / "dist" / "new"
        source.parent.mkdir()
        target = self.root / "existing"
        target.write_text("original")
        source.write_text("updated")
        with self.assertRaises(FileExistsError):
            publish(source, target, False)
        self.assertEqual(target.read_text(), "original")
        publish(source, target, True)
        self.assertEqual(target.read_text(), "updated")

    def test_window_and_detection(self):
        window = Window(Storage(self.root))
        self.addCleanup(window.close)
        window.show()
        result = self.wait(window.runner, lambda: None)
        self.assertTrue(result[1], result)
        window.inputs.select(str(self.script))
        self.assertIn("PyInstaller", window.command.text())
        window.inputs.mode.group.button(1).click()
        self.assertIn("--onedir", window.command.text())
        window.inputs.window.group.button(1).click()
        self.assertIn("--windowed", window.command.text())
        window.copy_command()
        self.assertEqual(app.clipboard().text(), window.command.text())
        for index in (1, 2, 0):
            window.navigate(index)
            self.assertEqual(window.pages.currentIndex(), index)
        self.assertFalse(self.marker.exists())
        window.auto_open.setChecked(True)
        self.assertTrue(Storage(self.root).preferences["auto_open"])

    def test_cancel(self):
        runner = Runner()
        result = self.wait(runner, lambda: runner.build(self.project), cancel=True)
        self.assertEqual(result, ("Build", False, "Cancelled"))
        self.assertFalse(self.project.target.exists())
        self.assertFalse(self.marker.exists())

    @unittest.skipUnless(os.name == "nt", "Windows executable integration")
    def test_windows_builds(self):
        assets = self.root / "assets"
        assets.mkdir()
        (assets / "message.txt").write_text("packaged")
        self.project.files = [str(assets)]
        self.project.imports = ["json.decoder"]
        with self.script.open("a") as source:
            source.write("assert (Path(__file__).parent / 'assets/message.txt').read_text() == 'packaged'\n")
        runner = Runner()
        for mode in (False, True):
            self.project.onefile = mode
            self.project.console = mode
            result = self.wait(runner, lambda: runner.build(self.project))
            self.assertTrue(result[1], result)
            self.assertFalse(self.marker.exists())
            executable = Path(result[2])
            self.assertTrue(executable.is_file())
            self.assertEqual(executable.read_bytes()[:2], b"MZ")
        # Only the test explicitly launches a generated executable.
        subprocess.run([str(executable)], check=True, timeout=30)
        self.assertTrue(self.marker.exists())
        original = executable.stat().st_size
        self.script.write_text("invalid syntax !")
        result = self.wait(runner, lambda: runner.build(self.project, replace=True))
        self.assertFalse(result[1])
        self.assertEqual(executable.stat().st_size, original)
