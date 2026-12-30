"""Project format, validation and PyInstaller argument generation."""
from __future__ import annotations

import json
import keyword
import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path


def interpreter_path(value: str) -> Path:
    path = Path(value)
    if path.is_dir():
        path = path / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not path.is_absolute() or not path.is_file() or (os.name == "nt" and path.suffix.lower() != ".exe"):
        raise ValueError("Select a Python executable or a virtual environment containing Python.")
    return path


def absolute(value: str, label: str) -> Path:
    if not value or not Path(value).is_absolute():
        raise ValueError(f"{label} must be an absolute path.")
    return Path(value)


@dataclass
class Project:
    script: str = ""
    name: str = ""
    icon: str = ""
    output: str = ""
    python: str = sys.executable
    onefile: bool = True
    console: bool = True
    files: list[str] = field(default_factory=list)
    imports: list[str] = field(default_factory=list)

    @classmethod
    def load(cls, path: Path) -> Project:
        if path.stat().st_size > 2_000_000:
            raise ValueError("Project file is too large.")
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(raw, dict) or raw.pop("version", None) != 1:
            raise ValueError("Expected a PyFoundry project with format version 1.")
        if raw.keys() != cls.__dataclass_fields__.keys():
            raise ValueError("Project fields are missing or unrecognized.")
        for key, value in raw.items():
            expected = type(getattr(cls(), key))
            if type(value) is not expected or (expected is list and not all(isinstance(s, str) for s in value)):
                raise ValueError(f"Invalid value for {key}.")
            if any("\0" in s for s in (value if expected is list else [value] if expected is str else [])):
                raise ValueError(f"Invalid characters in {key}.")
        return cls(**raw)

    def save(self, path: Path):
        from .storage import write_json
        write_json(path, {"version": 1, **asdict(self)})

    @property
    def target(self) -> Path:
        return Path(self.output) / (self.name + ".exe" if self.onefile else self.name)

    def validate(self):
        script = absolute(self.script, "Entry point")
        if script.suffix.lower() not in {".py", ".pyw"} or not script.is_file():
            raise ValueError("Choose an existing Python script (.py or .pyw).")
        if (not self.name or len(self.name) > 120 or self.name.strip(" .") != self.name
                or re.search(r'[<>:"/\\|?*\x00-\x1f]', self.name)
                or self.name.lower().endswith(".exe")
                or re.fullmatch(r"(?i:con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])", self.name.split(".")[0])):
            raise ValueError("Use a valid Windows application name without the .exe extension.")
        interpreter_path(self.python)
        output = absolute(self.output, "Output directory")
        if output.exists() and not output.is_dir():
            raise ValueError("The output path is a file. Choose a directory.")
        inputs = [script, interpreter_path(self.python)]
        if self.icon:
            icon = absolute(self.icon, "Icon")
            if not icon.is_file() or icon.suffix.lower() != ".ico":
                raise ValueError("Choose a Windows .ico file.")
            inputs.append(icon)
        destinations = set()
        for value in self.files:
            source = absolute(value, "Additional file")
            if not source.is_file() and not source.is_dir():
                raise ValueError(f"Missing additional file or folder: {value}")
            if source.is_dir() and output.resolve().is_relative_to(source.resolve()):
                raise ValueError("The output directory must be outside any included folder.")
            if source.name.casefold() in destinations or not source.name:
                raise ValueError("Additional items must have distinct names and cannot be drive roots.")
            destinations.add(source.name.casefold())
            inputs.append(source)
        if any(not all(part.isidentifier() and not keyword.iskeyword(part) for part in item.split("."))
               for item in self.imports):
            raise ValueError("Hidden imports must be Python module names, for example package.module.")
        target = self.target
        if target.is_symlink() or target.is_junction():
            raise ValueError("Choose an output that is not a symbolic link or junction.")
        if target.exists() and target.is_file() != self.onefile:
            raise ValueError("An incompatible file or directory already occupies the output path.")
        if any(p.resolve().is_relative_to(target.resolve()) for p in inputs):
            raise ValueError("The build would overwrite an input. Choose another output or name.")

    def arguments(self, workspace: Path | None = None) -> list[str]:
        self.validate()
        output = Path(self.output)
        work = workspace or output / ".pyfoundry-build"
        dist = work / "dist" if workspace else output
        args = [str(interpreter_path(self.python)), "-I", "-m", "PyInstaller",
                "--name", self.name, "--onefile" if self.onefile else "--onedir",
                "--console" if self.console else "--windowed", "--distpath", str(dist),
                "--workpath", str(work / "work"), "--specpath", str(work / "spec")]
        if workspace:
            args.append("--noconfirm")
        if self.icon:
            args.extend(["--icon", self.icon])
        for item in self.files:
            source = Path(item)
            dest = source.name if source.is_dir() else "."
            args.extend(["--add-data", f"{source}{os.pathsep}{dest}"])
        for module in self.imports:
            args.extend(["--hidden-import", module])
        return [*args, self.script]

    def preview(self) -> str:
        return subprocess.list2cmdline(self.arguments())
