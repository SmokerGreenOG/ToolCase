# Windows support and troubleshooting

Windows is tested on `windows-latest` for Python 3.11, 3.12 and 3.13. The CI
matrix covers compilation, unit tests, package building, clean-wheel
installation and the installed command-line entry points.

## Recommended installation

```powershell
py -3.11 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install .
& .\.venv\Scripts\toolcase.exe --verify-install
```

Calling executables directly avoids PowerShell execution-policy restrictions on
`Activate.ps1`.

## Unicode or CP1252 output

ToolCase preserves the parent process encoding and safely escapes unsupported
glyphs. To retain all status symbols in an older wrapper, select UTF-8 before
starting:

```powershell
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
python recursive_self_improve.py . --dry-run
```

## Command not found after installation

Use the executable from the active environment or run the module through its
Python interpreter:

```powershell
& .\.venv\Scripts\toolcase.exe --version
& .\.venv\Scripts\python.exe improve.py --verify-install
```

## External analyzers

Go, Rust, PHP, Node and Android analyzers require their own executables on
`PATH`. Confirm resolution with `Get-Command <name>`. Missing optional toolchains
do not affect the Python-only scanners.

## File locks and antivirus

Real-time scanners can briefly lock build artifacts. Close processes that use
the virtual environment, remove the local `build` and `dist` directories, then
retry the build. ToolCase never disables antivirus or changes system policy.
