#!/usr/bin/env python3
"""
unity_control.py — Bedien Unity Editor via batch mode CLI + HTTP Bridge.

Twee modi:
  1. BATCH MODE — compileer, build, parse errors (geen Editor nodig)
  2. BRIDGE MODE — live control via HermesBridge.cs HTTP server IN de Editor

Bridge vereist: HermesBridge.cs in Assets/Editor/ van het project.
Start in Unity: Window > Hermes Bridge > Start Server

Bridge-authenticatie: bij Start schrijft HermesBridge.cs twee sessietokens naar
<project>/Library/HermesBridge.token (regels "read=<token>" en "write=<token>"),
met bestandsrechten die alleen de huidige gebruiker toegang geven.
De client leest dat bestand vanuit de huidige map of --project-root, of gebruikt
de omgevingsvariabele HERMES_BRIDGE_TOKEN / --token. Zonder geldig token weigert
de bridge het verzoek (401) en een read-token mag alleen GET-endpoints (403).
--read-only wordt ook lokaal afgedwongen: alleen het read-token uit het
tokenbestand wordt gebruikt (HERMES_BRIDGE_TOKEN en schrijftokens worden
genegeerd) en schrijfacties worden geweigerd voordat er een verzoek vertrekt.

Gebruik:
  # === Batch mode ===
  python unity_control.py --find-unity
  python unity_control.py --compile-check <project_path>
  python unity_control.py --build <project_path> <target>
  python unity_control.py --parse-errors <logfile>

  # === Bridge mode (live Editor control) ===
  python unity_control.py --bridge-ping [--port 9876]
  python unity_control.py --bridge-scene [--port 9876]
  python unity_control.py --bridge-gameobject --name Player [--port 9876]
  python unity_control.py --bridge-create-go --name Enemy --type Rigidbody
  python unity_control.py --bridge-add-component --name Player --type BoxCollider
  python unity_control.py --bridge-set-prop --name Player --component Transform --props '{"m_LocalPosition.x":5}'
  python unity_control.py --bridge-console --filter error [--port 9876]
  python unity_control.py --bridge-compile [--port 9876]
  python unity_control.py --bridge-menu --path "GameObject/Create Empty"
  python unity_control.py --bridge-assets --folder "Assets/Scripts" [--port 9876]
  python unity_control.py --bridge-create-asset --type script --name MyScript
  python unity_control.py --bridge-info [--port 9876]

ToolCase v5.7.0 — Unity Editor control
"""

__maker__ = "SmokerGreenOG"

import _protect
from safe_run import SafeRunResult, safe_run

import argparse
import json
import os
import re
import shlex
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from http.client import HTTPConnection, HTTPException
from urllib.parse import urlencode, quote


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2

BRIDGE_DEFAULT_PORT = 9876
BRIDGE_DEFAULT_HOST = "localhost"
BRIDGE_TOKEN_HEADER = "X-Hermes-Bridge-Token"
BRIDGE_TOKEN_ENV = "HERMES_BRIDGE_TOKEN"
BRIDGE_TOKEN_FILE = Path("Library") / "HermesBridge.token"

# Endpoints a read-only client may call. Everything else is a write and is
# refused locally by BridgeClient before any HTTP request is made.
BRIDGE_READ_ENDPOINTS = frozenset({
    "ping",
    "scene/hierarchy",
    "scene/active",
    "gameobject",
    "console",
    "assets/list",
    "project/info",
})

UNITY_HUB_PATHS = [
    Path("C:/Program Files/Unity/Hub/Editor"),
    Path("C:/Program Files/Unity"),
]
UNITY_MAC_PATHS = [
    Path("/Applications/Unity/Hub/Editor"),
    Path("/Applications/Unity"),
]
UNITY_LINUX_PATHS = [
    Path.home() / "Unity/Hub/Editor",
    Path("/opt/Unity"),
]

BUILD_TARGETS = {
    "win64": "StandaloneWindows64", "win": "StandaloneWindows64", "windows": "StandaloneWindows64",
    "android": "Android", "webgl": "WebGL", "linux": "StandaloneLinux64",
    "macos": "StandaloneOSX", "ios": "iOS",
}

ERROR_PRIORITY = [
    "CS0234", "CS0246", "CS1061", "CS0117", "CS0120", "CS0103", "CS0023", "CS0019", "CS0619",
]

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
# Bridge HTTP client
# ---------------------------------------------------------------------------

def parse_bridge_token_file(path: Path) -> dict:
    """Read ``read=<token>`` / ``write=<token>`` lines from a token file.

    Returns an empty dict when the file is missing or unreadable.
    """
    tokens: dict[str, str] = {}
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return tokens
    for line in lines:
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().lower()
        value = value.strip()
        if key in ("read", "write") and value and "=" not in value and len(value) <= 256:
            tokens[key] = value
    return tokens


def _token_file_roots(project_root: Optional[Path] = None) -> list:
    roots = [Path(project_root)] if project_root else []
    roots.append(Path.cwd())
    return roots


def find_read_token(project_root: Optional[Path] = None) -> Optional[str]:
    """Return only the ``read=`` token from Library/HermesBridge.token.

    Never consults HERMES_BRIDGE_TOKEN: that variable may hold the write token
    and read-only mode must not be widened by it.
    """
    for root in _token_file_roots(project_root):
        tokens = parse_bridge_token_file(root / BRIDGE_TOKEN_FILE)
        if tokens.get("read"):
            return tokens["read"]
    return None


def find_bridge_token(project_root: Optional[Path] = None,
                      read_only: bool = False) -> Optional[str]:
    """Locate a bridge token.

    Normal mode: env var first, then token file in project root/cwd.
    Read-only mode: only the ``read=`` token from the token file; env is ignored.
    """
    if read_only:
        return find_read_token(project_root)
    env_token = os.environ.get(BRIDGE_TOKEN_ENV, "").strip()
    if env_token:
        return env_token
    for root in _token_file_roots(project_root):
        tokens = parse_bridge_token_file(root / BRIDGE_TOKEN_FILE)
        if tokens.get("write"):
            return tokens["write"]
        if tokens.get("read"):
            return tokens["read"]
    return None


class BridgeClient:
    """HTTP client for HermesBridge running in Unity Editor.

    Every request carries the session token issued by HermesBridge
    (``X-Hermes-Bridge-Token``). A read token only works for GET endpoints;
    mutating endpoints need the write token.
    """

    def __init__(self, host: str = BRIDGE_DEFAULT_HOST, port: int = BRIDGE_DEFAULT_PORT,
                 timeout: int = 30, token: Optional[str] = None,
                 project_root: Optional[Path] = None, read_only: bool = False):
        # Match the local-only Host policy in templates/HermesBridge.cs.
        host = host.lower() if isinstance(host, str) else ""
        if host not in ("localhost", "127.0.0.1", "::1", "[::1]"):
            raise ValueError("HermesBridge requires a loopback host")
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("Invalid HermesBridge port")
        self._host = "::1" if host == "[::1]" else host
        self._port = port
        self.base_url = f"http://{'[::1]' if self._host == '::1' else host}:{port}"
        self.timeout = timeout
        self.read_only = read_only
        self.token_error: Optional[str] = None

        if read_only:
            file_read = find_read_token(project_root)
            if token:
                if file_read is None or token != file_read:
                    # An explicit token may be a write token; read-only mode
                    # refuses it instead of trusting the caller.
                    self.token = None
                    self.token_error = (
                        "Read-only modus weigert een token dat niet het read-token "
                        "uit Library/HermesBridge.token is (schrijftokens en "
                        f"{BRIDGE_TOKEN_ENV} worden genegeerd)."
                    )
                else:
                    self.token = token
            else:
                self.token = file_read
                if self.token is None:
                    self.token_error = (
                        "Read-only modus: geen read-token gevonden in "
                        "Library/HermesBridge.token (gebruik --project-root of "
                        f"start HermesBridge; {BRIDGE_TOKEN_ENV} wordt genegeerd)."
                    )
        else:
            self.token = token or find_bridge_token(project_root, read_only=False)

    def _request(self, method: str, endpoint: str, body: dict = None, params: dict = None) -> dict:
        """Send HTTP request to the bridge."""
        if self.read_only and (method != "GET" or endpoint not in BRIDGE_READ_ENDPOINTS):
            return {
                "success": False,
                "blocked": True,
                "error": (
                    f"Read-only modus: {method} /{endpoint} is een schrijfactie en "
                    "is lokaal geblokkeerd (geen verzoek verstuurd)."
                ),
            }
        if self.token_error:
            return {"success": False, "error": self.token_error}
        if not self.token:
            return {
                "success": False,
                "error": (
                    "No bridge token. Start HermesBridge in Unity (it writes "
                    "Library/HermesBridge.token), pass --token or set "
                    f"{BRIDGE_TOKEN_ENV}."
                ),
            }
        path = "/" + endpoint
        if params:
            path += "?" + urlencode({k: v for k, v in params.items() if v is not None},
                                    quote_via=quote, safe="/")

        data = None
        headers = {BRIDGE_TOKEN_HEADER: self.token}
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"

        # Direct HTTP only. Never forward the token via a proxy or redirect.
        conn = HTTPConnection(self._host, self._port, timeout=self.timeout)
        try:
            conn.request(method, path, body=data, headers=headers)
            with conn.getresponse() as resp:
                status, reason = resp.status, resp.reason
                if 300 <= status < 400:
                    return {"success": False, "status": status, "error": "Bridge redirect refused"}
                raw = resp.read()
            if 200 <= status < 300:
                return json.loads(raw.decode("utf-8"))
            detail = ""
            try:
                payload = json.loads(raw.decode("utf-8", errors="replace"))
                if isinstance(payload, dict) and payload.get("error"):
                    detail = f" ({payload['error']})"
            except json.JSONDecodeError:
                pass
            hint = ""
            if status == 401:
                hint = " Bridge token missing or expired; restart HermesBridge to get a new token."
            elif status == 403:
                hint = " This token has no write permission; use the write token."
            return {"success": False, "status": status,
                    "error": f"HTTP {status}: {reason}{detail}.{hint}"}
        except (OSError, HTTPException) as exc:
            return {"success": False, "error": f"Bridge connection failed: {exc}. Is Unity Editor running with HermesBridge started?"}
        except (json.JSONDecodeError, UnicodeDecodeError):
            return {"success": False, "error": "Invalid JSON response from bridge"}
        finally:
            conn.close()

    def ping(self) -> dict:
        return self._request("GET", "ping")

    def get_scene(self) -> dict:
        return self._request("GET", "scene/hierarchy")

    def get_active_scene(self) -> dict:
        return self._request("GET", "scene/active")

    def get_gameobject(self, name: str = None, path: str = None) -> dict:
        params = {}
        if name: params["name"] = name
        if path: params["path"] = path
        return self._request("GET", "gameobject", params=params)

    def create_gameobject(self, name: str, component_type: str = None,
                          parent_path: str = None) -> dict:
        body = {"name": name}
        if component_type: body["type"] = component_type
        if parent_path: body["path"] = parent_path
        return self._request("POST", "gameobject/create", body=body)

    def add_component(self, go_name: str, component_type: str) -> dict:
        return self._request("POST", "component/add",
                             body={"name": go_name, "type": component_type})

    def set_property(self, go_name: str, component: str, properties: dict) -> dict:
        return self._request("PATCH", "property/set",
                             body={"name": go_name, "component": component, "properties": properties})

    def get_console(self, filter: str = None, limit: int = 50) -> dict:
        params = {"limit": str(limit)}
        if filter: params["filter"] = filter
        return self._request("GET", "console", params=params)

    def compile_scripts(self) -> dict:
        return self._request("POST", "compile")

    def click_menu(self, menu_path: str) -> dict:
        return self._request("POST", "menu/click", body={"menuPath": menu_path})

    def list_assets(self, folder: str = "Assets") -> dict:
        return self._request("GET", "assets/list", params={"folder": folder})

    def create_asset(self, asset_type: str, name: str, folder: str = "Assets",
                     template: str = None) -> dict:
        body = {"type": asset_type, "name": name, "folder": folder}
        if template: body["template"] = template
        return self._request("POST", "asset/create", body=body)

    def get_project_info(self) -> dict:
        return self._request("GET", "project/info")


# ---------------------------------------------------------------------------
# Unity subprocess runner
# ---------------------------------------------------------------------------

def _run_unity(unity_path: Path, args: str, timeout: int,
               workspace: Path) -> SafeRunResult:
    """Run Unity through the central safe_run executor.

    No workspace containment: Unity.exe lives outside the project directory by
    design. The command still goes through risk classification and logging, and
    never uses a shell. Callers check ``returncode == 0`` so a blocked or timed
    out run is never reported as success.
    """
    if "-batchmode" not in args and "-version" not in args:
        raise ValueError(
            f"Unsafe Unity command rejected. Use -batchmode -quit. Got: {args[:100]}"
        )
    cmd = [str(unity_path)] + shlex.split(args)
    return safe_run(
        cmd,
        risk_level="medium",
        approval_required=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        cwd=str(workspace),
    )


# ---------------------------------------------------------------------------
# Unity detection
# ---------------------------------------------------------------------------

def find_unity_executable() -> Optional[Path]:
    exe_name = "Unity.exe" if sys.platform == "win32" else "Unity"
    if sys.platform == "win32": search_paths = UNITY_HUB_PATHS
    elif sys.platform == "darwin": search_paths = UNITY_MAC_PATHS
    else: search_paths = UNITY_LINUX_PATHS
    for base in search_paths:
        if not base.exists(): continue
        for entry in sorted(base.iterdir(), reverse=True):
            if entry.is_dir():
                candidate = entry / "Editor" / exe_name if sys.platform == "win32" else entry / f"{exe_name}.app/Contents/MacOS/{exe_name}"
                if candidate.exists(): return candidate
        candidate = base / exe_name
        if candidate.exists(): return candidate
    return None


def find_unity_version(unity_path: Path) -> Optional[str]:
    result = _run_unity(unity_path, "-version", timeout=30, workspace=unity_path.parent)
    if result.returncode == 0 and result.stdout:
        return result.stdout.strip()
    return None


def find_unity_projects(search_path: Path, max_depth: int = 4) -> list[dict]:
    projects = []
    search_path = Path(search_path).resolve()
    for root, dirs, files in os.walk(str(search_path)):
        rel = Path(root).relative_to(search_path)
        if len(rel.parts) > max_depth: dirs.clear(); continue
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in (
            "node_modules", "__pycache__", "Library", "Temp", "Logs", "Build", "Builds")]
        root_path = Path(root)
        if (root_path / "ProjectSettings" / "ProjectVersion.txt").exists() and (root_path / "Assets").exists():
            try:
                content = (root_path / "ProjectSettings/ProjectVersion.txt").read_text(encoding="utf-8")
                vm = re.search(r"m_EditorVersion:\s*(.+)", content)
                ev = vm.group(1).strip() if vm else "unknown"
            except Exception: ev = "unknown"
            projects.append({"path": str(root_path), "name": root_path.name, "editor_version": ev})
    return projects


# ---------------------------------------------------------------------------
# Batch operations
# ---------------------------------------------------------------------------

def unity_compile_check(project_path: Path, unity_path: Path, log_file: Optional[Path] = None) -> dict:
    project_path = Path(project_path).resolve()
    if log_file is None: log_file = project_path / "unity_compile.log"
    log_file = Path(log_file).resolve()
    args = f'-projectPath "{project_path}" -batchmode -quit -logFile "{log_file}"'
    start = time.time()
    result = _run_unity(unity_path, args, timeout=300, workspace=project_path)
    elapsed = time.time() - start
    errors = parse_compile_log(log_file)
    # A non-zero exit code (crash, blocked, timeout) is a failure even when no
    # error lines could be parsed from the log.
    success = result.returncode == 0 and len(errors) == 0
    out = {
        "success": success, "exit_code": result.returncode,
        "elapsed_seconds": round(elapsed, 1), "error_count": len(errors),
        "errors": errors, "log_file": str(log_file), "project": str(project_path),
        "stdout": (result.stdout or "")[-500:],
    }
    if result.blocked:
        out["blocked"] = True
        out["block_reason"] = result.block_reason
    return out


def unity_build(project_path: Path, unity_path: Path, target: str,
                output_path: Optional[Path] = None, log_file: Optional[Path] = None) -> dict:
    project_path = Path(project_path).resolve()
    if log_file is None: log_file = project_path / f"unity_build_{target}.log"
    log_file = Path(log_file).resolve()
    target_lower = target.lower()
    if target_lower not in BUILD_TARGETS:
        return {"success": False, "error": f"Unknown build target: {target}. Valid: {', '.join(BUILD_TARGETS.keys())}"}
    unity_target = BUILD_TARGETS[target_lower]
    args = f'-projectPath "{project_path}" -batchmode -quit -buildTarget {unity_target}'
    if output_path:
        output_path = Path(output_path).resolve()
        if target_lower in ("win64", "win", "windows"): args += f' -buildWindows64Player "{output_path}"'
        elif target_lower == "android": args += f' -buildAndroidPlayer "{output_path}"'
    args += f' -logFile "{log_file}"'
    start = time.time()
    result = _run_unity(unity_path, args, timeout=600, workspace=project_path)
    elapsed = time.time() - start
    errors = parse_compile_log(log_file)
    success = result.returncode == 0 and len(errors) == 0
    if log_file.exists():
        log_content = log_file.read_text(encoding="utf-8", errors="replace")
        if "Build succeeded" in log_content or "result=Succeeded" in log_content: success = True
    return {
        "success": success, "exit_code": result.returncode,
        "elapsed_seconds": round(elapsed, 1), "target": target_lower,
        "unity_target": unity_target, "error_count": len(errors),
        "errors": errors, "log_file": str(log_file), "project": str(project_path),
    }


def unity_execute_method(project_path: Path, unity_path: Path, method: str,
                         log_file: Optional[Path] = None) -> dict:
    project_path = Path(project_path).resolve()
    if log_file is None: log_file = project_path / "unity_execute.log"
    log_file = Path(log_file).resolve()
    args = f'-projectPath "{project_path}" -batchmode -quit -executeMethod {method} -logFile "{log_file}"'
    start = time.time()
    result = _run_unity(unity_path, args, timeout=300, workspace=project_path)
    elapsed = time.time() - start
    errors = parse_compile_log(log_file)
    return {
        "success": result.returncode == 0 and len(errors) == 0,
        "exit_code": result.returncode, "elapsed_seconds": round(elapsed, 1),
        "method": method, "error_count": len(errors), "errors": errors,
        "log_file": str(log_file), "project": str(project_path),
    }


# ---------------------------------------------------------------------------
# Log parsing
# ---------------------------------------------------------------------------

def parse_compile_log(log_path: Path) -> list[dict]:
    log_path = Path(log_path)
    if not log_path.exists(): return []
    errors = []; seen = set()
    try: content = log_path.read_text(encoding="utf-8", errors="replace")
    except Exception: return []
    for match in re.finditer(
        r"(?P<file>[A-Za-z]:[^\s(]+|/[^\s(]+|Assets/[^\s(]+)\((?P<line>\d+),\d+\):\s*error\s+(?P<code>CS\d+):\s*(?P<message>.+?)(?=\n|$)",
        content):
        ec = match.group("code"); em = match.group("message").strip()
        dk = f"{ec}:{em[:80]}"
        if dk in seen: continue
        seen.add(dk)
        try: pri = ERROR_PRIORITY.index(ec)
        except ValueError: pri = len(ERROR_PRIORITY)
        errors.append({"code": ec, "message": em, "file": match.group("file"),
                        "line": int(match.group("line")), "priority": pri,
                        "fix_hint": ERROR_FIXES.get(ec, "Check Unity documentation")})
    errors.sort(key=lambda e: (e["priority"], e["code"]))
    return errors


# ---------------------------------------------------------------------------
# Bridge command handlers
# ---------------------------------------------------------------------------

# Bridge client options set from the CLI (token / project-root / read-only).
_BRIDGE_OPTIONS: dict = {}


def _get_bridge(port: int) -> BridgeClient:
    return BridgeClient(port=port, **_BRIDGE_OPTIONS)


def cmd_bridge_ping(port: int, json_out: bool):
    client = _get_bridge(port)
    resp = client.ping()
    _print_response(resp, json_out, "Bridge ping")


def cmd_bridge_scene(port: int, json_out: bool):
    client = _get_bridge(port)
    resp = client.get_scene()
    if json_out:
        print(json.dumps(resp, indent=2))
    else:
        if resp.get("success"):
            roots = resp.get("data", [])
            _print_scene_tree(roots)
        else:
            print(f"❌ {resp.get('error', 'Unknown error')}")


def _print_scene_tree(objects, indent=0):
    for obj in objects:
        components = obj.get("components", [])
        comp_str = ", ".join(str(c) for c in components[:5])
        if len(components) > 5: comp_str += f" +{len(components)-5}"
        prefix = "  " * indent
        active = "✔" if obj.get("activeInHierarchy") else "✘"
        print(f"{prefix}{active} {obj['name']} [{comp_str}]")
        children = obj.get("children", [])
        if children:
            _print_scene_tree(children, indent + 1)


def cmd_bridge_gameobject(name: str, path: str, port: int, json_out: bool):
    client = _get_bridge(port)
    resp = client.get_gameobject(name=name, path=path)
    _print_response(resp, json_out, f"GameObject: {name or path}")


def cmd_bridge_create_go(name: str, component_type: str, parent: str, port: int, json_out: bool):
    client = _get_bridge(port)
    resp = client.create_gameobject(name, component_type=component_type, parent_path=parent)
    _print_response(resp, json_out, f"Create GameObject: {name}")


def cmd_bridge_add_component(go_name: str, component_type: str, port: int, json_out: bool):
    client = _get_bridge(port)
    resp = client.add_component(go_name, component_type)
    _print_response(resp, json_out, f"Add {component_type} to {go_name}")


def cmd_bridge_set_prop(go_name: str, component: str, props_json: str, port: int, json_out: bool):
    try: properties = json.loads(props_json)
    except json.JSONDecodeError:
        print(f"ERROR: Invalid JSON for --props: {props_json}", file=sys.stderr); return
    client = _get_bridge(port)
    resp = client.set_property(go_name, component, properties)
    _print_response(resp, json_out, f"Set properties on {go_name}.{component}")


def cmd_bridge_console(filter_str: str, limit: int, port: int, json_out: bool):
    client = _get_bridge(port)
    resp = client.get_console(filter=filter_str, limit=limit)
    if json_out:
        print(json.dumps(resp, indent=2))
    else:
        entries = resp.get("data", [])
        if entries:
            for e in entries:
                print(f"   {e}")
        else:
            print("   (geen console entries)")


def cmd_bridge_compile(port: int, json_out: bool):
    client = _get_bridge(port)
    resp = client.compile_scripts()
    _print_response(resp, json_out, "Trigger compilation")


def cmd_bridge_menu(menu_path: str, port: int, json_out: bool):
    client = _get_bridge(port)
    resp = client.click_menu(menu_path)
    if json_out:
        print(json.dumps(resp, indent=2))
    else:
        if resp.get("success"):
            print(f"✅ Menu clicked: {menu_path}")
        else:
            print(f"❌ {resp.get('error', 'Menu not found or not executable')}")


def cmd_bridge_assets(folder: str, port: int, json_out: bool):
    client = _get_bridge(port)
    resp = client.list_assets(folder)
    if json_out:
        print(json.dumps(resp, indent=2))
    else:
        data = resp.get("data", {})
        files = data.get("files", [])
        print(f"📁 {data.get('folder', folder)} ({len(files)} bestanden)")
        for f in files:
            size_kb = f.get("size", 0) / 1024
            print(f"   {f['name']} ({size_kb:.1f} KB)")


def cmd_bridge_create_asset(asset_type: str, name: str, folder: str, template: str,
                            port: int, json_out: bool):
    client = _get_bridge(port)
    resp = client.create_asset(asset_type, name, folder=folder, template=template)
    _print_response(resp, json_out, f"Create {asset_type}: {name}")


def cmd_bridge_info(port: int, json_out: bool):
    client = _get_bridge(port)
    resp = client.get_project_info()
    if json_out:
        print(json.dumps(resp, indent=2))
    else:
        info = resp.get("data", {})
        print(f"📊 Project: {info.get('productName', '?')}")
        print(f"   Unity: {info.get('unityVersion', '?')}")
        print(f"   Platform: {info.get('platform', '?')}")
        print(f"   Build Target: {info.get('buildTarget', '?')}")
        print(f"   Scenes in build: {len(info.get('scenesInBuild', []))}")


def _print_response(resp: dict, json_out: bool, label: str):
    if json_out:
        print(json.dumps(resp, indent=2))
    else:
        if resp.get("success"):
            print(f"✅ {label}: OK")
            data = resp.get("data")
            if isinstance(data, dict):
                for k, v in data.items():
                    if isinstance(v, (list, dict)): continue
                    print(f"   {k}: {v}")
            elif isinstance(data, list):
                print(f"   {len(data)} items")
        else:
            print(f"❌ {label}: {resp.get('error', 'Unknown error')}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Unity Control — Batch mode + Live Bridge voor Unity Editor",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Batch mode voorbeelden:
  python unity_control.py --find-unity
  python unity_control.py --compile-check C:/Users/Smoker/Desktop/MyGame
  python unity_control.py --build C:/Users/Smoker/Desktop/MyGame android

Bridge mode voorbeelden (Unity Editor moet draaien met HermesBridge gestart):
  python unity_control.py --bridge-ping
  python unity_control.py --bridge-scene
  python unity_control.py --bridge-gameobject --name Player
  python unity_control.py --bridge-create-go --name Enemy --type Rigidbody
  python unity_control.py --bridge-menu --path "GameObject/Create Empty"
  python unity_control.py --bridge-console --filter error
  python unity_control.py --bridge-create-asset --type script --name MyScript
  python unity_control.py --bridge-ping --project-root C:/Users/Smoker/Desktop/MyGame
        """,
    )

    # --- Batch mode args ---
    parser.add_argument("--find-unity", action="store_true", help="Vind Unity.exe")
    parser.add_argument("--compile-check", metavar="PATH", help="Batch compile check")
    parser.add_argument("--build", nargs=2, metavar=("PATH", "TARGET"), help="Build project")
    parser.add_argument("--output", metavar="PATH", help="Build output path")
    parser.add_argument("--execute-method", nargs=2, metavar=("PATH", "METHOD"), help="Run Editor method (batch)")
    parser.add_argument("--parse-errors", metavar="LOG", help="Parse compile log")
    parser.add_argument("--parse-build", metavar="LOG", help="Parse build log")
    parser.add_argument("--list-projects", metavar="PATH", help="Find Unity projects")
    parser.add_argument("--unity-path", metavar="PATH", help="Unity.exe path override")
    parser.add_argument("--max-depth", type=int, default=4)

    # --- Bridge mode args ---
    parser.add_argument("--port", type=int, default=BRIDGE_DEFAULT_PORT, help=f"Bridge port (default: {BRIDGE_DEFAULT_PORT})")
    parser.add_argument("--bridge-ping", action="store_true", help="Ping de Unity bridge")
    parser.add_argument("--bridge-scene", action="store_true", help="Toon scene hiërarchie")
    parser.add_argument("--bridge-gameobject", action="store_true", help="Inspecteer game object")
    parser.add_argument("--bridge-create-go", action="store_true", help="Maak nieuw game object")
    parser.add_argument("--bridge-add-component", action="store_true", help="Voeg component toe")
    parser.add_argument("--bridge-set-prop", action="store_true", help="Wijzig component property")
    parser.add_argument("--bridge-console", action="store_true", help="Lees Unity console")
    parser.add_argument("--bridge-compile", action="store_true", help="Trigger recompilatie")
    parser.add_argument("--bridge-menu", action="store_true", help="Klik menu item")
    parser.add_argument("--bridge-assets", action="store_true", help="Toon assets")
    parser.add_argument("--bridge-create-asset", action="store_true", help="Maak asset aan")
    parser.add_argument("--bridge-info", action="store_true", help="Toon project info")

    # --- Common bridge query args ---
    parser.add_argument("--name", help="GameObject/asset name")
    parser.add_argument("--path", help="Hierarchy path or menu path")
    parser.add_argument("--type", help="Component/asset type")
    parser.add_argument("--component", help="Target component for property set")
    parser.add_argument("--props", help="JSON properties dict for --bridge-set-prop")
    parser.add_argument("--folder", default="Assets", help="Asset folder")
    parser.add_argument("--template", help="Asset template (shader name, script content)")
    parser.add_argument("--filter", help="Console filter (error, warning, log)")
    parser.add_argument("--limit", type=int, default=50, help="Console entry limit")
    parser.add_argument("--json", action="store_true", help="JSON output")
    parser.add_argument("--token", help="Bridge session token (default: HERMES_BRIDGE_TOKEN or Library/HermesBridge.token)")
    parser.add_argument("--project-root", metavar="PATH",
                        help="Unity project root used to locate Library/HermesBridge.token")
    parser.add_argument("--read-only", action="store_true",
                        help="Use only the read token from Library/HermesBridge.token; "
                             "write endpoints and other tokens are refused locally")

    args = parser.parse_args()

    # Bridge auth options for every bridge command (token/session, project root)
    _BRIDGE_OPTIONS.clear()
    if args.token:
        _BRIDGE_OPTIONS["token"] = args.token
    if args.project_root:
        _BRIDGE_OPTIONS["project_root"] = Path(args.project_root)
    if args.read_only:
        _BRIDGE_OPTIONS["read_only"] = True

    # --- Determine Unity path (for batch mode) ---
    unity_path = None
    if args.unity_path:
        unity_path = Path(args.unity_path)
        if not unity_path.exists():
            print(f"ERROR: Unity niet gevonden: {unity_path}", file=sys.stderr)
            return EXIT_ERROR
    else:
        unity_path = find_unity_executable()

    # ================================================================
    # BRIDGE COMMANDS (live Editor control)
    # ================================================================

    if args.bridge_ping:
        cmd_bridge_ping(args.port, args.json); return EXIT_OK

    if args.bridge_scene:
        cmd_bridge_scene(args.port, args.json); return EXIT_OK

    if args.bridge_gameobject:
        if not args.name and not args.path:
            print("ERROR: --name of --path is verplicht voor --bridge-gameobject", file=sys.stderr)
            return EXIT_USAGE
        cmd_bridge_gameobject(args.name, args.path, args.port, args.json); return EXIT_OK

    if args.bridge_create_go:
        if not args.name:
            print("ERROR: --name is verplicht voor --bridge-create-go", file=sys.stderr)
            return EXIT_USAGE
        cmd_bridge_create_go(args.name, args.type, args.path, args.port, args.json); return EXIT_OK

    if args.bridge_add_component:
        if not args.name or not args.type:
            print("ERROR: --name en --type zijn verplicht", file=sys.stderr)
            return EXIT_USAGE
        cmd_bridge_add_component(args.name, args.type, args.port, args.json); return EXIT_OK

    if args.bridge_set_prop:
        if not args.name or not args.props:
            print("ERROR: --name en --props zijn verplicht", file=sys.stderr)
            return EXIT_USAGE
        cmd_bridge_set_prop(args.name, args.component or "Transform", args.props, args.port, args.json)
        return EXIT_OK

    if args.bridge_console:
        cmd_bridge_console(args.filter, args.limit, args.port, args.json); return EXIT_OK

    if args.bridge_compile:
        cmd_bridge_compile(args.port, args.json); return EXIT_OK

    if args.bridge_menu:
        if not args.path:
            print("ERROR: --path (menu path) is verplicht", file=sys.stderr)
            return EXIT_USAGE
        cmd_bridge_menu(args.path, args.port, args.json); return EXIT_OK

    if args.bridge_assets:
        cmd_bridge_assets(args.folder, args.port, args.json); return EXIT_OK

    if args.bridge_create_asset:
        if not args.type or not args.name:
            print("ERROR: --type en --name zijn verplicht", file=sys.stderr)
            return EXIT_USAGE
        cmd_bridge_create_asset(args.type, args.name, args.folder, args.template, args.port, args.json)
        return EXIT_OK

    if args.bridge_info:
        cmd_bridge_info(args.port, args.json); return EXIT_OK

    # ================================================================
    # BATCH COMMANDS
    # ================================================================

    if args.find_unity:
        if unity_path:
            version = find_unity_version(unity_path)
            output = {"found": True, "path": str(unity_path), "version": version}
        else:
            output = {"found": False, "error": "Unity.exe niet gevonden"}
        if args.json: print(json.dumps(output, indent=2))
        else:
            if output["found"]:
                print(f"✅ Unity: {output['path']}"); print(f"   Versie: {output['version']}")
            else: print(f"❌ {output['error']}")
        return EXIT_OK

    if args.list_projects:
        sp = Path(args.list_projects)
        if not sp.exists():
            print(f"ERROR: Pad niet gevonden: {sp}", file=sys.stderr); return EXIT_ERROR
        projects = find_unity_projects(sp, args.max_depth)
        if args.json: print(json.dumps({"count": len(projects), "projects": projects}, indent=2))
        else:
            print(f"🔍 Unity projecten in {sp}:")
            for p in projects: print(f"   📁 {p['name']} — {p['path']} (Unity {p['editor_version']})")
        return EXIT_OK

    if args.parse_errors:
        errors = parse_compile_log(Path(args.parse_errors))
        if args.json: print(json.dumps({"errors": errors, "count": len(errors)}, indent=2))
        else:
            if errors:
                print(f"❌ {len(errors)} compile errors:")
                for e in errors:
                    print(f"   {e['code']} | {e['file']}:{e['line']}")
                    print(f"        {e['message']}")
                    print(f"        💡 {e['fix_hint']}")
            else: print("✅ Geen compile errors")
        return EXIT_OK

    if args.parse_build:
        log_path = Path(args.parse_build)
        if not log_path.exists():
            print(json.dumps({"error": "Log not found"}) if args.json else "Log not found"); return EXIT_ERROR
        content = log_path.read_text(encoding="utf-8", errors="replace")
        success = "Build succeeded" in content or "result=Succeeded" in content
        result = {"success": success, "warnings": len(re.findall(r"warning CS\d+:", content)),
                  "errors": len(re.findall(r"error CS\d+:", content))}
        if args.json: print(json.dumps(result, indent=2))
        else: print(f"{'✅ Build SUCCESS' if success else '❌ Build FAILED'} — {result['errors']} errors, {result['warnings']} warnings")
        return EXIT_OK

    if not unity_path and (args.compile_check or args.build or args.execute_method):
        print("ERROR: Unity.exe niet gevonden. Gebruik --unity-path.", file=sys.stderr); return EXIT_ERROR

    if args.compile_check:
        pp = Path(args.compile_check)
        if not pp.exists():
            print(f"ERROR: Project niet gevonden: {pp}", file=sys.stderr); return EXIT_ERROR
        print(f"🔨 Compilen: {pp.name}...")
        result = unity_compile_check(pp, unity_path)
        if args.json: print(json.dumps(result, indent=2))
        else:
            if result["success"]: print(f"✅ SUCCESS ({result['elapsed_seconds']}s)")
            else:
                print(f"❌ FAILED — {result['error_count']} errors ({result['elapsed_seconds']}s)")
                for e in result["errors"]:
                    print(f"   {e['code']} | {e['file']}:{e['line']} — {e['message']}")
            print(f"   Log: {result['log_file']}")
        return EXIT_OK if result["success"] else EXIT_ERROR

    if args.build:
        pp, target = args.build; pp = Path(pp)
        if not pp.exists():
            print(f"ERROR: Project niet gevonden: {pp}", file=sys.stderr); return EXIT_ERROR
        op = Path(args.output) if args.output else None
        print(f"📦 Build: {pp.name} → {target}...")
        result = unity_build(pp, unity_path, target, op)
        if args.json: print(json.dumps(result, indent=2))
        else:
            if result.get("success"): print(f"✅ BUILD SUCCESS ({result['elapsed_seconds']}s)")
            elif "error" in result: print(f"❌ {result['error']}")
            else:
                print(f"❌ BUILD FAILED — {result.get('error_count',0)} errors")
                for e in result.get("errors", []): print(f"   {e['code']}: {e['message']}")
        return EXIT_OK if result.get("success") else EXIT_ERROR

    if args.execute_method:
        pp, method = args.execute_method; pp = Path(pp)
        if not pp.exists():
            print(f"ERROR: Project niet gevonden: {pp}", file=sys.stderr); return EXIT_ERROR
        print(f"⚙️  {method} in {pp.name}...")
        result = unity_execute_method(pp, unity_path, method)
        if args.json: print(json.dumps(result, indent=2))
        else:
            if result["success"]: print(f"✅ {method} OK ({result['elapsed_seconds']}s)")
            else:
                print(f"❌ {method} FAILED — {result['error_count']} errors")
                for e in result["errors"]: print(f"   {e['code']}: {e['message']}")
        return EXIT_OK if result["success"] else EXIT_ERROR

    parser.print_help()
    return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
