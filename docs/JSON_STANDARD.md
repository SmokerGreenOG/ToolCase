# ToolCase JSON result standard (`toolcase.result/v1`)

ToolCase tools each have their own report fields. For AI agents and scripts, the
`improve.py` gateway can wrap any tool result (or its own code analysis) in one
uniform envelope so callers only need to understand one top-level shape.

Enabled per call with `--json`. Without `--json`, existing output is unchanged.

```bash
python improve.py --json --security-scan .
python improve.py --json --max-items 5 --max-chars 3000 --complexity src/app.py
python improve.py --json src/app.py
```

## Envelope

```json
{
  "schema": "toolcase.result/v1",
  "tool": "command_guard",
  "status": "ok",
  "exit_code": 0,
  "summary": "command_guard: ok",
  "findings": [],
  "data": {"command": "ls -la", "classification": "safe"},
  "meta": {
    "findings_total": 0,
    "findings_returned": 0,
    "truncated": false,
    "findings_source": "findings",
    "tokens_estimate": 89,
    "token_method": "estimate:chars/4"
  }
}
```

| Field | Meaning |
|-------|---------|
| `schema` | Always `toolcase.result/v1` for this format. |
| `tool` | Tool name that produced the result (`improve` for direct analysis, `core_scan` for aggregated scans). |
| `status` | `ok`, `findings`, `error`, or `not_run`. A payload's own valid `status` (e.g. tests not run) wins. |
| `exit_code` | Exit code of the underlying tool or analysis. |
| `summary` | One line an agent can read without parsing `data`. |
| `findings` | Uniform list of findings/issues/todos/recommendations extracted from the tool payload (see below). |
| `data` | Remaining tool-specific report with findings lists removed; `null` when absent or omitted to fit the budget. |
| `meta` | `findings_total`, `findings_returned`, `truncated`, optional `findings_source`, and token estimate metadata. |
| `hint` | Present only when output was truncated; explains what was dropped and which flag to raise. |
| `error` | Present when `status` is `error`; first non-empty line of stderr/stdout, max 300 chars. |

## Status rules

- Findings extracted from the payload -> `findings` (regardless of the tool's
  non-zero exit code, e.g. `security_scan` uses exit 3 for issues found)
- `0` exit code, no findings -> `ok`
- `1` exit code, no findings, no error text -> `findings` (legacy tools)
- any other non-zero exit code, or exit 1 with error text and no findings -> `error`
- A payload's own valid `status` (`ok`, `findings`, `error`, `not_run`) always wins.

## Findings extraction

The gateway checks these payload keys in order and moves the first list it finds
into `findings`; the rest of the payload becomes `data` (its key is recorded in
`meta.findings_source`):

`findings`, `issues`, `warnings`, `errors`, `violations`, `todos`,
`suggestions`, `recommendations`, `results`, `matches`, `items`

A list payload becomes `findings` directly. Plain-text tool output (tools without
`--json`, or crashes) becomes `data: {"output": "..."}` or `error`.

## Token efficiency

- Compact JSON only: single line, no indentation, no spaces after separators.
- Strings inside `findings` and `data` are shortened to 400 characters.
- `--max-items N` (default `20`) caps findings; `meta.findings_total` keeps the real total.
- `--max-chars N` (default `6000`) caps the whole envelope. Priority: findings first,
  then drop `data`, then reduce the number of findings. Truncation is never silent:
  `meta.truncated` is `true` and `hint` names the limit.
- `meta.tokens_estimate` uses `tiktoken` (`cl100k_base`) when the optional `tokens`
  extra is installed, otherwise `ceil(characters / 4)`; `meta.token_method` says which.

## Gateway notes

- Dispatched tools that support `--json` are called with it automatically; banner lines
  are suppressed and one pure JSON line is printed to stdout.
- `core_scan --json` runs its tools and aggregates them into one `core_scan` envelope
  (`data.tools` holds per-tool status/counts) instead of many JSON documents.
- Invalid/missing paths produce an `error` envelope with exit code 2.
- `--json-config` still dumps the raw tool configuration, not a result envelope.
