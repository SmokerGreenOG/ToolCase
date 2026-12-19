"""Tests for deterministic tool selection (5.6.0)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from toolcase_core import registry, selector

ROOT = Path(__file__).resolve().parent.parent
IMPROVE = ROOT / "improve.py"


def test_registry_has_63_tools_and_unique_mcp_names():
    entries = registry.tool_entries()
    assert len(entries) == 63
    names = [e["name"] for e in entries]
    assert len(set(names)) == 63
    mcp_names = [e["mcp_name"] for e in entries]
    assert len(set(mcp_names)) == 63
    assert all(name for name in mcp_names)


def test_every_registered_tool_has_curated_keywords():
    names = {entry["name"] for entry in registry.tool_entries()}
    missing = sorted(names - set(selector.TOOL_KEYWORDS))
    extra = sorted(set(selector.TOOL_KEYWORDS) - names)
    assert missing == []
    assert extra == []


def test_security_task_ranks_security_scan_first():
    result = selector.select_tools("check hardcoded secrets and api keys", limit=5)
    assert 1 <= result["count"] <= 5
    assert result["total_tools"] == 63
    assert result["selected"][0]["name"] == "security_scan.py"
    assert "secrets" in result["selected"][0]["matched_keywords"]
    assert result["fallback"] is False


def test_dutch_php_complexity_task_ranks_php_complexity_first():
    result = selector.select_tools("analyseer php complexiteit van methodes", limit=3)
    assert result["selected"][0]["name"] == "php_complexity.py"
    assert result["selected"][0]["mcp_name"] == "php_complexity"


def test_dead_code_task_and_limit():
    result = selector.select_tools("find dead code and unused functions", limit=2)
    assert result["count"] == 2
    assert result["selected"][0]["name"] == "dead_code_finder.py"


def test_plural_phrase_matching_does_not_false_positive_control():
    matched_control = selector._word_matches("control", "controleer dit bestand", {"controleer", "dit", "bestand"})
    assert matched_control is False
    assert selector._word_matches("api key", "check api keys", {"check", "api", "keys"}) is True


def test_unknown_task_returns_generic_fallback():
    result = selector.select_tools("qwertyuiop zxcvbnm", limit=4)
    assert result["fallback"] is True
    assert result["count"] >= 1
    names = [item["name"] for item in result["selected"]]
    assert set(names).issubset(set(selector.FALLBACK_TOOLS))


def test_path_extension_guides_selection_when_text_is_generic():
    result = selector.select_tools("controleer dit bestand", paths=["app.php"], limit=4)
    assert result["fallback"] is False
    assert result["selected"][0]["name"] == "php_checker.py"
    assert any("path extension" in reason for reason in result["selected"][0]["reasons"])


def test_only_scripts_restricts_pool():
    result = selector.select_tools(
        "check secrets", limit=10,
        only_scripts={"todo_tracker.py", "security_scan.py"},
    )
    assert [item["name"] for item in result["selected"]] == ["security_scan.py"]
    assert result["available_tools"] == 2


def test_format_selection_is_human_readable():
    result = selector.select_tools("check secrets", limit=2)
    text = selector.format_selection(result)
    assert "Task:" in text
    assert "security_scan.py" in text
    assert "match:" in text


def test_improve_suggest_json_returns_envelope():
    proc = subprocess.run(
        [sys.executable, str(IMPROVE), "--suggest", "check secrets", "--json", "--suggest-limit", "3"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert proc.returncode == 0
    env = json.loads(proc.stdout)
    assert env["schema"] == "toolcase.result/v1"
    assert env["tool"] == "selector"
    assert env["status"] == "ok"
    assert env["data"]["count"] <= 3
    assert env["data"]["selected"][0]["name"] == "security_scan.py"


def test_improve_suggest_text_mode():
    proc = subprocess.run(
        [sys.executable, str(IMPROVE), "--suggest", "analyseer php complexiteit", "--suggest-limit", "2"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert proc.returncode == 0
    assert "php_complexity" in proc.stdout
    assert "Selected" in proc.stdout
