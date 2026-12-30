# PyFoundry

A Windows desktop interface for PyInstaller by [WQZX](https://github.com/wqzx0). Configure a build, inspect its command, and follow the output in a live console. PyFoundry uses Python and PySide6.

![PyFoundry Builder on Windows](preview.png)

## Install

Use Windows 10 or 11 with 64-bit Python 3.12–3.14. From the repository directory in PowerShell, run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Substitute your installed Python version as needed. The dependencies include PyInstaller for the default environment. PyFoundry also supports a separate Python environment for each project.

## Build an executable

1. In **Settings**, select the interpreter or virtual environment containing your application's dependencies. Check the PyInstaller version or install it with pip in that environment.
2. In **Builder**, drop a single `.py` or `.pyw` file onto the entry point area, or choose **Browse**. The script name and a nearby `dist` folder become the defaults.
3. Choose an executable name without the extension, an optional Windows `.ico` file and an output path.
4. Choose **Onefile** for a single executable or **Onedir** for an executable with its dependencies in a folder. Distribute the entire Onedir folder. Choose **Console** for command-line programs or **Windowed** for graphical applications.
5. Add files, folders and hidden imports as needed. Files go into the bundle root. Folders retain their names. Use module names such as `package.module` for imports discovered dynamically.
6. Review the command and select **Build executable**. Use **Cancel** to stop a build. On success, open the output folder from the builder or history.

The command preview uses the final output path and a separate work directory for manual runs. The GUI builds in a temporary directory on the destination volume and publishes the result after verifying the executable exists. It asks before replacing an existing target. For Onedir, this replaces the entire named directory. Choose a dedicated output folder.

PyFoundry never launches the selected script or generated executable. Only use trusted interpreters and projects. PyInstaller can run dependency hooks during analysis, and selected Python environments can execute startup code. A project file can specify an interpreter path. Check it before building.

## Projects and preferences

Use **Save** and **Open** to manage `.pyfoundry.json` files. They contain absolute paths, so review them when moving between machines. Local preferences and the last 100 build records are stored in `state.json` under Qt's application-local data directory. History includes paths and error summaries. Clear it from **History**.

| Shortcut | Action |
| --- | --- |
| Ctrl+N | New project |
| Ctrl+O | Open project |
| Ctrl+S | Save project |
| Ctrl+Enter | Build |

## Troubleshooting

- **Missing PyInstaller** — select the application's Python environment and use **Install PyInstaller** in Settings. Installation requires pip and access to a package index.
- **Missing module** — install the dependency in the selected environment. For runtime imports, add the module to Hidden imports.
- **Cannot replace output** — close any running copy of the executable and check directory permissions. If a rollback fails, the console reports the backup location.
- **Windowed application exits immediately** — rebuild in Console mode to inspect its runtime errors.
- **Long paths or locked files** — choose a short local output path outside synchronized folders.

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md) for the automated tests and contribution workflow. The Windows integration suite builds temporary Onefile and Onedir applications and explicitly launches a generated test executable to verify its bundled resources.

## License

PyFoundry source code is available under the [MIT License](LICENSE). The bundled Geist and Geist Mono typefaces are distributed under their respective SIL Open Font Licenses in [pyfoundry/fonts](pyfoundry/fonts). Third-party dependencies and packaged applications retain their own licenses.
