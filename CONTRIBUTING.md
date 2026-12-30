# Contributing to PyFoundry

Create a branch from the default branch and follow the installation instructions in [README.md](README.md). Keep changes focused. Include a regression test for behavior changes and describe the Windows version, Python version and steps used to verify the change.

## Test locally

Run from the root of the repository.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests use temporary directories and a Qt application. Windows integration tests invoke PyInstaller and launch a generated test fixture. No external projects are needed. For headless environments, set `QT_QPA_PLATFORM=offscreen`.

## Code organization

- `project.py` validates project data and constructs argument lists.
- `process.py` owns asynchronous subprocesses, cancellation and output publication.
- `storage.py` handles local persistence.
- `window.py`, `widgets.py` and `design.py` implement the user interface.

Keep process execution separate from project loading and previews. Pass arguments directly to QProcess and keep slow work off the UI thread. Avoid committing binaries, local paths, private build logs or virtual environments.

Submit a pull request with the test results and a screenshot for visible changes. Contributions to the original source are licensed under MIT.
