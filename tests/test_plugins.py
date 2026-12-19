"""Tests for the optional ToolCase plugin interface (5.7.0).

Plugins are discovered through the ``toolcase.tools`` entry point group.  No
plugin has to be installed to run these tests: entry points are injected and
the import-time MCP specs are rebuilt after patching ``plugins.loaded_plugins``.
Tests that assert built-in counts run against an empty ``PluginLoadResult`` so
they also pass when a real plugin distribution is installed.
"""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import pytest

from toolcase_core import mcp_server, mcp_specs, plugins, registry
from toolcase_core.mcp_server import ToolCaseMcpServer
from toolcase_core.output import SCHEMA
from toolcase_core.plugins import LoadedPlugin, PluginLoadResult

FAKE_PLUGIN = "fakeplug"
FAKE_SCRIPT = "fake_plugin.py"
# Only used as a path root for command building; subprocess.run is patched.
FAKE_ROOT = Path("fake_toolcase_root")
_MISSING = object()


class FakeDist:
    def __init__(self, name="toolcase-fake-plugin", version="1.2.3"):
        self.metadata = {"Name": name}
        self.name = name
        self.version = version


class FakeEntryPoint:
    def __init__(self, name, module=None, *, value=None, dist=None, error=None):
        self.name = name
        self.value = value if value is not None else f"fake_{name}_module:entry"
        self.dist = dist if dist is not None else FakeDist()
        self._module = module
        self._error = error
        self.load_calls = 0

    def load(self):
        self.load_calls += 1
        if self._error is not None:
            raise self._error
        return self._module


def _fake_build_command(tool_name, arguments):
    argv = [FAKE_SCRIPT, "--tool", tool_name]
    for key in sorted(arguments):
        argv.extend(["--arg", f"{key}={arguments[key]}"])
    return argv


def make_module(
    entries=None,
    *,
    api_version=1,
    build_command=None,
    include_tool_entries=True,
    include_build_command=True,
    tool_entries=None,
):
    module = types.ModuleType("fake_toolcase_plugin")
    if api_version is not _MISSING:
        module.PLUGIN_API_VERSION = api_version
    if include_tool_entries:
        if tool_entries is not None:
            module.tool_entries = tool_entries
        else:
            module.tool_entries = lambda: list(entries or [])
    if include_build_command:
        module.build_command = build_command or _fake_build_command
    return module


def make_ep(
    name="fakeplug",
    entries=None,
    *,
    value=None,
    module=None,
    dist_name="toolcase-fake",
    version="1.2.3",
    **module_kwargs,
):
    if module is None:
        module = make_module(entries if entries is not None else [], **module_kwargs)
    return FakeEntryPoint(
        name, module, value=value, dist=FakeDist(dist_name, version)
    )


def _fake_entries():
    return [
        {
            "name": "fake_ping",
            "description": "Fake plugin ping with no parameters.",
            "category": "FakePlug",
            "risk": "Low",
            "read_only": True,
            "tags": ["fake", "plugin"],
            "timeout": 30,
            "params": [],
        },
        {
            "name": "fake_read",
            "description": "Fake read-only plugin analysis tool.",
            "category": "FakePlug",
            "risk": "Low",
            "read_only": True,
            "tags": ["fake", "plugin"],
            "timeout": 90,
            "params": [
                {
                    "name": "target",
                    "type": "string",
                    "description": "Target path.",
                    "required": True,
                },
                {
                    "name": "detail",
                    "type": "string",
                    "description": "Detail level.",
                    "enum": ["summary", "full"],
                },
                {
                    "name": "limit",
                    "type": "integer",
                    "description": "Maximum findings.",
                    "minimum": 1,
                    "maximum": 50,
                },
                {
                    "name": "strict",
                    "type": "boolean",
                    "description": "Strict mode.",
                },
                {
                    "name": "categories",
                    "type": "array",
                    "item_type": "string",
                    "description": "Categories to include.",
                },
            ],
        },
        {
            "name": "fake_write",
            "description": "Fake plugin tool that writes a baseline file.",
            "category": "FakePlug",
            "risk": "Medium",
            "read_only": False,
            "needs_approval": True,
            "approval_reason": "Writes inside the project.",
            "tags": ["fake", "plugin", "write"],
            "timeout": 45,
            "params": [
                {
                    "name": "target",
                    "type": "string",
                    "description": "Project directory.",
                    "required": True,
                },
            ],
        },
    ]


def fake_plugin_result(*, entries=None, name=FAKE_PLUGIN, dist_name="toolcase-fake", version="1.2.3"):
    ep = make_ep(
        name,
        entries if entries is not None else _fake_entries(),
        dist_name=dist_name,
        version=version,
    )
    result = plugins.load_plugins([ep])
    assert result.issues == []
    return result


@pytest.fixture
def plugin_env(monkeypatch):
    """Install a PluginLoadResult and rebuild the import-time MCP specs."""

    def install(result):
        monkeypatch.setattr(plugins, "_CACHED", None)

        def _loaded_plugins(*, refresh=False):
            return result

        monkeypatch.setattr(plugins, "loaded_plugins", _loaded_plugins)
        specs = mcp_specs._build_specs()
        monkeypatch.setattr(mcp_specs, "SPECS", specs)
        monkeypatch.setattr(
            mcp_specs,
            "SCRIPT_TO_MCP",
            {spec.script: spec.mcp_name for spec in specs.values()},
        )
        return specs

    return install


class _CompletedProcess:
    def __init__(self, stdout="", stderr="", returncode=0):
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode


def _fake_envelope(tool="fake_ping", **overrides):
    envelope = {
        "schema": SCHEMA,
        "tool": tool,
        "status": "ok",
        "exit_code": 0,
        "summary": f"{tool}: ok",
        "findings": [],
        "data": {"pong": True},
        "meta": {
            "findings_total": 0,
            "findings_returned": 0,
            "truncated": False,
            "plugin": FAKE_PLUGIN,
        },
    }
    envelope.update(overrides)
    return envelope


def _init_message(msg_id=1, version="2025-06-18"):
    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "method": "initialize",
        "params": {
            "protocolVersion": version,
            "capabilities": {},
            "clientInfo": {"name": "pytest", "version": "1.0"},
        },
    }


# ---------------------------------------------------------------------------
# 1. Loading a valid plugin
# ---------------------------------------------------------------------------
def test_load_plugins_valid_module_normalizes_entries_and_defaults():
    full_entry = {
        "name": "fake_read",
        "mcp_name": "fake_read_custom",
        "description": "  Read-only plugin tool.  ",
        "category": "FakePlug",
        "risk": "Low",
        "read_only": True,
        "needs_approval": False,
        "approval_reason": "n/a",
        "timeout": 90,
        "tags": ["fake", "plugin"],
        "params": [
            {
                "name": "target",
                "type": "string",
                "description": "Target path.",
                "required": True,
            },
            {"name": "detail", "type": "string", "enum": ["summary", "full"]},
            {"name": "limit", "type": "integer", "minimum": 1, "maximum": 50},
            {"name": "categories", "type": "array", "item_type": "string"},
        ],
    }
    minimal_entry = {"name": "fake_min", "description": "Minimal plugin tool."}
    module = make_module([full_entry, minimal_entry])
    ep = FakeEntryPoint(
        FAKE_PLUGIN,
        module,
        value="fake_mod:entry",
        dist=FakeDist("toolcase-fake", "1.2.3"),
    )

    result = plugins.load_plugins([ep])

    assert result.issues == []
    assert len(result.plugins) == 1
    plugin = result.plugins[0]
    assert isinstance(plugin, LoadedPlugin)
    assert plugin.name == FAKE_PLUGIN
    assert plugin.distribution == "toolcase-fake"
    assert plugin.version == "1.2.3"
    assert plugin.module_name == "fake_mod:entry"
    assert plugin.module is module
    assert [entry["name"] for entry in plugin.entries] == ["fake_read", "fake_min"]
    assert result.entries == plugin.entries

    full = plugin.entries[0]
    assert full["mcp_name"] == "fake_read_custom"
    assert full["description"] == "Read-only plugin tool."
    assert full["type"] == full["tool_type"] == "plugin"
    assert full["category"] == "FakePlug"
    assert full["risk"] == "Low"
    assert full["read_only"] is True
    assert full["needs_approval"] is False
    assert full["approval_reason"] == "n/a"
    assert full["timeout"] == 90
    assert full["tags"] == ["fake", "plugin"]
    assert full["plugin"] == FAKE_PLUGIN
    assert full["plugin_version"] == "1.2.3"
    assert [p["name"] for p in full["params"]] == [
        "target", "detail", "limit", "categories",
    ]
    assert full["params"][0] == {
        "name": "target",
        "type": "string",
        "description": "Target path.",
        "required": True,
        "item_type": "string",
    }
    assert full["params"][1]["enum"] == ["summary", "full"]
    assert full["params"][1]["required"] is False
    assert full["params"][1]["description"] == ""
    assert full["params"][1]["item_type"] == "string"
    assert full["params"][2]["minimum"] == 1
    assert full["params"][2]["maximum"] == 50
    assert full["params"][3]["item_type"] == "string"
    assert plugins.plugin_script_id(plugin, full) == "plugin:fakeplug:fake_read"

    minimal = plugin.entries[1]
    assert minimal["mcp_name"] == "fake_min"
    assert minimal["type"] == minimal["tool_type"] == "plugin"
    assert minimal["category"] == "Plugin"
    assert minimal["risk"] == "Medium"
    assert minimal["read_only"] is False
    assert minimal["needs_approval"] is False
    assert minimal["timeout"] == 120
    assert minimal["tags"] == []
    assert minimal["params"] == []
    assert minimal["plugin"] == FAKE_PLUGIN
    assert minimal["plugin_version"] == "1.2.3"
    assert "approval_reason" not in minimal


def test_load_plugins_without_entry_points_returns_empty_result():
    result = plugins.load_plugins(entry_points=[])
    assert result.plugins == []
    assert result.issues == []
    assert result.entries == []


def test_load_plugins_entry_timeout_falls_back_to_default():
    entries = [
        {"name": f"timeout_{i}", "description": "Timeout test.", "timeout": timeout}
        for i, timeout in enumerate([0, -5, "30", True, 60])
    ]
    result = plugins.load_plugins([make_ep("timeouts", entries)])
    assert result.issues == []
    assert [entry["timeout"] for entry in result.entries] == [120, 120, 120, 120, 60]


def test_load_plugins_trusted_allowlist_skips_without_loading(monkeypatch):
    trusted = make_ep("trusted", _fake_entries())
    untrusted = make_ep("untrusted", _fake_entries())
    monkeypatch.setenv(plugins.ENV_TRUSTED_PLUGINS, "trusted")

    result = plugins.load_plugins([trusted, untrusted])

    assert [plugin.name for plugin in result.plugins] == ["trusted"]
    assert trusted.load_calls == 1
    assert untrusted.load_calls == 0
    assert [issue["code"] for issue in result.issues] == ["PLUGIN_NOT_TRUSTED"]
    assert result.issues[0]["plugin"] == "untrusted"
    assert "TOOLCASE_TRUSTED_PLUGINS" in result.issues[0]["message"]
    assert all(entry["plugin"] == "trusted" for entry in result.entries)


def test_load_plugins_trusted_allowlist_is_casefolded_and_optional(monkeypatch):
    ep = make_ep("FakePlug", _fake_entries())
    monkeypatch.delenv(plugins.ENV_TRUSTED_PLUGINS, raising=False)
    assert len(plugins.load_plugins([ep]).plugins) == 1

    monkeypatch.setenv(plugins.ENV_TRUSTED_PLUGINS, "  ")
    assert len(plugins.load_plugins([ep]).plugins) == 1

    monkeypatch.setenv(plugins.ENV_TRUSTED_PLUGINS, " other, FAKEPLUG ")
    assert len(plugins.load_plugins([ep]).plugins) == 1

    denied = plugins.load_plugins([ep], trusted_plugins=[])
    assert denied.plugins == []
    assert denied.issues[0]["code"] == "PLUGIN_NOT_TRUSTED"


def test_loaded_plugins_passes_explicit_trusted_allowlist(monkeypatch):
    result = PluginLoadResult()
    calls = []

    def fake_load_plugins(entry_points=None, *, trusted_plugins=None):
        calls.append(trusted_plugins)
        return result

    monkeypatch.setattr(plugins, "_CACHED", None)
    monkeypatch.setattr(plugins, "load_plugins", fake_load_plugins)

    assert plugins.loaded_plugins(trusted_plugins=[]) is result
    assert plugins.loaded_plugins() is result
    assert plugins.loaded_plugins(trusted_plugins="x") is result
    assert calls == [[], "x"]


def test_loaded_plugins_caches_discovery_until_refreshed(monkeypatch):
    calls = []
    result = PluginLoadResult()

    def fake_load_plugins(entry_points=None):
        calls.append(entry_points)
        return result

    monkeypatch.setattr(plugins, "_CACHED", None)
    monkeypatch.setattr(plugins, "load_plugins", fake_load_plugins)

    assert plugins.loaded_plugins() is result
    assert plugins.loaded_plugins() is result
    assert len(calls) == 1
    assert plugins.loaded_plugins(refresh=True) is result
    assert len(calls) == 2


# ---------------------------------------------------------------------------
# 2. Validation failures produce issues, never raise
# ---------------------------------------------------------------------------
def test_load_plugins_reports_load_failure_without_raising():
    ep = FakeEntryPoint(
        "broken",
        error=RuntimeError("boom"),
        dist=FakeDist("toolcase-broken", "0.9"),
    )
    result = plugins.load_plugins([ep])

    assert result.plugins == []
    assert len(result.issues) == 1
    issue = result.issues[0]
    assert issue["code"] == "PLUGIN_LOAD_FAILED"
    assert issue["severity"] == "warning"
    assert issue["plugin"] == "broken"
    assert issue["distribution"] == "toolcase-broken"
    assert "RuntimeError: boom" in issue["message"]


@pytest.mark.parametrize("api_version", [_MISSING, None, 2, "1"])
def test_load_plugins_rejects_missing_or_wrong_api_version(api_version):
    module = make_module(_fake_entries(), api_version=api_version)
    result = plugins.load_plugins([FakeEntryPoint("wrongapi", module)])

    assert result.plugins == []
    assert len(result.issues) == 1
    issue = result.issues[0]
    assert issue["code"] == "PLUGIN_API_VERSION"
    assert issue["plugin"] == "wrongapi"
    assert "ToolCase supports version 1" in issue["message"]


@pytest.mark.parametrize(
    "module_kwargs, missing",
    [
        ({"include_tool_entries": False}, ["tool_entries"]),
        ({"include_build_command": False}, ["build_command"]),
        (
            {"include_tool_entries": False, "include_build_command": False},
            ["tool_entries", "build_command"],
        ),
    ],
)
def test_load_plugins_requires_callable_interface(module_kwargs, missing):
    module = make_module(_fake_entries(), **module_kwargs)
    result = plugins.load_plugins([FakeEntryPoint("incomplete", module)])

    assert result.plugins == []
    assert len(result.issues) == 1
    issue = result.issues[0]
    assert issue["code"] == "PLUGIN_INTERFACE_INCOMPLETE"
    for attr in missing:
        assert attr in issue["message"]


def test_load_plugins_rejects_non_callable_interface_attrs():
    module = make_module(_fake_entries())
    module.tool_entries = "not callable"
    module.build_command = 42
    result = plugins.load_plugins([FakeEntryPoint("incomplete", module)])

    assert result.plugins == []
    assert len(result.issues) == 1
    issue = result.issues[0]
    assert issue["code"] == "PLUGIN_INTERFACE_INCOMPLETE"
    assert "tool_entries" in issue["message"]
    assert "build_command" in issue["message"]


def test_load_plugins_reports_tool_entries_failures():
    def boom():
        raise ValueError("entries exploded")

    raising = make_module(tool_entries=boom)
    result = plugins.load_plugins([FakeEntryPoint("raising", raising)])
    assert result.plugins == []
    issue = result.issues[0]
    assert issue["code"] == "PLUGIN_ENTRIES_FAILED"
    assert "ValueError: entries exploded" in issue["message"]

    non_list = make_module(tool_entries=lambda: {"name": "not-a-list"})
    result = plugins.load_plugins([FakeEntryPoint("nonlist", non_list)])
    assert result.plugins == []
    issue = result.issues[0]
    assert issue["code"] == "PLUGIN_ENTRIES_FAILED"
    assert "must return a list" in issue["message"]


def test_load_plugins_skips_invalid_entries_and_keeps_valid_ones():
    entries = [
        _fake_entries()[0],
        "not-a-dict",
        {"description": "missing name"},
        {"name": "no_desc"},
        {"name": "blank_desc", "description": "   "},
        {"name": "bad_params", "description": "Bad params.", "params": "target"},
        {
            "name": "bad_param_type",
            "description": "Bad param type.",
            "params": [{"name": "x", "type": "float"}],
        },
        {
            "name": "bad_param_obj",
            "description": "Bad param object.",
            "params": ["x"],
        },
        {
            "name": "missing_param_name",
            "description": "Missing param name.",
            "params": [{"type": "string"}],
        },
        {
            "name": "dup_param",
            "description": "Duplicate param.",
            "params": [
                {"name": "target", "type": "string"},
                {"name": "target", "type": "integer"},
            ],
        },
        {
            "name": "bad_enum",
            "description": "Bad enum.",
            "params": [{"name": "mode", "type": "string", "enum": [1, 2]}],
        },
        {
            "name": "bad_min",
            "description": "Bad minimum.",
            "params": [{"name": "n", "type": "integer", "minimum": True}],
        },
        {
            "name": "bad_max",
            "description": "Bad maximum.",
            "params": [{"name": "n", "type": "integer", "maximum": "5"}],
        },
    ]
    result = plugins.load_plugins([make_ep("mixed", entries)])

    assert len(result.plugins) == 1
    plugin = result.plugins[0]
    assert [entry["name"] for entry in plugin.entries] == ["fake_ping"]
    assert len(result.issues) == len(entries) - 1
    assert {issue["code"] for issue in result.issues} == {"PLUGIN_ENTRY_INVALID"}
    assert all(issue["plugin"] == "mixed" for issue in result.issues)
    messages = "\n".join(issue["message"] for issue in result.issues)
    assert "tool entry must be an object" in messages
    assert "needs a non-empty string 'name'" in messages
    assert "needs a description" in messages
    assert "params must be a list" in messages
    assert "param must be an object" in messages
    assert "unsupported type 'float'" in messages
    assert "duplicate param 'target'" in messages
    assert "enum must be a list of strings" in messages
    assert "minimum must be an integer" in messages
    assert "maximum must be an integer" in messages


def test_plugin_with_no_valid_entries_is_not_loaded():
    entries = [
        {"name": "broken_entry", "description": ""},
        {
            "name": "bad_type",
            "description": "Bad type.",
            "params": [{"name": "a", "type": "bogus"}],
        },
    ]
    result = plugins.load_plugins([make_ep("allbad", entries)])

    assert result.plugins == []
    assert result.entries == []
    assert len(result.issues) == 2
    assert {issue["code"] for issue in result.issues} == {"PLUGIN_ENTRY_INVALID"}


def test_load_plugins_rejects_duplicate_names_and_mcp_names():
    alpha_entries = [
        {"name": "dup", "mcp_name": "dup", "description": "First duplicate."},
        {"name": "twice", "description": "First twice."},
        {"name": "twice", "description": "Second twice."},
        {"name": "shared_mcp", "mcp_name": "shared", "description": "Shared mcp."},
    ]
    beta_entries = [
        {"name": "dup", "mcp_name": "dup_beta", "description": "Duplicate name."},
        {"name": "other", "mcp_name": "shared", "description": "Duplicate mcp."},
        {"name": "unique", "description": "Unique tool."},
    ]
    result = plugins.load_plugins(
        [make_ep("alpha", alpha_entries), make_ep("beta", beta_entries)]
    )

    assert [plugin.name for plugin in result.plugins] == ["alpha", "beta"]
    assert [entry["name"] for entry in result.plugins[0].entries] == [
        "dup", "twice", "shared_mcp",
    ]
    assert [entry["name"] for entry in result.plugins[1].entries] == ["unique"]
    assert [issue["code"] for issue in result.issues] == [
        "PLUGIN_ENTRY_DUPLICATE",
        "PLUGIN_ENTRY_DUPLICATE",
        "PLUGIN_ENTRY_DUPLICATE",
    ]
    assert [issue["plugin"] for issue in result.issues] == ["alpha", "beta", "beta"]
    assert "twice" in result.issues[0]["message"]
    assert "dup" in result.issues[1]["message"]
    assert "other" in result.issues[2]["message"]


# ---------------------------------------------------------------------------
# 3. Registry integration
# ---------------------------------------------------------------------------
def test_registry_appends_plugin_entries_and_keeps_builtins(plugin_env):
    plugin_env(PluginLoadResult())
    builtin = registry.tool_entries()
    assert len(builtin) == 63
    assert builtin[0]["name"] == "improve.py"

    result = fake_plugin_result()
    plugin_env(result)

    entries = registry.tool_entries()
    assert entries[: len(builtin)] == builtin
    assert len(entries) == len(builtin) + 3
    plugin_entries = entries[len(builtin):]
    assert [entry["name"] for entry in plugin_entries] == [
        "fake_ping", "fake_read", "fake_write",
    ]
    read_entry = next(e for e in plugin_entries if e["name"] == "fake_read")
    assert read_entry["type"] == "plugin"
    assert read_entry["category"] == "FakePlug"
    assert read_entry["category_name"] == "FakePlug"
    assert read_entry["mcp_name"] == "fake_read"
    assert read_entry["plugin"] == FAKE_PLUGIN
    assert read_entry["plugin_version"] == "1.2.3"
    assert json.loads(json.dumps(entries)) == entries

    explicit = registry.tool_entries(str(registry.data_file("tools_config.json")))
    assert len(explicit) == len(builtin)
    assert all(entry["type"] != "plugin" for entry in explicit)


def test_registry_plugin_entries_never_shadow_builtins(plugin_env):
    entries = [
        {
            "name": "improve.py",
            "description": "Shadows built-in script name.",
            "read_only": True,
        },
        {
            "name": "security_scan.py",
            "mcp_name": "security_scan_custom",
            "description": "Shadows built-in script name with custom mcp name.",
            "read_only": True,
        },
        {
            "name": "custom_tool",
            "mcp_name": "improve",
            "description": "Shadows built-in mcp name.",
            "read_only": True,
        },
        {
            "name": "fake_ok",
            "mcp_name": "fake_ok",
            "description": "Legitimate plugin tool.",
            "read_only": True,
        },
    ]
    result = plugins.load_plugins([make_ep("shadowplug", entries)])
    # load_plugins only de-duplicates within plugin entries; it cannot see built-ins.
    assert len(result.entries) == 4
    plugin_env(result)

    registry_entries = registry.tool_entries()
    builtin_count = len(
        registry.tool_entries(str(registry.data_file("tools_config.json")))
    )
    plugin_names = [
        entry["name"] for entry in registry_entries if entry["type"] == "plugin"
    ]
    assert plugin_names == ["fake_ok"]
    assert len(registry_entries) == builtin_count + 1
    assert sum(1 for e in registry_entries if e["name"] == "improve.py") == 1
    assert sum(1 for e in registry_entries if e["mcp_name"] == "improve") == 1
    assert "custom_tool" not in {e["name"] for e in registry_entries}
    assert "security_scan_custom" not in {e["mcp_name"] for e in registry_entries}

    assert mcp_specs.SPECS["improve"].script == "improve.py"
    assert "fake_ok" in mcp_specs.SPECS
    assert "custom_tool" not in mcp_specs.SPECS


# ---------------------------------------------------------------------------
# 4. MCP specs
# ---------------------------------------------------------------------------
def test_mcp_specs_builtin_baseline_without_plugins(plugin_env):
    plugin_env(PluginLoadResult())
    assert len(mcp_specs.SPECS) == 63
    assert len(mcp_specs.SCRIPT_TO_MCP) == 63
    assert len(mcp_specs.default_exposed_scripts()) == 42
    assert "plugin:" not in "".join(mcp_specs.SCRIPT_TO_MCP)


def test_mcp_specs_maps_plugin_entries_to_tool_specs(plugin_env):
    plugin_env(PluginLoadResult())
    baseline = len(mcp_specs.SPECS)
    plugin_env(fake_plugin_result())
    assert len(mcp_specs.SPECS) == baseline + 3

    spec = mcp_specs.SPECS["fake_read"]
    assert spec.script == "plugin:fakeplug:fake_read"
    assert spec.mcp_name == "fake_read"
    assert spec.description == "Fake read-only plugin analysis tool."
    assert spec.tool_type == "plugin"
    assert spec.registry_id is None
    assert spec.read_only is True
    assert spec.needs_approval is False
    assert spec.risk == "Low"
    assert spec.category == "FakePlug"
    assert spec.timeout == 90
    assert spec.json_flag is False
    assert spec.cwd_from_target is False
    assert spec.tags == ("fake", "plugin")
    assert [param.name for param in spec.params] == [
        "target", "detail", "limit", "strict", "categories",
    ]

    target, detail, limit, strict, categories = spec.params
    assert (target.name, target.type, target.required, target.description) == (
        "target", "string", True, "Target path.",
    )
    assert detail.enum == ("summary", "full")
    assert detail.required is False
    assert (limit.type, limit.minimum, limit.maximum, limit.required) == (
        "integer", 1, 50, False,
    )
    assert (strict.type, strict.required) == ("boolean", False)
    assert (categories.type, categories.item_type) == ("array", "string")

    schema = spec.schema()
    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False
    assert schema["required"] == ["target"]
    props = schema["properties"]
    assert props["target"] == {"type": "string", "description": "Target path."}
    assert props["detail"]["enum"] == ["summary", "full"]
    assert props["limit"]["minimum"] == 1
    assert props["limit"]["maximum"] == 50
    assert props["strict"]["type"] == "boolean"
    assert props["categories"] == {
        "type": "array",
        "items": {"type": "string"},
        "description": "Categories to include.",
    }
    json.dumps(schema)

    definition = spec.definition()
    assert definition["name"] == "fake_read"
    assert definition["annotations"] == {
        "readOnlyHint": True,
        "openWorldHint": False,
    }

    write_spec = mcp_specs.SPECS["fake_write"]
    assert write_spec.script == "plugin:fakeplug:fake_write"
    assert write_spec.read_only is False
    assert write_spec.needs_approval is True
    assert write_spec.risk == "Medium"
    assert write_spec.timeout == 45
    assert write_spec.json_flag is False

    argv, cwd = mcp_specs.build_command(spec, {"target": "src", "limit": 5})
    assert argv == [
        FAKE_SCRIPT, "--tool", "fake_read", "--arg", "limit=5", "--arg", "target=src",
    ]
    assert cwd is None


def test_mcp_specs_plugin_exposure_and_allowlist(plugin_env):
    plugin_env(PluginLoadResult())
    builtin_exposed = mcp_specs.default_exposed_scripts()
    assert len(builtin_exposed) == 42
    assert "security_scan.py" in builtin_exposed
    assert "safe_run.py" not in builtin_exposed

    plugin_env(fake_plugin_result())
    exposed = mcp_specs.default_exposed_scripts()
    assert builtin_exposed <= exposed
    assert "plugin:fakeplug:fake_ping" in exposed
    assert "plugin:fakeplug:fake_read" in exposed
    assert "plugin:fakeplug:fake_write" not in exposed
    assert mcp_specs.SCRIPT_TO_MCP["plugin:fakeplug:fake_read"] == "fake_read"

    assert mcp_specs.resolve_tool_allowlist(
        ["fake_read", "plugin:fakeplug:fake_write"]
    ) == {"plugin:fakeplug:fake_read", "plugin:fakeplug:fake_write"}
    assert mcp_specs.resolve_tool_allowlist(["FAKE_READ"]) == {
        "plugin:fakeplug:fake_read"
    }
    assert mcp_specs.resolve_tool_allowlist(["fake_write"]) == {
        "plugin:fakeplug:fake_write"
    }
    assert mcp_specs.resolve_tool_allowlist(["plugin:fakeplug:fake_read"]) == {
        "plugin:fakeplug:fake_read"
    }
    with pytest.raises(ValueError, match="Unknown tool"):
        mcp_specs.resolve_tool_allowlist(["no_such_plugin_tool"])


def test_mcp_specs_validates_plugin_arguments(plugin_env):
    plugin_env(fake_plugin_result())
    spec = mcp_specs.SPECS["fake_read"]

    _clean, errors = mcp_specs.validate_arguments(spec, {})
    assert errors == ["missing required argument: target"]

    _clean, errors = mcp_specs.validate_arguments(
        spec, {"target": "src", "detail": "nope"}
    )
    assert any("detail must be one of" in error for error in errors)

    _clean, errors = mcp_specs.validate_arguments(
        spec, {"target": "src", "limit": 51, "strict": "yes", "bogus": 1}
    )
    assert any("limit must be <= 50" in error for error in errors)
    assert any("strict must be a boolean" in error for error in errors)
    assert any("unknown argument" in error for error in errors)

    clean, errors = mcp_specs.validate_arguments(
        spec, {"target": "src", "limit": 10, "detail": "full"}
    )
    assert errors == []
    assert clean == {"target": "src", "limit": 10, "detail": "full"}


# ---------------------------------------------------------------------------
# 5. Server exposure and plugin execution
# ---------------------------------------------------------------------------
def test_server_exposes_plugin_tools_according_to_read_only_mode(plugin_env):
    plugin_env(PluginLoadResult())
    builtin_ro = ToolCaseMcpServer().info()
    builtin_rw = ToolCaseMcpServer(allow_write=True).info()
    assert builtin_ro["tool_count"] == 42
    assert builtin_rw["tool_count"] == 63

    plugin_env(fake_plugin_result())
    read_server = ToolCaseMcpServer()
    info = read_server.info()
    assert "fake_read" in info["tools"]
    assert "fake_ping" in info["tools"]
    assert "fake_write" not in info["tools"]
    assert "fake_write" not in read_server.tools
    assert info["tool_count"] == builtin_ro["tool_count"] + 2
    assert read_server.tools["fake_read"].script == "plugin:fakeplug:fake_read"

    write_server = ToolCaseMcpServer(allow_write=True)
    info = write_server.info()
    assert {"fake_read", "fake_ping", "fake_write"} <= set(info["tools"])
    assert info["tool_count"] == builtin_rw["tool_count"] + 3

    with pytest.raises(ValueError, match="not exposed in read-only mode"):
        ToolCaseMcpServer(only_tools=["fake_write"])
    with pytest.raises(ValueError, match="not exposed in read-only mode"):
        ToolCaseMcpServer(only_tools=["plugin:fakeplug:fake_write"])

    restricted = ToolCaseMcpServer(only_tools=["fake_read"])
    assert set(restricted.tools) == {"fake_read"}
    restricted_write = ToolCaseMcpServer(
        allow_write=True, only_tools=["fake_write"]
    )
    assert set(restricted_write.tools) == {"fake_write"}


def test_call_tool_plugin_command_envelope_and_allow_write(plugin_env, monkeypatch):
    plugin_env(fake_plugin_result())
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append((list(cmd), kwargs))
        tool = cmd[cmd.index("--tool") + 1]
        return _CompletedProcess(
            stdout=json.dumps(_fake_envelope(tool)),
            stderr="",
            returncode=0,
        )

    monkeypatch.setattr(mcp_server.subprocess, "run", fake_run)
    root = FAKE_ROOT
    ping_spec = mcp_specs.SPECS["fake_ping"]
    read_spec = mcp_specs.SPECS["fake_read"]
    write_spec = mcp_specs.SPECS["fake_write"]

    ro_server = ToolCaseMcpServer(root=root)
    result = ro_server.call_tool(ping_spec, {})
    assert result == _fake_envelope("fake_ping")
    assert calls[0][0] == [
        sys.executable, str(root / FAKE_SCRIPT), "--tool", "fake_ping",
    ]
    assert calls[0][1]["timeout"] == 30
    assert calls[0][1]["cwd"] is None
    assert calls[0][1]["capture_output"] is True
    assert calls[0][1]["text"] is True
    assert calls[0][1]["encoding"] == "utf-8"

    result = ro_server.call_tool(read_spec, {"target": "src", "limit": 5})
    assert result == _fake_envelope("fake_read")
    assert calls[1][0] == [
        sys.executable, str(root / FAKE_SCRIPT), "--tool", "fake_read",
        "--arg", "limit=5", "--arg", "target=src",
    ]
    assert calls[1][1]["timeout"] == 90

    rw_server = ToolCaseMcpServer(allow_write=True, root=root)
    result = rw_server.call_tool(read_spec, {"target": "src"})
    assert result == _fake_envelope("fake_read")
    assert calls[2][0] == [
        sys.executable, str(root / FAKE_SCRIPT), "--tool", "fake_read",
        "--arg", "target=src", "--allow-write",
    ]
    assert calls[2][1]["timeout"] == 90

    result = rw_server.call_tool(write_spec, {})
    assert result == _fake_envelope("fake_write")
    assert calls[3][0] == [
        sys.executable, str(root / FAKE_SCRIPT), "--tool", "fake_write",
        "--allow-write",
    ]
    assert calls[3][1]["timeout"] == 45
    assert result["meta"]["plugin"] == FAKE_PLUGIN


def test_server_granular_write_permission_limits_write_tools(plugin_env, monkeypatch):
    plugin_env(fake_plugin_result())
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(list(cmd))
        tool = cmd[cmd.index("--tool") + 1]
        return _CompletedProcess(
            stdout=json.dumps(_fake_envelope(tool)), stderr="", returncode=0
        )

    monkeypatch.setattr(mcp_server.subprocess, "run", fake_run)
    server = ToolCaseMcpServer(
        allow_write_tools=["fake_write"], root=FAKE_ROOT
    )
    info = server.info()
    assert info["allow_write"] is False
    assert info["allow_write_tools"] == ["fake_write"]
    assert "fake_write" in info["tools"]
    assert "fake_read" in info["tools"]
    assert "fake_ping" in info["tools"]
    assert "safe_run" not in info["tools"]

    write_spec = mcp_specs.SPECS["fake_write"]
    env = server.call_tool(write_spec, {})
    assert env["status"] == "ok"
    assert calls[-1][-1] == "--allow-write"

    read_spec = mcp_specs.SPECS["fake_read"]
    server.call_tool(read_spec, {"target": "src"})
    assert "--allow-write" not in calls[-1]

    restricted = ToolCaseMcpServer(
        allow_write_tools=["plugin:fakeplug:fake_write"],
        only_tools=["fake_write"],
    )
    assert set(restricted.tools) == {"fake_write"}

    with pytest.raises(ValueError, match="Read-only tool"):
        ToolCaseMcpServer(allow_write_tools=["fake_read"])
    with pytest.raises(ValueError, match="Unknown tool"):
        ToolCaseMcpServer(allow_write_tools=["no_such_write_tool"])
    with pytest.raises(ValueError, match="not exposed in read-only mode"):
        ToolCaseMcpServer(only_tools=["safe_run"])


def test_server_granular_write_permission_does_not_expose_other_writes(plugin_env):
    entries = _fake_entries() + [
        {
            "name": "fake_write2",
            "description": "Second fake write tool.",
            "read_only": False,
            "params": [],
        }
    ]
    plugin_env(fake_plugin_result(entries=entries))
    server = ToolCaseMcpServer(allow_write_tools=["fake_write"])
    assert "fake_write" in server.tools
    assert "fake_write2" not in server.tools


def test_build_server_from_args_accepts_granular_write_permissions(
    plugin_env, monkeypatch
):
    plugin_env(fake_plugin_result())
    monkeypatch.delenv("TOOLCASE_MCP_ALLOW_WRITE", raising=False)
    monkeypatch.delenv("TOOLCASE_MCP_ALLOW_WRITE_TOOLS", raising=False)
    monkeypatch.delenv("TOOLCASE_MCP_TOOLS", raising=False)
    server = mcp_server.build_server_from_args(
        ["--allow-write-tool", "fake_write"]
    )
    assert server.allow_write is False
    assert server.allow_write_tools == ["fake_write"]
    assert "fake_write" in server.tools

    monkeypatch.setenv("TOOLCASE_MCP_ALLOW_WRITE_TOOLS", "fake_write")
    env_server = mcp_server.build_server_from_args([])
    assert env_server.allow_write_tools == ["fake_write"]
    assert "fake_write" in env_server.tools


def test_call_tool_limits_plugin_json_envelopes(plugin_env, monkeypatch):
    plugin_env(fake_plugin_result())
    findings = [
        {"id": index, "message": f"finding-{index} " + "x" * 200}
        for index in range(12)
    ]
    oversized = _fake_envelope(
        "fake_read",
        status="findings",
        summary="fake_read: 12 findings",
        findings=findings,
        data={"big": "y" * 5000, "items": list(range(200))},
        meta={
            "findings_total": 12,
            "findings_returned": 12,
            "truncated": False,
            "plugin": FAKE_PLUGIN,
            "blob": "z" * 3000,
        },
        extra_blob={"blob": "q" * 3000},
    )
    assert len(mcp_server.tc_output.compact_json(oversized)) > 1200
    monkeypatch.setattr(
        mcp_server.subprocess,
        "run",
        lambda cmd, **kwargs: _CompletedProcess(
            stdout=json.dumps(oversized), stderr="", returncode=0
        ),
    )
    server = ToolCaseMcpServer(root=FAKE_ROOT, max_items=3, max_chars=1200)
    env = server.call_tool(mcp_specs.SPECS["fake_read"], {"target": "src"})

    assert len(env["findings"]) <= 3
    assert len(mcp_server.tc_output.compact_json(env)) <= 1200
    assert env["meta"]["truncated"] is True
    assert env["meta"]["findings_total"] == 12
    assert env["meta"]["findings_returned"] == len(env["findings"])
    assert "MCP server limits" in env["hint"]
    assert "max_chars=1200" in env["hint"]
    assert env["summary"].endswith("(truncated by server)")
    assert isinstance(env["meta"].get("tokens_estimate"), int)


def test_call_tool_caps_small_plugin_envelope_by_max_items(plugin_env, monkeypatch):
    plugin_env(fake_plugin_result())
    findings = [{"id": index} for index in range(5)]
    envelope = _fake_envelope(
        "fake_ping",
        findings=findings,
        data={"ok": True},
        meta={
            "findings_total": 5,
            "findings_returned": 5,
            "truncated": False,
            "plugin": FAKE_PLUGIN,
        },
    )
    monkeypatch.setattr(
        mcp_server.subprocess,
        "run",
        lambda cmd, **kwargs: _CompletedProcess(
            stdout=json.dumps(envelope), stderr="", returncode=0
        ),
    )
    server = ToolCaseMcpServer(root=FAKE_ROOT, max_items=2, max_chars=6000)
    env = server.call_tool(mcp_specs.SPECS["fake_ping"], {})
    assert len(env["findings"]) == 2
    assert env["meta"]["findings_total"] == 5
    assert env["meta"]["findings_returned"] == 2
    assert env["meta"]["truncated"] is True
    assert "MCP server limits" in env["hint"]


def test_plugin_tool_call_over_jsonrpc_roundtrip(plugin_env, monkeypatch):
    plugin_env(fake_plugin_result())
    envelope = _fake_envelope("fake_ping")

    def fake_run(cmd, **kwargs):
        return _CompletedProcess(
            stdout=json.dumps(envelope), stderr="", returncode=0
        )

    monkeypatch.setattr(mcp_server.subprocess, "run", fake_run)
    server = ToolCaseMcpServer(root=FAKE_ROOT)

    init = server.handle_message(_init_message())
    assert init["result"]["serverInfo"]["name"] == "toolcase"
    listed = server.handle_message(
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
    )
    names = {tool["name"] for tool in listed["result"]["tools"]}
    assert {"fake_ping", "fake_read"} <= names
    assert "fake_write" not in names

    call = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "fake_ping", "arguments": {}},
        }
    )
    result = call["result"]
    assert result["structuredContent"] == envelope
    assert json.loads(result["content"][0]["text"]) == envelope
    assert result["isError"] is False


def test_call_tool_wraps_plugin_output_without_envelope(plugin_env, monkeypatch):
    plugin_env(fake_plugin_result())
    monkeypatch.setattr(
        mcp_server.subprocess,
        "run",
        lambda cmd, **kwargs: _CompletedProcess(
            stdout='{"answer": 42}', stderr="", returncode=0
        ),
    )
    server = ToolCaseMcpServer(root=FAKE_ROOT)
    env = server.call_tool(mcp_specs.SPECS["fake_ping"], {})
    assert env["schema"] == SCHEMA
    assert env["tool"] == "fake_ping"
    assert env["status"] == "ok"
    assert env["findings"] == []
    assert env["data"] == {"answer": 42}


# ---------------------------------------------------------------------------
# 6. LoadedPlugin.build_command validation
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "bad_argv",
    ["script.py", None, [], [1, 2], ["ok", 3], {"cmd": "x"}],
)
def test_loaded_plugin_build_command_rejects_invalid_argv(bad_argv):
    module = make_module([], build_command=lambda tool_name, arguments: bad_argv)
    plugin = LoadedPlugin(
        distribution="toolcase-fake",
        name=FAKE_PLUGIN,
        version="1.2.3",
        module_name="fake_mod:entry",
        module=module,
    )
    with pytest.raises(
        ValueError,
        match=r"build_command\(\) must return a non-empty list of strings",
    ):
        plugin.build_command("fake_ping", {})


def test_call_tool_returns_error_envelope_when_build_command_raises(plugin_env, monkeypatch):
    plugin_env(fake_plugin_result())

    def boom(spec, arguments):
        raise ValueError("bad argv")

    monkeypatch.setattr(mcp_specs, "build_command", boom)
    server = ToolCaseMcpServer(root=FAKE_ROOT)
    env = server.call_tool(mcp_specs.SPECS["fake_ping"], {})

    assert env["schema"] == SCHEMA
    assert env["tool"] == "fake_ping"
    assert env["status"] == "error"
    assert env["exit_code"] == 1
    assert env["summary"] == "fake_ping: command construction failed"
    assert "ValueError: bad argv" in env["error"]


def test_loaded_plugin_build_command_accepts_tuple_and_copies_arguments():
    seen = {}

    def build_command(tool_name, arguments):
        seen["tool"] = tool_name
        seen["arguments"] = arguments
        arguments["mutated"] = True
        return ("plug.py", "--tool", tool_name)

    module = make_module([], build_command=build_command)
    plugin = LoadedPlugin(
        "toolcase-fake", FAKE_PLUGIN, "1.2.3", "fake_mod:entry", module
    )
    original = {"target": "src"}

    argv = plugin.build_command("fake_read", original)

    assert argv == ["plug.py", "--tool", "fake_read"]
    assert isinstance(argv, list)
    assert seen == {
        "tool": "fake_read",
        "arguments": {"target": "src", "mutated": True},
    }
    assert original == {"target": "src"}

    plugin.build_command("fake_read", None)
    assert seen["arguments"] == {"mutated": True}
