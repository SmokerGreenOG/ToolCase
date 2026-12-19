"""Optional third-party plugin discovery for ToolCase.

ToolCase stays self-contained: nothing here is required to use the 63
built-in tools.  A plugin is a separately installed Python distribution that
advertises the entry point group ``toolcase.tools`` and implements a tiny,
versioned interface::

    PLUGIN_API_VERSION = 1            # required, must equal PLUGIN_API_VERSION

    def tool_entries() -> list[dict]  # registry-style tool definitions
    def build_command(tool_name, arguments) -> list[str]

``tool_entries()`` returns plain JSON-serialisable dicts with the same shape
as entries in ``tools_config.json`` plus a ``params`` list (schema fields
``name``, ``type``, ``description``, ``required``, ``enum``, ``minimum``,
``maximum``, ``item_type``).  ``build_command`` returns an argv list whose
first item is the plugin's own script path; the MCP server prepends the
current interpreter and never uses a shell.

Plugins are discovered at runtime; a broken plugin is skipped with an issue
entry and never prevents ToolCase from starting or serving its built-in
tools.  ToolCase never installs plugins by itself.

Plugin imports execute third-party code with the current user's privileges.
The optional allowlist in ``TOOLCASE_TRUSTED_PLUGINS`` (comma-separated entry
point names) restricts discovery to those plugins; untrusted entry points are
skipped with a ``PLUGIN_NOT_TRUSTED`` issue *before* ``entry_point.load()`` is
called.  When the variable is unset or empty, all discovered plugins are
loaded (backwards-compatible default).
"""
from __future__ import annotations

import importlib
import importlib.metadata
import os
from dataclasses import dataclass, field
from typing import Any, Iterable

PLUGIN_ENTRY_POINT_GROUP = "toolcase.tools"
PLUGIN_API_VERSION = 1
PLUGIN_SCRIPT_PREFIX = "plugin:"
ENV_TRUSTED_PLUGINS = "TOOLCASE_TRUSTED_PLUGINS"
_PARAM_TYPES = ("string", "integer", "boolean", "array")


@dataclass
class LoadedPlugin:
    """One validated plugin module and its tool entries."""

    distribution: str
    name: str
    version: str
    module_name: str
    module: Any
    entries: list[dict[str, Any]] = field(default_factory=list)

    def build_command(self, tool_name: str, arguments: dict[str, Any]) -> list[str]:
        argv = self.module.build_command(tool_name, dict(arguments or {}))
        if not isinstance(argv, (list, tuple)) or not argv or not all(isinstance(x, str) for x in argv):
            raise ValueError(f"plugin {self.name}: build_command() must return a non-empty list of strings")
        return list(argv)


@dataclass
class PluginLoadResult:
    plugins: list[LoadedPlugin] = field(default_factory=list)
    issues: list[dict[str, str]] = field(default_factory=list)

    @property
    def entries(self) -> list[dict[str, Any]]:
        return [entry for plugin in self.plugins for entry in plugin.entries]


def _issue(code: str, message: str, *, plugin: str = "", distribution: str = "") -> dict[str, str]:
    return {
        "code": code,
        "severity": "warning",
        "plugin": plugin,
        "distribution": distribution,
        "message": message,
    }


def _entry_points() -> Iterable[Any]:
    try:
        discovered = importlib.metadata.entry_points()
    except Exception:
        return []
    if hasattr(discovered, "select"):
        return list(discovered.select(group=PLUGIN_ENTRY_POINT_GROUP))
    return list(discovered.get(PLUGIN_ENTRY_POINT_GROUP, []))


def _distribution_name(entry_point: Any) -> str:
    dist = getattr(entry_point, "dist", None)
    if dist is not None:
        try:
            name = dist.metadata["Name"]
            if name:
                return str(name)
        except Exception:
            pass
        name = getattr(dist, "name", None)
        if name:
            return str(name)
    value = getattr(entry_point, "value", "") or ""
    module_name = value.split(":", 1)[0] if isinstance(value, str) else ""
    return module_name or "unknown"


def _distribution_version(entry_point: Any) -> str:
    dist = getattr(entry_point, "dist", None)
    version = getattr(dist, "version", None) if dist is not None else None
    return str(version) if version else "0"


def _validate_param(raw: Any, *, entry_name: str) -> tuple[dict[str, Any] | None, str | None]:
    if not isinstance(raw, dict):
        return None, "param must be an object"
    name = raw.get("name")
    if not isinstance(name, str) or not name.strip():
        return None, "param needs a non-empty string 'name'"
    ptype = raw.get("type", "string")
    if ptype not in _PARAM_TYPES:
        return None, f"param '{name}' has unsupported type {ptype!r}"
    param: dict[str, Any] = {
        "name": name.strip(),
        "type": ptype,
        "description": str(raw.get("description", "")),
        "required": bool(raw.get("required", False)),
        "item_type": str(raw.get("item_type", "string")),
    }
    enum = raw.get("enum")
    if enum is not None:
        if not isinstance(enum, (list, tuple)) or not all(isinstance(x, str) for x in enum):
            return None, f"param '{name}' enum must be a list of strings"
        param["enum"] = [str(x) for x in enum]
    for bound in ("minimum", "maximum"):
        value = raw.get(bound)
        if value is not None:
            if isinstance(value, bool) or not isinstance(value, int):
                return None, f"param '{name}' {bound} must be an integer"
            param[bound] = value
    return param, None


def _validate_entry(raw: Any, *, plugin: LoadedPlugin) -> tuple[dict[str, Any] | None, str | None]:
    if not isinstance(raw, dict):
        return None, "tool entry must be an object"
    name = raw.get("name")
    if not isinstance(name, str) or not name.strip():
        return None, "tool entry needs a non-empty string 'name'"
    name = name.strip()
    description = raw.get("description", "")
    if not isinstance(description, str) or not description.strip():
        return None, f"tool '{name}' needs a description"
    raw_params = raw.get("params", [])
    if raw_params is None:
        raw_params = []
    if not isinstance(raw_params, (list, tuple)):
        return None, f"tool '{name}' params must be a list"
    params: list[dict[str, Any]] = []
    seen_params: set[str] = set()
    for raw_param in raw_params:
        param, problem = _validate_param(raw_param, entry_name=name)
        if problem or param is None:
            return None, f"tool '{name}': {problem}"
        if param["name"] in seen_params:
            return None, f"tool '{name}': duplicate param '{param['name']}'"
        seen_params.add(param["name"])
        params.append(param)
    tags = raw.get("tags", [])
    if not isinstance(tags, (list, tuple)):
        tags = []
    timeout = raw.get("timeout", 120)
    if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout <= 0:
        timeout = 120
    entry: dict[str, Any] = {
        "name": name,
        "mcp_name": str(raw.get("mcp_name") or name),
        "description": description.strip(),
        "type": "plugin",
        "tool_type": "plugin",
        "category": str(raw.get("category") or "Plugin"),
        "risk": str(raw.get("risk") or "Medium"),
        "read_only": bool(raw.get("read_only", False)),
        "needs_approval": bool(raw.get("needs_approval", False)),
        "timeout": timeout,
        "tags": [str(tag) for tag in tags],
        "params": params,
        "plugin": plugin.name,
        "plugin_version": plugin.version,
    }
    if raw.get("approval_reason"):
        entry["approval_reason"] = str(raw["approval_reason"])
    return entry, None


def _parse_trusted_names(value: str | Iterable[str] | None) -> set[str] | None:
    """Normalise a trusted-plugin allowlist.

    ``None`` means "use the environment" (unset or blank -> no allowlist).
    An explicitly passed empty iterable is an allowlist that trusts nothing.
    """
    if value is None:
        raw = os.environ.get(ENV_TRUSTED_PLUGINS)
        if raw is None:
            return None
        names = {part.strip().casefold() for part in raw.split(",") if part.strip()}
        return names or None
    if isinstance(value, str):
        parts = value.split(",")
    else:
        parts = [str(part) for part in value]
    return {part.strip().casefold() for part in parts if part.strip()}


def load_plugins(
    entry_points: Iterable[Any] | None = None,
    *,
    trusted_plugins: Iterable[str] | str | None = None,
) -> PluginLoadResult:
    """Load and validate plugins from ``entry_points`` (or real discovery).

    When ``trusted_plugins`` is given, only entry points whose names are in
    that allowlist are imported.  When it is omitted, the optional
    ``TOOLCASE_TRUSTED_PLUGINS`` environment variable is used; if that is
    unset or empty, every discovered plugin is loaded as before.
    """
    trusted = _parse_trusted_names(trusted_plugins)
    candidates = list(entry_points) if entry_points is not None else list(_entry_points())
    result = PluginLoadResult()
    seen_names: set[str] = set()
    seen_mcp: set[str] = set()
    ordered = sorted(
        candidates,
        key=lambda ep: (str(getattr(ep, "name", "")), str(getattr(ep, "value", ""))),
    )
    for entry_point in ordered:
        plugin_label = str(getattr(entry_point, "name", "") or "plugin")
        distribution = _distribution_name(entry_point)
        if trusted is not None and plugin_label.casefold() not in trusted:
            result.issues.append(
                _issue(
                    "PLUGIN_NOT_TRUSTED",
                    f"plugin '{plugin_label}' is not in the trusted plugins list "
                    f"({ENV_TRUSTED_PLUGINS}); skipped without loading",
                    plugin=plugin_label,
                    distribution=distribution,
                )
            )
            continue
        try:
            module = entry_point.load()
        except Exception as exc:
            result.issues.append(
                _issue(
                    "PLUGIN_LOAD_FAILED",
                    f"plugin '{plugin_label}' could not be loaded: {type(exc).__name__}: {exc}",
                    plugin=plugin_label,
                    distribution=distribution,
                )
            )
            continue
        api_version = getattr(module, "PLUGIN_API_VERSION", None)
        if api_version != PLUGIN_API_VERSION:
            result.issues.append(
                _issue(
                    "PLUGIN_API_VERSION",
                    f"plugin '{plugin_label}' targets plugin API version {api_version!r}; "
                    f"ToolCase supports version {PLUGIN_API_VERSION}",
                    plugin=plugin_label,
                    distribution=distribution,
                )
            )
            continue
        missing = [
            attr
            for attr in ("tool_entries", "build_command")
            if not callable(getattr(module, attr, None))
        ]
        if missing:
            result.issues.append(
                _issue(
                    "PLUGIN_INTERFACE_INCOMPLETE",
                    f"plugin '{plugin_label}' does not implement required callable(s): "
                    + ", ".join(missing),
                    plugin=plugin_label,
                    distribution=distribution,
                )
            )
            continue
        try:
            raw_entries = module.tool_entries()
        except Exception as exc:
            result.issues.append(
                _issue(
                    "PLUGIN_ENTRIES_FAILED",
                    f"plugin '{plugin_label}' tool_entries() raised {type(exc).__name__}: {exc}",
                    plugin=plugin_label,
                    distribution=distribution,
                )
            )
            continue
        if not isinstance(raw_entries, (list, tuple)):
            result.issues.append(
                _issue(
                    "PLUGIN_ENTRIES_FAILED",
                    f"plugin '{plugin_label}' tool_entries() must return a list of tool entries",
                    plugin=plugin_label,
                    distribution=distribution,
                )
            )
            continue
        plugin = LoadedPlugin(
            distribution=distribution,
            name=plugin_label,
            version=_distribution_version(entry_point),
            module_name=str(getattr(entry_point, "value", "") or getattr(module, "__name__", "")),
            module=module,
        )
        for raw_entry in raw_entries:
            entry, problem = _validate_entry(raw_entry, plugin=plugin)
            if problem or entry is None:
                result.issues.append(
                    _issue(
                        "PLUGIN_ENTRY_INVALID",
                        f"plugin '{plugin_label}': {problem}",
                        plugin=plugin_label,
                        distribution=distribution,
                    )
                )
                continue
            if entry["name"] in seen_names or entry["mcp_name"] in seen_mcp:
                result.issues.append(
                    _issue(
                        "PLUGIN_ENTRY_DUPLICATE",
                        f"plugin '{plugin_label}': duplicate tool name '{entry['name']}' skipped",
                        plugin=plugin_label,
                        distribution=distribution,
                    )
                )
                continue
            seen_names.add(entry["name"])
            seen_mcp.add(entry["mcp_name"])
            plugin.entries.append(entry)
        if plugin.entries:
            result.plugins.append(plugin)
    return result


_CACHED: PluginLoadResult | None = None


def loaded_plugins(
    *,
    refresh: bool = False,
    trusted_plugins: Iterable[str] | str | None = None,
) -> PluginLoadResult:
    """Cached plugin discovery for registry and MCP spec building."""
    global _CACHED
    if _CACHED is None or refresh or trusted_plugins is not None:
        if trusted_plugins is None:
            _CACHED = load_plugins()
        else:
            _CACHED = load_plugins(trusted_plugins=trusted_plugins)
    return _CACHED


def plugin_script_id(plugin: LoadedPlugin, entry: dict[str, Any]) -> str:
    """Stable ToolCase-internal script id for a plugin tool."""
    return f"{PLUGIN_SCRIPT_PREFIX}{plugin.name}:{entry['name']}"
