"""ToolCase registry helpers shared by the selector and MCP server.

The canonical tool list lives in ``tools_config.json`` (63 tools).  This module
keeps path resolution and name normalisation in one place so selection and MCP
exposure always describe the same registry.
"""

from __future__ import annotations

import json
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any


def tool_root() -> Path:
    """Directory containing the ToolCase scripts (repo root or site-packages)."""
    return Path(__file__).resolve().parent.parent


def data_file(filename: str) -> Path:
    """Find a ToolCase data file in the source tree or installed wheel data."""
    local = tool_root() / filename
    if local.exists():
        return local
    for base in (Path(sys.prefix), Path(sys.base_prefix)):
        candidate = base / "share" / "toolcase" / filename
        if candidate.exists():
            return candidate
    return local


@lru_cache(maxsize=4)
def load_tools_config(path: str | None = None) -> dict[str, Any]:
    """Load and cache ``tools_config.json``."""
    cfg_path = Path(path) if path else data_file("tools_config.json")
    return json.loads(cfg_path.read_text(encoding="utf-8"))


def mcp_name_for(tool_name: str) -> str:
    """Stable MCP-safe identifier for a registry script name."""
    normalized = tool_name.replace("\\", "/")
    if normalized.startswith("apk_reverse_suite/"):
        return "apk_reverse"
    stem = Path(normalized).name
    if stem.endswith(".py"):
        stem = stem[:-3]
    name = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_").lower()
    return name or "tool"


def _plugin_entries(existing: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Entries from installed ToolCase plugins; never shadows a built-in tool."""
    try:
        from .plugins import loaded_plugins
        loaded = loaded_plugins()
    except Exception:  # a broken plugin layer must never hide built-in tools
        return []
    seen_names = {str(entry.get("name", "")) for entry in existing}
    seen_mcp = {str(entry.get("mcp_name", "")) for entry in existing}
    extras: list[dict[str, Any]] = []
    for entry in loaded.entries:
        name = str(entry.get("name", ""))
        mcp_name = str(entry.get("mcp_name") or mcp_name_for(name))
        if not name or name in seen_names or mcp_name in seen_mcp:
            continue
        plugin_entry = dict(entry)
        plugin_entry["mcp_name"] = mcp_name
        plugin_entry["category_name"] = str(entry.get("category") or "Plugin")
        seen_names.add(name)
        seen_mcp.add(mcp_name)
        extras.append(plugin_entry)
    return extras


def tool_entries(path: str | None = None) -> list[dict[str, Any]]:
    """Return registry entries with category, MCP name and risk metadata added.

    With the default configuration, tools contributed by installed plugins
    (entry point group ``toolcase.tools``) are appended after the built-in
    tools.  Plugin entries never replace or shadow a built-in entry.
    """
    cfg = load_tools_config(path)
    category_by_tool: dict[str, str] = {}
    for cat in cfg.get("categories", []):
        for tool_name in cat.get("tools", []):
            category_by_tool[tool_name] = cat.get("name", cat.get("id", ""))

    entries: list[dict[str, Any]] = []
    for raw in cfg.get("tools", []):
        entry = dict(raw)
        entry["mcp_name"] = mcp_name_for(entry.get("name", ""))
        entry["category_name"] = category_by_tool.get(entry.get("name", ""), "")
        entries.append(entry)
    if path is None:
        entries.extend(_plugin_entries(entries))
    return entries
