#!/usr/bin/env python3
"""CI coverage gate — full visibility plus floors for security-critical modules.

Checks a coverage.py JSON report and fails when:
  1. any declared production module is missing from the report (so a module
     cannot silently drop out of measurement);
  2. the overall coverage is below OVERALL_FLOOR;
  3. a security-critical module is below its per-module floor.

The floors are regression baselines set at the measured level when the gate
was introduced. Raise a floor whenever tests are added; never lower one to
make CI pass.
"""
from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

OVERALL_FLOOR = 11.0

# Per-module minimum coverage (%) for security-critical and reliability-critical
# modules. Measured with `pytest --cov=. --cov-config=.coveragerc --cov-branch`.
CRITICAL_FLOORS: dict[str, float] = {
    "toolcase_core/output.py": 75.0,
    "safe_run.py": 59.0,
    "safe_delete.py": 76.0,
    "security_scan.py": 49.0,
    "unity_control.py": 22.0,
    "self_improve_loop.py": 18.0,
    "prompt_optimizer.py": 35.0,
    "command_guard.py": 34.0,
    "file_guard.py": 16.0,
    "test_runner.py": 12.0,
}

# Directories that are not production code for coverage purposes.
EXCLUDED_PARTS = {"tests", "examples", "__pycache__", "demo", "docs", "scripts"}


def production_files() -> set[str]:
    """Return every declared production Python file as a POSIX relative path."""
    with open(ROOT / "pyproject.toml", "rb") as f:
        cfg = tomllib.load(f)
    modules = cfg["tool"]["setuptools"]["py-modules"]
    files = {f"{m}.py" for m in modules}
    for pkg in ("toolcase_core", "apk_reverse_suite"):
        base = ROOT / pkg
        if not base.is_dir():
            continue
        for path in base.rglob("*.py"):
            rel = path.relative_to(ROOT)
            if not (set(rel.parts) & EXCLUDED_PARTS):
                files.add(rel.as_posix())
    return files


def normalise_keys(files: dict) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for key, value in files.items():
        norm = key.replace("\\", "/")
        while norm.startswith("./"):
            norm = norm[2:]
        out[norm] = value
    return out


def main(argv: list[str]) -> int:
    report_path = Path(argv[1]) if len(argv) > 1 else Path("coverage.json")
    if not report_path.exists():
        print(f"ERROR: coverage report not found: {report_path}")
        return 1
    data = json.loads(report_path.read_text(encoding="utf-8"))
    measured = normalise_keys(data.get("files", {}))
    expected = production_files()
    missing = sorted(expected - set(measured))

    failures: list[str] = []
    if missing:
        failures.append(f"{len(missing)} production modules missing from coverage report: {missing[:10]}")

    total = data["totals"]["percent_covered"]
    print(f"Overall coverage: {total:.2f}% (floor {OVERALL_FLOOR:.2f}%) — {len(expected)} production modules measured")
    if total < OVERALL_FLOOR:
        failures.append(f"overall coverage {total:.2f}% < {OVERALL_FLOOR:.2f}%")

    print("Security-critical module floors:")
    for module, floor in sorted(CRITICAL_FLOORS.items()):
        info = measured.get(module)
        if info is None:
            failures.append(f"{module}: missing from report")
            print(f"  FAIL {module}: missing")
            continue
        pct = info["summary"]["percent_covered"]
        status = "ok" if pct >= floor else "FAIL"
        if pct < floor:
            failures.append(f"{module}: {pct:.1f}% < {floor:.1f}%")
        print(f"  {status:4} {module}: {pct:.1f}% (floor {floor:.1f}%)")

    if failures:
        print("\nCOVERAGE GATE FAILED:")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("\nCoverage gate OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
