"""Tests for generated API documentation and Windows-safe console output."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from toolcase_core.docs_generator import extract_parameters, generate_docs


ROOT = Path(__file__).parent.parent


def test_extract_parameters_without_executing_tool(tmp_path: Path) -> None:
    script = tmp_path / "sample.py"
    script.write_text(
        "import argparse\n"
        "p = argparse.ArgumentParser()\n"
        "p.add_argument('target', help='Target path')\n"
        "p.add_argument('--mode', choices=['safe', 'full'], default='safe', help='Mode')\n",
        encoding="utf-8",
    )

    parameters = extract_parameters(script)

    assert [item["name"] for item in parameters] == ["target", "--mode"]
    assert parameters[1]["choices"] == "safe, full"
    assert parameters[1]["default"] == "safe"


def test_generate_markdown_and_html(tmp_path: Path) -> None:
    output = tmp_path / "API.md"

    written = generate_docs(ROOT / "tools_config.json", output, "both")

    assert written == [output, output.with_suffix(".html")]
    assert "# ToolCase API Reference" in output.read_text(encoding="utf-8")
    html = output.with_suffix(".html").read_text(encoding="utf-8")
    assert 'id="search"' in html
    assert "improve.py" in html


def test_self_improve_help_survives_cp1252_environment() -> None:
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "cp1252"

    result = subprocess.run(
        [sys.executable, str(ROOT / "self_improve_loop.py"), "--help"],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )

    assert result.returncode == 0, result.stderr.decode("utf-8", errors="replace")
