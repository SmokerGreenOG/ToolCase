"""Tests for the ToolCase MCP server and specifications (5.6.0)."""
from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

from toolcase_core import mcp_server, mcp_specs, output as tc_output
from toolcase_core.mcp_server import ToolCaseMcpServer, serve_stdio

ROOT = Path(__file__).resolve().parent.parent
IMPROVE = ROOT / "improve.py"


def _init_message(msg_id=1, version="2025-06-18"):
    return {
        "jsonrpc": "2.0", "id": msg_id, "method": "initialize",
        "params": {
            "protocolVersion": version,
            "capabilities": {},
            "clientInfo": {"name": "pytest", "version": "1.0"},
        },
    }


def _call(msg_id, name, arguments=None):
    return {
        "jsonrpc": "2.0", "id": msg_id, "method": "tools/call",
        "params": {"name": name, "arguments": arguments or {}},
    }


def test_specs_cover_all_registry_tools_with_explicit_specs():
    from toolcase_core import registry

    scripts = {entry["name"] for entry in registry.tool_entries()}
    assert len(mcp_specs.SPECS) == 63
    assert set(mcp_specs.SCRIPT_TO_MCP) == scripts
    assert not [s for s in mcp_specs.SPECS.values() if "direct_builder" in s.builder.__name__]


def test_default_exposed_is_read_only_only():
    exposed = mcp_specs.default_exposed_scripts()
    assert len(exposed) == 42
    write_scripts = {
        "safe_run.py", "rollback.py", "backup_manager.py", "file_guard.py",
        "self_improve_loop.py", "command_guard.py", "rsi_apply_docs.py",
    }
    assert not (exposed & write_scripts)
    assert "security_scan.py" in exposed
    assert "agent_memory.py" not in exposed
    assert "sarif_exporter.py" not in exposed


def test_server_initialization_and_tools_list():
    server = ToolCaseMcpServer()
    resp = server.handle_message(_init_message(1, "2025-03-26"))
    result = resp["result"]
    assert result["protocolVersion"] == "2025-03-26"
    assert result["serverInfo"]["name"] == "toolcase"
    assert result["capabilities"]["tools"]["listChanged"] is False
    note = server.handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"})
    assert note is None
    listed = server.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    tools = listed["result"]["tools"]
    assert len(tools) == 42
    names = [t["name"] for t in tools]
    assert len(set(names)) == 42
    assert "security_scan" in names
    assert "safe_run" not in names
    for tool in tools:
        schema = tool["inputSchema"]
        assert schema["type"] == "object"
        assert schema["additionalProperties"] is False
        assert tool["annotations"]["readOnlyHint"] is True


def test_unknown_protocol_version_falls_back_to_default():
    server = ToolCaseMcpServer()
    resp = server.handle_message(_init_message(1, "1999-01-01"))
    assert resp["result"]["protocolVersion"] == mcp_server.DEFAULT_PROTOCOL


def test_allow_write_exposes_all_63_tools():
    server = ToolCaseMcpServer(allow_write=True)
    server.handle_message(_init_message())
    listed = server.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert len(listed["result"]["tools"]) == 63
    names = {t["name"] for t in listed["result"]["tools"]}
    assert {"safe_run", "rollback", "command_guard", "agent_memory"} <= names


def test_allow_write_tool_exposes_single_builtin_write_tool():
    server = ToolCaseMcpServer(allow_write_tools=["safe_run"])
    assert server.allow_write is False
    assert server.allow_write_tools == ["safe_run"]
    assert "safe_run" in server.tools
    assert len(server.tools) == 43
    assert "rollback" not in server.tools
    assert server.info()["allow_write_tools"] == ["safe_run"]
    restricted = ToolCaseMcpServer(
        allow_write_tools=["safe_run"],
        only_tools=["safe_run", "security_scan"],
    )
    assert set(restricted.tools) == {"safe_run", "security_scan"}
    with pytest.raises(ValueError, match="Read-only tool"):
        ToolCaseMcpServer(allow_write_tools=["security_scan"])


def test_write_tool_requires_allow_write():
    with pytest.raises(ValueError):
        ToolCaseMcpServer(only_tools=["safe_run"])


def test_only_tools_intersection_and_unknown_tool_error():
    server = ToolCaseMcpServer(only_tools=["security_scan", "check_syntax"])
    server.handle_message(_init_message())
    assert set(server.tools) == {"security_scan", "check_syntax"}
    with pytest.raises(ValueError):
        ToolCaseMcpServer(only_tools=["no_such_tool"])


def test_task_profile_restricts_tools_and_records_selection():
    server = ToolCaseMcpServer(task="check hardcoded secrets", limit=4)
    assert server.tools
    assert "security_scan" in server.tools
    assert len(server.tools) <= 4
    assert server.selection is not None
    assert server.selection["selected"][0]["name"] == "security_scan.py"
    server.handle_message(_init_message())
    listed = server.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert {t["name"] for t in listed["result"]["tools"]} == set(server.tools)


def test_tools_calls_require_initialize_and_known_tool():
    server = ToolCaseMcpServer()
    before = server.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert before["error"]["code"] == -32002
    server.handle_message(_init_message())
    unknown = server.handle_message(_call(2, "does_not_exist"))
    assert unknown["error"]["code"] == -32602
    assert "Unknown tool" in unknown["error"]["message"]
    invalid = server.handle_message(_call(3, "security_scan", {}))
    assert invalid["error"]["code"] == -32602
    assert "target" in invalid["error"]["message"]
    extra = server.handle_message(_call(4, "security_scan", {"target": ".", "bogus": 1}))
    assert "unknown argument" in extra["error"]["message"]


def test_validation_types_enum_and_bounds():
    spec = mcp_specs.SPECS["rollback"]
    _clean, errors = mcp_specs.validate_arguments(spec, {"action": "nuke", "target": "x"})
    assert any("action must be one of" in e for e in errors)
    spec = mcp_specs.SPECS["self_improve_loop"]
    _clean, errors = mcp_specs.validate_arguments(
        spec, {"target": ".", "cycles": 0, "dry_run": "yes"}
    )
    assert any("cycles" in e for e in errors)
    assert any("dry_run" in e for e in errors)
    spec = mcp_specs.SPECS["safe_run"]
    _clean, errors = mcp_specs.validate_arguments(spec, {"command": "not-a-list"})
    assert any("array of strings" in e for e in errors)
    _clean, errors = mcp_specs.validate_arguments(spec, {"command": []})
    assert any("must not be empty" in e for e in errors)


def test_build_command_for_various_specs():
    argv, cwd = mcp_specs.build_command(
        mcp_specs.SPECS["security_scan"], {"target": "src"}
    )
    assert argv == ["improve.py", "--json", "--security-scan", "src"]
    assert cwd is None
    argv, cwd = mcp_specs.build_command(
        mcp_specs.SPECS["code_churn_analyzer"], {"target": "repo"}
    )
    assert argv == ["code_churn_analyzer.py", "--json"]
    assert cwd == "repo"
    argv, _cwd = mcp_specs.build_command(
        mcp_specs.SPECS["rollback"], {"action": "list", "target": "."}
    )
    assert argv == ["improve.py", "--json", "--rollback", "list", "."]
    argv, _cwd = mcp_specs.build_command(
        mcp_specs.SPECS["prompt_optimizer"], {"prompt": "fix bugs", "min_tokens": 10}
    )
    assert argv == ["prompt_optimizer.py", "--analyze", "fix bugs", "--json", "--min-tokens", "10"]


def test_call_tool_check_syntax_returns_envelope():
    server = ToolCaseMcpServer()
    server.handle_message(_init_message())
    response = server.handle_message(_call(2, "check_syntax", {}))
    result = response["result"]
    env = result["structuredContent"]
    assert env["schema"] == tc_output.SCHEMA
    assert env["tool"] == "check_syntax"
    assert env["status"] in ("ok", "findings")
    assert result["isError"] is False
    text_env = json.loads(result["content"][0]["text"])
    assert text_env == env


def test_allow_write_tool_result_and_command_guard_input_not_blocked():
    server = ToolCaseMcpServer(allow_write=True)
    server.handle_message(_init_message())
    response = server.handle_message(
        _call(2, "command_guard", {"command": "rm -rf /"})
    )
    env = response["result"]["structuredContent"]
    assert env["tool"] == "command_guard"
    assert env["data"]["classification"] == "dangerous"
    assert response["result"]["isError"] is False


def test_invalid_cwd_returns_error_envelope():
    server = ToolCaseMcpServer()
    spec = mcp_specs.SPECS["code_churn_analyzer"]
    env = server.call_tool(spec, {"target": "Z:/definitely/not/here"})
    assert env["status"] == "error"
    assert "directory not found" in env["summary"]


def test_serve_stdio_roundtrip_and_parse_error():
    server = ToolCaseMcpServer()
    messages = [
        _init_message(1),
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "ping"},
    ]
    stdin = io.StringIO("\n".join(json.dumps(m) for m in messages) + "\nnot-json\n")
    stdout = io.StringIO()
    assert serve_stdio(server, stdin=stdin, stdout=stdout) == 0
    lines = [json.loads(line) for line in stdout.getvalue().splitlines()]
    assert lines[0]["id"] == 1
    assert len(lines[1]["result"]["tools"]) == 42
    assert lines[2] == {"jsonrpc": "2.0", "id": 3, "result": {}}
    assert lines[3]["error"]["code"] == -32700


def test_method_not_found_and_invalid_request():
    server = ToolCaseMcpServer()
    server.handle_message(_init_message())
    resp = server.handle_message({"jsonrpc": "2.0", "id": 9, "method": "nope"})
    assert resp["error"]["code"] == -32601
    bad = server.handle_message({"jsonrpc": "2.0", "id": 10})
    assert bad["error"]["code"] == -32600


def test_print_config_cli_via_improve():
    proc = subprocess.run(
        [sys.executable, str(IMPROVE), "--mcp", "--print-config", "--task", "check secrets", "--limit", "3"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert proc.returncode == 0
    info = json.loads(proc.stdout)
    assert info["server"] == "toolcase"
    assert info["tool_count"] <= 3
    assert "security_scan" in info["tools"]


def test_mcp_cli_stdio_subprocess():
    messages = [
        _init_message(1),
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        _call(2, "check_syntax", {}),
    ]
    proc = subprocess.run(
        [sys.executable, "-m", "toolcase_core.mcp_server"],
        cwd=str(ROOT),
        input="\n".join(json.dumps(m) for m in messages) + "\n",
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )
    assert proc.returncode == 0
    responses = [json.loads(line) for line in proc.stdout.splitlines()]
    assert responses[0]["id"] == 1
    env = responses[1]["result"]["structuredContent"]
    assert env["schema"] == tc_output.SCHEMA
    assert env["tool"] == "check_syntax"


def test_build_server_from_args_unknown_tool_exits_2():
    proc = subprocess.run(
        [sys.executable, "-m", "toolcase_core.mcp_server", "--print-config", "--tools", "nope"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert proc.returncode == 2
    assert "Unknown tool" in proc.stderr
