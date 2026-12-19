# ToolCase plugins

ToolCase stays self-contained: the 63 built-in tools need no plugins. A plugin
is an optional, separately installed Python distribution that advertises the
entry point group `toolcase.tools`. Its tools are appended to the same registry
and MCP tool list as the built-ins, without replacing or shadowing built-in
names. A broken plugin is skipped with an issue record and never prevents
ToolCase from starting or serving its built-in tools.

ToolCase never installs, downloads or updates plugins. Plugins must be
installed in the same Python environment that runs ToolCase / the MCP server.

## Entry point declaration

Declare one entry point per plugin package in `pyproject.toml`:

```toml
[project.entry-points."toolcase.tools"]
my_tools = "my_toolcase_plugin:toolcase_entry"
```

The entry point name (`my_tools`) is the plugin name used in script ids
(`plugin:my_tools:<tool>`). The distribution name and version are read from
installed package metadata (version falls back to `"0"` if unavailable).

## Module interface

The object named by the entry point (a module or any object carrying the
attributes below) must provide:

```python
PLUGIN_API_VERSION = 1


def tool_entries() -> list[dict]:
    """Return registry-style tool definitions (see below)."""


def build_command(tool_name: str, arguments: dict) -> list[str]:
    """Return the plugin subprocess argv for one tool call."""
```

- `PLUGIN_API_VERSION` must equal `1`. A missing or different value rejects the
  plugin with a `PLUGIN_API_VERSION` issue.
- `tool_entries()` must be callable and return a list (or tuple) of entry
  dicts. It is called once per plugin load.
- `build_command(tool_name, arguments)` must be callable and return a non-empty
  list (or tuple) of strings. `tool_name` is the entry's `name` field (not
  `mcp_name`); `arguments` is a fresh dict of the validated tool arguments.
  The first argv element is the plugin's script path: an absolute path is used
  as-is, a relative path is resolved against the ToolCase root directory. The
  MCP server runs the command as
  `[sys.executable, <script path>, *argv[1:]]` without a shell.

Example plugin module:

```python
# my_toolcase_plugin.py
from __future__ import annotations

PLUGIN_API_VERSION = 1


def tool_entries() -> list[dict]:
    return [
        {
            "name": "my_scan",
            "mcp_name": "my_scan",
            "description": "Scan a project with MyTool.",
            "category": "MyTools",
            "risk": "Low",
            "read_only": True,
            "timeout": 90,
            "tags": ["my", "scan"],
            "params": [
                {
                    "name": "target",
                    "type": "string",
                    "description": "Project directory to analyse.",
                    "required": True,
                },
                {
                    "name": "detail",
                    "type": "string",
                    "description": "Output detail.",
                    "enum": ["summary", "full"],
                },
                {
                    "name": "limit",
                    "type": "integer",
                    "description": "Maximum findings.",
                    "minimum": 1,
                    "maximum": 200,
                },
                {
                    "name": "strict",
                    "type": "boolean",
                    "description": "Strict mode.",
                },
            ],
        }
    ]


def build_command(tool_name: str, arguments: dict) -> list[str]:
    script = r"C:\path\to\my_tool_cli.py"  # installed path of your script
    argv = [script, "--tool", tool_name]
    if arguments.get("target") is not None:
        argv.extend(["--target", str(arguments["target"])])
    if arguments.get("detail") is not None:
        argv.extend(["--detail", str(arguments["detail"])])
    if arguments.get("limit") is not None:
        argv.extend(["--limit", str(arguments["limit"])])
    if arguments.get("strict"):
        argv.append("--strict")
    return argv
```

The plugin subprocess must print one `toolcase.result/v1` JSON envelope on
stdout (see `docs/JSON_STANDARD.md`). When the parsed object has
`schema == "toolcase.result/v1"`, the MCP server returns it unchanged. Any
other output is wrapped by the server in a `toolcase.result/v1` envelope built
from the parsed payload, exit code and stderr. Subprocess timeout and OSError
failures return an error envelope (timeout exit code `124`).

## Tool entry schema

Each dict returned by `tool_entries()` supports these keys:

| Key | Type | Default | Meaning |
|-----|------|---------|---------|
| `name` | non-empty string | required | Tool name; used in the script id `plugin:<entry point name>:<name>` and passed to `build_command`. |
| `mcp_name` | string | `name` | MCP tool name. Must not collide with another plugin tool or a built-in MCP name. |
| `description` | non-empty string | required | Tool description shown by MCP `tools/list`. |
| `category` | string | `"Plugin"` | Category label. |
| `risk` | string | `"Medium"` | Risk label (`Low` / `Medium` / `High` in the registry). |
| `read_only` | boolean | `False` | Controls default MCP exposure (see below). |
| `needs_approval` | boolean | `False` | Metadata copied to the MCP spec; not enforced by the MCP server. |
| `approval_reason` | string | omitted | Included only when truthy; metadata only. |
| `timeout` | positive integer | `120` | Subprocess timeout in seconds; invalid values fall back to `120`. |
| `tags` | list of strings | `[]` | Tags copied to the spec. |
| `params` | list of param dicts | `[]` | Argument schema (see below). |

ToolCase sets `type` and `tool_type` to `"plugin"`, adds `plugin` (entry point
name) and `plugin_version`, and normalises unknown or invalid timeout values.
Other keys (for example `default`) are ignored by validation; plugins must
apply their own defaults inside `build_command`.

### Param schema

| Key | Type | Default | Meaning |
|-----|------|---------|---------|
| `name` | non-empty string | required | Parameter name; unique within the tool. |
| `type` | `"string"`, `"integer"`, `"boolean"`, `"array"` | `"string"` | Parameter type. |
| `description` | string | `""` | Shown in the MCP JSON Schema. |
| `required` | boolean | `False` | Missing required arguments fail validation. |
| `enum` | list of strings | omitted | Allowed values; enforced for `string` parameters and shown in the schema. |
| `minimum` / `maximum` | integer (not boolean) | omitted | Integer bounds; enforced for `integer` parameters and shown in the schema. |
| `item_type` | string | `"string"` | JSON Schema `items.type` for `array` parameters. |

Array parameters are validated as a list of strings; an empty array is rejected
for `item_type == "string"`.

## Mapping to MCP tools

For every valid plugin entry, `toolcase_core.mcp_specs` builds a `ToolSpec`:

| ToolSpec field | Value |
|----------------|-------|
| `script` | `plugin:<entry point name>:<tool name>` |
| `mcp_name` | Entry `mcp_name` (defaults to `name`), used as key in `SPECS` |
| `params` | Entry params converted to `Param` (enum as tuple, `minimum`, `maximum`, `item_type`) |
| `builder` | Calls `plugin.build_command(tool_name, arguments)` |
| `read_only`, `needs_approval`, `risk`, `category`, `timeout`, `tags` | Copied from the entry |
| `tool_type` | `"plugin"` |
| `registry_id` | `None` |
| `json_flag`, `cwd_from_target` | `False` |

Exposure rules:

- Read-only MCP server (default): a plugin tool is exposed only when
  `read_only` is `True`. Write plugin tools are hidden.
- `--allow-write` MCP server: read-only and write plugin tools are exposed.
- `--allow-write-tool TOOL` (repeatable) or `TOOLCASE_MCP_ALLOW_WRITE_TOOLS`:
  exposes only the named write tool(s) in addition to the default read-only
  set. A read-only tool name or unknown name is rejected. This is separate
  from `--allow-write`, which still exposes every write tool.
- `--tools` / `only_tools` accepts plugin MCP names or `plugin:<name>:<tool>`
  script ids (case-insensitive). Requesting a write plugin tool in read-only
  mode without `--allow-write-tool` raises `ValueError` (the CLI prints the
  reason and exits 2).
- When the server was created with `allow_write=True`, `--allow-write` is
  appended to every plugin subprocess argv (for any `plugin:` spec). With
  granular `--allow-write-tool`, the flag is appended only for those named
  write specs. Read-only plugin calls never receive it. The plugin must honour
  the flag to protect its own write operations.
- `timeout` is passed to `subprocess.run` as the tool timeout.

## Error handling and issues

`load_plugins()` never raises for a broken entry point. It returns a
`PluginLoadResult` with `plugins` and `issues`. Each issue is a dict:

```json
{"code": "PLUGIN_ENTRY_INVALID", "severity": "warning", "plugin": "my_tools", "distribution": "my-toolcase-plugin", "message": "plugin 'my_tools': tool 'x': param 'n' minimum must be an integer"}
```

| Code | Cause | Effect |
|------|-------|--------|
| `PLUGIN_NOT_TRUSTED` | Plugin name is not in `TOOLCASE_TRUSTED_PLUGINS` | Plugin skipped before `load()`; module is never imported |
| `PLUGIN_LOAD_FAILED` | `entry_point.load()` raised | Plugin skipped |
| `PLUGIN_API_VERSION` | `PLUGIN_API_VERSION` missing or not `1` | Plugin skipped |
| `PLUGIN_INTERFACE_INCOMPLETE` | `tool_entries` or `build_command` missing/not callable | Plugin skipped |
| `PLUGIN_ENTRIES_FAILED` | `tool_entries()` raised or returned a non-list | Plugin skipped |
| `PLUGIN_ENTRY_INVALID` | Entry or param failed validation | Entry skipped; other entries kept |
| `PLUGIN_ENTRY_DUPLICATE` | Duplicate tool name or `mcp_name` among plugin entries | Later entry skipped |

A plugin with zero valid entries is not added to `plugins`. Plugin entries
whose `name` or `mcp_name` collides with a built-in entry are dropped silently
by `toolcase_core.registry`; built-in entries are never replaced.

## Security notes

- **Plugins are trusted code.** Loading a plugin imports and executes its
  module inside the ToolCase / MCP server process with your user privileges.
  Install only plugins you trust.
- **Optional trusted-plugin allowlist.** Set `TOOLCASE_TRUSTED_PLUGINS` to a
  comma-separated list of entry point names (case-insensitive) before starting
  ToolCase or the MCP server to load only those plugins. Entry points not on
  the list are skipped with a `PLUGIN_NOT_TRUSTED` issue *before*
  `entry_point.load()` is called, so their code never runs. When the variable
  is unset or empty, every discovered plugin is loaded as before
  (backwards-compatible default). Programmatic callers can pass
  `trusted_plugins=[...]` to `load_plugins()` / `loaded_plugins()`; an explicit
  empty list trusts nothing. Because `mcp_specs` discovers plugins at import
  time, set the environment variable before the process starts.
- **No installation or updates.** ToolCase discovers installed entry points
  via `importlib.metadata`; it never installs, downloads or auto-updates
  plugins.
- **Input validation.** ToolCase validates arguments against the declared
  params before running anything (unknown arguments, missing required values,
  wrong types, enum and integer bounds return JSON-RPC `-32602`). Plugins must
  still validate their own inputs: values remain client-supplied and may
  contain paths, patterns or flags meaningful to your tool.
- **No shell.** Plugin commands run as a fixed argv list, never through a
  shell. `build_command` must return an argv list; do not interpolate values
  into a single string.
- **Write permission.** Read-only mode never exposes `read_only: false` plugin
  tools and never appends `--allow-write`; `--allow-write-tool NAME` enables
  only that named write tool. In full write mode the flag is forwarded to
  plugin subprocesses; with granular permissions it is forwarded only for the
  named write plugin specs. Enforcement inside the plugin remains the plugin's
  responsibility.
- **Output size.** Every valid `toolcase.result/v1` envelope printed by a
  plugin passes through the server's central `--max-items` / `--max-chars`
  bounds (`toolcase_core.output.limit_result`). Envelopes that fit are returned
  unchanged; oversized envelopes are trimmed deterministically (strings
  shortened, plugin metadata/extras dropped as needed, findings capped) with
  `meta.truncated=true`, `meta.findings_total`/`findings_returned` updated and
  a `hint` naming the limits. Plugins should still bound their own output, but
  a large valid JSON envelope can no longer bypass the MCP output limits.

## How to verify

```bash
# MCP server options
python -m toolcase_core.mcp_server --help

# Exposed tool list as JSON (plugin tools appear when installed)
python -m toolcase_core.mcp_server --print-config --tools my_scan

# Write plugin tools require --allow-write, or just the named tool:
python -m toolcase_core.mcp_server --print-config --allow-write --tools my_write_tool
python -m toolcase_core.mcp_server --print-config --allow-write-tool my_write_tool

# Restrict plugin discovery to trusted entry point names (before import)
TOOLCASE_TRUSTED_PLUGINS=my_tools python -m toolcase_core.mcp_server --print-config

# Inspect discovered plugins and load issues
python -c "from toolcase_core import plugins; r = plugins.loaded_plugins(refresh=True); print([p.name for p in r.plugins]); print(r.issues)"

# Plugin tests (fake entry points, no plugin required)
python -m pytest -q tests/test_plugins.py
```

`tests/test_plugins.py` injects fake entry points, patches
`plugins.loaded_plugins` and rebuilds `mcp_specs.SPECS` /
`mcp_specs.SCRIPT_TO_MCP`; built-in count checks run against an empty
`PluginLoadResult` so the tests also pass when a real plugin is installed.

## Limitations

- `mcp_specs.SPECS` and `mcp_specs.SCRIPT_TO_MCP` are built once at import
  time. Installing or removing a plugin requires restarting the MCP server (or
  the Python process); tests that patch plugins must rebuild both dicts.
- `plugins.loaded_plugins()` caches the discovery result per process.
  `loaded_plugins(refresh=True)` runs discovery again; `load_plugins()` always
  performs a fresh discovery. Passing `trusted_plugins` explicitly also runs
  discovery again so a previously cached permissive result cannot bypass a
  later allowlist. The trusted-plugin allowlist is read when discovery runs;
  restart the process after changing `TOOLCASE_TRUSTED_PLUGINS`.
- Discovery only sees distributions installed in the active Python environment
  (`importlib.metadata` entry point group `toolcase.tools`). There is no
  remote plugin index or install command.
- `build_command()` failures are contained: if a plugin's `build_command()`
  raises (or returns invalid argv), `ToolCaseMcpServer.call_tool` returns a
  `toolcase.result/v1` error envelope (`status="error"`, summary
  `"<tool>: command construction failed"`, error text with the exception
  type/message) instead of propagating an exception to JSON-RPC. Plugin
  authors should still keep `build_command` total for valid inputs.
