"""Human approval and persistent history tests for RSI v2.0."""

from __future__ import annotations

import json
from pathlib import Path

from recursive_self_improve import CycleReport, ImprovementAttempt, RecursiveSelfImprove


def test_human_in_loop_declines_by_default(tmp_path: Path) -> None:
    rsi = RecursiveSelfImprove(
        tmp_path,
        human_in_loop=True,
        no_report=True,
        approval_func=lambda _prompt: "",
    )
    attempt = ImprovementAttempt(file=str(tmp_path / "sample.py"), description="format file")

    assert rsi._approve_attempt(attempt, "auto-fix") is False
    assert attempt.error == "declined_by_user"


def test_human_in_loop_accepts_explicit_yes(tmp_path: Path) -> None:
    rsi = RecursiveSelfImprove(
        tmp_path,
        human_in_loop=True,
        no_report=True,
        approval_func=lambda _prompt: "yes",
    )

    assert rsi._approve_attempt(ImprovementAttempt(description="safe fix"), "auto-fix") is True


def test_rsi_history_records_effect_and_attempts(tmp_path: Path) -> None:
    history_path = tmp_path / "history.json"
    rsi = RecursiveSelfImprove(tmp_path, history_path=history_path, human_in_loop=True)
    report = CycleReport(
        cycle=1,
        total_quality_before=0.8,
        total_quality_after=0.9,
        improvements_attempted=1,
        improvements_succeeded=1,
        status="completed",
        attempts=[ImprovementAttempt(description="format file", success=True)],
    )

    rsi._append_history(report)
    data = json.loads(history_path.read_text(encoding="utf-8"))

    assert data["runs"][0]["human_in_loop"] is True
    assert data["runs"][0]["cycle"]["improvement"] == 0.1
    assert data["runs"][0]["attempts"][0]["description"] == "format file"
