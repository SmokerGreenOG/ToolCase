# ToolCase

Find unfinished work in a source tree with a local command.

**First run** · Python 3.11+, defusedxml installed by pip. From the source checkout in an activated environment run `python -m pip install .`. Then use the commands below in the [sample shop](https://github.com/SmokerGreenOG/SmokerGreenOG/blob/main/docs/WALKTHROUGH.md) or a fresh copy of a project you trust. PowerShell and POSIX shells use the same commands.

```sh
toolcase --todo-tracker .
```

On the linked shop example the output includes `prices.py:2 — validate quantity`. Open line 2 before deciding how the function should handle negative counts.

Keep local reports and caches private. To report a problem, include your OS, tool version and a sanitized reproducer. Run the linked example after changing the integration. See [LICENSE](LICENSE) for terms.

[Choose a tool](https://github.com/SmokerGreenOG/SmokerGreenOG/blob/main/docs/ECOSYSTEM.md) · [Run the four-file example](https://github.com/SmokerGreenOG/SmokerGreenOG/blob/main/docs/WALKTHROUGH.md)

[![Version](https://img.shields.io/badge/version-5.7.0-7C3AED?style=flat-square)](https://github.com/SmokerGreenOG/ToolCase/releases)
[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-7C3AED?style=flat-square)](LICENSE)
[![Bandit](https://github.com/SmokerGreenOG/ToolCase/actions/workflows/security.yml/badge.svg)](https://github.com/SmokerGreenOG/ToolCase/actions/workflows/security.yml)
[![CI](https://github.com/SmokerGreenOG/ToolCase/actions/workflows/ci.yml/badge.svg)](https://github.com/SmokerGreenOG/ToolCase/actions/workflows/ci.yml)

> Built with ❤️ by [SmokerGreenOG](https://github.com/SmokerGreenOG)

---

## 🆕 v5.7.0 Highlights

- **Optional plugin interface**: third-party tools can register through the `toolcase.tools` entry-point group, with an opt-in `TOOLCASE_TRUSTED_PLUGINS` allowlist.
- **Uniform output limits**: public `limit_result()` trims oversized plugin envelopes using `--max-items` / `--max-chars`.
- **Granular write access**: `--allow-write-tool TOOL` and `TOOLCASE_MCP_ALLOW_WRITE_TOOLS` allow selected write tools without enabling all writes.
- **Sabine CodeScope adapter**: the separate `toolcase-codescope-adapter` package exposes 15 CodeScope operations as ToolCase tools through the plugin interface.

---

## 🛡️ Security

See [the security policy](SECURITY.md) and the [workflow history](https://github.com/SmokerGreenOG/ToolCase/actions/workflows/security.yml) for checks on a specific revision.

## 🚀 What is ToolCase?

ToolCase is a portable code improvement toolkit for **AI agents** (Hermes, Claude Code, Codex) and **developers**. It includes tools for common engineering tasks — static analysis, security scanning, build diagnostics, release packaging, recursive self-improvement, APK reverse engineering, and Unity Editor control.

**Python 3.11+** with one hardened dependency (`defusedxml`). Linux and Windows CI-gated.

---

## 🤖 Built for AI agents

**Built for AI agents. Proven in daily development.**

ToolCase is an open-source toolkit designed to extend the capabilities of AI coding agents.

Developed and actively used by its creator with both OpenAI Codex and Hermes since its inception, ToolCase is continuously improved through real-world development workflows.

- 63 integrated tools
- MIT licensed
- No additional AI subscription required
- Designed for autonomous development workflows
- Built around practical experience, not theoretical use cases

---

## 🖥️ Quick Start

```bash
git clone https://github.com/SmokerGreenOG/ToolCase.git
cd ToolCase
python -m pip install .

# Browse all registered tools
python improve.py --list-tools

# Full project audit
python recursive_self_improve.py . --dry-run

# Security audit
python security_scan.py .

# Unity project compile
python unity_control.py --compile-check "C:/path/to/project"

# Unity live bridge (requires HermesBridge.cs in project)
python unity_control.py --bridge-scene

# Uniform, token-bounded JSON result for any dispatched tool (schema toolcase.result/v1)
python improve.py --json --command-guard "ls -la"
python improve.py --json --max-items 10 --max-chars 4000 --security-scan .
```

### Uniform JSON results (`--json`)

`improve.py --json` wraps any tool report (or analysis) in one stable envelope:
`schema` (`toolcase.result/v1`), `tool`, `status` (`ok`, `findings`, `error`, `not_run`),
`exit_code`, a one-line `summary`, `findings`, `data`, and `meta` (counts, truncation,
estimated tokens). Output is compact single-line JSON. `--max-items` (default 20) and
`--max-chars` (default 6000) bound the response for AI context windows; when anything
is cut, `meta.truncated` is `true` and `hint` says what to adjust. Without `--json`,
tool output is unchanged. Details: [`docs/JSON_STANDARD.md`](docs/JSON_STANDARD.md).

### Automatic tool selection (`--suggest`)

Pick relevant tools for a task without a model or network call:

```bash
python improve.py --suggest "check for exposed secrets"
python improve.py --suggest "analyze php complexity" --json --suggest-limit 5
python improve.py --suggest "review this file" app.php
```

Deterministic keyword and file-extension scoring over all registered tools with a
generic fallback when nothing matches. Details: [`docs/TOOL_SELECTION.md`](docs/TOOL_SELECTION.md).

### MCP server (stdio)

```bash
python improve.py --mcp                   # read-only tools (42) over JSON-RPC 2.0
python improve.py --mcp --allow-write     # all registered tools
python improve.py --mcp --task "security review" --print-config
```

After `pip install .`, `toolcase-mcp` is available as a console script. Tool
results use the same `toolcase.result/v1` envelope. Details:
[`docs/MCP.md`](docs/MCP.md).

### Benchmarks

```bash
python benchmarks/run_benchmark.py --runs 3
```

Measured on a fixed 12-file fixture: 57.9% fewer input tokens across four scan
tasks (8,952 baseline tokens vs 3,765 envelope tokens) with 6,000-character envelopes.
LLM inference time is not measured. Method and limits:
[`docs/BENCHMARKS.md`](docs/BENCHMARKS.md).

---

## 🧰 Tool Reference

### 🔍 Code Quality
| Tool | Description |
|------|-------------|
| `improve.py` | Main dispatcher — all registered tools |
| `multiscan.py` | Multi-language scan (.py/.ts/.tsx/.rs) |
| `complexity.py` | Cyclomatic complexity & cognitive load |
| `depgraph.py` | Dependency graph + circular deps |
| `dead_code_finder.py` | Unused imports, dead functions |
| `self_improve_loop.py` | 13-step autonomous improvement |
| `code_churn_analyzer.py` | Git churn hotspot detection |

### 🔒 Security & Compliance
| Tool | Description |
|------|-------------|
| `security_scan.py` | API keys, eval/exec, SQL injection |
| `env_check.py` | .env validation |
| `dependency_audit.py` | Python/Node/Rust audit |
| `license_checker.py` | MIT LICENSE text + attribution report |

### 🐘 PHP Tools
| Tool | Description |
|------|-------------|
| `php_checker.py` | Code quality & security |
| `php_complexity.py` | Complexity per function |
| `php_depgraph.py` | Dependency graph |
| `php_dead_code.py` | Dead code detection |
| `php_config_audit.py` | php.ini/.htaccess audit |
| `php_version_audit.py` | PHP 5.x-8.x compatibility |
| `php_test_runner.py` | PHPUnit/Pest runner |
| `php_dep_audit.py` | Composer audit |

### 📱 APK Reverse Engineering
| Tool | Description |
|------|-------------|
| `apk_reverse_suite/analyze.py` | APK analysis: extraction, manifest parsing, URL/secret scanning, framework detection, risk scoring, HTML+JSON reports |

### 🎮 Unity Control (#63) — NEW
| Tool | Description |
|------|-------------|
| `unity_control.py` | Batch mode: compile, build, parse errors. Bridge mode: live scene inspection, GameObject create/modify, component properties, console read, menu clicks, asset management |
| `templates/HermesBridge.cs` | C# HTTP server for Unity Editor — 12 REST endpoints |

**Batch mode:**
```bash
python unity_control.py --find-unity
python unity_control.py --compile-check "C:/path/to/project"
python unity_control.py --build "C:/path/to/project" android
```

**Bridge mode** (Unity Editor must be open with HermesBridge started):
```bash
python unity_control.py --bridge-scene
python unity_control.py --bridge-create-go --name Enemy --type Rigidbody
python unity_control.py --bridge-menu --path "GameObject/3D Object/Cube"
python unity_control.py --bridge-console --filter error
```

### 🧠 Agent Skills
| Skill | Description |
|-------|-------------|
| `skills/token-efficiency/` | Auto-load Hermes skill — 35-55% token savings, 12 techniques, error prevention gates |
| `skills/toolcase-self-improve/` | Hermes skill manifest for ToolCase |

---

## 🔒 10 Safety Rules

| # | Rule |
|---|------|
| 1 | No destructive action without a backup |
| 2 | Command guard check before subprocess calls |
| 3 | No changes to .env, package.json, or config without `file_guard.py` |
| 4 | No patch without `patch_preview.py` first |
| 5 | No release if `security_scan.py` finds API keys |
| 6 | No release if `build_doctor.py` fails |
| 7 | No restore without explicit confirmation |
| 8 | No writing outside the workspace |
| 9 | No deletion without approval |
| 10 | No hidden changes — always show the diff |

---

## 📦 Installation

```bash
git clone https://github.com/SmokerGreenOG/ToolCase.git
cd ToolCase
pip install .
toolcase --verify-install

# Optional: measured token counts (tiktoken) for prompt_optimizer.py
pip install ".[tokens]"
```

Docker:
```bash
docker build -t toolcase .
docker run --rm -v "$PWD:/workspace" toolcase .
```

Hermes skill only:
```bash
mkdir -p ~/.hermes/skills/toolcase-self-improve
cp SKILL.md manifest.json improve.py self_improve_loop.py ~/.hermes/skills/toolcase-self-improve/
```

---

## 🛡️ Error Prevention Protocol (token-efficiency skill)

Every modification follows verify-before-act:
```
1. READ   → understand current state
2. CHECK  → grep for cross-references
3. PLAN   → "I will change X in Y, which affects Z"
4. BACKUP → git or backup_manager
5. ACT    → ONE atomic change
6. VERIFY → read back, syntax-check, compile
7. COMMIT → descriptive message
```

3-failure rule: stop, don't try a 4th. Quality gates override token savings.

---

## 📄 License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 SmokerGreenOG & Sabine.

Third-party dependencies and external tools keep their own licenses; the MIT license above applies to ToolCase's own code.

---

[Full Changelog](CHANGELOG.md) · [GitHub](https://github.com/SmokerGreenOG/ToolCase)