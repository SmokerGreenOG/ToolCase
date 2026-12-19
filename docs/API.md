# ToolCase API Reference

> Generated from `tools_config.json` for ToolCase 5.6.0.
> Regenerate with `python improve.py --generate-docs docs/API.md`.

Generated: 2026-07-06T13:22:27+00:00

## Tool index

| Tool | Category | Type | Risk |
|---|---|---|---|
| [improve.py](#improvepy) | Analyse & Code Quality | Scan | Low |
| [multiscan.py](#multiscanpy) | Analyse & Code Quality | Scan | Low |
| [complexity.py](#complexitypy) | Analyse & Code Quality | Analyze | Low |
| [depgraph.py](#depgraphpy) | Analyse & Code Quality | Analyze | Low |
| [patch_preview.py](#patch_previewpy) | Analyse & Code Quality | Patch | Low |
| [dead_code_finder.py](#dead_code_finderpy) | Analyse & Code Quality | Analyze | Low |
| [security_scan.py](#security_scanpy) | Security & Environment | Scan | Low |
| [env_check.py](#env_checkpy) | Security & Environment | Scan | Low |
| [dependency_audit.py](#dependency_auditpy) | Security & Environment | Analyze | Low |
| [project_doctor.py](#project_doctorpy) | Project Health & Diagnostics | Analyze | Low |
| [workspace_indexer.py](#workspace_indexerpy) | Project Health & Diagnostics | Index | Low |
| [test_runner.py](#test_runnerpy) | Project Health & Diagnostics | Execute | Medium |
| [agent_memory.py](#agent_memorypy) | Project Health & Diagnostics | Memory | Low |
| [route_scanner.py](#route_scannerpy) | Frontend/Backend & UI | Scan | Low |
| [frontend_backend_linker.py](#frontend_backend_linkerpy) | Frontend/Backend & UI | Analyze | Low |
| [ui_consistency.py](#ui_consistencypy) | Frontend/Backend & UI | Analyze | Low |
| [feature_gap_analyzer.py](#feature_gap_analyzerpy) | Frontend/Backend & UI | Analyze | Low |
| [rollback.py](#rollbackpy) | Lifecycle & Recovery | Restore | High |
| [todo_tracker.py](#todo_trackerpy) | Lifecycle & Recovery | Scan | Low |
| [command_guard.py](#command_guardpy) | Agent Safety | Guard | Medium |
| [safe_run.py](#safe_runpy) | Agent Safety | Guard | High |
| [file_guard.py](#file_guardpy) | Agent Safety | Guard | High |
| [permission_audit.py](#permission_auditpy) | Security & Environment | Guard | Low |
| [api_contract_checker.py](#api_contract_checkerpy) | Frontend/Backend & UI | Analyze | Low |
| [fake_ui_detector.py](#fake_ui_detectorpy) | Frontend/Backend & UI | Analyze | Low |
| [button_action_scanner.py](#button_action_scannerpy) | Frontend/Backend & UI | Scan | Low |
| [state_inspector.py](#state_inspectorpy) | Frontend/Backend & UI | Analyze | Low |
| [build_doctor.py](#build_doctorpy) | Build, Test & Release | Execute | Medium |
| [log_viewer.py](#log_viewerpy) | Project Health & Diagnostics | Analyze | Low |
| [error_explainer.py](#error_explainerpy) | Project Health & Diagnostics | Analyze | Low |
| [release_packager.py](#release_packagerpy) | Build, Test & Release | Release | Medium |
| [changelog_generator.py](#changelog_generatorpy) | Build, Test & Release | Analyze | Low |
| [backup_manager.py](#backup_managerpy) | Agent Safety | Backup | High |
| [docs_sync.py](#docs_syncpy) | Lifecycle & Recovery | Analyze | Low |
| [skill_installer.py](#skill_installerpy) | Skills & Memory | Skill | Medium |
| [self_improve_loop.py](#self_improve_looppy) | Analyse & Code Quality | Workflow | Medium |
| [php_checker.py](#php_checkerpy) | Analyse & Code Quality | Scan | Low |
| [php_complexity.py](#php_complexitypy) | Analyse & Code Quality | Analyze | Low |
| [php_depgraph.py](#php_depgraphpy) | Analyse & Code Quality | Analyze | Low |
| [php_dead_code.py](#php_dead_codepy) | Analyse & Code Quality | Analyze | Low |
| [php_config_audit.py](#php_config_auditpy) | Security & Environment | Scan | Low |
| [php_version_audit.py](#php_version_auditpy) | Analyse & Code Quality | Analyze | Low |
| [php_test_runner.py](#php_test_runnerpy) | Build, Test & Release | Execute | Medium |
| [php_dep_audit.py](#php_dep_auditpy) | Security & Environment | Execute | Medium |
| [code_churn_analyzer.py](#code_churn_analyzerpy) | Meta & AI | Analyze | Low |
| [config_validator.py](#config_validatorpy) | Config & Docs | Validate | Low |
| [dependency_visualizer.py](#dependency_visualizerpy) | Meta & AI | Analyze | Low |
| [docs_sync_auto_fix.py](#docs_sync_auto_fixpy) | Config & Docs | Modify | Medium |
| [git_workflow_checker.py](#git_workflow_checkerpy) | Config & Docs | Analyze | Low |
| [license_checker.py](#license_checkerpy) | Config & Docs | Validate | Low |
| [performance_profiler.py](#performance_profilerpy) | Meta & AI | Analyze | Low |
| [prompt_optimizer.py](#prompt_optimizerpy) | Meta & AI | Analyze | Low |
| [recursive_self_improve.py](#recursive_self_improvepy) | Meta & AI | Workflow | Medium |
| [type_coverage.py](#type_coveragepy) | Meta & AI | Analyze | Low |
| [apk_reverse_suite/analyze.py](#apk_reverse_suiteanalyzepy) | Analyse & Code Quality | Reverse Engineering | Low |
| [rsi_llm_bridge.py](#rsi_llm_bridgepy) | Meta & AI | Bridge | Low |
| [rsi_report_html.py](#rsi_report_htmlpy) | Meta & AI | Report | Low |
| [rsi_apply_docs.py](#rsi_apply_docspy) | Meta & AI | Modify | Medium |
| [scan_reliability.py](#scan_reliabilitypy) | Meta & AI | Meta | Low |
| [release_readiness.py](#release_readinesspy) | Meta & AI | Release | Low |
| [sarif_exporter.py](#sarif_exporterpy) | Meta & AI | Export | Low |
| [check_syntax.py](#check_syntaxpy) | Analyse & Code Quality | Analyse | Low |

## improve.py

Syntax check + lint (lange regels, trailing whitespace, TODO/FIXME markers)

- Category: Analyse & Code Quality
- Type: Scan
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py <file>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| target | argument |  |  |  | Bestand of directory om te analyseren |
| --code, -c | option |  |  |  | Code snippet direct analyseren |
| --recursive, -r | option |  |  |  | Recursief door directories (default: aan) |
| --no-recursive | option |  |  |  | Alleen top-level .py bestanden scannen |
| --verbose, -v | option |  |  |  | Uitgebreide uitvoer |
| --version | option |  |  |  |  |
| --list-tools | option |  |  |  | Toon alle beschikbare tools in de ToolCase |
| --json-config | option |  |  |  | Output tool configuratie als JSON |
| --verify-install | option |  |  |  | Controleer of ToolCase correct is geinstalleerd |
| --generate-docs | option | OUTPUT |  |  | Genereer API-documentatie uit tools_config.json |
| --docs-format | option |  | markdown, html, both | markdown | Documentatieformaat voor --generate-docs (default: markdown) |
| --multiscan, -m | option | PATH |  |  | Multi-taal scan: detecteer issues in .py/.ts/.tsx/.rs bestanden |
| --complexity, -x | option | PATH |  |  | Cyclomatische complexiteitsanalyse van functies |
| --depgraph, -d | option | PATH |  |  | Import/export dependency graph van de codebase |
| --core-scan, -a | option | PATH |  |  | Draai core read-only tools (10 tools) |
| --security-scan | option | PATH |  |  | Security scan: detecteer hardcoded secrets en risico's |
| --env-check | option | PATH |  |  | Environment check: controleer env variabelen en config |
| --project-doctor | option | PATH |  |  | Project doctor: diagnoseer project gezondheid |
| --route-scanner | option | PATH |  |  | Route scanner: vind frontend routes en navigatie |
| --fe-be-link | option | PATH |  |  | Frontend-backend linker: cross-ref API endpoints |
| --dead-code | option | PATH |  |  | Dead code finder: vind ongebruikte imports/functies |
| --todo-tracker | option | PATH |  |  | TODO tracker: scan voor TODO/FIXME/HACK markers |
| --test-runner | option | PATH |  |  | Test runner: discover en run tests |
| --patch-preview | option | FILE |  |  | Patch preview: toon diff voor wijzigingen |
| --rollback | option | ('ACTION', 'TARGET') |  |  | Rollback: herstel .bak backups |
| --dep-audit | option | PATH |  |  | Dependency audit: check dependency status |
| --workspace-index | option | PATH |  |  | Workspace index: indexeer en analyseer workspace |
| --agent-memory | option | PATH |  |  | Agent memory: toon Hermes agent state |
| --ui-consistency | option | PATH |  |  | UI consistency: check UI patroon consistentie |
| --feature-gap | option | PATH |  |  | Feature gap analyzer: vind frontend/backend gaten |
| --command-guard | option | CMD |  |  | Guard: controleer terminal commands op veiligheid |
| --safe-run | option | ('CMD', 'ARGS') |  |  | Guard: veilige subprocess executor met workspace containment |
| --file-guard | option | FILE |  |  | Guard: bescherm belangrijke bestanden tegen overschrijven |
| --permission-audit | option |  |  |  | Audit: controleer agent permissies |
| --api-contract | option | PATH |  |  | Analyze: controleer frontend-backend API contracten |
| --fake-ui | option | PATH |  |  | Analyze: detecteer fake/demo UI in projecten |
| --button-scan | option | PATH |  |  | Scan: zoek buttons/forms zonder echte actie |
| --state-inspect | option | PATH |  |  | Analyze: inspecteer React/Vue/Svelte state usage |
| --build-doctor | option | PATH |  |  | Execute: diagnosticeer build problemen |
| --log-viewer | option | PATH |  |  | Analyze: vind logs en vat errors samen |
| --error-explain | option | ERROR |  |  | Analyze: vertaal error/traceback naar uitleg + fix |
| --release-package | option | PATH |  |  | Release: maak release package met checks |
| --changelog | option | PATH |  |  | Analyze: genereer changelog uit git/patch history |
| --backup-mgr | option | ('ACTION', 'TARGET') |  |  | Backup: beheer snapshots en backups (snapshot\|restore\|list\|diff) |
| --docs-sync | option | PATH |  |  | Analyze: check of README/docs kloppen met code |
| --skill-install | option | SKILL |  |  | Skill: installeer en valideer Hermes/Sabine skill |
| --php-check | option | PATH |  |  | Scan: PHP code quality & security checker |
| --php-complexity | option | PATH |  |  | Analyze: PHP cyclomatic complexity |
| --php-depgraph | option | PATH |  |  | Analyze: PHP dependency graph |
| --php-dead-code | option | PATH |  |  | Analyze: PHP dead code finder |
| --php-config-audit | option | PATH |  |  | Security: PHP config audit (php.ini, .env, .htaccess) |
| --php-version-audit | option | PATH |  |  | Compat: PHP version compatibility check |
| --php-test-runner | option | PATH |  |  | Execute: PHP test runner (PHPUnit/Pest) |
| --php-dep-audit | option | PATH |  |  | Security: Composer dependency auditor |
| --apk-reverse | option | APK |  |  | Reverse: Android APK reverse engineering suite — safe extraction, secrets, risk scoring, HTML+JSON reports |
| --self-improve | option |  |  |  | ♻️  Self-improve: 13-step autonome verbeteringsloop |
| --target | option |  |  |  | Workspace path voor --self-improve |
| --dry-run | option |  |  |  | Self-improve analyse only; wijzig geen bestanden |
| --apply | option |  |  |  | Self-improve apply mode met backup/test/rollback |
| --safe-only | option |  |  |  | Self-improve safe-only mode |
| --cycles | option |  |  |  | Aantal self-improve cycli |
| --focus | option |  | all, docs, security, code-quality, tests |  | Focus voor self-improve |
| --json | option |  |  |  | Self-improve output als JSON |

## multiscan.py

Multi-language scanner voor Python, TypeScript, TSX en Rust bestanden

- Category: Analyse & Code Quality
- Type: Scan
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --multiscan <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  |  | Bestand of directory om te scannen |
| --lang, -l | option |  |  |  | Filters op taal (comma-separated: py,ts,tsx,rs) |
| --limit, -m | option |  |  |  |  |
| --json, -j | option |  |  |  | Output als JSON |
| --version | option |  |  |  |  |

## complexity.py

Meet cyclomatic complexity, cognitive load en te grote functies

- Category: Analyse & Code Quality
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --complexity <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  |  | Bestand of directory om te analyseren |
| --recursive, -r | option |  |  |  | Recursief scannen |
| --json | option |  |  |  | JSON output |
| --threshold, -t | option |  |  | 0 | Alleen functies rapporteren met complexiteit > N |

## depgraph.py

Visualiseer imports/exports, dependency graph en circular dependencies

- Category: Analyse & Code Quality
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --depgraph <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  |  | Root directory or file to analyse |
| --depth | option |  |  |  | Maximum tree depth (default: 3) |
| --json | option |  |  |  | Output as JSON instead of tree |
| --external | option |  |  |  | Include external library imports |
| --cycles | option |  |  |  | Detect and report circular dependencies |

## patch_preview.py

Toon diff preview voordat een patch wordt toegepast

- Category: Analyse & Code Quality
- Type: Patch
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --patch-preview <file>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| target | argument |  |  |  | Bestand om te previewen |
| --code, -c | option |  |  |  | Code snippet direct previewen |
| --side-by-side, -s | option |  |  |  | Toon side-by-side vergelijking |
| --json, -j | option |  |  |  | Output als JSON |
| --max-line, -m | option |  |  |  |  |
| --version | option |  |  |  |  |

## dead_code_finder.py

Vind ongebruikte imports, ongebruikte functies en commented-out codeblokken

- Category: Analyse & Code Quality
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --dead-code <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Bestand of directory |
| --json, -j | option |  |  |  | Output als JSON |
| --threshold, -t | option |  |  | 3 | Min regels commented code (default: 3) |
| --version | option |  |  |  |  |

## security_scan.py

Detecteer hardcoded API keys, tokens, passwords, private keys, eval/exec, SQL injection en shell injection risico's

- Category: Security & Environment
- Type: Scan
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --security-scan <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  |  | Bestand of directory om te scannen |
| --json, -j | option |  |  |  | Output als JSON |
| --patterns-only, -p | option |  |  |  | Groepeer resultaten per patroon i.p.v. per file |
| --version | option |  |  |  |  |

## env_check.py

Controleer .env, ontbrekende variabelen, gegenereerde .env.example en cross-reference met code

- Category: Security & Environment
- Type: Scan
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --env-check <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| action | argument |  |  | check | 'check' (default) of 'init' (genereer .env.example) |
| path | argument |  |  | . | Project root directory |
| --template, -t | option |  |  |  | Path to .env.example template |
| --json, -j | option |  |  |  | Output als JSON |
| --version | option |  |  |  |  |

## dependency_audit.py

Audit Python/Node/Rust dependencies op kwetsbaarheden, unpinned versions en verdachte packages

- Category: Security & Environment
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --dep-audit <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Project root |
| --json, -j | option |  |  |  | Output als JSON |
| --check-versions, -v | option |  |  |  | Check minimum recommended versions |
| --version | option |  |  |  |  |

## project_doctor.py

Diagnoseer projectstructuur, ontbrekende __init__.py, lege directories, naming conventions, git status en grote bestanden

- Category: Project Health & Diagnostics
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --project-doctor <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Project root directory |
| --fix, -f | option |  |  |  | Probeer auto-fixes |
| --deep | option |  |  |  | Diepere analyse (naming, large files) |
| --json, -j | option |  |  |  | Output als JSON |
| --version | option |  |  |  |  |

## workspace_indexer.py

Indexeer workspace per taal/grootte, vind duplicaten, glob search en ASCII tree

- Category: Project Health & Diagnostics
- Type: Index
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --workspace-index <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Project root |
| --json, -j | option |  |  |  | Output als JSON |
| --tree, -t | option |  |  |  | ASCII directory tree |
| --duplicates, -d | option |  |  |  | Find duplicate filenames |
| --search, -s | option |  |  |  | Search by glob pattern |
| --version | option |  |  |  |  |

## test_runner.py

Discover en run tests zoals pytest, unittest, vitest, jest en cargo test

- Category: Project Health & Diagnostics
- Type: Execute
- Risk: Medium
- Read-only: no
- Approval required: yes

Example:

```console
python improve.py --test-runner <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Project root |
| --dry-run, -d | option |  |  |  | Alleen test discovery, niet uitvoeren |
| --verbose, -v | option |  |  |  | Uitgebreide output |
| --json, -j | option |  |  |  | Output als JSON |
| --pattern, -p | option |  |  |  | Custom test file pattern |
| --version | option |  |  |  |  |

## agent_memory.py

Toon en beheer Hermes agent state: config, providers, profiles, skills, plugins, memory en cron

- Category: Project Health & Diagnostics
- Type: Memory
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --agent-memory <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| --config, -c | option |  |  |  | Toon config info |
| --skills, -s | option |  |  |  | Toon skills |
| --session | option |  |  |  | Toon session info |
| --json, -j | option |  |  |  | Output als JSON |
| --version | option |  |  |  |  |

## route_scanner.py

Scan frontend routes in React/TS/Next.js projecten en vind ongebruikte routes of orphaned pages

- Category: Frontend/Backend & UI
- Type: Scan
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --route-scanner <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Project root |
| --json, -j | option |  |  |  | Output als JSON |
| --unused, -u | option |  |  |  | Toon ongebruikte routes |
| --graph, -g | option |  |  |  | Toon ASCII route dependency graph |
| --version | option |  |  |  |  |

## frontend_backend_linker.py

Cross-reference frontend API calls met backend endpoint definitions en vind orphans, method mismatches en param mismatches

- Category: Frontend/Backend & UI
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --fe-be-link <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Project root |
| --api-prefix, -p | option |  |  | /api | API prefix voor backend routes (default: /api) |
| --json, -j | option |  |  |  | Output als JSON |
| --fix, -f | option |  |  |  | Probeer mismatches te fixen (experimenteel) |
| --version | option |  |  |  |  |

## ui_consistency.py

Check UI consistentie: CSS vars vs hardcoded hex, naming conventions en inline class styling ratio

- Category: Frontend/Backend & UI
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --ui-consistency <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Project root |
| --json, -j | option |  |  |  | Output als JSON |
| --tailwind, -t | option |  |  |  | Tailwind CSS mode (extra checks) |
| --strict, -s | option |  |  |  | Strict mode (lagere tolerantie) |
| --version | option |  |  |  |  |

## feature_gap_analyzer.py

Vind feature gaps tussen frontend en backend: missing error handling, loading states en validation

- Category: Frontend/Backend & UI
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --feature-gap <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Project root |
| --json, -j | option |  |  |  | Output als JSON |
| --deep, -d | option |  |  |  | Diepere analyse (patronen, error handling) |
| --version | option |  |  |  |  |

## rollback.py

Herstel .bak backups: list, restore enkel/alle en toon inhoud met safety checks

- Category: Lifecycle & Recovery
- Type: Restore
- Risk: High
- Read-only: no
- Approval required: yes

Example:

```console
python improve.py --rollback <action> <target>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| action | argument |  | list, restore, show |  | list: toon backups, restore: herstel, show: toon inhoud |
| target | argument |  |  |  | Bestand, .bak bestand of directory |
| --all, -a | option |  |  |  | Herstel alle backups in een directory |
| --from, -f | option | DIR |  |  | Directory met de backups |
| --preview, -p | option |  |  |  | Preview alleen (niet herstellen) |
| --json, -j | option |  |  |  | Output als JSON |
| --limit, -l | option |  |  | 20 | Max regels voor show (default: 20) |
| --confirm, -c | option |  |  |  | Automatisch bevestigen (geen prompt) |
| --version | option |  |  |  |  |

## todo_tracker.py

Scan TODO/FIXME/HACK/XXX/BUG met assignees, prioriteiten en per-file report

- Category: Lifecycle & Recovery
- Type: Scan
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --todo-tracker <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Bestand of directory |
| --json, -j | option |  |  |  | Output als JSON |
| --assignees, -a | option |  |  |  | Toon toegewezen personen |
| --priority-only, -p | option |  | high, medium, low |  | Filter op priority |
| --version | option |  |  |  |  |

## command_guard.py

Controleert terminal commands voordat de agent ze mag uitvoeren. Detecteert/blokkeert rm -rf, del /s, format, curl|sh, wget|sh, powershell download execute en gevaarlijke chmod/chown

- Category: Agent Safety
- Type: Guard
- Risk: Medium
- Read-only: no
- Approval required: yes

Example:

```console
python command_guard.py <command>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| commands | argument |  |  |  | Command(s) to check |
| --json, -j | option |  |  |  | Output results as JSON |
| --explain, -e | option |  |  |  | Show extended explanation even for safe commands |
| --batch, -b | option | CMD |  |  | Check multiple commands in batch mode |
| --stdin, -i | option |  |  |  | Read commands from stdin (one per line) |
| --list-patterns, -l | option |  |  |  | List all known dangerous/warning patterns |
| --version, -V | option |  |  |  |  |

## safe_run.py

Centrale veilige subprocess executor. Blokkeert python -c, powershell -EncodedCommand, docker prune, rm -rf, curl|sh en shell interpreters. Dwingt workspace containment en approval af.

- Category: Agent Safety
- Type: Guard
- Risk: High
- Read-only: no
- Approval required: yes

Example:

```console
python safe_run.py run <command> --workspace <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| command | argument |  |  |  | Command to classify. |
| --json | option |  |  |  | Output as JSON. |
| --verbose, -v | option |  |  |  | Verbose output. |
| command | argument |  |  |  | Command to execute. |
| --workspace, -w | option |  |  |  | Restrict to workspace directory. |
| --risk | option |  | safe, low, medium, high | medium | Maximum allowed risk level (default: medium). |
| --approve | option |  |  |  | Approve medium/high risk execution. |
| --allow-shell | option |  |  |  | Allow shell interpreter execution (python -c, bash -c). |
| --allow-encoded | option |  |  |  | Allow encoded commands (PowerShell -EncodedCommand). |
| --timeout | option |  |  | 300 | Timeout in seconds (default: 300). |
| --json | option |  |  |  | Output as JSON. |

## file_guard.py

Beschermt belangrijke bestanden (.env, package.json, config) tegen overschrijven. Laat diff zien, vraagt approval en blokkeert mass-edit/delete operaties

- Category: Agent Safety
- Type: Guard
- Risk: High
- Read-only: no
- Approval required: yes

Example:

```console
python file_guard.py <file>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| --json | option |  |  |  | Output results in JSON format instead of human-readable text. |
| --force, -f | option |  |  |  | Skip user approval prompts (use with caution). |
| path | argument |  |  |  | Path to the file to check |
| path | argument |  |  |  | Path to the protected file |
| content | argument |  |  |  | New content (optional; reads from stdin if omitted) |
| path | argument |  |  |  | Path to the file to write |
| content | argument |  |  |  | New content (optional; reads from stdin if omitted) |
| path | argument |  |  |  | Path to the file to delete |
| source | argument |  |  |  | Source path |
| destination | argument |  |  |  | Destination path |
| paths | argument |  |  |  | Paths to check |
| path | argument |  |  |  | Path to the file to back up |
| path | argument |  |  |  | Directory to scan (default: current working directory) |

## permission_audit.py

Controleert welke rechten de agent heeft: lezen, schrijven, terminal, dependencies, .env lezen, internet, buiten workspace schrijven

- Category: Security & Environment
- Type: Guard
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python permission_audit.py
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| --json | option |  |  |  | Output results as JSON (includes reason field). |

## api_contract_checker.py

Controleert of frontend API calls overeenkomen met backend endpoints: endpoint path, HTTP method, request body, response field mismatches en ontbrekende error/loading handling

- Category: Frontend/Backend & UI
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python api_contract_checker.py <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Project root path to scan |
| --api-prefix, -p | option |  |  | /api | API prefix for backend routes (default: /api) |
| --json, -j | option |  |  |  | Output results as JSON |
| --strict, -s | option |  |  |  | Exit with code 2 on warnings, 1 on errors |
| --version | option |  |  |  |  |

## fake_ui_detector.py

Detecteert of een app alleen demo/fake UI toont: hardcoded files, mock project tree, demo responses, placeholder routes, buttons zonder echte actie, fake terminal output

- Category: Frontend/Backend & UI
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python fake_ui_detector.py --frontend <path> --backend <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Project root to scan |
| --json, -j | option |  |  |  | Output as JSON |
| --threshold, -t | option |  |  | 0.0 | Minimum score threshold to exit with code 1 (default: 0.0) |
| --verbose, -v | option |  |  |  | Show per-file scanning progress |
| --version | option |  |  |  |  |

## button_action_scanner.py

Zoekt knoppen, forms en menu-items die geen echte actie hebben: buttons zonder onClick, lege onClick, forms zonder submit, disabled buttons zonder reden, href='#'

- Category: Frontend/Backend & UI
- Type: Scan
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python button_action_scanner.py <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | File or directory to scan |
| --json | option |  |  |  | Output results as JSON (machine-readable) |
| --threshold | option |  |  | 0 | Minimum number of issues to exit with code 1 (default: 0) |
| --min-severity | option |  | info, warning, error | info | Minimum severity level to report (default: info) |
| --exclude | option |  |  | [] | Additional directory names to exclude (can be used multiple times) |

## state_inspector.py

Analyseert React/Vue/Svelte state usage: useState die nooit verandert, useEffect zonder dependency sanity, unused state/props, ontbrekende loading/error state

- Category: Frontend/Backend & UI
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python state_inspector.py <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Project root directory |
| --json, -j | option |  |  |  | Output as JSON |
| --threshold, -t | option |  |  | 3 | Minimum occurrences to report (default: 3) |
| --version | option |  |  |  |  |

## build_doctor.py

Diagnostiek voor buildproblemen: npm run build, vite build, tsc --noEmit, Python import errors, missing imports, verkeerde tsconfig/alias paden, broken package scripts

- Category: Build, Test & Release
- Type: Execute
- Risk: Medium
- Read-only: no
- Approval required: yes

Example:

```console
python build_doctor.py --npm <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Project root directory to diagnose |
| --json, -j | option |  |  |  | Output as JSON |
| --fix, -f | option |  |  |  | Attempt auto-fixes (install missing deps where possible) |
| --checks, -c | option |  | npm, vite, next, tsc, python, scripts, deps |  | Run specific checks only |
| --version | option |  |  |  |  |

## log_viewer.py

Vindt logs en vat errors samen: scant logs/, *.log, npm-debug.log, tracebacks, backend errors, crash reports

- Category: Project Health & Diagnostics
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python log_viewer.py <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Project root directory to scan for log files |
| --json, -j | option |  |  |  | Output as JSON |
| --since | option |  |  |  | Only show errors after this date (YYYY-MM-DD) |
| --type | option |  |  |  | Comma-separated list of error categories to show (python,backend,frontend,node,database,infra,crash,build,security) |
| --version | option |  |  |  |  |

## error_explainer.py

Pakt een error/traceback en vertaalt die naar normale uitleg plus fix suggestions

- Category: Project Health & Diagnostics
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python error_explainer.py <error_message>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| message | argument |  |  |  | Error message, traceback, or log snippet to analyse. |
| --json | option |  |  |  | Output the explanation as JSON. |

## release_packager.py

Maakt een release package: preflight checks, tests/build run, .env guard, release folder, zip, changelog, install instructies. Blokkeert als .env/API keys gevonden zijn of build/tests falen

- Category: Build, Test & Release
- Type: Release
- Risk: Medium
- Read-only: no
- Approval required: yes

Example:

```console
python release_packager.py <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Project root directory |
| --version, -V | option | X.Y.Z |  |  | Override version number |
| --json, -j | option |  |  |  | Output as JSON |
| --skip-tests | option |  |  |  | Skip test execution step |
| --skip-build | option |  |  |  | Skip build step |
| --dry-run | option |  |  |  | Run all checks but do not package anything |
| --no-clean | option |  |  |  | Skip cleaning temporary files |

## changelog_generator.py

Maakt automatisch een changelog uit git diff, patches of tool reports (Added/Fixed/Changed/Security/Removed format)

- Category: Build, Test & Release
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python changelog_generator.py <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| --git-log | option | RANGE |  |  | Read commits via `git log` (default range: HEAD) |
| --git-diff | option | RANGE |  |  | Read file changes via `git diff --stat` (default range: HEAD) |
| --patches | option | DIR |  |  | Directory containing .patch / .diff / .txt files |
| --stdin | option |  |  | False | Read changelog lines from stdin |
| --json | option |  |  | False | Output as JSON instead of Markdown |
| --cwd | option |  |  |  | Working directory for git commands (default: current dir) |

## backup_manager.py

Beheert snapshots en backups: maak snapshot voor patches, bewaar vorige versies, backup history, diff, restore per bestand of volledige snapshot

- Category: Agent Safety
- Type: Backup
- Risk: High
- Read-only: no
- Approval required: yes

Example:

```console
python backup_manager.py <action> <target>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| --json | option |  |  |  | Output results as JSON. |
| path | argument |  |  |  | File or directory to snapshot. |
| path | argument |  |  |  | Optional path to filter snapshots. |
| snapshot_id | argument |  |  |  | Snapshot ID (YYYY-MM-DD-HHMMSS). |
| file | argument |  |  |  | Optional specific file to diff. |
| snapshot_id | argument |  |  |  | Snapshot ID (YYYY-MM-DD-HHMMSS). |
| --force | option |  |  |  | Skip confirmation prompt for destructive restore. |
| snapshot_id | argument |  |  |  | Snapshot ID (YYYY-MM-DD-HHMMSS). |
| file | argument |  |  |  | File to restore. |
| --force | option |  |  |  | Skip confirmation prompt for destructive restore. |
| --keep | option |  |  |  |  |
| --force | option |  |  |  | Skip confirmation prompt for destructive prune. |

## docs_sync.py

Controleert of README/docs overeenkomen met echte code: terminal support claims, feature claims, install instructies en ontbrekende/oude documentatie

- Category: Lifecycle & Recovery
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python docs_sync.py <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Project root directory to check (default: current directory) |
| --json | option |  |  |  | Output results as JSON (machine-readable) |
| --verbose, -v | option |  |  |  | Show detailed diagnostic information |

## skill_installer.py

Installeert en valideert Hermes/Sabine skills: folder structuur, metadata, commands/prompts, permissions, tool dependencies en registry updates

- Category: Skills & Memory
- Type: Skill
- Risk: Medium
- Read-only: no
- Approval required: yes

Example:

```console
python skill_installer.py <skill_name>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| skill_path | argument |  |  |  | Pad naar de skill directory |
| --fix, -f | option |  |  |  | Probeer auto-fixes (indien van toepassing) |
| --json, -j | option |  |  |  | Output als JSON |
| source | argument |  |  |  | Skill naam of pad naar skill directory |
| --force, -f | option |  |  |  | Forceer installatie (overschrijf bestaand, negeer fouten, sta symlinks toe) |
| --trust-executables | option |  |  |  | Maak command bestanden uitvoerbaar (alleen voor vertrouwde skill packages) |
| --json, -j | option |  |  |  | Output als JSON |
| skill_name | argument |  |  |  | Naam van de geïnstalleerde skill |
| --json, -j | option |  |  |  | Output als JSON |
| --json, -j | option |  |  |  | Output als JSON |
| --json, -j | option |  |  |  | Output als JSON (global, voor subcommands) |

## self_improve_loop.py

13-step autonome self-improvement loop met dry-run, safe-only, apply, test en rollback checks

- Category: Analyse & Code Quality
- Type: Workflow
- Risk: Medium
- Read-only: no
- Approval required: yes

Example:

```console
python self_improve_loop.py <path> [--dry-run] [--cycles N] [--json]
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| target | argument |  |  | . | Workspace path (default: current directory) |
| --dry-run | option |  |  |  | Analyse only — no files modified, show plan |
| --apply | option |  |  |  | Apply mode — backup, preview, test, rollback on failure |
| --safe-only | option |  |  |  | Only trailing whitespace, formatting, docs, __init__.py fixes |
| --cycles | option |  |  | 1 |  |
| --json | option |  |  |  | Output machine-readable JSON |
| --no-report | option |  |  |  | Do not write a report file to the target workspace |
| --focus | option |  | all, docs, security, code-quality, tests | all | Focus scanning on a specific area |

## php_checker.py

PHP code quality & security checker: syntax (php -l), SQL injection, XSS, file inclusion, command injection, eval, hardcoded secrets, deprecated mysql_*, display_errors, short open tags, and more

- Category: Analyse & Code Quality
- Type: Scan
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --php-check <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  |  | PHP file or directory to scan |
| --recursive, -r | option |  |  |  | Recursively scan directories |
| --limit, -l | option |  |  |  |  |
| --json, -j | option |  |  |  | Output as JSON |
| --security-only | option |  |  |  | Only run security checks (skip code quality) |
| --version | option |  |  |  |  |

## php_complexity.py

PHP cyclomatic complexity & cognitive load analyzer per function/method

- Category: Analyse & Code Quality
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --php-complexity <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  |  | PHP file or directory |
| --recursive, -r | option |  |  |  | Recursive scan |
| --json, -j | option |  |  |  | JSON output |
| --threshold, -t | option |  |  |  |  |
| --version | option |  |  |  |  |

## php_depgraph.py

PHP dependency graph: include/require chains, namespaces, class refs, circular deps

- Category: Analyse & Code Quality
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --php-depgraph <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  |  | PHP file or directory |
| --recursive, -r | option |  |  |  | Recursive scan |
| --json, -j | option |  |  |  | JSON output |
| --version | option |  |  |  |  |

## php_dead_code.py

PHP dead code: unused functions/classes, empty functions, commented-out code

- Category: Analyse & Code Quality
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --php-dead-code <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  |  | PHP file or directory |
| --recursive, -r | option |  |  |  |  |
| --json, -j | option |  |  |  |  |
| --version | option |  |  |  |  |

## php_config_audit.py

PHP config audit: php.ini, .env, .htaccess, display_errors, session security

- Category: Security & Environment
- Type: Scan
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --php-config-audit <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  |  | PHP project directory |
| --json, -j | option |  |  |  |  |
| --version | option |  |  |  |  |

## php_version_audit.py

PHP version compatibility: deprecated/removed functions for PHP 5.x-8.x

- Category: Analyse & Code Quality
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --php-version-audit <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  |  | PHP file or directory |
| --recursive, -r | option |  |  |  |  |
| --target | option |  |  | 8.1 | Target PHP version (default: 8.1) |
| --json, -j | option |  |  |  |  |
| --version | option |  |  |  |  |

## php_test_runner.py

PHP test runner: discover + run PHPUnit/Pest tests with coverage

- Category: Build, Test & Release
- Type: Execute
- Risk: Medium
- Read-only: no
- Approval required: yes

Example:

```console
python improve.py --php-test-runner <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  |  | PHP project directory |
| --filter | option | TEST |  |  | Filter tests by name |
| --coverage | option |  |  |  | Generate coverage report |
| --json, -j | option |  |  |  |  |
| --dry-run | option |  |  |  | Discover tests only, don't run |
| --version | option |  |  |  |  |

## php_dep_audit.py

Composer dependency audit: vulnerabilities, outdated packages, license check

- Category: Security & Environment
- Type: Execute
- Risk: Medium
- Read-only: no
- Approval required: yes

Example:

```console
python improve.py --php-dep-audit <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  |  | PHP project directory with composer.json |
| --json, -j | option |  |  |  | JSON output |
| --skip-audit | option |  |  |  | Skip vulnerability scan |
| --skip-outdated | option |  |  |  | Skip outdated check |
| --version | option |  |  |  |  |

## code_churn_analyzer.py

Analyseert wijzigingsfrequentie en bestandsgrootte om risicovolle hotspots te vinden

- Category: Meta & AI
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python code_churn_analyzer.py <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| --json, -j | option |  |  |  |  |

## config_validator.py

Valideert tools_config.json, manifest.json, scripts en categorie-toewijzingen

- Category: Config & Docs
- Type: Validate
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python config_validator.py [--json]
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| target | argument |  |  |  | Optional target path (default: ToolCase project root) |
| --json, -j | option |  |  |  | JSON output |

## dependency_visualizer.py

Genereert Mermaid dependencydiagrammen voor Python-projecten

- Category: Meta & AI
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python dependency_visualizer.py <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Workspace |
| --json, -j | option |  |  |  |  |
| --mermaid-only, -m | option |  |  |  | Alleen Mermaid output |
| --version | option |  |  |  |  |

## docs_sync_auto_fix.py

Synchroniseert tool- en testtellingen in README.md

- Category: Config & Docs
- Type: Modify
- Risk: Medium
- Read-only: no
- Approval required: yes

Example:

```console
python docs_sync_auto_fix.py [--dry-run]
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| --dry-run, -n | option |  |  |  | Toon wat er zou veranderen |
| --tool-list | option |  |  |  | Genereer tool lijst voor README |
| --count | option |  |  |  | Toon tool + test counts |

## git_workflow_checker.py

Controleert branchnaam, commits en repositoryhygiëne

- Category: Config & Docs
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python git_workflow_checker.py <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| --json, -j | option |  |  |  |  |

## license_checker.py

Controleert MIT-licentietekst en rapporteert maker-attributie

- Category: Config & Docs
- Type: Validate
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python license_checker.py [--json]
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| target | argument |  |  |  | Optional target path (default: ToolCase project root) |
| --json, -j | option |  |  |  |  |

## performance_profiler.py

Detecteert statische performance-antipatronen

- Category: Meta & AI
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python performance_profiler.py <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Workspace |
| --json, -j | option |  |  |  |  |

## prompt_optimizer.py

Analyseert prompts op duidelijkheid, structuur en tokengebruik

- Category: Meta & AI
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python prompt_optimizer.py --analyze <prompt>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Bestand of directory om te scannen |
| --analyze, -a | option | PROMPT |  |  | Analyseer een directe prompt string |
| --json, -j | option |  |  |  | Output als JSON |
| --min-tokens | option |  |  | 5 | Minimum tokens voor prompt detectie (default: 5) |
| --version | option |  |  |  |  |

## recursive_self_improve.py

Voert cyclische analyse, verbetering, evaluatie en leerlussen uit

- Category: Meta & AI
- Type: Workflow
- Risk: Medium
- Read-only: no
- Approval required: yes

Example:

```console
python recursive_self_improve.py <path> [--dry-run]
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | ToolCase directory |
| --cycles, -c | option |  |  | 1 |  |
| --focus, -f | option |  | all, types, docs, code-quality, tests, security, refactor, performance, architecture, dead-code, bugs | all | Focus area (uitgebreid in v2.0) |
| --dry-run, -n | option |  |  |  | Alleen analyse, geen wijzigingen |
| --json, -j | option |  |  |  | JSON output |
| --no-report | option |  |  |  | Geen rapport of memory opslaan |
| --learn-from | option | FILE |  |  | Laad memory uit bestand |
| --human-in-loop | option |  |  |  | Vraag voor iedere fix of LLM-queueactie expliciete goedkeuring |
| --history-file | option | FILE |  |  | RSI runhistorie binnen de workspace (default: .rsi_history.json) |
| --show-history | option |  |  |  | Toon de opgeslagen RSI runhistorie en stop |
| --auto-only | option |  |  |  | Alleen auto-fixes, geen LLM queue |
| --llm-queue | option |  |  |  | Alleen LLM queue vullen, geen auto-fixes |
| --llm-eval | option |  |  |  | Evalueer LLM queue resultaten en leer ervan |
| --version | option |  |  |  |  |

## type_coverage.py

Meet typehintdekking per Python-bestand

- Category: Meta & AI
- Type: Analyze
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python type_coverage.py <path>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  | . | Workspace path |
| --json, -j | option |  |  |  |  |
| --min-funcs | option |  |  | 1 | Minimale functies om file mee te tellen |
| --version | option |  |  |  |  |

## apk_reverse_suite/analyze.py

APK reverse engineering suite: safe extraction, manifest parsing, DEX indicators, URL/secret scanning, framework detection, risk scoring, HTML+JSON reports. JADX/apktool optional.

- Category: Analyse & Code Quality
- Type: Reverse Engineering
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python improve.py --apk-reverse <file.apk>
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| --apk | option |  |  |  | Path to APK file |
| --out | option |  |  |  | Output report directory |
| --jadx | option |  |  |  | Run JADX if available on PATH |
| --apktool | option |  |  |  | Run apktool if available on PATH |

## rsi_llm_bridge.py

RSI↔Hermes LLM bridge: fix-request queue voor intelligente code verbeteringen zonder API keys. Submit, poll, en leer van LLM-gegenereerde fixes.

- Category: Meta & AI
- Type: Bridge
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python rsi_llm_bridge.py [list-pending|list-done|show <id>|stats|clear]
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| --workspace, -w | option |  |  | . | ToolCase workspace directory |
| id | argument |  |  |  | Request ID |
| id | argument |  |  |  | Request ID |
| --file | option |  |  |  | Bestandspad |
| --message | option |  |  |  | Beschrijving van de fix |
| --failed | option |  |  |  | Markeer als gefaald |
| --version | option |  |  |  |  |

## rsi_report_html.py

Genereert dark-themed HTML dashboard van RSI resultaten: Chart.js grafieken, stat cards, severity dots, cross-file analyse — ToolCase signature stijl.

- Category: Meta & AI
- Type: Report
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python rsi_report_html.py [--input <json>] [--output <html>] [--open]
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| --input, -i | option |  |  |  | Input JSON rapport (default: laatste in .rsi_reports/) |
| --output, -o | option |  |  |  |  |
| --open | option |  |  |  | Open in browser na generatie |

## rsi_apply_docs.py

Batch docstring applicator: leest RSI queue, voegt ontbrekende docstrings toe aan Python functies via AST, valideert syntax, markeert resultaten in bridge.

- Category: Meta & AI
- Type: Modify
- Risk: Medium
- Read-only: no
- Approval required: yes

Example:

```console
python rsi_apply_docs.py [--dry-run] [--id <request_id>]
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| --dry-run | option |  |  |  | Toon wat er zou gebeuren zonder te schrijven |
| --id | option |  |  |  | Verwerk alleen deze request ID |
| --version | option |  |  |  |  |

## scan_reliability.py

Meet scannerbetrouwbaarheid: found/scanned/skipped/errors per scanner, reliability score 0.0-1.0, per-file error tracking

- Category: Meta & AI
- Type: Meta
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python scan_reliability.py <path> [--json] [--scan <name>]
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| path | argument |  |  |  | Directory or file to analyze |
| --json, -j | option |  |  |  | Output as JSON |
| --summary, -s | option |  |  |  | One-line summary only |
| --scan | option |  |  |  | Specific scanners to check (default: all) |
| --version | option |  |  |  |  |

## release_readiness.py

Pre-release GO/NO-GO checklist: version consistency, tool counts, syntax, tests, security scan, install verify, generated files, changelog, git tag

- Category: Meta & AI
- Type: Release
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python release_readiness.py [--json] [--ci]
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| --json, -j | option |  |  |  | Output as JSON |
| --ci | option |  |  |  | CI mode (skip git checks) |
| --pre-tag | option |  |  |  | Pre-tag mode: skip git tag check (tag not yet created) |
| target | argument |  |  |  | Optional target path (default: ToolCase project root) |
| --version | option |  |  |  |  |

## sarif_exporter.py

Exporteer ToolCase findings als SARIF v2.1.0 voor GitHub Code Scanning integratie — toont findings direct in Security tab

- Category: Meta & AI
- Type: Export
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python sarif_exporter.py --scan security --path . -o toolcase.sarif
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| --scan, -s | option |  |  |  | Comma-separated scanner names (security, php_checker, etc.) |
| --path, -p | option |  |  | . | Path to scan (default: current dir) |
| --output, -o | option |  |  |  | Output SARIF file (default: stdout) |
| --stdin | option |  |  |  | Read JSON findings from stdin |
| --repo-root | option |  |  |  | Repository root for relative paths (default: current dir) |
| --validate | option | FILE |  |  | Validate an existing SARIF file |
| --version | option |  |  |  |  |

## check_syntax.py

Syntax checker die zowel ast.parse() als compile() gebruikt. compile() vangt from __future__ placement errors die ast.parse() stil accepteert.

- Category: Analyse & Code Quality
- Type: Analyse
- Risk: Low
- Read-only: yes
- Approval required: no

Example:

```console
python check_syntax.py [--json] [path]
```

| Parameter | Kind | Metavar | Choices | Default | Description |
|---|---|---|---|---|---|
| --json | option |  |  |  | Output results as JSON. |
| path | argument |  |  | . | Directory to scan (default: current directory). |
