# ⚡ ToolCase v5.5 — AI Agent Code Toolkit

[![Version](https://img.shields.io/badge/version-5.5.0-7C3AED?style=flat-square)](https://github.com/SmokerGreenOG/ToolCase/releases/tag/v5.5.0)
[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-ToolCase%201.0-7C3AED?style=flat-square)](LICENSE)
[![Hermes](https://img.shields.io/badge/hermes--agent-ready-06b6d4?style=flat-square)]()
[![Tests](https://img.shields.io/badge/tests-148-blue?style=flat-square)]()
[![Reliability](https://img.shields.io/badge/scanner--reliability-0.99-blue?style=flat-square)]()
[![Bandit](https://github.com/SmokerGreenOG/ToolCase/actions/workflows/security.yml/badge.svg)](https://github.com/SmokerGreenOG/ToolCase/actions/workflows/security.yml)
[![CI](https://github.com/SmokerGreenOG/ToolCase/actions/workflows/ci.yml/badge.svg)](https://github.com/SmokerGreenOG/ToolCase/actions/workflows/ci.yml)
[![GitHub](https://img.shields.io/badge/github-SmokerGreenOG%2FToolCase-181717?style=flat-square&logo=github)]()

> **62 tools · 10 categories · RSI v2.0 · APK Reverse Suite · Beta-stage toolkit**
> Built with ❤️ by [SmokerGreenOG](https://github.com/SmokerGreenOG)
> [![Repo](https://img.shields.io/badge/Repo-SmokerGreenOG%2FToolCase-7C3AED?style=flat-square)](https://github.com/SmokerGreenOG/ToolCase)

---

## 🛡️ Security

ToolCase combineert de eigen security-scanner met een onafhankelijke Bandit-scan.
Bandit draait bij iedere pull request, wekelijks en bij iedere push naar de default
branch. Het SARIF-resultaat wordt als artifact bewaard en naar GitHub Code Scanning
geüpload.

| Check | Status |
|-------|--------|
| HIGH/MEDIUM findings (ToolCase scanner) | **0** |
| HIGH/MEDIUM findings (Bandit, medium+ confidence) | **0** |
| External report | **Bandit SARIF artifact + Code Scanning** |
| `eval()` / `exec()` in productiecode | **0** |
| `shell=True` in subprocess | **0** |
| `os.system()` calls | **0** |
| License compliance | **62/62** |
| RSI quality score | **Self-audited** |

**Active security-measures:**
- **Safe run executor** (`safe_run.py`): Central safe subprocess executor with workspace containment, shell-interpreter detection, encoded command blocking, and risk-based approval. All 62 tools migrated; CI gate blocks new direct `subprocess.run()` calls.
- **Command guard** (`command_guard.py`): Heuristic scanner that detects dangerous command patterns
- **File guard** (`file_guard.py`): Protects config files from overwrites
- **Backup manager workspace containment** (`backup_manager.py`): Workspace boundary — blocks writes outside workspace
- **Skill installer hardening** (`skill_installer.py`): Symlink protection, path containment verification
- **AST + compile syntax checks**: `check_syntax.py` uses `ast.parse()` + `compile()` for full validation
- **Independent audit** (`security.yml`): pinned Bandit scan with an enforced medium/high gate and SARIF upload
- **Maker attribution**: All tools contain `__maker__` + `_protect.py` for attribution

> 💡 ToolCase is een **analyse-toolkit**, geen netwerkdienst. Het draait lokaal en voert
> alleen code uit die je zelf aanroept. Sommige tools kunnen netwerkverkeer genereren
> wanneer ze worden aangeroepen (composer audit, package managers, Chart.js CDN in HTML
> reports). De skill installer is de enige component die externe packages verwerkt —
> en die is expliciet gehard.

---

## 🚀 What is ToolCase?

**ToolCase** is a portable, beta-stage code improvement toolkit designed for **AI agents** (Hermes, Claude Code, Codex) and **developers**.

It gives you **62 tools** across 10 categories — from static analysis and security scanning to build diagnostics, release packaging, **RSI v2.0 recursive self-improvement with LLM Bridge**, and AI prompt optimization.

**🆕 RSI v2.0**: Recursive Self-Improvement nu met Hermes LLM integratie — de RSI analyseert, Hermes fixt, de RSI leert. Geen API keys nodig.

**Python 3.11+ with one hardened runtime dependency (`defusedxml`).** Linux and
Windows are supported platforms and both gate every pull request on Python
3.11, 3.12 and 3.13.

---

## 🖥️ Quick Start

```bash
# 1. Browse all 62 tools
python improve.py --list-tools

# 2. Full project audit (all tools)
python recursive_self_improve.py . --dry-run

# 3. Type coverage analysis
python type_coverage.py .

# 4. Security audit
python security_scan.py .

# 5. Project health check
python project_doctor.py .

# 6. Run all tests
python -m unittest discover -s tests

# 7. Full auto-improvement (5 cycles)
python recursive_self_improve.py . --cycles 5
```

---

## 📊 Dashboard

```
https://toolcase.nousresearch.com
```

Or run locally:
```bash
python -m http.server 8080 --directory .
# toolcase: ignore-security — expected local dashboard address.
# → http://localhost:8080/dashboard.html
```

The generated API reference is available as [Markdown](docs/API.md) and as a
[searchable HTML page](docs/API.html). Regenerate both from the canonical tool
registry:

```bash
python improve.py --generate-docs docs/API.md --docs-format both
```

---

## 📦 Installation

**Option A: Windows installer (recommended on Windows)**
```bash
.\install_toolcase.bat
```
Runs: Python ≥ 3.11 check → `pip install .` → compile check → `pytest` → `--verify-install` → `release_readiness --ci` → Hermes skill install. Hard-fails on any error.

**Option B: pip install (any OS)**
```bash
git clone https://github.com/SmokerGreenOG/ToolCase.git
cd ToolCase
pip install .
toolcase --verify-install
```

**Option C: Docker**

```bash
docker build -t toolcase .
docker run --rm -v "$PWD:/workspace" toolcase .
```

The image runs as an unprivileged user. Mount the project to scan at
`/workspace`; the image does not modify the host unless an explicitly mutating
ToolCase command is selected.

**Option D: Hermes skill only (for Hermes Agent users)**
After installing with pip, copy the skill files including root scripts:
```bash
mkdir -p ~/.hermes/skills/toolcase-self-improve/{scripts,references}
cp SKILL.md manifest.json improve.py self_improve_loop.py security_scan.py \
   project_doctor.py multiscan.py complexity.py depgraph.py \
   dead_code_finder.py todo_tracker.py dependency_audit.py \
   license_checker.py env_check.py safe_run.py command_guard.py \
   ~/.hermes/skills/toolcase-self-improve/
cp scripts/*.py ~/.hermes/skills/toolcase-self-improve/scripts/
cp references/*.md ~/.hermes/skills/toolcase-self-improve/references/ 2>/dev/null
```
Or use `install_toolcase.bat` which does all of this automatically.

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

## 🧰 Tool Reference — workflow highlights

ToolCase registers 62 unique tools. Tools can support multiple workflows, so a
tool may be relevant to more than one section below. The canonical complete
registry is maintained in `manifest.json` and `tools_config.json`.

### 🔍 Code Quality
| Tool | Description |
|------|-------------|
| `improve.py` | Main dispatcher — syntax, lint, and tool dispatch |
| `multiscan.py` | Multi-language scan (.py/.ts/.tsx/.rs) |
| `complexity.py` | Cyclomatic complexity & cognitive load |
| `depgraph.py` | Import/export dependency graph + circular deps |
| `patch_preview.py` | Diff preview before applying patches |
| `dead_code_finder.py` | Unused imports, dead functions, commented-out code |
| `self_improve_loop.py` | 13-step autonomous improvement loop |
| `code_churn_analyzer.py` | Hotspot detection — finds frequently-changed files |
| `performance_profiler.py` | Detects import-in-loop, open-in-loop patterns |

### 🔒 Security & Compliance
| Tool | Description |
|------|-------------|
| `security_scan.py` | Hardcoded API keys, eval/exec, SQL injection |
| `env_check.py` | .env validation, missing variables |
| `dependency_audit.py` | Python/Node/Rust dependency audit |
| `license_checker.py` | Verifies `__maker__` + `_protect` in all tools |
| `php_checker.py` | PHP code quality and security |

### 🐘 PHP Tools
| Tool | Description |
|------|-------------|
| `php_checker.py` | Code quality & security: syntax, SQL injection, XSS, file inclusion, secrets |
| `php_complexity.py` | Cyclomatic complexity & cognitive load per function |
| `php_depgraph.py` | Dependency graph: includes, namespaces, circular deps |
| `php_dead_code.py` | Dead code: unused functions, empty funcs, commented-out blocks |
| `php_config_audit.py` | Config audit: php.ini, .env, .htaccess, session security |
| `php_version_audit.py` | Version compatibility: deprecated/removed for PHP 5.x-8.x |
| `php_test_runner.py` | Test runner: PHPUnit/Pest discovery + execution |
| `php_dep_audit.py` | Composer audit: vulnerabilities, outdated packages, licenses |

### 🔍 APK Reverse Engineering
| Tool | Description |
|------|-------------|
| `apk_reverse_suite/analyze.py` | Full APK analysis suite: safe extraction (zip bomb protection, path traversal blocking), manifest parsing, URL/secret scanning (SHA256-fingerprinted), framework detection (Flutter/Unity/React Native/Cordova/Xamarin/Kotlin), risk scoring (0-100), HTML+JSON reports. Optional JADX + apktool integration. |

**Quick commands:**
```bash
# Full analysis (via dispatcher)
python improve.py --apk-reverse app.apk

# Direct CLI
python -m apk_reverse_suite.analyze --apk app.apk --out reports/app_audit

# With JADX + apktool (if installed)
python -m apk_reverse_suite.analyze --apk app.apk --out reports/app_audit --jadx --apktool

# Python API
from apk_reverse_suite.toolcase_integration import run_toolcase_apk_reverse
result = run_toolcase_apk_reverse(apk_path="app.apk", output_dir="reports/app")
```

### 🩺 Project Health
| Tool | Description |
|------|-------------|
| `project_doctor.py` | Project structure, `__init__.py`, git status |
| `workspace_indexer.py` | Index by language, duplicates, ASCII tree |
| `test_runner.py` | Discover + run tests (pytest, vitest, cargo) |
| `agent_memory.py` | Hermes agent config state viewer |
| `type_coverage.py` | Type hint coverage measurement per file |

### 🌐 Frontend/Backend
| Tool | Description |
|------|-------------|
| `route_scanner.py` | Frontend routes, orphaned pages |
| `frontend_backend_linker.py` | Cross-reference API endpoints |
| `ui_consistency.py` | CSS vars vs hardcoded hex |
| `feature_gap_analyzer.py` | Missing error/loading states |
| `todo_tracker.py` | TODO/FIXME/HACK marker scanner |

### 🛡️ Agent Safety
| Tool | Description |
|------|-------------|
| `command_guard.py` | Terminal command safety checker |
| `file_guard.py` | Protects .env, config from overwrite |
| `permission_audit.py` | Agent permissions overview |

### 🎭 Frontend QA
| Tool | Description |
|------|-------------|
| `api_contract_checker.py` | Frontend-backend API contract mismatches |
| `fake_ui_detector.py` | Demo/fake UI detection |
| `button_action_scanner.py` | Buttons without real actions |
| `state_inspector.py` | React/Vue/Svelte state analysis |

### 🚀 Build & Release
| Tool | Description |
|------|-------------|
| `build_doctor.py` | Build diagnostics (npm, vite, tsc, Python) |
| `log_viewer.py` | Log scanner + error summary |
| `error_explainer.py` | Error → explanation + fix (30+ patterns) |
| `release_packager.py` | Preflight + build + zip + changelog |
| `changelog_generator.py` | CHANGELOG.md from git log |

### ♻️ Lifecycle
| Tool | Description |
|------|-------------|
| `backup_manager.py` | Timestamped snapshots + restore |
| `rollback.py` | .bak backup restoration |
| `docs_sync.py` | README vs code cross-reference |
| `skill_installer.py` | Hermes skill installer + validator |

### 📋 Config & Docs
| Tool | Description |
|------|-------------|
| `config_validator.py` | Validates tools_config.json ↔ manifest.json |
| `docs_sync_auto_fix.py` | Auto-updates README tool counts |
| `git_workflow_checker.py` | Conventional Commits + branch validation |

### 🤖 Meta & AI
| Tool | Description |
|------|-------------|
| `recursive_self_improve.py` | **RSI** — recursive self-improvement with memory |
| `rsi_llm_bridge.py` | RSI↔Hermes LLM bridge — fix-request queue zonder API keys |
| `rsi_report_html.py` | Dark-themed HTML dashboard met Chart.js grafieken |
| `rsi_apply_docs.py` | Batch docstring applicator via AST |
| `prompt_optimizer.py` | AI prompt analysis + optimization |
| `dependency_visualizer.py` | Mermaid.js dependency diagrams |
| `_protect.py` | Maker attribution integrity (SHA256) |

### 🔬 Quality Assurance
| Tool | Description |
|------|-------------|
| `scan_reliability.py` | Scanner reliability report — found/scanned/skipped/errors per scanner |
| `release_readiness.py` | Pre-release GO/NO-GO checklist — 10 checks before you ship |
| `sarif_exporter.py` | Export findings as SARIF v2.1.0 for GitHub Code Scanning |

---

## 🧪 Recursive Self-Improvement (RSI)

The crown jewel — `recursive_self_improve.py` learns from every cycle:

```
Analyze → Reflect → Generate → Evaluate → Learn → Repeat
```

```bash
# Quick scan (no changes)
python recursive_self_improve.py . --dry-run

# Full auto-improvement
python recursive_self_improve.py . --cycles 5

# Focus on code quality only
python recursive_self_improve.py . --focus code-quality

# Review and approve every proposed side effect
python recursive_self_improve.py . --cycles 3 --human-in-loop

# Inspect the append-only run history
python recursive_self_improve.py . --show-history
```

Mutating RSI runs persist their proposals, approvals, results and before/after
quality metrics to `.rsi_history.json`. `--history-file` selects another file
inside the workspace. `--no-report` disables both reports and history writes.

### Pre-commit checks

```bash
python -m pip install pre-commit
pre-commit install
pre-commit run --all-files
```

The hooks run ToolCase's security scan, type-coverage report and syntax check
before changes reach CI.

### Windows support and known issues

Windows is a stable, CI-gated platform. ToolCase escapes unsupported glyphs on
legacy consoles, so the common CP1252 crash no longer requires a workaround.

- Legacy terminals can still render status symbols differently; set
  `PYTHONIOENCODING=utf-8` when output is consumed by an older wrapper.
- PowerShell execution policy can block local activation scripts; call
  `.venv\Scripts\python.exe` directly instead of activating the environment.
- Language-specific analyzers still require their external toolchain on `PATH`.

See [Windows troubleshooting](docs/WINDOWS.md) for commands and diagnostics.

---

## 📁 Project Structure

```
ToolCase v5.5/
├── improve.py                 # Main dispatcher
├── recursive_self_improve.py  # RSI — learns & improves itself
├── self_improve_loop.py       # 13-step improvement loop
├── apk_reverse_suite/         # APK reverse engineering suite
│   ├── analyze.py             #   CLI entry point
│   ├── toolcase_integration.py #   Python API wrapper
│   └── core/                  #   engine, scanner, report, patterns, compare
├── tools_config.json          # Central JSON config
├── manifest.json              # Hermes skill manifest
├── SKILL.md                   # Hermes agent skill definition
├── dashboard.html             # Visual dashboard
├── i18n.py                    # EN/NL/DE translations
├── _protect.py                # Maker signature protection
├── install_toolcase.bat       # Windows installer
├── LICENSE                    # ToolCase License 1.0
├── *.py                       # 63 registered tool scripts + check_syntax.py
├── safe_delete.py              # Central safe deletion helper
├── safe_run.py                 # Central safe subprocess executor
├── toolcase_core/              # Shared internal helpers (utils, safety)
├── scripts/
│   └── check_version_consistency.py  # CI version + toolcount validator
├── tests/
│   ├── test_*.py              # 132 tests
│   └── __init__.py
└── README.md
```

---

## 📊 Metrics

| Metric | Value |
|--------|-------|
| Tools | 62 |
| Categories | 10 |
| Unit tests | 148 |
| Self-audit | Passing (compile + syntax) |
| Syntax errors | 0 |
| Security HIGH/MEDIUM | 0 |
| External security audit | Bandit passing; SARIF uploaded by CI |
| License compliance | Passing |
| Python files | 108 |
| Lines of code | 42,481+ |
| RSI Quality | Self-audited |
| E501 long lines | ~130 (under active reduction) |
| Scanner reliability | 1.0 |
| Doc coverage | 94.9% (761/803) |
| Core helpers | 3 (safe_run, safe_delete, toolcase_core) |

---

## ⚙️ Requirements

- **Python 3.11+**
- **defusedxml 0.7.1+** for untrusted XML from APK and PHPUnit inputs

---

## 📝 License

ToolCase License 1.0 — see [LICENSE](LICENSE).

**Maker:** [SmokerGreenOG](https://github.com/SmokerGreenOG)
**Version:** 5.5.0
**Built for:** Hermes Agent · Claude Code · Codex · Every AI Agent

---

> ⚡ *"Your code's best friend — whether human or AI."*
