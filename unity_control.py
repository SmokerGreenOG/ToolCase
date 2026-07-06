#!/usr/bin/env python3
"""
unity_control.py — Bedien Unity Editor via batch mode CLI.

Compileer projecten, build players, parse errors, en voer Editor scripts uit
zonder de Unity GUI te openen. Volledig geïntegreerd met ToolCase safety guards.

Gebruik:
    python unity_control.py --compile-check <project_path>    # Compileer en toon errors
    python unity_control.py --build <project_path> <target>   # Build voor platform
    python unity_control.py --parse-errors <logfile>          # Parse Unity compile log
    python unity_control.py --find-unity                      # Vind Unity.exe locatie
    python unity_control.py --list-projects <search_path>     # Vind Unity projecten
    python unity_control.py --execute-method <proj> <method>  # Run Editor script
    python unity_control.py --json                            # JSON output mode

ToolCase v5.5.1+ — Unity batch mode control
"""

__maker__ = "SmokerGreenOG"

import _protect
from safe_run import safe_run

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2

# Common Unity install locations (Windows)
UNITY_HUB_PATHS = [
    Path("C:/Program Files/Unity/Hub/Editor"),
    Path("C:/Program Files/Unity"),
]

# Common Unity install locations (macOS)
UNITY_MAC_PATHS = [
    Path("/Applications/Unity/Hub/Editor"),
    Path("/Applications/Unity"),
]

# Common Unity install locations (Linux)
UNITY_LINUX_PATHS = [
    Path.home() / "Unity/Hub/Editor",
    Path("/opt/Unity"),
]

# Valid Unity project indicators
PROJECT_INDICATORS = [
    "ProjectSettings/ProjectVersion.txt",
    "Assets",
    "Packages/manifest.json",
]

# Build targets mapping
BUILD_TARGETS = {
    "win64": "StandaloneWindows64",
    "win": "StandaloneWindows64",
    "windows": "StandaloneWindows64",
    "android": "Android",
    "webgl": "WebGL",
    "linux": "StandaloneLinux64",
    "macos": "StandaloneOSX",
    "ios": "iOS",
}

# Error priority order (earlier = more likely root cause)
ERROR_PRIORITY = [
    "CS0234",  # Missing assembly reference
    "CS0246",  # Type not found
    "CS1061",  # Method/property not found
    "CS0117",  # Enum value missing
    "CS0120",  # Static method requires instance
    "CS0103",  # Name doesn't exist
    "CS0023",  # Operator on value type
    "CS0019",  # Operator cannot be applied
    "CS0619",  # Obsolete API
]

# Known error fixes
ERROR_FIXES = {
    "CS0234": "Add package reference to .asmdef (e.g. 'Unity.InputSystem')",
    "CS0246": "Add 'using Namespace;' or asmdef reference",
    "CS1061": "Check PascalCase vs camelCase field names",
    "CS0117": "Add missing enum value to canonical enum definition",
    "CS0120": "Convert static call to instance: Class.Method() → Class.Instance.Method()",
    "CS0103": "Add 'using' directive for the type's namespace",
    "CS0023": "Cannot use '?.' on value type (struct) — check field instead",
    "CS0019": "Operator mismatch — check operand types",
    "CS0619": "Use replacement API: GetInstanceID() → GetHashCode()",
}


# ---------------------------------------------------------------------------
# Safe Unity subprocess runner
# ---------------------------------------------------------------------------


def _run_unity(unity_path: Path, args: str, timeout: int,
               workspace: Path) -> subprocess.CompletedProcess:
    """Run a Unity batch command.

    Unity.exe in batch mode (-batchmode -quit) is safe: it compiles scripts
    and writes log files. Non-batch commands like -version are also read-only.
    All commands are executed via subprocess.run() with a timeout.
    """
    # Safety check: reject commands without -batchmode -quit unless they're -version
    if "-batchmode" not in args and "-version" not in args:
        raise ValueError(
            f"Unsafe Unity command rejected. Use -batchmode -quit for builds/compiles, "
            f"or -version for version check. Got: {args[:100]}"
        )

    cmd = f'"{unity_path}" {args}'
    return subprocess.run(
        cmd,
        shell=True,
        capture_output=True,
        text=True,
        timeout=timeout,
        cwd=str(workspace),
    )


# ---------------------------------------------------------------------------
# Unity detection
# ---------------------------------------------------------------------------


def find_unity_executable() -> Optional[Path]:
    """Find Unity.exe / Unity binary on this system."""
    exe_name = "Unity.exe" if sys.platform == "win32" else "Unity"

    # Check common paths
    if sys.platform == "win32":
        search_paths = UNITY_HUB_PATHS
    elif sys.platform == "darwin":
        search_paths = UNITY_MAC_PATHS
    else:
        search_paths = UNITY_LINUX_PATHS

    for base in search_paths:
        if not base.exists():
            continue
        # Check for versioned subdirectories (Hub-style)
        for entry in sorted(base.iterdir(), reverse=True):
            if entry.is_dir():
                candidate = entry / "Editor" / exe_name if sys.platform == "win32" else entry / f"{exe_name}.app/Contents/MacOS/{exe_name}"
                if candidate.exists():
                    return candidate
        # Check direct install
        candidate = base / exe_name
        if candidate.exists():
            return candidate

    return None


def find_unity_version(unity_path: Path) -> Optional[str]:
    """Get Unity version string from the executable."""
    result = _run_unity(
        unity_path,
        "-version",
        timeout=30,
        workspace=unity_path.parent,
    )
    if result.returncode == 0 and result.stdout:
        return result.stdout.strip()
    return None


def find_unity_projects(search_path: Path, max_depth: int = 4) -> list[dict]:
    """Find Unity projects under a directory."""
    projects = []
    search_path = Path(search_path).resolve()

    for root, dirs, files in os.walk(str(search_path)):
        # Limit depth
        rel = Path(root).relative_to(search_path)
        if len(rel.parts) > max_depth:
            dirs.clear()
            continue

        # Skip hidden/system dirs
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "__pycache__", "Library", "Temp", "Logs", "Build", "Builds")]

        # Check for Unity project indicators
        root_path = Path(root)
        if (root_path / "ProjectSettings" / "ProjectVersion.txt").exists() and (root_path / "Assets").exists():
            version_file = root_path / "ProjectSettings" / "ProjectVersion.txt"
            try:
                content = version_file.read_text(encoding="utf-8")
                version_match = re.search(r"m_EditorVersion:\s*(.+)", content)
                editor_version = version_match.group(1).strip() if version_match else "unknown"
            except Exception:
                editor_version = "unknown"

            projects.append({
                "path": str(root_path),
                "name": root_path.name,
                "editor_version": editor_version,
            })

    return projects


# ---------------------------------------------------------------------------
# Unity batch operations
# ---------------------------------------------------------------------------

def unity_compile_check(project_path: Path, unity_path: Path, log_file: Optional[Path] = None) -> dict:
    """Run Unity in batch mode to compile a project and return error list."""
    project_path = Path(project_path).resolve()
    if log_file is None:
        log_file = project_path / "unity_compile.log"

    log_file = Path(log_file).resolve()

    args = f'-projectPath "{project_path}" -batchmode -quit -logFile "{log_file}"'

    start = time.time()
    result = _run_unity(unity_path, args, timeout=300, workspace=project_path)
    elapsed = time.time() - start

    rc = result.returncode
    out = result.stdout if result.stdout else ""

    # Parse errors from log
    errors = parse_compile_log(log_file)

    return {
        "success": len(errors) == 0,
        "exit_code": rc,
        "elapsed_seconds": round(elapsed, 1),
        "error_count": len(errors),
        "errors": errors,
        "log_file": str(log_file),
        "project": str(project_path),
        "stdout": out[-500:],
    }


def unity_build(project_path: Path, unity_path: Path, target: str,
                output_path: Optional[Path] = None, log_file: Optional[Path] = None) -> dict:
    """Build a Unity project for a target platform."""
    project_path = Path(project_path).resolve()
    if log_file is None:
        log_file = project_path / f"unity_build_{target}.log"

    log_file = Path(log_file).resolve()

    target_lower = target.lower()
    if target_lower not in BUILD_TARGETS:
        return {
            "success": False,
            "error": f"Unknown build target: {target}. Valid: {', '.join(BUILD_TARGETS.keys())}",
        }

    unity_target = BUILD_TARGETS[target_lower]

    args = f'-projectPath "{project_path}" -batchmode -quit -buildTarget {unity_target}'

    # Add output path if specified
    if output_path:
        output_path = Path(output_path).resolve()
        if target_lower in ("win64", "win", "windows"):
            args += f' -buildWindows64Player "{output_path}"'
        elif target_lower == "android":
            args += f' -buildAndroidPlayer "{output_path}"'

    args += f' -logFile "{log_file}"'

    start = time.time()
    result = _run_unity(unity_path, args, timeout=600, workspace=project_path)
    elapsed = time.time() - start

    errors = parse_compile_log(log_file)
    success = result.returncode == 0 and len(errors) == 0

    # Check for build success in log
    if log_file.exists():
        log_content = log_file.read_text(encoding="utf-8", errors="replace")
        if "Build succeeded" in log_content or "result=Succeeded" in log_content:
            success = True

    return {
        "success": success,
        "exit_code": result.returncode,
        "elapsed_seconds": round(elapsed, 1),
        "target": target_lower,
        "unity_target": unity_target,
        "error_count": len(errors),
        "errors": errors,
        "log_file": str(log_file),
        "project": str(project_path),
    }


def unity_execute_method(project_path: Path, unity_path: Path, method: str,
                         log_file: Optional[Path] = None) -> dict:
    """Run a static Editor method via -executeMethod."""
    project_path = Path(project_path).resolve()
    if log_file is None:
        log_file = project_path / "unity_execute.log"

    log_file = Path(log_file).resolve()

    args = f'-projectPath "{project_path}" -batchmode -quit -executeMethod {method} -logFile "{log_file}"'

    start = time.time()
    result = _run_unity(unity_path, args, timeout=300, workspace=project_path)
    elapsed = time.time() - start

    errors = parse_compile_log(log_file)

    return {
        "success": result.returncode == 0 and len(errors) == 0,
        "exit_code": result.returncode,
        "elapsed_seconds": round(elapsed, 1),
        "method": method,
        "error_count": len(errors),
        "errors": errors,
        "log_file": str(log_file),
        "project": str(project_path),
    }


# ---------------------------------------------------------------------------
# Log parsing
# ---------------------------------------------------------------------------


def parse_compile_log(log_path: Path) -> list[dict]:
    """Parse a Unity compile log and extract errors with priority info."""
    log_path = Path(log_path)
    if not log_path.exists():
        return []

    errors = []
    seen = set()  # dedup

    try:
        content = log_path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return []

    # Find all CS errors with context
    for match in re.finditer(
        r"(?P<file>[A-Za-z]:[^\s(]+|/[^\s(]+|Assets/[^\s(]+)\((?P<line>\d+),\d+\):\s*error\s+(?P<code>CS\d+):\s*(?P<message>.+?)(?=\n|$)",
        content
    ):
        error_code = match.group("code")
        error_msg = match.group("message").strip()
        dup_key = f"{error_code}:{error_msg[:80]}"

        if dup_key in seen:
            continue
        seen.add(dup_key)

        # Determine priority
        try:
            priority = ERROR_PRIORITY.index(error_code)
        except ValueError:
            priority = len(ERROR_PRIORITY)

        error_entry = {
            "code": error_code,
            "message": error_msg,
            "file": match.group("file"),
            "line": int(match.group("line")),
            "priority": priority,
            "fix_hint": ERROR_FIXES.get(error_code, "Check Unity documentation"),
        }
        errors.append(error_entry)

    # Sort by priority
    errors.sort(key=lambda e: (e["priority"], e["code"]))

    return errors


def parse_build_log(log_path: Path) -> dict:
    """Parse a Unity build log for success/failure and timing."""
    log_path = Path(log_path)
    if not log_path.exists():
        return {"success": False, "error": f"Log file not found: {log_path}"}

    try:
        content = log_path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return {"success": False, "error": "Could not read log file"}

    result = {
        "success": False,
        "build_result": "Unknown",
        "output_path": None,
        "total_size": 0,
        "total_time": "",
        "warnings": 0,
        "errors": 0,
    }

    # Check for build result
    if "Build succeeded" in content:
        result["success"] = True
        result["build_result"] = "Succeeded"
    elif "result=Succeeded" in content:
        result["success"] = True
        result["build_result"] = "Succeeded"
    elif "Build failed" in content or "result=Failed" in content:
        result["success"] = False
        result["build_result"] = "Failed"

    # Extract output path
    path_match = re.search(r"Build completed.*?at\s+(.+?)(?:\n|$)", content)
    if path_match:
        result["output_path"] = path_match.group(1).strip()

    # Count warnings
    result["warnings"] = len(re.findall(r"warning CS\d+:", content))

    # Count errors
    result["errors"] = len(re.findall(r"error CS\d+:", content))

    return result


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Unity Control — Bedien Unity Editor via batch mode CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Voorbeelden:
  python unity_control.py --find-unity
  python unity_control.py --compile-check C:/Users/Smoker/Desktop/MyGame
  python unity_control.py --build C:/Users/Smoker/Desktop/MyGame android
  python unity_control.py --parse-errors unity_compile.log
  python unity_control.py --list-projects C:/Users/Smoker/Desktop
  python unity_control.py --execute-method C:/path/to/project Builder.BuildWindows
        """,
    )

    parser.add_argument("--find-unity", action="store_true", help="Vind Unity.exe en toon versie")
    parser.add_argument("--compile-check", metavar="PATH", help="Compileer Unity project")
    parser.add_argument("--build", nargs=2, metavar=("PATH", "TARGET"), help="Build project voor platform (win64, android, webgl, linux, macos, ios)")
    parser.add_argument("--output", metavar="PATH", help="Output path voor build (optioneel)")
    parser.add_argument("--execute-method", nargs=2, metavar=("PATH", "METHOD"), help="Run Editor static method")
    parser.add_argument("--parse-errors", metavar="LOG", help="Parse Unity compile log voor errors")
    parser.add_argument("--parse-build", metavar="LOG", help="Parse Unity build log")
    parser.add_argument("--list-projects", metavar="PATH", help="Vind Unity projecten in directory")
    parser.add_argument("--unity-path", metavar="PATH", help="Pad naar Unity.exe (override auto-detect)")
    parser.add_argument("--max-depth", type=int, default=4, help="Max diepte voor --list-projects (default: 4)")
    parser.add_argument("--json", action="store_true", help="Output in JSON formaat")

    args = parser.parse_args()

    # Determine Unity path
    if args.unity_path:
        unity_path = Path(args.unity_path)
        if not unity_path.exists():
            print(f"ERROR: Unity niet gevonden op: {unity_path}", file=sys.stderr)
            return EXIT_ERROR
    else:
        unity_path = find_unity_executable()

    # --find-unity
    if args.find_unity:
        if unity_path:
            version = find_unity_version(unity_path)
            output = {
                "found": True,
                "path": str(unity_path),
                "version": version,
            }
        else:
            output = {"found": False, "error": "Unity.exe niet gevonden"}

        if args.json:
            print(json.dumps(output, indent=2))
        else:
            if output["found"]:
                print(f"✅ Unity gevonden: {output['path']}")
                print(f"   Versie: {output['version']}")
            else:
                print(f"❌ {output['error']}")
        return EXIT_OK

    # --list-projects
    if args.list_projects:
        search_path = Path(args.list_projects)
        if not search_path.exists():
            print(f"ERROR: Pad niet gevonden: {search_path}", file=sys.stderr)
            return EXIT_ERROR

        projects = find_unity_projects(search_path, args.max_depth)
        output = {"count": len(projects), "projects": projects, "search_path": str(search_path)}

        if args.json:
            print(json.dumps(output, indent=2))
        else:
            print(f"🔍 Unity projecten in {search_path}:")
            if projects:
                for p in projects:
                    print(f"   📁 {p['name']}")
                    print(f"      Pad: {p['path']}")
                    print(f"      Unity: {p['editor_version']}")
            else:
                print(f"   (geen projecten gevonden binnen {args.max_depth} niveaus)")
        return EXIT_OK

    # --parse-errors
    if args.parse_errors:
        log_path = Path(args.parse_errors)
        errors = parse_compile_log(log_path)
        output = {
            "log_file": str(log_path),
            "error_count": len(errors),
            "errors": errors,
        }

        if args.json:
            print(json.dumps(output, indent=2))
        else:
            if errors:
                print(f"❌ {len(errors)} compile errors in {log_path.name}:")
                for e in errors:
                    print(f"   {e['code']} | {e['file']}:{e['line']}")
                    print(f"        {e['message']}")
                    print(f"        💡 {e['fix_hint']}")
            else:
                print(f"✅ Geen compile errors in {log_path.name}")
        return EXIT_OK

    # --parse-build
    if args.parse_build:
        log_path = Path(args.parse_build)
        result = parse_build_log(log_path)

        if args.json:
            print(json.dumps(result, indent=2))
        else:
            if result["success"]:
                print(f"✅ Build SUCCESS")
                if result["output_path"]:
                    print(f"   Output: {result['output_path']}")
            else:
                print(f"❌ Build FAILED")
                print(f"   Errors: {result['errors']}")
                print(f"   Warnings: {result['warnings']}")
        return EXIT_OK

    # Operations that need Unity
    if not unity_path:
        print("ERROR: Unity.exe niet gevonden. Gebruik --unity-path of installeer Unity Hub.", file=sys.stderr)
        print("Gebruik --find-unity om te zien of Unity detecteerbaar is.", file=sys.stderr)
        return EXIT_ERROR

    # --compile-check
    if args.compile_check:
        project_path = Path(args.compile_check)
        if not project_path.exists():
            print(f"ERROR: Project niet gevonden: {project_path}", file=sys.stderr)
            return EXIT_ERROR

        print(f"🔨 Compilen: {project_path.name}...")
        result = unity_compile_check(project_path, unity_path)

        if args.json:
            print(json.dumps(result, indent=2))
        else:
            if result["success"]:
                print(f"✅ Compile SUCCESS ({result['elapsed_seconds']}s)")
            else:
                print(f"❌ Compile FAILED — {result['error_count']} errors ({result['elapsed_seconds']}s)")
                for e in result["errors"]:
                    print(f"   {e['code']} | {e['file']}:{e['line']}")
                    print(f"        {e['message']}")
                    print(f"        💡 {e['fix_hint']}")
            print(f"   Log: {result['log_file']}")

        return EXIT_OK if result["success"] else EXIT_ERROR

    # --build
    if args.build:
        project_path, target = args.build
        project_path = Path(project_path)
        if not project_path.exists():
            print(f"ERROR: Project niet gevonden: {project_path}", file=sys.stderr)
            return EXIT_ERROR

        output_path = Path(args.output) if args.output else None

        print(f"📦 Builden: {project_path.name} → {target}...")
        result = unity_build(project_path, unity_path, target, output_path)

        if args.json:
            print(json.dumps(result, indent=2))
        else:
            if result.get("success"):
                print(f"✅ Build SUCCESS ({result['elapsed_seconds']}s)")
            elif "error" in result:
                print(f"❌ {result['error']}")
            else:
                print(f"❌ Build FAILED — {result.get('error_count', 0)} errors ({result['elapsed_seconds']}s)")
                for e in result.get("errors", []):
                    print(f"   {e['code']} | {e['file']}:{e['line']}")
                    print(f"        {e['message']}")
            if "log_file" in result:
                print(f"   Log: {result['log_file']}")

        return EXIT_OK if result.get("success") else EXIT_ERROR

    # --execute-method
    if args.execute_method:
        project_path, method = args.execute_method
        project_path = Path(project_path)
        if not project_path.exists():
            print(f"ERROR: Project niet gevonden: {project_path}", file=sys.stderr)
            return EXIT_ERROR

        print(f"⚙️  Uitvoeren: {method} in {project_path.name}...")
        result = unity_execute_method(project_path, unity_path, method)

        if args.json:
            print(json.dumps(result, indent=2))
        else:
            if result["success"]:
                print(f"✅ {method} succesvol ({result['elapsed_seconds']}s)")
            else:
                print(f"❌ {method} gefaald — {result['error_count']} errors ({result['elapsed_seconds']}s)")
                for e in result["errors"]:
                    print(f"   {e['code']}: {e['message']}")

        return EXIT_OK if result["success"] else EXIT_ERROR

    # No action specified
    parser.print_help()
    return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
