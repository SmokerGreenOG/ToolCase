"""Tests for the reproducible benchmark harness (5.6.0)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from benchmarks import run_benchmark as bench

ROOT = Path(__file__).resolve().parent.parent


def test_benchmark_runs_selected_scenarios_and_measures_tokens():
    result = bench.run_benchmark(
        runs=1, scenario_names=["security_scan", "todo_tracker"]
    )
    assert result["schema"] == bench.BENCHMARK_SCHEMA
    assert result["fixture"]["files"] >= 7
    assert result["fixture"]["baseline_tokens_per_task"] > 1000
    assert len(result["scenarios"]) == 2
    names = [item["name"] for item in result["scenarios"]]
    assert names == ["security_scan", "todo_tracker"]
    for item in result["scenarios"]:
        assert item["schema"] == "toolcase.result/v1"
        assert item["status"] == "findings"
        assert item["tool_tokens"] > 0
        assert item["baseline_tokens"] > item["tool_tokens"]
        assert item["baseline_token_reduction_percent"] > 0
        assert item["tool_time_ms_median"] >= 0
    assert result["totals"]["token_reduction_percent"] > 0
    assert "LLM inference" in result["limitations"][0]


def test_benchmark_format_table_mentions_limits():
    result = bench.run_benchmark(runs=1, scenario_names=["security_scan"])
    table = bench.format_table(result)
    assert "security_scan" in table
    assert "Not measured: LLM inference time and provider cost." in table


def test_benchmark_unknown_scenario_raises():
    import pytest

    with pytest.raises(ValueError):
        bench.run_benchmark(runs=1, scenario_names=["does_not_exist"])


def test_benchmark_cli_json_output():
    proc = subprocess.run(
        [
            sys.executable, str(ROOT / "benchmarks" / "run_benchmark.py"),
            "--runs", "1", "--scenario", "security_scan", "--json",
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )
    assert proc.returncode == 0
    result = json.loads(proc.stdout)
    assert result["schema"] == bench.BENCHMARK_SCHEMA
    assert result["scenarios"][0]["name"] == "security_scan"
