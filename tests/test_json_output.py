"""Tests for toolcase_core.output and the uniform JSON gateway (5.6.0)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from toolcase_core import output as out

ROOT = Path(__file__).resolve().parent.parent
IMPROVE = ROOT / "improve.py"


# ── Envelope construction ────────────────────────────────────


def test_compact_json_is_single_line_and_unicode_safe():
    text = out.compact_json({"a": [1, 2], "b": "snël"})
    assert text == '{"a":[1,2],"b":"snël"}'
    assert "\n" not in text


def test_ok_result_wraps_payload_and_extracts_empty_findings():
    env = out.build_result("demo", {"issues": [], "count": 2}, exit_code=0)
    assert env["schema"] == out.SCHEMA
    assert env["tool"] == "demo"
    assert env["status"] == "ok"
    assert env["findings"] == []
    assert env["data"] == {"count": 2}
    assert env["meta"]["findings_source"] == "issues"
    assert env["meta"]["truncated"] is False
    assert isinstance(env["meta"]["tokens_estimate"], int)


def test_findings_result_sets_status_and_counts():
    payload = {"findings": [{"line": 1}, {"line": 2}], "scanned": 5}
    env = out.build_result("scan", payload, exit_code=1)
    assert env["status"] == "findings"
    assert env["exit_code"] == 1
    assert len(env["findings"]) == 2
    assert env["data"] == {"scanned": 5}
    assert "2 finding" in env["summary"]


def test_error_status_carries_short_error_text():
    env = out.build_result(
        "demo", None, exit_code=2, stderr="Traceback...\nValueError: boom\nmore"
    )
    assert env["status"] == "error"
    assert env["error"] == "Traceback..."
    assert env["data"] is None


def test_payload_status_overrides_exit_code():
    env = out.build_result(
        "tests", {"status": "not_run", "findings": []}, exit_code=2
    )
    assert env["status"] == "not_run"
    assert env["exit_code"] == 2


def test_plain_stdout_becomes_data_output():
    env = out.build_result("tool", None, stdout_text="hello world", exit_code=0)
    assert env["status"] == "ok"
    assert env["data"] == {"output": "hello world"}


# ── Token-bounded truncation ────────────────────────────────


def test_max_items_truncates_findings_with_hint():
    payload = {"findings": [f"finding {i}" for i in range(5)], "extra": True}
    env = out.build_result("scan", payload, exit_code=1, max_items=2)
    assert env["meta"]["findings_total"] == 5
    assert env["meta"]["findings_returned"] == 2
    assert env["meta"]["truncated"] is True
    assert env["findings"] == ["finding 0", "finding 1"]
    assert "Showing 2 of 5" in env["hint"]
    assert env["data"] == {"extra": True}


def test_long_strings_are_shortened_and_flagged():
    long_text = "x" * 1000
    env = out.build_result("scan", {"findings": [long_text]}, exit_code=1)
    assert env["meta"]["truncated"] is True
    assert len(env["findings"][0]) == out.MAX_STRING_CHARS
    assert env["findings"][0].endswith("…")
    assert "shortened" in env["hint"]


def test_max_chars_drops_data_before_findings():
    payload = {
        "findings": [f"f{i}" for i in range(10)],
        "blob": "y" * 5000,
    }
    env = out.build_result(
        "scan", payload, exit_code=1, max_items=20, max_chars=600
    )
    assert env["meta"]["truncated"] is True
    assert env["data"] is None
    assert "Data was omitted" in env["hint"]
    assert len(out.compact_json(env)) <= 600


def test_max_chars_shrinks_finding_count_when_needed():
    payload = {"findings": ["z" * 350 for _ in range(40)]}
    env = out.build_result(
        "scan", payload, exit_code=1, max_items=40, max_chars=900
    )
    assert env["meta"]["truncated"] is True
    assert 0 <= env["meta"]["findings_returned"] < 40
    assert len(out.compact_json(env)) <= 900
    assert "--max-chars" in env["hint"]


def test_compact_envelope_is_smaller_than_pretty_legacy_report():
    payload = {"findings": [{"line": i, "message": "problem " * 5} for i in range(40)]}
    legacy = json.dumps(payload, indent=2)
    env = out.build_result("scan", payload, exit_code=1, max_items=10)
    assert len(out.compact_json(env)) < len(legacy)


def test_estimate_tokens_reports_method():
    tokens, method = out.estimate_tokens("a" * 400)
    assert tokens >= 1
    assert method.startswith(("tiktoken:", "estimate:"))


# ── Mixed stdout parsing ────────────────────────────────────


def test_parse_json_output_handles_plain_and_banner_output():
    obj, ok = out.parse_json_output('{"a": 1}')
    assert ok is True and obj == {"a": 1}

    mixed = "🔍 scanning file\nsome log line\n{\n  \"total\": 2\n}\n"
    obj, ok = out.parse_json_output(mixed)
    assert ok is True and obj == {"total": 2}

    obj, ok = out.parse_json_output("no json here")
    assert ok is False and obj is None

    obj, ok = out.parse_json_output("[1, 2, 3]")
    assert ok is True and obj == [1, 2, 3]


# ── Gateway integration (improve.py) ────────────────────────


def _run_improve(args, cwd=ROOT):
    return subprocess.run(
        [sys.executable, str(IMPROVE)] + args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=str(cwd),
        timeout=60,
    )


def test_gateway_command_guard_emits_single_envelope():
    result = _run_improve(["--json", "--command-guard", "ls -la"])
    assert result.returncode == 0, result.stderr
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    assert len(lines) == 1, result.stdout[:300]
    env = json.loads(lines[0])
    assert env["schema"] == out.SCHEMA
    assert env["tool"] == "command_guard"
    assert env["status"] in ("ok", "findings")
    assert env["data"]["classification"] == "safe"


def test_gateway_todo_tracker_truncates_findings(tmp_path):
    target = tmp_path / "todos.py"
    target.write_text(
        "\n".join(f"x{i} = {i}  # TODO item {i}" for i in range(12)) + "\n",
        encoding="utf-8",
    )
    result = _run_improve(["--json", "--max-items", "3", "--todo-tracker", str(target)])
    assert result.returncode == 0, result.stderr
    env = json.loads(result.stdout)
    assert env["tool"] == "todo_tracker"
    assert env["meta"]["findings_total"] == 12
    assert env["meta"]["findings_returned"] == 3
    assert env["meta"]["truncated"] is True
    assert "Showing 3 of 12" in env["hint"]
    assert len(env["findings"]) == 3


def test_gateway_missing_path_returns_json_error():
    result = _run_improve(["--json", "--complexity", "does_not_exist_12345.py"])
    assert result.returncode == 2
    env = json.loads(result.stdout)
    assert env["schema"] == out.SCHEMA
    assert env["status"] == "error"
    assert env["tool"] == "complexity"
    assert "error" in env


def test_gateway_analysis_mode_json(tmp_path):
    target = tmp_path / "bad.py"
    target.write_text("x = '" + "a" * 120 + "'\n", encoding="utf-8")
    result = _run_improve(["--json", str(target)])
    assert result.returncode in (0, 1)
    env = json.loads(result.stdout)
    assert env["tool"] == "improve"
    assert env["data"]["file"] == str(target)
    assert env["status"] == ("findings" if env["findings"] else "ok")


def test_findings_win_over_nonzero_issue_exit_code():
    env = out.build_result(
        "security_scan",
        {"findings": [{"rule": "hardcoded-secret"}]},
        exit_code=3,
    )
    assert env["status"] == "findings"
    assert env["meta"]["findings_total"] == 1


def test_exit_one_with_stderr_and_no_findings_is_error():
    env = out.build_result(
        "complexity",
        None,
        exit_code=1,
        stdout_text="",
        stderr="Error: target must be a file (use --recursive)",
    )
    assert env["status"] == "error"
    assert "recursive" in env["error"]
    assert "complexity: ok" not in env["summary"]


def test_exit_one_without_error_text_stays_findings():
    env = out.build_result("legacy", None, exit_code=1)
    assert env["status"] == "findings"
