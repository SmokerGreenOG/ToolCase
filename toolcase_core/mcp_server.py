"""ToolCase MCP server (Model Context Protocol, stdio transport).

Run with ``python -m toolcase_core.mcp_server`` or ``toolcase-mcp``.  The
server speaks newline-delimited JSON-RPC 2.0 on stdin/stdout, exposes the
existing ToolCase tools as MCP tools and wraps every result in the uniform
``toolcase.result/v1`` envelope.  Read-only tools are exposed by default;
write/approval tools require ``--allow-write``.  Pass ``--task`` to expose
only the tools selected for that task.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterable, TextIO

from . import mcp_specs, output as tc_output, registry, selector

SERVER_NAME = "toolcase"
SUPPORTED_PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
DEFAULT_PROTOCOL = "2025-06-18"
MCP_LIMIT_DEFAULT = 8


class JsonRpcError(Exception):
    def __init__(self, code: int, message: str, data: Any = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data


def _version() -> str:
    meta = registry.load_tools_config().get("__meta", {})
    return str(meta.get("version", "0.0.0"))


def _truncate_text(text: str, limit: int = 4000) -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return text[:limit] + "... [truncated]"


class ToolCaseMcpServer:
    """MCP request handler with a task-scoped, safety-filtered tool list."""

    def __init__(
        self,
        *,
        allow_write: bool = False,
        allow_write_tools: Iterable[str] | None = None,
        task: str | None = None,
        paths: Iterable[str] | None = None,
        only_tools: Iterable[str] | None = None,
        limit: int = MCP_LIMIT_DEFAULT,
        max_items: int = tc_output.DEFAULT_MAX_ITEMS,
        max_chars: int = tc_output.DEFAULT_MAX_CHARS,
        root: Path | None = None,
    ) -> None:
        self.root = Path(root) if root else registry.tool_root()
        self.allow_write = bool(allow_write)
        self._granular_write_scripts: set[str] = set()
        self.allow_write_tools: list[str] = []
        requested_write_tools = [
            str(t).strip() for t in (allow_write_tools or []) if str(t).strip()
        ]
        if requested_write_tools:
            resolved_write = mcp_specs.resolve_tool_allowlist(requested_write_tools)
            by_script = {spec.script: spec for spec in mcp_specs.SPECS.values()}
            read_only_names = sorted(
                by_script[script].mcp_name
                for script in resolved_write
                if by_script[script].read_only
            )
            if read_only_names:
                raise ValueError(
                    "Read-only tool(s) do not need --allow-write-tool: "
                    + ", ".join(read_only_names)
                )
            self._granular_write_scripts = resolved_write
            self.allow_write_tools = sorted(
                by_script[script].mcp_name for script in resolved_write
            )
        self.task = task or None
        self.paths = [str(p) for p in (paths or []) if str(p).strip()]
        self.limit = max(1, min(selector.MAX_LIMIT, int(limit)))
        self.max_items = max(0, int(max_items))
        self.max_chars = max(256, int(max_chars))
        self.version = _version()
        self.initialized = False
        self.protocol_version = DEFAULT_PROTOCOL
        self.selection: dict[str, Any] | None = None

        if self.allow_write:
            allowed_scripts = set(mcp_specs.SCRIPT_TO_MCP)
        else:
            allowed_scripts = (
                set(mcp_specs.default_exposed_scripts())
                | self._granular_write_scripts
            )
        requested: set[str] | None = None
        if only_tools:
            requested = mcp_specs.resolve_tool_allowlist([str(t) for t in only_tools])
            blocked = sorted(requested - allowed_scripts)
            if blocked:
                raise ValueError(
                    "Tool(s) not exposed in read-only mode "
                    "(use --allow-write or --allow-write-tool): "
                    + ", ".join(blocked)
                )
            allowed_scripts &= requested

        if self.task:
            self.selection = selector.select_tools(
                self.task,
                paths=self.paths,
                limit=self.limit,
                only_scripts=allowed_scripts,
            )
            chosen = {item["name"] for item in self.selection.get("selected", [])}
            if requested is not None:
                chosen &= requested
            exposed_scripts = chosen
        else:
            exposed_scripts = allowed_scripts

        self.exposed_scripts = exposed_scripts
        tools = [
            spec for spec in mcp_specs.SPECS.values()
            if spec.script in exposed_scripts
        ]
        tools.sort(key=lambda s: (s.registry_id is None, s.registry_id or 0, s.mcp_name))
        self.tools = {spec.mcp_name: spec for spec in tools}

    # ---- protocol -----------------------------------------------------
    def handle_message(self, message: Any) -> dict[str, Any] | None:
        if isinstance(message, list):
            # JSON-RPC batch (not used by MCP transports, but harmless).
            responses = [
                resp for resp in (self.handle_message(item) for item in message)
                if resp is not None
            ]
            return responses  # type: ignore[return-value]
        if not isinstance(message, dict):
            return self._error(None, -32600, "Invalid Request")
        method = message.get("method")
        msg_id = message.get("id")
        has_id = "id" in message
        if not isinstance(method, str):
            return self._error(msg_id, -32600, "Invalid Request")
        params = message.get("params")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            if method == "initialize":
                params = {}
            else:
                return self._error(msg_id, -32602, "params must be an object")

        try:
            if method == "initialize":
                result = self._initialize(params)
                self.initialized = True
            elif method.startswith("notifications/"):
                return None
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                self._require_initialized()
                result = {"tools": [spec.definition() for spec in self._ordered_tools()]}
            elif method == "tools/call":
                self._require_initialized()
                result = self._tools_call(params)
            else:
                raise JsonRpcError(-32601, f"Method not found: {method}")
        except JsonRpcError as exc:
            if not has_id:
                return None
            return self._error(msg_id, exc.code, exc.message, exc.data)
        except Exception as exc:  # defensive: never crash the stdio loop
            if not has_id:
                return None
            return self._error(msg_id, -32603, f"Internal error: {exc}")

        if not has_id:
            return None
        return {"jsonrpc": "2.0", "id": msg_id, "result": result}

    def _initialize(self, params: dict[str, Any]) -> dict[str, Any]:
        requested = params.get("protocolVersion")
        if isinstance(requested, str) and requested in SUPPORTED_PROTOCOLS:
            self.protocol_version = requested
        else:
            self.protocol_version = DEFAULT_PROTOCOL
        instructions = (
            "ToolCase exposes local analysis tools for coding agents. "
            "Every call returns the uniform toolcase.result/v1 JSON envelope."
        )
        if self.task:
            instructions += f" Task profile: {self.task} ({len(self.tools)} tools)."
        if self.allow_write:
            pass
        elif self.allow_write_tools:
            instructions += (
                " Read-only tools plus explicitly allowed write tool(s): "
                + ", ".join(self.allow_write_tools)
                + "; other write tools require --allow-write or --allow-write-tool."
            )
        else:
            instructions += (
                " Read-only tools only; write tools require --allow-write "
                "or --allow-write-tool."
            )
        return {
            "protocolVersion": self.protocol_version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": self.version},
            "instructions": instructions,
        }

    def _require_initialized(self) -> None:
        if not self.initialized:
            raise JsonRpcError(-32002, "Server not initialized")

    def _ordered_tools(self) -> list[mcp_specs.ToolSpec]:
        return sorted(
            self.tools.values(),
            key=lambda s: (s.registry_id is None, s.registry_id or 0, s.mcp_name),
        )

    @staticmethod
    def _error(
        msg_id: Any, code: int, message: str, data: Any = None
    ) -> dict[str, Any]:
        error: dict[str, Any] = {"code": code, "message": message}
        if data is not None:
            error["data"] = data
        return {"jsonrpc": "2.0", "id": msg_id, "error": error}

    # ---- tools --------------------------------------------------------
    def _tools_call(self, params: dict[str, Any]) -> dict[str, Any]:
        name = params.get("name")
        if not isinstance(name, str) or not name:
            raise JsonRpcError(-32602, "tools/call requires a tool name")
        spec = self.tools.get(name)
        if spec is None:
            raise JsonRpcError(-32602, f"Unknown tool: {name}")
        arguments = params.get("arguments")
        clean, errors = mcp_specs.validate_arguments(spec, arguments)
        if errors:
            raise JsonRpcError(-32602, "Invalid arguments: " + "; ".join(errors))
        envelope = self.call_tool(spec, clean)
        return self._tool_result(envelope)

    def call_tool(self, spec: mcp_specs.ToolSpec, arguments: dict[str, Any]) -> dict[str, Any]:
        """Execute one tool and return its envelope (never raises)."""
        try:
            argv, cwd_override = mcp_specs.build_command(spec, arguments)
        except Exception as exc:  # broken third-party plugin builder
            return tc_output.build_result(
                spec.mcp_name, None, exit_code=1, status="error",
                summary=f"{spec.mcp_name}: command construction failed",
                stderr=f"{type(exc).__name__}: {exc}",
                max_items=self.max_items, max_chars=self.max_chars,
            )
        if not argv:
            envelope = tc_output.build_result(
                spec.mcp_name, None, exit_code=1, status="error",
                summary=f"{spec.mcp_name}: empty command",
                max_items=self.max_items, max_chars=self.max_chars,
            )
            return envelope
        script_path = self.root / argv[0]
        cmd = [sys.executable, str(script_path), *argv[1:]]
        if spec.script.startswith("plugin:") and (
            self.allow_write or spec.script in self._granular_write_scripts
        ):
            # Plugins gate their own write operations; forward the server's
            # write permission only for an explicitly enabled write path.
            cmd.append("--allow-write")
        if argv[0] == "improve.py":
            # Keep gateway envelopes inside the server's token budget.
            cmd.extend(["--max-items", str(self.max_items), "--max-chars", str(self.max_chars)])
        cwd: str | None = None
        if cwd_override:
            candidate = Path(cwd_override).expanduser()
            if not candidate.is_absolute():
                candidate = Path.cwd() / candidate
            if not candidate.is_dir():
                return tc_output.build_result(
                    spec.mcp_name, None, exit_code=1, status="error",
                    summary=f"{spec.mcp_name}: target directory not found",
                    stderr=f"Target directory not found: {cwd_override}",
                    max_items=self.max_items, max_chars=self.max_chars,
                )
            cwd = str(candidate)

        # Fixed internal script + argv list, never a shell.  Calling safe_run
        # here would classify analyser input such as "rm -rf /" as a command
        # and block command_guard instead of letting it inspect the string.
        try:
            result = subprocess.run(  # nosec - fixed internal script argv, never a shell
                cmd,
                cwd=cwd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=spec.timeout,
            )
        except subprocess.TimeoutExpired as exc:
            stderr_text = exc.stderr or ""
            if isinstance(stderr_text, bytes):
                stderr_text = stderr_text.decode("utf-8", "replace")
            return tc_output.build_result(
                spec.mcp_name, None, exit_code=124, status="error",
                summary=f"{spec.mcp_name}: timed out after {spec.timeout}s",
                stderr=_truncate_text((stderr_text + "\nTimed out").strip()),
                max_items=self.max_items, max_chars=self.max_chars,
            )
        except OSError as exc:
            return tc_output.build_result(
                spec.mcp_name, None, exit_code=1, status="error",
                summary=f"{spec.mcp_name}: execution failed",
                stderr=_truncate_text(str(exc)),
                max_items=self.max_items, max_chars=self.max_chars,
            )

        stdout = result.stdout or ""
        stderr = result.stderr or ""
        rc = int(result.returncode)
        parsed, parsed_ok = tc_output.parse_json_output(stdout)
        if parsed_ok and isinstance(parsed, dict) and parsed.get("schema") == tc_output.SCHEMA:
            return tc_output.limit_result(
                parsed, max_items=self.max_items, max_chars=self.max_chars
            )
        payload = parsed if parsed_ok else None
        return tc_output.build_result(
            spec.mcp_name,
            payload,
            exit_code=rc,
            stderr=stderr,
            stdout_text="" if parsed_ok else stdout,
            max_items=self.max_items,
            max_chars=self.max_chars,
        )

    @staticmethod
    def _tool_result(envelope: dict[str, Any]) -> dict[str, Any]:
        text = tc_output.compact_json(envelope)
        is_error = envelope.get("status") == "error" and not envelope.get("data")
        return {
            "content": [{"type": "text", "text": text}],
            "structuredContent": envelope,
            "isError": is_error,
        }

    # ---- diagnostics -------------------------------------------------
    def info(self) -> dict[str, Any]:
        return {
            "server": SERVER_NAME,
            "version": self.version,
            "allow_write": self.allow_write,
            "allow_write_tools": list(self.allow_write_tools),
            "task": self.task,
            "paths": self.paths,
            "tools": [spec.mcp_name for spec in self._ordered_tools()],
            "tool_count": len(self.tools),
            "selection": self.selection,
        }


def serve_stdio(
    server: ToolCaseMcpServer,
    *,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
) -> int:
    """Run the newline-delimited JSON-RPC loop until EOF."""
    in_stream = stdin if stdin is not None else sys.stdin
    out_stream = stdout if stdout is not None else sys.stdout
    for raw_line in in_stream:
        line = raw_line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            response: Any = ToolCaseMcpServer._error(None, -32700, "Parse error")
        else:
            response = server.handle_message(message)
        if response is None:
            continue
        try:
            out_stream.write(tc_output.compact_json(response) + "\n")
            out_stream.flush()
        except (BrokenPipeError, KeyboardInterrupt):
            return 0
    return 0


def _bool_env(value: str | None) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def build_server_from_args(argv: list[str] | None = None) -> ToolCaseMcpServer:
    parser = argparse.ArgumentParser(
        prog="toolcase-mcp",
        description="ToolCase MCP server over stdio (JSON-RPC 2.0).",
    )
    parser.add_argument(
        "--allow-write", action="store_true",
        help="Also expose write/approval tools (default: read-only tools only).",
    )
    parser.add_argument(
        "--allow-write-tool", action="append", default=[], metavar="TOOL",
        help="Expose one write tool by MCP or script name (repeatable).",
    )
    parser.add_argument(
        "--task", default=os.environ.get("TOOLCASE_MCP_TASK") or None,
        help="Expose only tools selected for this task description.",
    )
    parser.add_argument(
        "--path", action="append", default=[],
        help="Path hint for tool selection (repeatable).",
    )
    parser.add_argument(
        "--tools", default=os.environ.get("TOOLCASE_MCP_TOOLS") or None,
        help="Comma-separated MCP or script tool names to expose.",
    )
    parser.add_argument(
        "--limit", type=int, default=MCP_LIMIT_DEFAULT,
        help="Maximum tools for a --task selection (default: 8).",
    )
    parser.add_argument(
        "--max-items", type=int, default=tc_output.DEFAULT_MAX_ITEMS,
        help="Maximum findings/data items per result.",
    )
    parser.add_argument(
        "--max-chars", type=int, default=tc_output.DEFAULT_MAX_CHARS,
        help="Maximum serialized characters per result.",
    )
    parser.add_argument(
        "--print-config", action="store_true",
        help="Print the exposed tool selection as JSON and exit.",
    )
    parser.add_argument("--version", action="version", version=f"ToolCase MCP {_version()}")
    args = parser.parse_args(argv)

    paths = list(args.path or [])
    env_paths = os.environ.get("TOOLCASE_MCP_PATH")
    if env_paths:
        paths.extend(p for p in env_paths.split(os.pathsep) if p.strip())
    tools = [t.strip() for t in args.tools.split(",")] if args.tools else None
    allow_write = args.allow_write or _bool_env(os.environ.get("TOOLCASE_MCP_ALLOW_WRITE"))
    allow_write_tools = list(args.allow_write_tool or [])
    env_write_tools = os.environ.get("TOOLCASE_MCP_ALLOW_WRITE_TOOLS")
    if env_write_tools:
        allow_write_tools.extend(
            part.strip() for part in env_write_tools.split(",") if part.strip()
        )
    server = ToolCaseMcpServer(
        allow_write=allow_write,
        allow_write_tools=allow_write_tools,
        task=args.task,
        paths=paths,
        only_tools=tools,
        limit=args.limit,
        max_items=args.max_items,
        max_chars=args.max_chars,
    )
    _ = args.print_config  # handled by main()
    return server


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if "--print-config" in raw_argv:
        try:
            server = build_server_from_args(raw_argv)
        except ValueError as exc:
            print(f"toolcase-mcp: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(server.info(), indent=2, ensure_ascii=False))
        return 0
    try:
        server = build_server_from_args(raw_argv)
    except ValueError as exc:
        print(f"toolcase-mcp: {exc}", file=sys.stderr)
        return 2
    return serve_stdio(server)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
