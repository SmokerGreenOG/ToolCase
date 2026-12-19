"""MCP tool specifications derived from the ToolCase registry.

Every registry tool gets one MCP tool definition with a small, safe argument
schema and a deterministic command builder.  Gateway-backed tools run through
``improve.py --json`` so the MCP server inherits the uniform result envelope.
Direct-only tools invoke their script with an explicit argument list (never a
shell).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .registry import mcp_name_for, tool_entries


@dataclass(frozen=True)
class Param:
    name: str
    type: str = "string"  # string | integer | boolean | array
    description: str = ""
    required: bool = False
    enum: tuple[str, ...] | None = None
    minimum: int | None = None
    maximum: int | None = None
    item_type: str = "string"


@dataclass(frozen=True)
class ToolSpec:
    script: str
    mcp_name: str
    description: str
    params: tuple[Param, ...]
    builder: Callable[[dict[str, Any]], list[str]]
    read_only: bool = False
    needs_approval: bool = False
    risk: str = "Low"
    category: str = ""
    tool_type: str = ""
    registry_id: int | None = None
    cwd_from_target: bool = False
    timeout: int = 120
    json_flag: bool = True
    tags: tuple[str, ...] = field(default_factory=tuple)

    def schema(self) -> dict[str, Any]:
        properties: dict[str, Any] = {}
        required: list[str] = []
        for param in self.params:
            prop = _param_schema(param)
            properties[param.name] = prop
            if param.required:
                required.append(param.name)
        schema: dict[str, Any] = {
            "type": "object",
            "properties": properties,
            "additionalProperties": False,
        }
        if required:
            schema["required"] = required
        return schema

    def definition(self) -> dict[str, Any]:
        return {
            "name": self.mcp_name,
            "description": self.description,
            "inputSchema": self.schema(),
            "annotations": {
                "readOnlyHint": bool(self.read_only),
                "openWorldHint": False,
            },
        }


def _param_schema(param: Param) -> dict[str, Any]:
    if param.type == "array":
        schema: dict[str, Any] = {
            "type": "array",
            "items": {"type": param.item_type},
        }
    else:
        schema = {"type": param.type}
    if param.description:
        schema["description"] = param.description
    if param.enum:
        schema["enum"] = list(param.enum)
    if param.minimum is not None:
        schema["minimum"] = param.minimum
    if param.maximum is not None:
        schema["maximum"] = param.maximum
    return schema


# Tools that are read-only per tools_config.json but still write, clear or
# expose sensitive local state, so they are NOT exposed by default over MCP.
MCP_DEFAULT_EXCLUDE = frozenset({
    "agent_memory.py",
    "apk_reverse_suite/analyze.py",
    "rsi_llm_bridge.py",
    "rsi_report_html.py",
    "sarif_exporter.py",
})


def _target_param(required: bool = True, description: str = "File or directory path to analyse.") -> Param:
    return Param("target", "string", description, required=required)


def _clean_builder(args: dict[str, Any]) -> list[str]:
    return ["improve.py", "--json", str(args["target"])]


def _gateway_flag_builder(flag: str) -> Callable[[dict[str, Any]], list[str]]:
    return lambda args: ["improve.py", "--json", flag, str(args["target"])]


def _direct_builder(script: str, *, with_json: bool = True, target_prefix: bool = True) -> Callable[[dict[str, Any]], list[str]]:
    def build(args: dict[str, Any]) -> list[str]:
        cmd = [script]
        target = args.get("target")
        if target:
            cmd.append(str(target))
        if with_json:
            cmd.append("--json")
        return cmd
    return build


# Single-target tools dispatched through the gateway.
_GATEWAY_TARGET_FLAGS: dict[str, str] = {
    "multiscan.py": "--multiscan",
    "complexity.py": "--complexity",
    "depgraph.py": "--depgraph",
    "patch_preview.py": "--patch-preview",
    "dead_code_finder.py": "--dead-code",
    "security_scan.py": "--security-scan",
    "env_check.py": "--env-check",
    "dependency_audit.py": "--dep-audit",
    "project_doctor.py": "--project-doctor",
    "workspace_indexer.py": "--workspace-index",
    "test_runner.py": "--test-runner",
    "route_scanner.py": "--route-scanner",
    "frontend_backend_linker.py": "--fe-be-link",
    "ui_consistency.py": "--ui-consistency",
    "feature_gap_analyzer.py": "--feature-gap",
    "todo_tracker.py": "--todo-tracker",
    "api_contract_checker.py": "--api-contract",
    "fake_ui_detector.py": "--fake-ui",
    "button_action_scanner.py": "--button-scan",
    "state_inspector.py": "--state-inspect",
    "build_doctor.py": "--build-doctor",
    "log_viewer.py": "--log-viewer",
    "release_packager.py": "--release-package",
    "changelog_generator.py": "--changelog",
    "docs_sync.py": "--docs-sync",
    "php_checker.py": "--php-check",
    "php_complexity.py": "--php-complexity",
    "php_depgraph.py": "--php-depgraph",
    "php_dead_code.py": "--php-dead-code",
    "php_config_audit.py": "--php-config-audit",
    "php_version_audit.py": "--php-version-audit",
    "php_test_runner.py": "--php-test-runner",
    "php_dep_audit.py": "--php-dep-audit",
    "unity_control.py": "--unity-control",
}


def _special_specs() -> dict[str, tuple[tuple[Param, ...], Callable[[dict[str, Any]], list[str]], dict[str, Any]]]:
    """Explicit specs for non-standard gateway and direct-only scripts."""

    def no_args_gateway(flag: str):
        return lambda args: ["improve.py", "--json", flag]

    def command_guard(args):
        return ["improve.py", "--json", "--command-guard", str(args["command"])]

    def error_explainer(args):
        return ["improve.py", "--json", "--error-explain", str(args["error"])]

    def skill_installer(args):
        return ["improve.py", "--json", "--skill-install", str(args["name"])]

    def rollback(args):
        return ["improve.py", "--json", "--rollback", str(args["action"]), str(args["target"])]

    def backup_manager(args):
        return ["improve.py", "--json", "--backup-mgr", str(args["action"]), str(args["target"])]

    def file_guard(args):
        return ["improve.py", "--json", "--file-guard", str(args["target"])]

    def apk_reverse(args):
        return ["improve.py", "--json", "--apk-reverse", str(args["apk"])]

    def safe_run(args):
        cmd = ["safe_run.py", "run", "--json", "--risk", "low"]
        workspace = args.get("workspace")
        if workspace:
            cmd.extend(["--workspace", str(workspace)])
        cmd.extend([str(part) for part in args["command"]])
        return cmd

    def self_improve(args):
        cmd = [
            "improve.py", "--json", "--self-improve",
            "--target", str(args["target"]),
        ]
        if args.get("dry_run"):
            cmd.append("--dry-run")
        if args.get("cycles") is not None:
            cmd.extend(["--cycles", str(args["cycles"])])
        if args.get("focus"):
            cmd.extend(["--focus", str(args["focus"])])
        return cmd

    def code_churn(args):
        return ["code_churn_analyzer.py", "--json"]

    def config_validator(args):
        cmd = ["config_validator.py", "--json"]
        if args.get("target"):
            cmd.append(str(args["target"]))
        return cmd

    def dependency_visualizer(args):
        return ["dependency_visualizer.py", str(args["target"]), "--json"]

    def docs_sync_auto_fix(args):
        cmd = ["docs_sync_auto_fix.py"]
        if args.get("dry_run"):
            cmd.append("--dry-run")
        return cmd

    def git_workflow_checker(args):
        return ["git_workflow_checker.py", "--json"]

    def license_checker(args):
        cmd = ["license_checker.py", "--json"]
        if args.get("target"):
            cmd.append(str(args["target"]))
        return cmd

    def performance_profiler(args):
        return ["performance_profiler.py", str(args["target"]), "--json"]

    def prompt_optimizer(args):
        cmd = ["prompt_optimizer.py", "--analyze", str(args["prompt"]), "--json"]
        if args.get("min_tokens") is not None:
            cmd.extend(["--min-tokens", str(args["min_tokens"])])
        return cmd

    def recursive_self_improve(args):
        cmd = ["recursive_self_improve.py"]
        if args.get("dry_run"):
            cmd.append("--dry-run")
        if args.get("cycles") is not None:
            cmd.extend(["--cycles", str(args["cycles"])])
        if args.get("focus"):
            cmd.extend(["--focus", str(args["focus"])])
        cmd.append("--json")
        return cmd

    def type_coverage(args):
        cmd = ["type_coverage.py", str(args["target"]), "--json"]
        if args.get("min_funcs") is not None:
            cmd.extend(["--min-funcs", str(args["min_funcs"])])
        return cmd

    def rsi_llm_bridge(args):
        cmd = ["rsi_llm_bridge.py"]
        if args.get("workspace"):
            cmd.extend(["--workspace", str(args["workspace"])])
        action = str(args.get("action") or "stats")
        cmd.append(action)
        if action == "show" and args.get("request_id"):
            cmd.append(str(args["request_id"]))
        return cmd

    def rsi_report_html(args):
        cmd = ["rsi_report_html.py"]
        if args.get("input"):
            cmd.extend(["--input", str(args["input"])])
        if args.get("output"):
            cmd.extend(["--output", str(args["output"])])
        if args.get("open"):
            cmd.append("--open")
        return cmd

    def rsi_apply_docs(args):
        cmd = ["rsi_apply_docs.py"]
        if args.get("dry_run"):
            cmd.append("--dry-run")
        if args.get("request_id"):
            cmd.extend(["--id", str(args["request_id"])])
        return cmd

    def scan_reliability(args):
        cmd = ["scan_reliability.py", "--json"]
        scan = args.get("scan")
        if scan:
            names = [p.strip() for p in str(scan).split(",") if p.strip()]
            if names:
                cmd.append("--scan")
                cmd.extend(names)
        return cmd

    def release_readiness(args):
        cmd = ["release_readiness.py", "--json"]
        if args.get("ci"):
            cmd.append("--ci")
        if args.get("pre_tag"):
            cmd.append("--pre-tag")
        return cmd

    def sarif_exporter(args):
        cmd = [
            "sarif_exporter.py",
            "--scan", str(args.get("scan") or "security"),
            "--path", str(args["path"]),
        ]
        if args.get("output"):
            cmd.extend(["--output", str(args["output"])])
        if args.get("repo_root"):
            cmd.extend(["--repo-root", str(args["repo_root"])])
        return cmd

    def check_syntax(args):
        cmd = ["check_syntax.py", "--json"]
        if args.get("target"):
            cmd.append(str(args["target"]))
        return cmd

    return {
        "improve.py": (
            (_target_param(),),
            _clean_builder,
            {},
        ),
        "permission_audit.py": (
            (),
            no_args_gateway("--permission-audit"),
            {},
        ),
        "command_guard.py": (
            (Param("command", "string", "Shell command to classify safely.", True),),
            command_guard,
            {},
        ),
        "error_explainer.py": (
            (Param("error", "string", "Error message or traceback to explain.", True),),
            error_explainer,
            {},
        ),
        "skill_installer.py": (
            (Param("name", "string", "Skill name to install and validate.", True),),
            skill_installer,
            {"timeout": 300},
        ),
        "rollback.py": (
            (Param("action", "string", "Rollback action.", True, ("list", "restore", "show")),
             Param("target", "string", "Backup file or directory.", True)),
            rollback,
            {},
        ),
        "backup_manager.py": (
            (Param("action", "string", "Backup action.", True,
                   ("snapshot", "list", "diff", "restore", "restore-file", "prune")),
             Param("target", "string", "File or directory for the backup action.", True)),
            backup_manager,
            {},
        ),
        "file_guard.py": (
            (_target_param(description="File to protect against overwriting."),),
            file_guard,
            {},
        ),
        "apk_reverse_suite/analyze.py": (
            (Param("apk", "string", "Path to the APK file.", True),),
            apk_reverse,
            {"timeout": 300},
        ),
        "safe_run.py": (
            (Param("command", "array", "Command argv to execute, e.g. ['pytest','-q'].", True),
             Param("workspace", "string", "Workspace boundary for the command.", False)),
            safe_run,
            {"timeout": 300},
        ),
        "self_improve_loop.py": (
            (_target_param(),
             Param("dry_run", "boolean", "Analyse only; do not change files.", False),
             Param("cycles", "integer", "Number of improvement cycles (1-10).", False, minimum=1, maximum=10),
             Param("focus", "string", "Focus area.", False,
                   ("all", "docs", "security", "code-quality", "tests"))),
            self_improve,
            {"timeout": 300},
        ),
        "code_churn_analyzer.py": (
            (_target_param(False, "Workspace directory to run git history analysis in."),),
            code_churn,
            {"cwd_from_target": True},
        ),
        "config_validator.py": (
            (_target_param(False, "Optional ToolCase root or config directory."),),
            config_validator,
            {},
        ),
        "dependency_visualizer.py": (
            (_target_param(),),
            dependency_visualizer,
            {},
        ),
        "docs_sync_auto_fix.py": (
            (Param("dry_run", "boolean", "Show what would change without writing.", False),),
            docs_sync_auto_fix,
            {"json_flag": False},
        ),
        "git_workflow_checker.py": (
            (_target_param(False, "Repository directory to inspect."),),
            git_workflow_checker,
            {"cwd_from_target": True},
        ),
        "license_checker.py": (
            (_target_param(False, "Optional project root to check the license in."),),
            license_checker,
            {},
        ),
        "performance_profiler.py": (
            (_target_param(),),
            performance_profiler,
            {},
        ),
        "prompt_optimizer.py": (
            (Param("prompt", "string", "Prompt text to analyse.", True),
             Param("min_tokens", "integer", "Minimum token count threshold.", False, minimum=1)),
            prompt_optimizer,
            {},
        ),
        "recursive_self_improve.py": (
            (_target_param(False, "Workspace directory to run in."),
             Param("dry_run", "boolean", "Analyse only; do not change files.", False),
             Param("cycles", "integer", "Number of cycles.", False, minimum=1, maximum=10),
             Param("focus", "string", "Focus area.", False,
                   ("all", "types", "docs", "code-quality", "tests", "security",
                    "refactor", "performance", "architecture", "dead-code", "bugs"))),
            recursive_self_improve,
            {"cwd_from_target": True, "json_flag": True, "timeout": 300},
        ),
        "type_coverage.py": (
            (_target_param(),
             Param("min_funcs", "integer", "Minimum function count per file.", False, minimum=1)),
            type_coverage,
            {},
        ),
        "rsi_llm_bridge.py": (
            (Param("action", "string", "Queue action.", False,
                   ("list-pending", "list-done", "stats", "show")),
             Param("request_id", "string", "Request id for the show action.", False),
             Param("workspace", "string", "Workspace path for the bridge queue.", False)),
            rsi_llm_bridge,
            {"json_flag": False},
        ),
        "rsi_report_html.py": (
            (Param("input", "string", "Input RSI report JSON file.", False),
             Param("output", "string", "Output HTML path.", False),
             Param("open", "boolean", "Open the generated report in a browser.", False)),
            rsi_report_html,
            {"json_flag": False},
        ),
        "rsi_apply_docs.py": (
            (Param("dry_run", "boolean", "Show docstring changes without writing.", False),
             Param("request_id", "string", "Process only this request id.", False)),
            rsi_apply_docs,
            {"json_flag": False},
        ),
        "scan_reliability.py": (
            (_target_param(False, "Workspace directory to measure scanners in."),
             Param("scan", "string", "Comma-separated scanner names (default all).", False)),
            scan_reliability,
            {"cwd_from_target": True, "timeout": 300},
        ),
        "release_readiness.py": (
            (_target_param(False, "Repository directory to check."),
             Param("ci", "boolean", "CI mode; skip git checks.", False),
             Param("pre_tag", "boolean", "Skip the git tag check.", False)),
            release_readiness,
            {"cwd_from_target": True, "timeout": 300},
        ),
        "sarif_exporter.py": (
            (Param("path", "string", "Path to scan.", True),
             Param("scan", "string", "Comma-separated scanner names.", False),
             Param("output", "string", "Output SARIF file (default stdout).", False),
             Param("repo_root", "string", "Repository root for relative paths.", False)),
            sarif_exporter,
            {"json_flag": False, "timeout": 300},
        ),
        "check_syntax.py": (
            (_target_param(False, "File or directory to syntax-check (default '.')."),),
            check_syntax,
            {},
        ),
    }


def _plugin_param(raw: dict[str, Any]) -> Param:
    enum = raw.get("enum")
    return Param(
        name=str(raw["name"]),
        type=str(raw.get("type", "string")),
        description=str(raw.get("description", "")),
        required=bool(raw.get("required", False)),
        enum=tuple(enum) if isinstance(enum, (list, tuple)) and enum else None,
        minimum=raw.get("minimum") if isinstance(raw.get("minimum"), int) else None,
        maximum=raw.get("maximum") if isinstance(raw.get("maximum"), int) else None,
        item_type=str(raw.get("item_type", "string")),
    )


def _plugin_builders() -> dict[str, tuple[Callable[[dict[str, Any]], list[str]], str]]:
    """Map plugin tool names to (command builder, internal script id)."""
    builders: dict[str, tuple[Callable[[dict[str, Any]], list[str]], str]] = {}
    try:
        from .plugins import loaded_plugins, plugin_script_id
        loaded = loaded_plugins()
    except Exception:
        return builders
    for plugin in loaded.plugins:
        for entry in plugin.entries:
            tool_name = entry["name"]

            def build(args: dict[str, Any], _plugin=plugin, _tool: str = tool_name) -> list[str]:
                return _plugin.build_command(_tool, args)

            builders[tool_name] = (build, plugin_script_id(plugin, entry))
    return builders


def _build_specs() -> dict[str, ToolSpec]:
    entries = {entry["name"]: entry for entry in tool_entries()}
    specials = _special_specs()
    plugin_builders = _plugin_builders()
    result: dict[str, ToolSpec] = {}
    for name, entry in entries.items():
        mcp_name = entry.get("mcp_name") or mcp_name_for(name)
        if str(entry.get("type", "")) == "plugin":
            # Plugin tools come from installed distributions; without the
            # loaded plugin module there is no command to build, so skip.
            plugin_info = plugin_builders.get(name)
            if plugin_info is None:
                continue
            builder, script_id = plugin_info
            params = tuple(
                _plugin_param(raw)
                for raw in entry.get("params", [])
                if isinstance(raw, dict) and raw.get("name")
            )
            result[mcp_name] = ToolSpec(
                script=script_id,
                mcp_name=mcp_name,
                description=str(entry.get("description", "")),
                params=params,
                builder=builder,
                read_only=bool(entry.get("read_only", False)),
                needs_approval=bool(entry.get("needs_approval", False)),
                risk=str(entry.get("risk", "Medium")),
                category=str(entry.get("category", "Plugin")),
                tool_type="plugin",
                registry_id=None,
                cwd_from_target=False,
                timeout=int(entry.get("timeout", 120)),
                json_flag=False,
                tags=tuple(str(tag) for tag in entry.get("tags", [])),
            )
            continue
        base_meta = {
            "read_only": bool(entry.get("read_only")),
            "needs_approval": bool(entry.get("needs_approval")),
            "risk": str(entry.get("risk", "Low")),
            "category": str(entry.get("category_name", "")),
            "tool_type": str(entry.get("type", "")),
            "registry_id": entry.get("id"),
            "tags": tuple(entry.get("tags", [])),
        }
        if name in specials:
            params, builder, extra = specials[name]
        elif name in _GATEWAY_TARGET_FLAGS:
            flag = _GATEWAY_TARGET_FLAGS[name]
            params, builder, extra = ((_target_param(),), _gateway_flag_builder(flag), {})
        else:
            # Safe generic fallback for an unknown future registry entry.
            params, builder, extra = (
                (_target_param(False),),
                _direct_builder(name),
                {},
            )
        result[mcp_name] = ToolSpec(
            script=name,
            mcp_name=mcp_name,
            description=str(entry.get("description", "")),
            params=params,
            builder=builder,
            json_flag=bool(extra.get("json_flag", getattr(builder, "__name__", "") != "direct_builder")),
            cwd_from_target=bool(extra.get("cwd_from_target", False)),
            timeout=int(extra.get("timeout", 120)),
            **base_meta,
        )
        # Extra keys that are not dataclass fields were filtered above.
    return result


# Frozen description of every MCP-exposed registry tool.
SPECS: dict[str, ToolSpec] = _build_specs()
SCRIPT_TO_MCP: dict[str, str] = {spec.script: spec.mcp_name for spec in SPECS.values()}


def validate_arguments(spec: ToolSpec, arguments: Any) -> tuple[dict[str, Any], list[str]]:
    """Validate MCP tool arguments against the spec; return (clean, errors)."""
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        return {}, ["arguments must be an object"]
    errors: list[str] = []
    clean: dict[str, Any] = {}
    by_name = {p.name: p for p in spec.params}
    unknown = sorted(set(arguments) - set(by_name))
    if unknown:
        errors.append(f"unknown argument(s): {', '.join(unknown)}")
    for param in spec.params:
        value = arguments.get(param.name)
        if value is None:
            if param.required:
                errors.append(f"missing required argument: {param.name}")
            continue
        if param.type == "string":
            if not isinstance(value, str):
                errors.append(f"{param.name} must be a string")
                continue
            if param.enum and value not in param.enum:
                errors.append(
                    f"{param.name} must be one of: {', '.join(param.enum)}"
                )
                continue
        elif param.type == "integer":
            if isinstance(value, bool) or not isinstance(value, int):
                errors.append(f"{param.name} must be an integer")
                continue
            if param.minimum is not None and value < param.minimum:
                errors.append(f"{param.name} must be >= {param.minimum}")
                continue
            if param.maximum is not None and value > param.maximum:
                errors.append(f"{param.name} must be <= {param.maximum}")
                continue
        elif param.type == "boolean":
            if not isinstance(value, bool):
                errors.append(f"{param.name} must be a boolean")
                continue
        elif param.type == "array":
            if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                errors.append(f"{param.name} must be an array of strings")
                continue
            if param.item_type == "string" and not value:
                errors.append(f"{param.name} must not be empty")
                continue
        clean[param.name] = value
    return clean, errors


def build_command(spec: ToolSpec, arguments: dict[str, Any]) -> tuple[list[str], str | None]:
    """Return (argv, cwd_override). argv[0] is the script path relative to root."""
    argv = spec.builder(arguments)
    cwd = None
    if spec.cwd_from_target and arguments.get("target"):
        cwd = str(arguments["target"])
    return argv, cwd


def default_exposed_scripts() -> set[str]:
    return {
        spec.script
        for spec in SPECS.values()
        if spec.read_only and spec.script not in MCP_DEFAULT_EXCLUDE
    }


def resolve_tool_allowlist(names: list[str]) -> set[str]:
    """Resolve MCP names or script names to registry script names."""
    by_mcp = {name.lower(): spec.script for name, spec in SPECS.items()}
    by_script = {script.lower(): script for script in SCRIPT_TO_MCP}
    resolved: set[str] = set()
    unknown: list[str] = []
    for raw in names:
        token = raw.strip()
        if not token:
            continue
        key = token.lower()
        if key in by_mcp:
            resolved.add(by_mcp[key])
        elif key in by_script:
            resolved.add(by_script[key])
        else:
            # allow script names with .py suffix
            stem_key = key[:-3] if key.endswith(".py") else key
            if stem_key in by_mcp:
                resolved.add(by_mcp[stem_key])
            elif f"{stem_key}.py" in by_script:
                resolved.add(by_script[f"{stem_key}.py"])
            else:
                unknown.append(token)
    if unknown:
        raise ValueError(f"Unknown tool(s): {', '.join(unknown)}")
    return resolved
