#!/usr/bin/env python3
"""Reproducible ToolCase benchmark (tokens and local execution time).

The benchmark answers two measurable questions on a fixed fixture:

1. How many input tokens does an agent need for a task with ToolCase (compact
   JSON envelope) versus reading the fixture source files itself?
2. How long does the ToolCase call take locally (median of N runs)?

It does NOT measure LLM inference latency or provider cost: those depend on the
model and are deliberately left out.  See docs/BENCHMARKS.md for the method and
its limits.
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from toolcase_core import output as tc_output  # noqa: E402

BENCHMARK_SCHEMA = "toolcase.benchmark/v1"

FIXTURE_FILES: dict[str, str] = {
    "app/main.py": '''"""Small demo service used by the ToolCase benchmark fixture."""
import os
import json
import unused_helper

API_KEY = "demo-secret-key-not-real-1234567890"
DATABASE_URL = "postgres://demo:demo@localhost/demo"


def calculate_total(items):
    # TODO: add discount rules for bulk orders
    total = 0
    for item in items:
        if item["price"] > 0:
            if item.get("category") == "books":
                total += item["price"] * 0.9
            elif item.get("category") == "games":
                total += item["price"] * 0.95
            else:
                total += item["price"]
    return total


def apply_coupon(total, coupon):
    # FIXME: coupon expiry is not checked yet
    if coupon == "SAVE10":
        return total * 0.9
    if coupon == "SAVE20":
        return total * 0.8
    if coupon == "SAVE30":
        return total * 0.7
    return total


def run_command(user_input):
    # HACK: remove eval before production
    return eval(user_input)


def load_config(path):
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    return data


def validate_order(order):
    errors = []
    if not order.get("id"):
        errors.append("missing id")
    if not order.get("items"):
        errors.append("missing items")
    if order.get("total", 0) < 0:
        errors.append("negative total")
    if len(order.get("note", "")) > 500:
        errors.append("note too long")
    return errors


def format_receipt(order):
    lines = ["RECEIPT", "=" * 40]
    lines.append(f"Order: {order.get('id')}")
    for item in order.get("items", []):
        lines.append(f"- {item.get('name', 'item')}: {item.get('price', 0)}")
    lines.append(f"Total: {order.get('total', 0)}")
    return "\\n".join(lines)


def build_report(orders):
    # TODO: include tax summary in report
    report = {"count": len(orders), "total": 0, "errors": []}
    for order in orders:
        errs = validate_order(order)
        if errs:
            report["errors"].append({"id": order.get("id"), "errors": errs})
            continue
        report["total"] += calculate_total(order.get("items", []))
    return report
''',
    "app/utils.py": '''"""Utility helpers for the benchmark fixture."""
import re


def is_valid_email(value):
    # TODO: stricter validation for international domains
    return bool(re.match(r"^[^@]+@[^@]+\\.[^@]+$", value or ""))


def slugify(value):
    # FIXME: handle unicode characters
    value = (value or "").strip().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-")


def chunk_list(items, size):
    # XXX: validate size > 0
    for index in range(0, len(items), size):
        yield items[index:index + size]


def merge_dicts(base, override):
    result = dict(base)
    result.update(override or {})
    return result


def clamp(value, low, high):
    return max(low, min(high, value))


def retry_delay(attempt):
    delays = [1, 2, 5, 10]
    if attempt < 0:
        return delays[0]
    if attempt >= len(delays):
        return delays[-1]
    return delays[attempt]
''',
    "app/legacy.py": '''"""Legacy importer kept for benchmark fixture volume."""
import csv


class LegacyImporter:
    def __init__(self, path):
        self.path = path
        self.rows = []

    def load(self):
        with open(self.path, "r", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                self.rows.append(row)
        return self.rows

    def summarize(self):
        result = {"count": 0, "empty": 0}
        for row in self.rows:
            if not row:
                result["empty"] += 1
            else:
                result["count"] += 1
        return result

    def find_duplicates(self, key):
        seen = set()
        duplicates = []
        for row in self.rows:
            value = row.get(key)
            if value in seen:
                duplicates.append(value)
            seen.add(value)
        return duplicates

    def export(self, target):
        with open(target, "w", encoding="utf-8") as handle:
            for row in self.rows:
                handle.write(str(row) + "\\n")
        return len(self.rows)
''',
    "app/routes.py": '''"""Route table for the benchmark fixture."""
ROUTES = [
    {"path": "/", "method": "GET"},
    {"path": "/orders", "method": "GET"},
    {"path": "/orders", "method": "POST"},
    {"path": "/orders/<id>", "method": "GET"},
    {"path": "/health", "method": "GET"},
]


def match_route(path, method):
    for route in ROUTES:
        if route["path"] == path and route["method"] == method:
            return route
    return None


def list_paths():
    return [route["path"] for route in ROUTES]
''',
    "web/app.ts": '''// Frontend fixture for multi-language scans.
export interface Order {
  id: string;
  total: number;
}

export function formatTotal(value: number): string {
  return value.toFixed(2);
}

// TODO: connect this button to the real checkout API
export function handleCheckout(order: Order): string {
  if (!order.id) {
    return "missing";
  }
  return `order ${order.id}: ${formatTotal(order.total)}`;
}
''',
    "web/legacy.js": '''// Legacy browser script with a few common issues.
var items = [];

function addItem(name) {
  // FIXME: sanitize input before rendering
  items.push(name);
  var node = document.createElement("div");
  node.innerHTML = name;
  document.body.appendChild(node);
}

function renderCount() {
  return items.length;
}
''',
    "README.md": "# Benchmark fixture\n\nSmall demo project used by ToolCase benchmarks. Contains intentional TODOs, complexity and demo secrets.\n",
    "app/billing.py": '''"""Billing helpers without intentional findings."""
from decimal import Decimal


def money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"))


def line_total(quantity, unit_price):
    return money(Decimal(quantity) * Decimal(str(unit_price)))


def invoice_total(lines):
    total = Decimal("0.00")
    for quantity, unit_price in lines:
        total += line_total(quantity, unit_price)
    return money(total)


def describe_invoice(number, lines):
    return {
        "number": number,
        "lines": len(lines),
        "total": str(invoice_total(lines)),
    }
''',
    "app/notifications.py": '''"""Notification formatting helpers."""
from datetime import datetime


def format_timestamp(value):
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat(timespec="seconds")
    return str(value)


def build_message(kind, title, body):
    return {
        "kind": kind,
        "title": str(title).strip(),
        "body": str(body).strip(),
        "created": format_timestamp(datetime.now()),
    }


def truncate_message(text, limit=120):
    text = str(text or "")
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 3)] + "..."
''',
    "app/storage.py": '''"""Tiny JSON storage helper."""
import json
from pathlib import Path


class JsonStore:
    def __init__(self, path):
        self.path = Path(path)

    def load(self, default=None):
        if not self.path.exists():
            return default
        with self.path.open("r", encoding="utf-8") as handle:
            return json.load(handle)

    def save(self, data):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self.path.with_suffix(self.path.suffix + ".tmp")
        with temp_path.open("w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
        temp_path.replace(self.path)

    def exists(self):
        return self.path.exists()
''',
    "app/auth.py": '''"""Simple auth helpers for the benchmark fixture."""
import hashlib
import hmac

DEMO_SALT = "benchmark-demo-salt"


def hash_value(value, salt=DEMO_SALT):
    payload = (str(value) + str(salt)).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def verify_value(value, expected, salt=DEMO_SALT):
    candidate = hash_value(value, salt)
    return hmac.compare_digest(candidate, str(expected or ""))


def mask_identifier(identifier):
    text = str(identifier or "")
    if len(text) <= 4:
        return "*" * len(text)
    return text[:2] + "***" + text[-2:]
''',
    "web/format.ts": '''// Formatting helpers without intentional findings.
export function formatCurrency(value: number, currency = "EUR"): string {
  return new Intl.NumberFormat("nl-NL", {
    style: "currency",
    currency,
  }).format(value);
}

export function formatDate(value: Date): string {
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function clampPercentage(value: number): number {
  return Math.max(0, Math.min(100, value));
}

export function pluralize(count: number, singular: string, plural: string): string {
  return count === 1 ? singular : plural;
}
''',
}


def write_fixture(root: Path) -> list[Path]:
    written: list[Path] = []
    for rel, content in FIXTURE_FILES.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        written.append(target)
    return written


def fixture_baseline_tokens(root: Path) -> tuple[int, str, float, int]:
    """Tokens an agent would load if it read every fixture source file."""
    parts: list[str] = []
    files = sorted(
        p for p in root.rglob("*")
        if p.is_file() and p.suffix.lower() in {".py", ".ts", ".js", ".md"}
    )
    read_start = time.perf_counter()
    raw_bytes = 0
    for path in files:
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        raw_bytes += len(text.encode("utf-8"))
        parts.append(f"--- {rel} ---\n{text}")
    read_ms = (time.perf_counter() - read_start) * 1000.0
    combined = "\n".join(parts)
    tokens, method = tc_output.estimate_tokens(combined)
    return tokens, method, read_ms, len(files)


def run_scenario(
    name: str,
    args: list[str],
    *,
    runs: int,
    fixture: Path,
    baseline_tokens: int,
    token_method: str,
    max_chars: int,
    max_items: int,
) -> dict[str, Any]:
    cmd = [
        sys.executable, str(ROOT / "improve.py"), "--json",
        "--max-items", str(max_items), "--max-chars", str(max_chars),
        *args,
    ]
    # Replace {fixture} placeholders in args
    cmd = [str(fixture) if part == "{fixture}" else part for part in cmd]
    times: list[float] = []
    last_env: dict[str, Any] | None = None
    last_stdout = ""
    last_rc = 1
    for _ in range(max(1, runs)):
        start = time.perf_counter()
        proc = subprocess.run(  # nosec - benchmark harness runs a fixed local script argv
            cmd,
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=300,
        )
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        times.append(elapsed_ms)
        last_rc = proc.returncode
        last_stdout = proc.stdout.strip()
        try:
            parsed = json.loads(last_stdout)
            if isinstance(parsed, dict):
                last_env = parsed
        except (json.JSONDecodeError, ValueError):
            last_env = None
    envelope = last_env or {}
    tool_tokens, method = tc_output.estimate_tokens(last_stdout)
    reduced = 0.0
    if baseline_tokens > 0:
        reduced = round((baseline_tokens - tool_tokens) / baseline_tokens * 100.0, 1)
    return {
        "name": name,
        "command": " ".join(
            part if part != str(ROOT / "improve.py") else "improve.py" for part in cmd
        ),
        "runs": max(1, runs),
        "exit_code": last_rc,
        "schema": envelope.get("schema"),
        "status": envelope.get("status"),
        "tool_time_ms_median": round(statistics.median(times), 1),
        "tool_time_ms_min": round(min(times), 1),
        "tool_time_ms_max": round(max(times), 1),
        "tool_tokens": tool_tokens,
        "token_method": method,
        "baseline_tokens": baseline_tokens,
        "baseline_token_reduction_percent": reduced,
        "findings_total": envelope.get("meta", {}).get("findings_total", 0),
        "envelope_chars": len(last_stdout),
        "truncated": bool(envelope.get("meta", {}).get("truncated", False)),
        "within_budget": len(last_stdout) <= max_chars + 200,
    }


SCENARIOS: list[tuple[str, list[str]]] = [
    ("security_scan", ["--security-scan", "{fixture}"]),
    ("todo_tracker", ["--todo-tracker", "{fixture}"]),
    ("complexity", ["--complexity", "{fixture}"]),
    ("core_scan", ["--core-scan", "{fixture}"]),
]


def run_benchmark(
    *,
    runs: int = 3,
    max_chars: int = tc_output.DEFAULT_MAX_CHARS,
    max_items: int = tc_output.DEFAULT_MAX_ITEMS,
    scenario_names: list[str] | None = None,
) -> dict[str, Any]:
    selected = SCENARIOS
    if scenario_names:
        wanted = {name for name in scenario_names}
        selected = [(name, args) for name, args in SCENARIOS if name in wanted]
        if not selected:
            raise ValueError(f"Unknown benchmark scenario(s): {', '.join(sorted(wanted))}")
    with tempfile.TemporaryDirectory(prefix="toolcase-bench-") as tmp:
        fixture = Path(tmp)
        write_fixture(fixture)
        baseline, token_method, read_ms, file_count = fixture_baseline_tokens(fixture)
        scenarios = [
            run_scenario(
                name,
                args,
                runs=runs,
                fixture=fixture,
                baseline_tokens=baseline,
                token_method=token_method,
                max_chars=max_chars,
                max_items=max_items,
            )
            for name, args in selected
        ]
    tool_token_total = sum(item["tool_tokens"] for item in scenarios)
    baseline_total = baseline * len(scenarios)
    return {
        "schema": BENCHMARK_SCHEMA,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "platform": {
            "python": platform.python_version(),
            "os": platform.platform(),
        },
        "method": {
            "token_estimator": token_method,
            "baseline": "concatenated fixture source files an agent would read without ToolCase",
            "tool_tokens": "stdout size of one compact toolcase.result/v1 envelope",
            "time": "wall-clock local subprocess time; LLM inference time is not measured",
            "runs_per_scenario": max(1, runs),
            "max_chars": max_chars,
            "max_items": max_items,
        },
        "fixture": {
            "files": file_count,
            "baseline_tokens_per_task": baseline,
            "baseline_read_ms": round(read_ms, 2),
        },
        "scenarios": scenarios,
        "totals": {
            "scenarios": len(scenarios),
            "baseline_tokens_all_scenarios": baseline_total,
            "tool_tokens_all_scenarios": tool_token_total,
            "token_reduction_percent": (
                round((baseline_total - tool_token_total) / baseline_total * 100.0, 1)
                if baseline_total > 0 else 0.0
            ),
            "tool_time_ms_sum": round(
                sum(item["tool_time_ms_median"] for item in scenarios), 1
            ),
        },
        "limitations": [
            "LLM inference latency and provider cost are not measured.",
            "Baseline token count is a fixed proxy: reading all fixture source files.",
            "Results depend on fixture size and the chosen max-items/max-chars budget.",
        ],
    }


def format_table(result: dict[str, Any]) -> str:
    lines = [
        f"ToolCase benchmark {result['schema']}  ({result['generated_at']})",
        f"Fixture: {result['fixture']['files']} files, "
        f"{result['fixture']['baseline_tokens_per_task']} baseline tokens/task",
        "",
        f"{'scenario':<14} {'time ms':>9} {'tool tok':>9} {'base tok':>9} "
        f"{'saved %':>8} {'findings':>8} {'status':<8}",
        "-" * 74,
    ]
    for item in result["scenarios"]:
        lines.append(
            f"{item['name']:<14} {item['tool_time_ms_median']:>9.1f} "
            f"{item['tool_tokens']:>9} {item['baseline_tokens']:>9} "
            f"{item['baseline_token_reduction_percent']:>7.1f}% "
            f"{item['findings_total']:>8} {str(item['status']):<8}"
        )
    totals = result["totals"]
    lines.extend([
        "-" * 74,
        f"{'total':<14} {totals['tool_time_ms_sum']:>9.1f} "
        f"{totals['tool_tokens_all_scenarios']:>9} "
        f"{totals['baseline_tokens_all_scenarios']:>9} "
        f"{totals['token_reduction_percent']:>7.1f}%",
        "",
        "Not measured: LLM inference time and provider cost.",
    ])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ToolCase reproducible benchmark")
    parser.add_argument("--runs", type=int, default=3, help="Runs per scenario (default: 3)")
    parser.add_argument("--max-items", type=int, default=tc_output.DEFAULT_MAX_ITEMS)
    parser.add_argument("--max-chars", type=int, default=tc_output.DEFAULT_MAX_CHARS)
    parser.add_argument(
        "--scenario", action="append", default=None,
        help="Run only this scenario (repeatable): security_scan, todo_tracker, complexity, core_scan",
    )
    parser.add_argument("--json", action="store_true", help="Print JSON result only")
    parser.add_argument("--output", metavar="FILE", help="Write JSON result to FILE")
    args = parser.parse_args(argv)
    result = run_benchmark(
        runs=args.runs,
        max_items=args.max_items,
        max_chars=args.max_chars,
        scenario_names=args.scenario,
    )
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(format_table(result))
        if args.output:
            print(f"\nJSON written to {args.output}")
    return 0 if all(item["schema"] == tc_output.SCHEMA for item in result["scenarios"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
