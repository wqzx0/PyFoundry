"""Asynchronous environment checks and staged builds."""
import codecs
import os
import shutil
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, QTimer, Signal

from .project import Project, interpreter_path


def publish(source: Path, target: Path, replace: bool):
    if target.is_symlink() or target.is_junction():
        raise OSError("Output is a link. Choose a different destination.")
    if not target.exists():
        source.rename(target)
        return
    if not replace:
        raise FileExistsError(f"Output already exists: {target}")
    if target.is_dir() != source.is_dir():
        raise OSError("Output type changed during the build.")
    backup = source.parent.parent / "previous-output"
    if backup.exists():
        raise OSError("Backup path already exists.")
    target.rename(backup)
    try:
        source.rename(target)
    except OSError:
        try:
            backup.rename(target)
        except OSError as error:
            raise OSError(f"Could not restore the previous output. It is saved at {backup}.") from error
        raise


class Runner(QObject):
    line = Signal(str)
    finished = Signal(str, bool, str)
    phase = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardOutput.connect(self.read)
        self.process.finished.connect(self.complete)
        self.process.errorOccurred.connect(self.error)
        self.operation = ""
        self.workspace = None
        self.cancelled = False
        self.timeout = QTimer(self, singleShot=True)
        self.timeout.timeout.connect(self.cancel)
        self.killer = QProcess(self)
        self.killer.finished.connect(self.force_stop)
        self.killer.errorOccurred.connect(self.force_stop)

    def start(self, operation, args):
        if self.operation:
            raise RuntimeError("Wait for the current operation to finish.")
        self.operation = operation
        self.cancelled = False
        self.started = time.monotonic()
        self.decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self.pending = self.last_error = self.version = ""
        self.process.setWorkingDirectory(str(Path.home()))
        env = QProcessEnvironment.systemEnvironment()
        for key in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "CONDA_PREFIX"):
            env.remove(key)
        env.insert("PYTHONUTF8", "1")
        env.insert("PYTHONIOENCODING", "utf-8")
        self.process.setProcessEnvironment(env)
        if operation == "Check":
            self.timeout.start(20000)
        self.process.start(args[0], args[1:])

    def check(self, python):
        self.start("Check", [str(interpreter_path(python)), "-I", "-m", "PyInstaller", "--version"])

    def install(self, python):
        self.start("Install", [str(interpreter_path(python)), "-I", "-m", "pip", "install",
                               "--disable-pip-version-check", "--no-input", "pyinstaller"])

    def build(self, project: Project, replace=False):
        if self.operation:
            raise RuntimeError("Another process is running.")
        project.validate()
        output = Path(project.output)
        output.mkdir(parents=True, exist_ok=True)
        self.workspace = Path(tempfile.mkdtemp(prefix=".pyfoundry-", dir=output))
        self.target = project.target
        self.executable = self.target if project.onefile else self.target / (project.name + ".exe")
        self.replace = replace
        try:
            args = project.arguments(self.workspace)
            self.line.emit("Building " + project.script)
            self.start("Build", args)
        except Exception:
            self.cleanup()
            raise

    def read(self, final=False):
        data = bytes(self.process.readAllStandardOutput())
        lines = (self.pending + self.decoder.decode(data, final)).replace("\r", "\n").split("\n")
        self.pending = lines.pop()
        if final or len(self.pending) > 16000:
            lines.append(self.pending)
            self.pending = ""
        for line in lines:
            if not line.strip():
                continue
            self.line.emit(line)
            if self.operation == "Check" and line.strip()[0].isdigit():
                self.version = line.strip()
            if "error" in line.lower() or "no module named" in line.lower():
                self.last_error = line.strip()
            if self.operation == "Build":
                for marker, phase in (("Analysis", "Analyzing"), ("Building PYZ", "Bundling"),
                                      ("Building PKG", "Packaging"), ("Building EXE", "Linking"),
                                      ("Building COLLECT", "Collecting")):
                    if marker in line:
                        self.phase.emit(phase)
                        break

    def cancel(self):
        if not self.operation or self.cancelled:
            return
        self.cancelled = True
        self.phase.emit("Cancelling")
        pid = self.process.processId()
        if os.name == "nt" and pid:
            taskkill = Path(os.environ["SystemRoot"]) / "System32/taskkill.exe"
            self.killer.start(str(taskkill), ["/PID", str(pid), "/T", "/F"])
        else:
            self.process.kill()

    def force_stop(self, *_):
        if self.cancelled and self.operation:
            self.process.kill()

    def error(self, code):
        if code == QProcess.ProcessError.FailedToStart:
            self.last_error = self.process.errorString()
            self.complete(-1, QProcess.ExitStatus.CrashExit)

    def cleanup(self):
        if self.workspace:
            try:
                shutil.rmtree(self.workspace)
            except OSError as error:
                self.line.emit(f"Could not remove temporary files: {error}")
            self.workspace = None

    def complete(self, code, status):
        if not self.operation:
            return
        self.timeout.stop()
        self.read(final=True)
        operation = self.operation
        success = code == 0 and status == QProcess.ExitStatus.NormalExit and not self.cancelled
        message = self.last_error or f"{operation} failed (exit code {code}). See the console for details."
        if self.cancelled:
            message = "Cancelled"
        elif operation == "Check":
            success = success and bool(self.version)
            if success:
                message = self.version
            elif "no module named pyinstaller" in message.lower():
                message = "PyInstaller is missing. Install it in Settings."
        elif success and operation == "Install":
            message = "Installation complete"
        elif success and operation == "Build":
            source = self.workspace / "dist" / self.target.name
            try:
                if not (self.workspace / "dist" / self.executable.relative_to(self.target.parent)).is_file():
                    raise OSError("PyInstaller did not produce the expected executable.")
                publish(source, self.target, self.replace)
                message = str(self.executable)
            except OSError as error:
                success = False
                message = str(error)
        if self.workspace and (self.workspace / "previous-output").exists() and not success:
            self.workspace = None
        self.cleanup()
        self.operation = ""
        self.finished.emit(operation, success, message)
