# Tool selection (`--suggest`)

ToolCase can pick the most relevant tools for a task description without a
language model or network call. Selection is deterministic keyword/extension
scoring over the 63 tools in `tools_config.json`.

```bash
python improve.py --suggest "controleer beveiliging op secrets"
python improve.py --suggest "analyseer php complexiteit" --json --suggest-limit 5
python improve.py --suggest "controleer dit bestand" app.php
```

## CLI options

| Option | Meaning |
|--------|---------|
| `--suggest TASK` | Print the tools selected for `TASK`. |
| `--suggest-limit N` | Maximum tools to return (default 8, capped at 63). |
| `--json` | Wrap the selection in a `toolcase.result/v1` envelope with `tool: "selector"`. |
| positional path | Optional file/directory hint; its extension boosts matching tools. |

`--suggest` exits 0.

## Python API

```python
from toolcase_core import selector

result = selector.select_tools(
    "check hardcoded secrets",
    paths=["src/"],
    limit=5,
)
print(selector.format_selection(result))
```

`select_tools(task, paths=None, limit=8, only_scripts=None)` returns a dict:

| Key | Meaning |
|-----|---------|
| `task` | Input task string. |
| `paths` | Path hints used for scoring. |
| `method` | Always `keyword-heuristic`. |
| `total_tools` | Tools in the full registry (63). |
| `available_tools` | Tools considered after `only_scripts` filtering. |
| `count` | Number of selected tools. |
| `fallback` | `true` when no keyword matched and the generic starter set was returned. |
| `selected` | List of tool entries: `id`, `name`, `mcp_name`, `description`, `category`, `type`, `risk`, `read_only`, `needs_approval`, `command`, `score`, `matched_keywords`, `reasons`. |

## How scoring works

- Every tool has a curated keyword list in `toolcase_core/selector.py`
  (English and Dutch terms: `secrets`, `api key`, `todo`, `complexiteit`,
  `dode code`, `linter`, ...).
- Matching is word-based with simple plural forms (`s`, `es`, `en`, `y` ->
  `ies`); there is no prefix matching, so `control` does not match `controleer`.
- Stopwords (`check`, `fix`, `analyseer`, `de`, `het`, ...) are ignored.
- A file extension in `paths` adds a bonus to tools for that language
  (`.php`, `.py`, `.ts`, `.js`, `.java`, `.cs`, `.rs`, `.apk`, ...) and gives
  the tool a `path extension` reason.
- Ties keep the registry order, so the output is stable across runs.
- If nothing matches, `fallback` is `true` and a small generic starter set is
  returned (`improve`, `check_syntax`, `security_scan`, `todo_tracker`).

## Limits

- This is a heuristic, not semantic search. Paraphrases with none of the
  curated terms fall back to the generic starter set or the path hint.
- Keyword coverage is curated per tool; adding a tool requires adding its
  keywords (tests enforce that every registry tool has keywords).
- Selection does not copy, enable, or hide tools by itself. The MCP server
  uses the same function for `--task` and intersects the result with allowed
  (read-only or `--allow-write`) tools.
