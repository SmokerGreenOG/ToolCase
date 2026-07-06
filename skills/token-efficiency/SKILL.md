---
name: token-efficiency
description: "Token optimization — English-first, JSON modes, parallel calls, lean reads, prompt-cache structuring, tool-output caps. Est. 25-40% savings (research-based, not benchmarked)."
version: 2.0.0
author: SmokerGreenOG
metadata:
  hermes:
    tags: [tokens, efficiency, optimization, caching, compression, prompt-engineering]
    auto_load: true
    sources:
      - "TokenSmith (Sunnylincc/TokenSmith) — prompt stabilization, dynamic tool loading, budget control"
      - "claude-context-saver (Munyathatguy) — context-budget, prompt-cache-optimizer, lean-read"
      - "llm-token-saver-rs (snailer-team) — compression tiers, selective filtering, hard-cap budgeting"
      - "Anthropic Prompt Caching docs — stable-prefix ordering, cache_control placement"
---

# Token Efficiency v2 — Token Optimization Skill

Auto-load cost: ~2,300 tokens/session. Net savings: estimated 25-40% (NOT benchmarked — based on published research from TokenSmith, claude-context-saver, llm-token-saver-rs, and Anthropic prompt caching docs).

**If token budget is tight, skip this skill.** Load manually with `/skill token-efficiency` when needed, or start session with `hermes -s token-efficiency`. The auto-load cost may outweigh savings for short sessions (<10 turns).

---

## 1. LANGUAGE — English by default

English uses ~30% fewer tokens than Dutch for equivalent content. Default response language: English. Switch to Dutch only for personal/conversational replies to Dutch messages.

## 2. PROMPT CACHE STRUCTURING

*Source: Anthropic prompt caching docs + claude-context-saver*

LLMs cache identical prompt prefixes. Structure every turn so the **largest stable prefix** (system prompt, tool defs, memory, context files) comes FIRST and never changes between turns in the same session.

Rules:
- Never reorder tool definitions mid-session — breaks cache
- Memory/user profile must stay at fixed position in system prompt
- Skills loaded once at session start, not re-loaded mid-session
- Avoid dynamic content in the first ~80% of the prompt

## 3. DYNAMIC TOOL LOADING

*Source: TokenSmith*

Only load tools relevant to the active task. For cron jobs, set `enabled_toolsets` to the minimum set needed. Don't load `browser` tools for file-only work. Don't load `image_gen` for code tasks.

```bash
# Cron jobs: pin enabled_toolsets
cronjob(..., enabled_toolsets=["terminal", "file"])
```

## 4. LEAN READ PATTERN

*Source: claude-context-saver/lean-read*

Never read whole files blindly. Three-step pattern:
1. `search_files(target="files")` — locate by name/glob
2. `search_files(target="content", output_mode="files_only")` — find files containing pattern
3. `read_file(offset=N, limit=50)` — read only the relevant slice

```python
# BAD: reads 2000 lines, uses 5
read_file("large_file.py")

# GOOD: target the exact range
search_files(pattern="class Player", target="content", path=".", output_mode="files_only")
read_file("player.py", offset=120, limit=40)
```

## 5. TOOL OUTPUT CAPS

*Source: TokenSmith (tool output redaction/truncation)*

Cap every tool output that supports it:
- `read_file`: set `limit` to what you need (50 for configs, 200 for code, 500 max)
- `terminal`: pipe through `| tail -20` or `--json` flag
- `browser_snapshot`: `full=false` (compact), only `full=true` when hunting
- `search_files`: use `output_mode="files_only"` first, then `content` on matches
- `process(action="log", limit=30)` — don't dump entire process history
- `browser_console`: `clear=true` after reading to avoid duplicate bloat

## 6. CONTEXT BUDGET AUDIT

*Source: claude-context-saver/context-budget*

When token usage spikes, run a quick audit:
```bash
hermes insights --days 1
```

Check what's burning tokens:
- Long tool outputs that could be truncated
- Repeated file reads (cache results in memory)
- Unnecessary browser navigations (use `terminal curl` for plain text)
- Skills loaded but never used in session

## 7. SELECTIVE CONTENT FILTERING

*Source: llm-token-saver-rs (selective_context)*

Strip noise from text content before it enters context:
- Web pages: `browser_console` to extract text, skip HTML/CSS/JS
- Build logs: grep only errors/warnings, skip info lines
- Test output: only failures, not passing tests
- JSON responses: extract relevant fields with `execute_code`, don't dump raw JSON

```python
# Instead of dumping 500 lines of test output:
execute_code("""
from hermes_tools import terminal
result = terminal("npm test 2>&1 | tail -30")
# Extract only FAIL lines
fails = [l for l in result['output'].split('\\n') if 'FAIL' in l or 'Error' in l]
print('\\n'.join(fails[:10]))
""")
```

## 8. ROLLING HISTORY

*Source: TokenSmith (rolling history windows)*

Hermes handles context compression automatically (threshold now 0.4). Don't fight it. But help it:
- Don't repeat information from earlier in the same conversation
- Use `memory` tool for durable facts, not for session state
- Close finished background processes: `close_terminal(process_id)` after reading output
- `/compress` slash command when context feels bloated

## 9. FILE PREPROCESSING

Convert binary/heavy formats to text before feeding to context:
- `.pdf` / `.docx`: use `ocr-and-documents` skill or `pymupdf`
- Images: `vision_analyze` returns text description, not raw pixels
- `.ipynb`: `read_file` auto-extracts to readable text — use it, don't re-extract

## 10. PARALLELISM & BATCHING

Fire independent calls together. One `assistant` turn with 5 parallel tool calls costs the same system prompt as one with 1 call. Never serialize:
```
# WRONG: 4 round trips
search_files(...)  # turn 1
search_files(...)  # turn 2
read_file(...)     # turn 3
terminal(...)      # turn 4

# RIGHT: 1 round trip (all 4 in same tool_calls block)
search_files(...) + search_files(...) + read_file(...) + terminal(...)
```

## 11. SKILL HYGIENE

*Source: claude-context-saver (progressive disclosure)*

Keep skills lean. Heavy reference material goes in `references/` files loaded on-demand. Never inline 500+ line examples in SKILL.md.

## 12. COMPRESSION CONFIG

Apply manually (not included in ToolCase archive):
```bash
hermes config set compression.enabled true
hermes config set compression.threshold 0.4
hermes config set compression.target_ratio 0.15
```

---

## Research Sources & Savings Estimates

| Technique | Source | Claimed saving | Risk |
|-----------|--------|---------------|------|
| English over Dutch | Tokenizer math | 25-30% fewer tokens | None |
| Parallel tool calls | Hermes design | 15-25% fewer round-trips | None |
| Lean read pattern | claude-context-saver | 20-40% per file read | Missing critical lines |
| Tool output caps | TokenSmith | 10-30% per tool call | Truncated error info |
| Selective filtering | llm-token-saver-rs | 30-60% on raw output | Stripped relevant data |
| Prompt cache structuring | Anthropic docs | 40-80% (cache hit, Anthropic only) | DeepSeek may not cache |
| Dynamic tool loading | TokenSmith | 20-30% tool schema tokens | Missing tool when needed |

**Net estimate: 25-40%** (conservative, accounting for DeepSeek's unknown caching, ~2,300 token auto-load cost, and quality gate overhead). NOT independently benchmarked.

---

## 🛡️ ERROR PREVENTION — Zero-Error Workflow

**The goal is not to catch errors. The goal is to make them structurally impossible.**

Every error has a root cause. Eliminate the root cause, not just the symptom.

### Root causes → Prevention

| Root cause | How it happens | Prevention |
|-----------|---------------|-----------|
| **Incomplete information** | Read 50 lines, miss the import at line 12 | `search_files` for cross-refs BEFORE modifying anything |
| **Silent failure** | Unity exits 0 with compile errors | Parse the log, never trust exit codes |
| **Race condition** | Write to file while Unity is reading it | Wait for compilation lock before writing new scripts |
| **Assumption** | Guess a function signature | `search_files` for the actual definition first |
| **Subagent hallucination** | "Uploaded successfully" — but didn't | Verify subagent output: read the file/URL/path yourself |
| **Tool misuse** | `terminal("cat file")` instead of `read_file` | Follow the tool-choice table in this skill |
| **Context drift** | Session too long, forgot earlier decisions | `memory` tool for decisions; `/compress` when context bloats |
| **Wrong target** | Edit the wrong file with same name in different folder | Always use absolute paths, verify with `search_files` first |

### The verify-before-act protocol

Every modification follows this sequence. Never skip steps 1-3.

```
1. READ   — search_files + read_file to understand current state
2. CHECK  — grep for cross-references, usages, dependencies
3. PLAN   — one sentence: "I will change X in file Y, which affects Z"
4. BACKUP — ToolCase backup_manager.py (configs) or git
5. ACT    — ONE atomic change (write_file over patch for new files)
6. VERIFY — read back, syntax-check, compile-check, or run tests
7. COMMIT — git commit with descriptive message
```

### Atomic operations only

| Do this | Not this | Why |
|---------|---------|-----|
| `write_file` for new files | `terminal("echo ... > file")` | Atomic, lint-checked |
| `patch` with unique old_string | `patch` with vague match | Unambiguous |
| One `patch` per logical change | 10 changes in one `patch` | Reversible |
| `terminal("git commit -m '...'")` | Interactive git | Reproducible |
| `subprocess.run` with timeout | Unbounded subprocess | Can't hang |

### The "what would break" test

Before modifying any file, answer:
1. What imports this file/module?
2. What references the function/class/field I'm changing?
3. Is there a test covering this?

Answer with `search_files`, not guesses. Can't answer → don't touch.

### Structural validation (automatic)

`write_file`/`patch` auto-validate: `.py`→compile, `.json`→parse, `.yaml`→structure.

Manual checks required: `.cs`→`unity_control.py --compile-check`, project-specific validators.

### Dead man's switch

| Operation | Pre-check | Post-check |
|----------|----------|-----------|
| `git push --force` | `git log origin/master..HEAD` | `git ls-remote` |
| `rm -rf` | `search_files` list targets | `search_files` confirm gone |
| Config changes | `hermes config show` | `hermes config show` |
| API key rotation | `hermes auth list` | `hermes auth list` |

### MUST stop and ask user

- "Needs Approval" operations, `.env`/`config.yaml`/credentials, multi-profile changes, 3+ failures.


