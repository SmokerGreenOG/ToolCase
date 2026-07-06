"""Generate searchable API documentation from ToolCase's canonical registry."""

from __future__ import annotations

import ast
import html
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _literal(node: ast.AST | None) -> Any:
    if node is None:
        return None
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError):
        return None


def extract_parameters(script: Path) -> list[dict[str, str]]:
    """Extract argparse declarations without importing or executing a tool."""
    if not script.exists() or script.suffix != ".py":
        return []
    try:
        tree = ast.parse(script.read_text(encoding="utf-8"), filename=str(script))
    except (OSError, SyntaxError, UnicodeDecodeError):
        return []

    parameters: list[dict[str, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if not isinstance(node.func, ast.Attribute) or node.func.attr != "add_argument":
            continue
        names = [value for arg in node.args if isinstance((value := _literal(arg)), str)]
        if not names:
            continue
        kwargs = {keyword.arg: _literal(keyword.value) for keyword in node.keywords if keyword.arg}
        choices = kwargs.get("choices")
        parameters.append(
            {
                "name": ", ".join(names),
                "kind": "option" if any(name.startswith("-") for name in names) else "argument",
                "help": str(kwargs.get("help") or ""),
                "metavar": str(kwargs.get("metavar") or ""),
                "default": "" if kwargs.get("default") is None else str(kwargs["default"]),
                "choices": ", ".join(map(str, choices))
                if isinstance(choices, (list, tuple, set))
                else "",
            }
        )
    return parameters


def _load_registry(config_path: Path) -> dict[str, Any]:
    data = json.loads(config_path.read_text(encoding="utf-8"))
    if not isinstance(data.get("tools"), list):
        raise ValueError("tools_config.json has no tools list")
    return data


def _category_map(data: dict[str, Any]) -> dict[str, str]:
    categories: dict[str, str] = {}
    for category in data.get("categories", []):
        for tool in category.get("tools", []):
            categories.setdefault(tool, category.get("name", "Uncategorized"))
    return categories


def _tool_records(config_path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    data = _load_registry(config_path)
    root = config_path.parent
    categories = _category_map(data)
    records: list[dict[str, Any]] = []
    for tool in data["tools"]:
        record = dict(tool)
        name = str(record.get("name", ""))
        record["category"] = categories.get(name, "Uncategorized")
        record["parameters"] = extract_parameters(root / name)
        records.append(record)
    return data, records


def _md(value: object) -> str:
    return str(value or "").replace("|", "\\|").replace("\n", " ")


def render_markdown(config_path: Path) -> str:
    """Render the registry as deterministic Markdown API documentation."""
    data, records = _tool_records(config_path)
    version = data.get("__meta", {}).get("version", "unknown")
    lines = [
        "# ToolCase API Reference",
        "",
        f"> Generated from `tools_config.json` for ToolCase {version}.",
        "> Regenerate with `python improve.py --generate-docs docs/API.md`.",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        "",
        "## Tool index",
        "",
        "| Tool | Category | Type | Risk |",
        "|---|---|---|---|",
    ]
    for tool in records:
        anchor = str(tool.get("name", "")).lower().replace(".", "").replace("/", "")
        lines.append(
            f"| [{_md(tool.get('name'))}](#{anchor}) | {_md(tool.get('category'))} | "
            f"{_md(tool.get('type'))} | {_md(tool.get('risk'))} |"
        )

    for tool in records:
        lines.extend(
            [
                "",
                f"## {tool.get('name', 'Unnamed tool')}",
                "",
                str(tool.get("description", "No description.")),
                "",
                f"- Category: {tool.get('category', 'Uncategorized')}",
                f"- Type: {tool.get('type', 'Unknown')}",
                f"- Risk: {tool.get('risk', 'Unknown')}",
                f"- Read-only: {'yes' if tool.get('read_only') else 'no'}",
                f"- Approval required: {'yes' if tool.get('needs_approval') else 'no'}",
                "",
                "Example:",
                "",
                "```console",
                str(tool.get("command", "")),
                "```",
                "",
            ]
        )
        parameters = tool.get("parameters", [])
        if not parameters:
            lines.append("No argparse parameters were detected.")
            continue
        lines.extend(
            [
                "| Parameter | Kind | Metavar | Choices | Default | Description |",
                "|---|---|---|---|---|---|",
            ]
        )
        for parameter in parameters:
            lines.append(
                "| {name} | {kind} | {metavar} | {choices} | {default} | {help} |".format(
                    **{key: _md(value) for key, value in parameter.items()}
                )
            )
    return "\n".join(lines) + "\n"


def render_html(config_path: Path) -> str:
    """Render a standalone searchable HTML reference."""
    data, records = _tool_records(config_path)
    version = html.escape(str(data.get("__meta", {}).get("version", "unknown")))
    cards: list[str] = []
    for tool in records:
        params = "".join(
            "<tr><td><code>{}</code></td><td>{}</td><td>{}</td></tr>".format(
                html.escape(parameter["name"]),
                html.escape(parameter["kind"]),
                html.escape(parameter["help"]),
            )
            for parameter in tool.get("parameters", [])
        )
        if not params:
            params = '<tr><td colspan="3">No argparse parameters detected.</td></tr>'
        searchable = " ".join(
            map(str, [tool.get("name"), tool.get("category"), tool.get("description"), tool.get("tags")])
        ).lower()
        cards.append(
            f'<article class="tool" data-search="{html.escape(searchable)}">'
            f"<h2>{html.escape(str(tool.get('name', 'Unnamed tool')))}</h2>"
            f"<p>{html.escape(str(tool.get('description', '')))}</p>"
            f"<p class=meta>{html.escape(str(tool.get('category')))} · "
            f"{html.escape(str(tool.get('type')))} · risk {html.escape(str(tool.get('risk')))}</p>"
            f"<pre><code>{html.escape(str(tool.get('command', '')))}</code></pre>"
            f"<table><thead><tr><th>Parameter</th><th>Kind</th><th>Description</th></tr></thead>"
            f"<tbody>{params}</tbody></table></article>"
        )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>ToolCase {version} API Reference</title>
<style>body{{font:16px system-ui;max-width:1100px;margin:auto;padding:2rem;background:#0b1020;color:#e8ecf3}}
input{{width:100%;padding:.8rem;font:inherit}}.tool{{margin:1.2rem 0;padding:1rem;background:#151d31;border-radius:10px}}
.meta{{color:#9fb0cc}}table{{width:100%;border-collapse:collapse}}th,td{{text-align:left;padding:.45rem;border-bottom:1px solid #334}}
pre{{overflow:auto;background:#090d18;padding:.8rem;border-radius:6px}}a{{color:#8cc8ff}}</style></head>
<body><h1>ToolCase {version} API Reference</h1><p>{len(records)} registered tools.</p>
<label for="search">Filter tools</label><input id="search" type="search" placeholder="Name, category, tag, description">
<main>{''.join(cards)}</main><script>
const input=document.querySelector('#search');const tools=[...document.querySelectorAll('.tool')];
input.addEventListener('input',()=>{{const q=input.value.toLowerCase().trim();tools.forEach(t=>t.hidden=!t.dataset.search.includes(q));}});
</script></body></html>"""


def generate_docs(config_path: Path, output: Path, output_format: str = "markdown") -> list[Path]:
    """Generate Markdown, HTML, or both and return the written paths."""
    output_format = output_format.lower()
    if output_format not in {"markdown", "html", "both"}:
        raise ValueError("output_format must be markdown, html, or both")
    output.parent.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    if output_format in {"markdown", "both"}:
        markdown_path = output if output.suffix.lower() == ".md" else output.with_suffix(".md")
        markdown_path.write_text(render_markdown(config_path), encoding="utf-8")
        written.append(markdown_path)
    if output_format in {"html", "both"}:
        html_path = output if output.suffix.lower() == ".html" else output.with_suffix(".html")
        html_path.write_text(render_html(config_path), encoding="utf-8")
        written.append(html_path)
    return written
