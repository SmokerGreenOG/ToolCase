"""Deterministic task-to-tool selection for ToolCase.

Given a natural-language task description (Dutch or English) and optional
paths, rank the existing 63 registered tools so an agent only has to consider
the relevant subset.  Selection is a local keyword/extension heuristic: no
network calls, no model, fully deterministic.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterable

from .registry import tool_entries

MAX_LIMIT = 63
DEFAULT_LIMIT = 8

# Tokens that carry no tool-specific meaning.
STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "check", "code",
    "do", "does", "for", "from", "has", "have", "how", "i", "in", "into",
    "is", "it", "its", "me", "my", "of", "on", "or", "please", "run", "scan",
    "scanner", "that", "the", "this", "to", "tool", "tools", "use", "using",
    "we", "what", "with", "you", "your",
    "bij", "de", "deze", "die", "dit", "een", "en", "er", "geen", "het",
    "hoe", "ik", "in", "is", "kan", "maar", "met", "mijn", "naar", "niet",
    "of", "om", "op", "te", "tool", "tools", "uit", "van", "voor", "wat",
    "we", "welke", "zoek", "controleer", "analyseer", "analyse", "scan",
    "scanner", "vind", "toon", "maak", "check", "checker", "fix", "fixen",
})

# Curated alias terms per registry script.  These are the strongest signals.
# Keys must be exact tools_config.json script names (checked in tests).
TOOL_KEYWORDS: dict[str, list[str]] = {
    "improve.py": [
        "lint", "linting", "syntax", "code quality", "codekwaliteit",
        "code stijl", "trailing whitespace", "lange regels", "long lines",
        "formatting", "opmaak", "improve", "review", "code review",
    ],
    "multiscan.py": [
        "multi language", "multilanguage", "meertalig", "typescript", "tsx",
        "javascript", "rust", "meerdere talen",
    ],
    "complexity.py": [
        "complexity", "complexiteit", "cyclomatic", "cyclomatisch",
        "cognitive load", "cognitieve", "te grote functies", "large functions",
        "refactor", "onderhoudbaarheid",
    ],
    "depgraph.py": [
        "dependency graph", "dependency graaf", "imports", "import graph",
        "circular", "circular dependency", "circulaire", "afhankelijkheden",
        "dependency analyseren", "graph",
    ],
    "patch_preview.py": [
        "diff", "patch", "patch preview", "preview wijzigingen",
        "wijzigingen bekijken", "veranderingen preview",
    ],
    "dead_code_finder.py": [
        "dead code", "dode code", "ongebruikte", "unused imports",
        "unused functions", "unused code", "commented-out", "cleanup code",
    ],
    "security_scan.py": [
        "security", "beveiliging", "veiligheid", "secrets", "hardcoded",
        "api keys", "api key", "wachtwoorden", "passwords", "credentials",
        "vulnerabilities", "kwetsbaar", "kwetsbaarheden", "injection",
        "sql injection", "shell injection", "private keys", "security audit",
        "veiligheidscheck", "securityscan",
    ],
    "env_check.py": [
        "env", ".env", "environment", "environment variables",
        "omgevingsvariabelen", "env vars", "env example", "missing env",
    ],
    "dependency_audit.py": [
        "dependencies", "dependency audit", "afhankelijkheden", "packages",
        "kwetsbare packages", "unpinned", "npm audit", "pip audit",
        "dependency check", "supply chain",
    ],
    "project_doctor.py": [
        "project health", "project structuur", "projectstructuur", "structuur",
        "project doctor", "healthy project", "missing init", "__init__.py",
        "naming conventions", "grote bestanden", "project check",
    ],
    "workspace_indexer.py": [
        "index", "indexeer", "workspace", "file tree", "directory tree",
        "duplicaten", "duplicates", "bestandsoverzicht", "workspace overzicht",
    ],
    "test_runner.py": [
        "tests", "testen", "test runner", "pytest", "unittest", "jest",
        "vitest", "cargo test", "run tests", "test suite", "test suite run",
    ],
    "agent_memory.py": [
        "agent memory", "agent state", "hermes", "geheugen", "herinneringen",
        "profiles", "profielen", "providers", "cron",
    ],
    "route_scanner.py": [
        "routes", "routing", "frontend routes", "next.js", "react router",
        "pagina", "pagina's", "pages", "navigatie", "orphaned pages",
        "unused routes",
    ],
    "frontend_backend_linker.py": [
        "frontend backend", "frontend-backend", "api calls", "api call",
        "endpoints", "orphan endpoints", "method mismatch", "param mismatch",
        "backend endpoints", "fe be",
    ],
    "ui_consistency.py": [
        "ui consistency", "ui consistentie", "css vars", "hardcoded hex",
        "hardcoded kleuren", "styling", "design consistency", "ui patronen",
        "css",
    ],
    "feature_gap_analyzer.py": [
        "feature gap", "feature gaps", "ontbrekende functionaliteit",
        "missing functionality", "loading state", "loading states",
        "error handling", "validation frontend",
    ],
    "todo_tracker.py": [
        "todo", "todos", "todo's", "fixme", "hack", "xxx", "bug markers",
        "takenlijst", "openstaande taken", "markers",
    ],
    "rollback.py": [
        "rollback", "herstel", "restore", "backup terug", "terugdraaien",
        ".bak", "backup herstellen",
    ],
    "command_guard.py": [
        "command", "terminal", "shell", "rm -rf", "del /s", "command guard",
        "gevaarlijk commando", "gevaarlijke commando's", "command veiligheid",
        "shell command", "command check",
    ],
    "safe_run.py": [
        "safe run", "veilig uitvoeren", "subprocess", "workspace containment",
        "veilige subprocess", "command uitvoeren",
    ],
    "file_guard.py": [
        "file guard", "fileguard", "bescherm bestanden", "bestand beschermen",
        ".env beschermen", "overschrijven", "file protection", "protected file",
    ],
    "permission_audit.py": [
        "permissions", "permissies", "rechten", "toegang", "agent rechten",
        "permission audit", "access audit", "rechten controle",
    ],
    "api_contract_checker.py": [
        "api contract", "api contracts", "api contracten", "endpoint mismatch",
        "api mismatch", "request body", "response field", "api consistentie",
        "contract",
    ],
    "fake_ui_detector.py": [
        "fake ui", "demo ui", "mock", "placeholder", "nep ui", "dummy data",
        "mock data", "fake backend", "demo responses", "hardcoded data",
    ],
    "button_action_scanner.py": [
        "buttons", "knoppen", "forms", "onclick", "dead buttons",
        "dode knoppen", "button action", "forms without submit", "href='#'",
    ],
    "state_inspector.py": [
        "react state", "vue", "svelte", "usestate", "useeffect", "state usage",
        "state inspector", "unused state", "props",
    ],
    "build_doctor.py": [
        "build", "build error", "buildproblemen", "build doctor", "compile",
        "npm run build", "vite build", "tsc", "build problemen", "build check",
    ],
    "log_viewer.py": [
        "logs", "log files", "logbestanden", "traceback", "crash", "errors in logs",
        "log viewer", "error logs", "fouten in logs",
    ],
    "error_explainer.py": [
        "error", "foutmelding", "exception", "error uitleg", "explain error",
        "error explainer", "traceback uitleg", "fout uitleg",
    ],
    "release_packager.py": [
        "release package", "release zip", "verpakken", "release pakket",
        "package release", "publiceren", "release build",
    ],
    "changelog_generator.py": [
        "changelog", "change log", "release notes", "wijzigingen log",
        "wat is er veranderd", "changelog generator", "release beschrijving",
    ],
    "backup_manager.py": [
        "backup", "backups", "snapshot", "snapshots", "back-up", "backups maken",
        "herstelpunt", "backup beheer", "restore point",
    ],
    "docs_sync.py": [
        "docs", "documentatie", "readme", "docs sync", "documentatie klopt",
        "docs kloppen", "docs controleren", "docs mismatch",
    ],
    "skill_installer.py": [
        "skill", "skills", "installeer skill", "skill install", "hermes skill",
        "sabine skill", "skill installeren",
    ],
    "self_improve_loop.py": [
        "self improve", "self-improve", "zelfverbetering", "autonoom",
        "verbeterloop", "improvement loop", "autonome verbetering",
    ],
    "php_checker.py": [
        "php", "php security", "php checker", "php kwaliteit", "laravel",
        "wordpress", "php lint",
    ],
    "php_complexity.py": [
        "php complexity", "php complexiteit", "php functies", "php methodes",
        "php complexity check",
    ],
    "php_depgraph.py": [
        "php dependencies", "php depgraph", "php dependency", "php use statements",
        "php include", "php require",
    ],
    "php_dead_code.py": [
        "php dead code", "php dode code", "php ongebruikt", "php unused",
    ],
    "php_config_audit.py": [
        "php config", "php.ini", ".htaccess", "display_errors", "php config audit",
        "php environment", "php sessie",
    ],
    "php_version_audit.py": [
        "php version", "php versie", "php 8", "php 7", "deprecated php",
        "php compatibility", "php compatibiliteit",
    ],
    "php_test_runner.py": [
        "phpunit", "pest", "php tests", "php testen", "php test runner",
    ],
    "php_dep_audit.py": [
        "composer", "composer audit", "composer packages", "php packages",
        "php dependency audit", "php dep audit",
    ],
    "code_churn_analyzer.py": [
        "churn", "hotspots", "git history", "wijzigingsfrequentie",
        "risk hotspots", "risicovolle bestanden", "code churn",
    ],
    "config_validator.py": [
        "config validatie", "config validator", "tools_config", "manifest.json",
        "config bestanden", "config files", "configuratie controleren",
    ],
    "dependency_visualizer.py": [
        "mermaid", "diagram", "dependency diagram", "dependencies visualiseren",
        "dependency visualizer", "architecture diagram", "architectuurdiagram",
    ],
    "docs_sync_auto_fix.py": [
        "docs fix", "readme tellingen", "docs sync fix", "readme bijwerken",
        "tool counts", "test counts",
    ],
    "git_workflow_checker.py": [
        "git workflow", "git hygiëne", "branch", "branchnaam", "commits",
        "repository hygiene", "git repo check", "git status",
    ],
    "license_checker.py": [
        "license", "licentie", "mit", "compliance", "attributie",
        "license check", "licentiecheck",
    ],
    "performance_profiler.py": [
        "performance", "prestatie", "traag", "antipattern", "antipatterns",
        "bottleneck", "performance profiler", "performantie",
    ],
    "prompt_optimizer.py": [
        "prompt", "prompts", "prompt optimalisatie", "prompt optimizer",
        "prompt verbeteren", "tokengebruik prompt", "ai prompt", "prompt analyse",
    ],
    "recursive_self_improve.py": [
        "recursive improve", "recursive self improve", "rsi", "leerlus",
        "autonome verbetering", "self improvement", "recursive self-improve",
    ],
    "type_coverage.py": [
        "type coverage", "type hints", "typehints", "typing", "typehint",
        "typecontrole", "type annotaties", "type annotations",
    ],
    "apk_reverse_suite/analyze.py": [
        "apk", "android", "reverse engineering", "reverse engineer", "jadx",
        "apktool", "android app", "apk analyse", "apk analyse",
    ],
    "rsi_llm_bridge.py": [
        "rsi queue", "fix requests", "llm bridge", "rsi bridge", "wachtrij",
        "fix request", "llm queue",
    ],
    "rsi_report_html.py": [
        "rsi report", "rsi dashboard", "html report", "rsi html",
        "dashboard rapport", "chart.js",
    ],
    "rsi_apply_docs.py": [
        "docstrings", "docstring", "docstrings toevoegen", "rsi docs",
        "docstring applicator",
    ],
    "scan_reliability.py": [
        "scanner reliability", "scan reliability", "betrouwbaarheid",
        "scanner betrouwbaarheid", "false negatives", "scanner kwaliteit",
        "reliability score",
    ],
    "release_readiness.py": [
        "release readiness", "release ready", "release check", "go no go",
        "klaar voor release", "preflight", "release checklist", "release controle",
    ],
    "sarif_exporter.py": [
        "sarif", "github code scanning", "code scanning", "export findings",
        "sarif exporter", "sarif export",
    ],
    "check_syntax.py": [
        "syntax", "syntaxfout", "syntax error", "syntax check", "syntaxcheck",
        "parse error", "compile", "py_compile", "syntax controle",
    ],
    "unity_control.py": [
        "unity", "gameobject", "scene", "unity build", "compile unity",
        "unity control", "unity project", "unity editor",
    ],
}

# Path extension -> tools that get a modest signal boost when the task already
# matches them. Used as fallback seeds when the task text has no keyword match.
EXTENSION_TOOLS: dict[str, dict[str, int]] = {
    ".py": {
        "improve.py": 3, "check_syntax.py": 3, "complexity.py": 2,
        "dead_code_finder.py": 2, "type_coverage.py": 2,
    },
    ".php": {
        "php_checker.py": 4, "php_complexity.py": 2, "php_config_audit.py": 1,
        "php_version_audit.py": 1,
    },
    ".ts": {
        "multiscan.py": 3, "route_scanner.py": 2, "state_inspector.py": 2,
        "button_action_scanner.py": 2, "ui_consistency.py": 1,
        "fake_ui_detector.py": 1,
    },
    ".tsx": {
        "multiscan.py": 3, "route_scanner.py": 2, "state_inspector.py": 2,
        "button_action_scanner.py": 2, "ui_consistency.py": 1,
        "fake_ui_detector.py": 1,
    },
    ".js": {
        "multiscan.py": 3, "route_scanner.py": 2, "state_inspector.py": 2,
        "button_action_scanner.py": 2, "ui_consistency.py": 1,
    },
    ".jsx": {
        "multiscan.py": 3, "state_inspector.py": 2, "button_action_scanner.py": 2,
    },
    ".rs": {"multiscan.py": 3},
    ".cs": {"unity_control.py": 3},
    ".apk": {"apk_reverse_suite/analyze.py": 5},
    ".log": {"log_viewer.py": 4},
    ".md": {"docs_sync.py": 3, "changelog_generator.py": 1},
    ".env": {"env_check.py": 4, "security_scan.py": 1},
    ".json": {"config_validator.py": 2},
    ".yaml": {"config_validator.py": 2},
    ".toml": {"config_validator.py": 2},
    ".ini": {"config_validator.py": 2},
}

FALLBACK_TOOLS = ("improve.py", "check_syntax.py", "security_scan.py", "todo_tracker.py")

_TOKEN_RE = re.compile(r"[a-z0-9_./+#-]+")


def _normalise_task(task: str) -> str:
    return " ".join(task.lower().replace("_", " ").split())


def _tokens(task: str) -> list[str]:
    return _TOKEN_RE.findall(task.lower())


def _word_matches(keyword: str, text: str, tokens: set[str]) -> bool:
    kw = keyword.lower().strip()
    if not kw or kw in STOPWORDS:
        return False
    suffix = r"(?:s|es|en)?"
    if " " in kw or "-" in kw:
        pattern = (
            r"(?<![a-z0-9_])" + re.escape(kw) + suffix + r"(?![a-z0-9_])"
        )
        return re.search(pattern, text) is not None
    variants = {kw, kw + "s", kw + "es", kw + "en"}
    if kw.endswith("y"):
        variants.add(kw[:-1] + "ies")
    return bool(variants & tokens)


def _keyword_weight(keyword: str) -> int:
    words = [w for w in keyword.lower().split() if w.strip()]
    if len(words) <= 1:
        return 4
    if len(words) == 2:
        return 7
    return 10


def _derived_keywords(entry: dict[str, Any]) -> list[str]:
    """Weak signals derived from the tool's script name and tags."""
    derived: list[str] = []
    stem = Path(entry.get("name", "")).stem
    parts = [p for p in re.split(r"[_\-]+", stem.lower()) if p]
    # Two-word script names like "dead_code_finder" yield "dead code" as phrase.
    if len(parts) >= 2:
        derived.append(" ".join(parts[:2]))
    for part in parts:
        if part not in STOPWORDS and len(part) > 2:
            derived.append(part)
    for tag in entry.get("tags", []):
        tag_l = str(tag).lower().strip()
        if tag_l and tag_l not in {"core", "safe", "read-only", "needs approval"} and tag_l not in STOPWORDS:
            derived.append(tag_l)
    # Deduplicate while preserving order.
    seen: set[str] = set()
    result: list[str] = []
    for item in derived:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def _paths_to_list(paths: Iterable[str] | str | None) -> list[str]:
    if paths is None:
        return []
    if isinstance(paths, (str, Path)):
        return [str(paths)]
    return [str(p) for p in paths if str(p).strip()]


def _extensions(paths: Iterable[str]) -> set[str]:
    exts: set[str] = set()
    for raw in paths:
        name = Path(raw).name.lower()
        if name == ".env" or name.startswith(".env."):
            exts.add(".env")
        suffix = Path(raw).suffix.lower()
        if suffix:
            exts.add(suffix)
    return exts


def _selection_payload(
    entry: dict[str, Any],
    score: int,
    keywords: list[str],
    reasons: list[str],
) -> dict[str, Any]:
    return {
        "id": entry.get("id"),
        "name": entry.get("name"),
        "mcp_name": entry.get("mcp_name"),
        "description": entry.get("description", ""),
        "category": entry.get("category_name", ""),
        "type": entry.get("type"),
        "risk": entry.get("risk"),
        "read_only": bool(entry.get("read_only")),
        "needs_approval": bool(entry.get("needs_approval")),
        "command": entry.get("command", ""),
        "score": score,
        "matched_keywords": keywords,
        "reasons": reasons,
    }


def select_tools(
    task: str,
    *,
    paths: Iterable[str] | str | None = None,
    limit: int = DEFAULT_LIMIT,
    only_scripts: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Rank registered tools for ``task``.

    Returns a dict with ``selected`` (ranked tools), ``total_tools``,
    ``available_tools`` and ``fallback``. Scores are deterministic integers.
    """
    task_text = _normalise_task(task or "")
    tokens = set(_tokens(task_text))
    path_list = _paths_to_list(paths)
    exts = _extensions(path_list)
    try:
        limit_int = max(1, min(MAX_LIMIT, int(limit)))
    except (TypeError, ValueError):
        limit_int = DEFAULT_LIMIT

    entries = tool_entries()
    if only_scripts is not None:
        allowed = {str(s) for s in only_scripts}
        entries = [e for e in entries if e.get("name") in allowed]

    scored: list[tuple[int, int, list[str], list[str], dict[str, Any]]] = []
    any_keyword_hit = False
    for entry in entries:
        name = entry.get("name", "")
        score = 0
        matched: list[str] = []
        seen: set[str] = set()
        for kw in TOOL_KEYWORDS.get(name, []):
            if kw in seen:
                continue
            seen.add(kw)
            if _word_matches(kw, task_text, tokens):
                score += _keyword_weight(kw)
                matched.append(kw)
        for kw in _derived_keywords(entry):
            if kw in seen:
                continue
            seen.add(kw)
            if _word_matches(kw, task_text, tokens):
                score += 2
                matched.append(kw)
        if matched:
            any_keyword_hit = True
        scored.append((score, int(entry.get("id") or 0), matched, [], entry))

    # Extension signal: boosts already-matched tools; seeds fallback if no hit.
    if any_keyword_hit:
        for idx, (score, ident, matched, reasons, entry) in enumerate(scored):
            if score <= 0:
                continue
            name = entry.get("name", "")
            bonus = 0
            for ext in exts:
                bonus = max(bonus, EXTENSION_TOOLS.get(ext, {}).get(name, 0))
            if bonus:
                scored[idx] = (
                    score + bonus,
                    ident,
                    matched,
                    [f"path extension {', '.join(sorted(exts))}"],
                    entry,
                )
    elif exts:
        for idx, (score, ident, matched, reasons, entry) in enumerate(scored):
            name = entry.get("name", "")
            bonus = 0
            for ext in exts:
                bonus = max(bonus, EXTENSION_TOOLS.get(ext, {}).get(name, 0))
            if bonus:
                scored[idx] = (
                    score + bonus,
                    ident,
                    matched,
                    [f"path extension {', '.join(sorted(exts))}"],
                    entry,
                )

    positive = [item for item in scored if item[0] > 0]
    fallback = False
    if not positive:
        # No signal: offer a small generic starter set that exists in the
        # allowed/available registry subset.
        fallback = True
        allowed_names = {e.get("name") for e in entries}
        seed_names = [n for n in FALLBACK_TOOLS if n in allowed_names]
        pool = seed_names or [e.get("name") for e in entries[:4]]
        positive = [
            (0, int(e.get("id") or 0), [], ["fallback: no specific match"], e)
            for e in entries
            if e.get("name") in pool
        ]
        # Keep registry order for the fallback starter set.
        positive.sort(key=lambda item: item[1])

    positive.sort(key=lambda item: (-item[0], item[1]))
    selected = [
        _selection_payload(entry, score, matched, reasons)
        for score, _ident, matched, reasons, entry in positive[:limit_int]
    ]
    return {
        "task": task or "",
        "paths": path_list,
        "selected": selected,
        "count": len(selected),
        "total_tools": len(tool_entries()),
        "available_tools": len(entries),
        "fallback": fallback,
        "method": "keyword+extension heuristic v1",
    }


def format_selection(result: dict[str, Any]) -> str:
    """Human-readable rendering for the ``--suggest`` CLI flag."""
    lines = [
        f"Task: {result.get('task', '')}",
        f"Selected {result.get('count', 0)} of {result.get('available_tools', 0)} "
        f"available tools (registry: {result.get('total_tools', 0)})",
    ]
    if result.get("fallback"):
        lines.append("No specific match: showing generic starter tools.")
    for i, tool in enumerate(result.get("selected", []), start=1):
        reasons = ", ".join(tool.get("reasons", []) + tool.get("matched_keywords", [])[:3])
        lines.append(
            f"{i:>2}. {tool.get('mcp_name')} ({tool.get('name')}) "
            f"[score {tool.get('score')}] {tool.get('description', '')}"
        )
        if reasons:
            lines.append(f"    match: {reasons}")
    return "\n".join(lines)
