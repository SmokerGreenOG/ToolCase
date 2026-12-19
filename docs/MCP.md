# ToolCase MCP server

ToolCase ships an MCP (Model Context Protocol) server over stdio using
newline-delimited JSON-RPC 2.0. It uses the same tool registry as the CLI and
returns `toolcase.result/v1` envelopes (see `docs/JSON_STANDARD.md`).

```bash
# read-only tool set (42 tools), stdio server
python improve.py --mcp

# or after installation
toolcase-mcp
```

`improve.py --mcp ...` forwards all following options to the MCP server. The
server itself is `python -m toolcase_core.mcp_server`.

## Options

| Option | Meaning |
|--------|---------|
| `--allow-write` | Also expose write/approval tools (all 63 tools). Off by default. |
| `--allow-write-tool TOOL` | Additionally expose one named write tool (MCP or script name); repeatable. Read-only tools remain exposed. |
| `--task TASK` | Expose only tools selected for `TASK` (deterministic selector). |
| `--path PATH` | Path hint for selection, repeatable. |
| `--tools A,B` | Comma-separated MCP or script tool names to expose. |
| `--limit N` | Maximum tools for a `--task` selection (default 8). |
| `--max-items N` | Max findings/items per envelope (default 20). |
| `--max-chars N` | Max serialized characters per envelope (default 6000). |
| `--print-config` | Print the exposed tool list and selection as JSON, then exit. |
| `--version` | Print the server version, then exit. |

Environment variables: `TOOLCASE_MCP_TASK`, `TOOLCASE_MCP_TOOLS`,
`TOOLCASE_MCP_PATH`, `TOOLCASE_MCP_ALLOW_WRITE` (`1/true/yes/on`),
`TOOLCASE_MCP_ALLOW_WRITE_TOOLS` (comma-separated write tool names for
per-tool permission), and `TOOLCASE_TRUSTED_PLUGINS` (comma-separated plugin
entry point names; read when plugins are discovered at startup — see
[`PLUGINS.md`](PLUGINS.md)).

## Protocol behaviour

- Supported protocol versions: `2025-06-18` (default), `2025-03-26`,
  `2024-11-05`. The requested version is echoed when supported, otherwise the
  default is returned.
- Methods: `initialize`, `notifications/initialized`, `ping`, `tools/list`,
  `tools/call`. Unknown methods return JSON-RPC `-32601`; malformed JSON
  returns `-32700`.
- Default exposure is read-only tools only (42). Write tools (`safe_run`,
  `rollback`, `backup_manager`, `file_guard`, `self_improve_loop`,
  `command_guard`, `rsi_apply_docs`, `agent_memory`, ...) require
  `--allow-write`, or can be enabled individually with `--allow-write-tool`.
  `--allow-write-tool` rejects read-only or unknown names.
- `tools/list` entries carry JSON Schema `inputSchema`
  (`additionalProperties: false`, typed parameters, enums and bounds) and
  `annotations.readOnlyHint`.
- `tools/call` validates the tool name and arguments before running anything:
  missing required argument, unknown argument, or wrong type/enum/bounds
  return JSON-RPC `-32602` with a readable message.
- Results contain `content[0].text` (compact JSON envelope), `structuredContent`
  (same envelope) and `isError`. `isError` is `true` only when the envelope
  status is `error` and there is no `data`. Valid `toolcase.result/v1`
  envelopes produced by plugins are also subject to `--max-items` /
  `--max-chars`; oversized ones are trimmed with `meta.truncated=true` and a
  `hint`.

## Safety model

- The MCP server never passes arguments through a shell. It builds an argv
  list from fixed internal scripts; direct-only tools use explicit per-tool
  argument builders in `toolcase_core/mcp_specs.py`.
- `safe_run` refuses an empty command array and receives the command as an argv
  list without a shell. Exposed only with `--allow-write` or
  `--allow-write-tool safe_run`.
- Running tools can create or modify files (for example `backup_manager` or
  `rollback`); expose write tools only when the client is trusted to do so.
  Prefer `--allow-write-tool` over `--allow-write` when only one write
  operation is needed.
- Tool paths are resolved from the installed package (repository root or
  `share/toolcase` in a wheel).

## Example client config

```json
{
  "mcpServers": {
    "toolcase": {
      "command": "python",
      "args": ["-m", "toolcase_core.mcp_server"],
      "env": {"TOOLCASE_MCP_TASK": "security review"}
    }
  }
}
```

Use `pytest tests/test_mcp.py` for the protocol tests (handshake, listing,
validation errors, read-only enforcement, stdio roundtrip).
