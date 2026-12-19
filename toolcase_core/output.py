"""Uniform, token-efficient JSON results for ToolCase (schema toolcase.result/v1).

Every ToolCase tool keeps its own report; this module wraps that report in one
stable envelope so AI agents and scripts can rely on the same top-level fields:

    {
      "schema": "toolcase.result/v1",
      "tool": "security_scan",
      "status": "ok" | "findings" | "error" | "not_run",
      "exit_code": 0,
      "summary": "security_scan: 3 findings",
      "findings": [...],
      "data": {...} | null,
      "meta": {
        "findings_total": 3,
        "findings_returned": 3,
        "truncated": false,
        "tokens_estimate": 142,
        "token_method": "estimate:chars/4"
      }
    }

Token efficiency: output is compact JSON (no indentation, no spaces after
separators). Findings are capped by ``max_items`` and the whole result by
``max_chars``; when anything is dropped or shortened, ``meta.truncated`` is
true and ``hint`` explains how to get more. Never pretend a truncated result
is complete.

Status conventions (ToolCase exit codes):
    0 -> "ok" (or "findings" when findings are present)
    1 -> "findings" (findings were reported)
    2+ -> "error"
A payload may carry its own valid ``"status"`` (e.g. "not_run") which wins.
"""
from __future__ import annotations

import json
import math
import sys
from typing import Any, Optional, TextIO

SCHEMA = "toolcase.result/v1"
VALID_STATUSES = frozenset({"ok", "findings", "error", "not_run"})

DEFAULT_MAX_ITEMS = 20
DEFAULT_MAX_CHARS = 6000

# Strings inside findings/data are shortened to this length (compact detail).
MAX_STRING_CHARS = 400
MAX_ERROR_CHARS = 300

# Order matters: the first list found is treated as the findings list.
FINDING_LIST_KEYS = (
    "findings",
    "issues",
    "warnings",
    "errors",
    "violations",
    "todos",
    "suggestions",
    "recommendations",
    "results",
    "matches",
    "items",
)

_TOKENS_RESERVE = 96  # room for meta.tokens_estimate/token_method + hint changes


def compact_json(obj: Any) -> str:
    """Serialize to the most compact stable JSON form (UTF-8, no spaces)."""
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), default=str)


def estimate_tokens(text: str) -> tuple[int, str]:
    """Return (tokens, method). Uses tiktoken when installed, else chars/4."""
    try:
        import tiktoken  # type: ignore

        enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(text)), "tiktoken:cl100k_base"
    except Exception:
        return max(1, math.ceil(len(text) / 4)), "estimate:chars/4"


def _shrink(value: Any, max_strings: int = MAX_STRING_CHARS) -> tuple[Any, bool]:
    """Recursively shorten long strings; return (value, changed)."""
    if isinstance(value, str):
        if len(value) > max_strings:
            return value[: max_strings - 1] + "…", True
        return value, False
    if isinstance(value, list):
        changed = False
        out = []
        for item in value:
            shrunk, ch = _shrink(item, max_strings)
            out.append(shrunk)
            changed = changed or ch
        return out, changed
    if isinstance(value, dict):
        changed = False
        out = {}
        for key, item in value.items():
            shrunk, ch = _shrink(item, max_strings)
            out[str(key)] = shrunk
            changed = changed or ch
        return out, changed
    return value, False


def _extract_findings(payload: Any) -> tuple[list, Any, Optional[str]]:
    """Split a legacy payload into (findings, remaining_data, source_key)."""
    if isinstance(payload, list):
        return list(payload), None, "payload"
    if isinstance(payload, dict):
        for key in FINDING_LIST_KEYS:
            if key in payload and isinstance(payload[key], list):
                rest = {k: v for k, v in payload.items() if k != key}
                return list(payload[key]), (rest if rest else None), key
    return [], payload, None


def _status_from(exit_code: int, total_findings: int, payload_status: Any,
                 has_error: bool = False) -> str:
    if isinstance(payload_status, str) and payload_status in VALID_STATUSES:
        return payload_status
    if total_findings:
        return "findings"
    if exit_code == 0:
        return "ok"
    if exit_code == 1 and not has_error:
        # Legacy tools sometimes use exit 1 as a generic findings signal.
        return "findings"
    return "error"


def _first_line(text: str, limit: int = MAX_ERROR_CHARS) -> str:
    line = ""
    for candidate in (text or "").splitlines():
        if candidate.strip():
            line = candidate.strip()
            break
    if len(line) > limit:
        line = line[: limit - 1] + "…"
    return line


def _summary_for(tool: str, status: str, total_findings: int, returned: int,
                 exit_code: int, truncated: bool, error_text: str,
                 explicit: Optional[str]) -> str:
    if explicit:
        return explicit
    if status == "error":
        detail = error_text[:160]
        return f"{tool}: error (exit {exit_code}){': ' + detail if detail else ''}"
    if status == "not_run":
        return f"{tool}: not run"
    if total_findings:
        shown = f" (showing {returned})" if truncated and returned != total_findings else ""
        return f"{tool}: {total_findings} finding(s){shown}"
    return f"{tool}: ok"


def build_result(
    tool: str,
    payload: Any = None,
    *,
    exit_code: int = 0,
    stderr: str = "",
    stdout_text: str = "",
    summary: Optional[str] = None,
    findings: Optional[list] = None,
    status: Optional[str] = None,
    max_items: int = DEFAULT_MAX_ITEMS,
    max_chars: int = DEFAULT_MAX_CHARS,
) -> dict:
    """Wrap a tool payload in the uniform, token-bounded result envelope.

    ``findings`` may be passed explicitly; otherwise a top-level list in the
    payload (under a known findings key, or the payload itself if it is a
    list) becomes ``findings`` and the rest becomes ``data``.
    """
    try:
        max_items = max(0, int(max_items))
    except (TypeError, ValueError):
        max_items = DEFAULT_MAX_ITEMS
    try:
        max_chars = max(256, int(max_chars))
    except (TypeError, ValueError):
        max_chars = DEFAULT_MAX_CHARS

    if findings is not None:
        raw_findings = list(findings)
        data = payload
        source_key = "explicit"
    else:
        raw_findings, data, source_key = _extract_findings(payload)

    if not raw_findings and not data and stdout_text and payload is None:
        data = {"output": stdout_text}

    strings_shrunk = False
    shrunk_findings = []
    for item in raw_findings:
        shrunk, changed = _shrink(item)
        strings_shrunk = strings_shrunk or changed
        shrunk_findings.append(shrunk)
    if data is not None:
        data, changed = _shrink(data)
        strings_shrunk = strings_shrunk or changed

    total = len(shrunk_findings)
    candidates = shrunk_findings[:max_items]
    dropped_by_items = total > len(candidates)

    payload_status = payload.get("status") if isinstance(payload, dict) else None
    peek_error = _first_line(stderr) or _first_line(stdout_text)
    status_value = status or _status_from(
        exit_code, total, payload_status, bool(peek_error)
    )
    error_text = ""
    if status_value == "error":
        error_text = _first_line(stderr) or _first_line(stdout_text)
        if not error_text and isinstance(data, dict):
            error_text = _first_line(str(data.get("error", "")))

    truncated = dropped_by_items or strings_shrunk
    data_omitted = False

    def make(items: list[dict], include_data: bool, truncated_now: bool,
             omitted_data: bool) -> dict:
        meta = {
            "findings_total": total,
            "findings_returned": len(items),
            "truncated": bool(truncated_now),
        }
        if source_key:
            meta["findings_source"] = source_key
        result: dict[str, Any] = {
            "schema": SCHEMA,
            "tool": tool,
            "status": status_value,
            "exit_code": exit_code,
            "summary": _summary_for(
                tool, status_value, total, len(items), exit_code,
                truncated_now, error_text, summary,
            ),
            "findings": items,
            "data": data if include_data else None,
            "meta": meta,
        }
        if status_value == "error" and error_text:
            result["error"] = error_text
        if truncated_now:
            if omitted_data and len(items) == 0 and total:
                tip = "Findings and data were omitted to fit the budget."
            elif omitted_data:
                tip = "Data was omitted to fit the budget."
            elif len(items) < total:
                tip = f"Showing {len(items)} of {total} findings."
            else:
                tip = "Long text values were shortened."
            result["hint"] = (
                f"{tip} Narrow the target or raise --max-items / --max-chars for more."
            )
        return result

    base = make(candidates, True, truncated, data_omitted)

    def fits(candidate: dict) -> bool:
        return len(compact_json(candidate)) <= max_chars - _TOKENS_RESERVE

    if not fits(base) and data is not None:
        # First try dropping the data payload while keeping findings.
        trial = make(candidates, False, True, True)
        if fits(trial):
            base = trial
            data_omitted = True
            truncated = True
        else:
            # Drop data, then binary-search how many findings fit.
            items = candidates
            lo, hi = 0, len(candidates)
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if fits(make(candidates[:mid], False, True, True)):
                    lo = mid
                else:
                    hi = mid - 1
            if lo == 0 and candidates and not fits(make([], False, True, True)):
                # Even an empty findings list is too large: only happen with
                # unusually big data-free metadata; keep a minimal result.
                pass
            base = make(candidates[:lo], False, True, True)
            data_omitted = True
            truncated = True
    elif not fits(base) and data is None:
        # Too many findings even without data: binary-search by count.
        lo, hi = 0, len(candidates)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if fits(make(candidates[:mid], False, True, False)):
                lo = mid
            else:
                hi = mid - 1
        base = make(candidates[:lo], False, True, False)
        truncated = True

    if truncated and data_omitted is False and len(base["findings"]) < total:
        data_omitted = False

    # Add a measured/estimated token count (final pass).
    encoded = compact_json(base)
    tokens, method = estimate_tokens(encoded)
    base["meta"]["tokens_estimate"] = tokens
    base["meta"]["token_method"] = method
    encoded = compact_json(base)
    if len(encoded) > max_chars and base.get("hint") is None:
        base["meta"]["truncated"] = True
        base["hint"] = "Output hit --max-chars; raise it or narrow the target."
    return base


def limit_result(
    envelope: dict[str, Any],
    *,
    max_items: int = DEFAULT_MAX_ITEMS,
    max_chars: int = DEFAULT_MAX_CHARS,
) -> dict[str, Any]:
    """Apply the central output limits to an existing ``toolcase.result/v1``
    envelope, e.g. one printed by a plugin.

    Envelopes that already fit ``max_items`` and ``max_chars`` are returned
    unchanged.  Oversized envelopes are trimmed with the same priorities as
    ``build_result`` (shorten strings, cap findings, drop data, then reduce
    findings), while also bounding plugin-specific metadata and extra
    top-level fields.  Any trimming sets ``meta.truncated`` and adds a hint.
    """
    if not isinstance(envelope, dict) or envelope.get("schema") != SCHEMA:
        return envelope
    try:
        max_items = max(0, int(max_items))
    except (TypeError, ValueError):
        max_items = DEFAULT_MAX_ITEMS
    try:
        max_chars = max(256, int(max_chars))
    except (TypeError, ValueError):
        max_chars = DEFAULT_MAX_CHARS

    raw_findings_value = envelope.get("findings")
    raw_findings = raw_findings_value if isinstance(raw_findings_value, list) else []
    if len(raw_findings) <= max_items and len(compact_json(envelope)) <= max_chars:
        return envelope

    tool = str(envelope.get("tool") or "tool")
    if len(tool) > 80:
        tool = tool[:79] + "…"
    raw_status = envelope.get("status")
    if isinstance(raw_status, str) and raw_status in VALID_STATUSES:
        status = raw_status
    elif raw_findings:
        status = "findings"
    else:
        status = "ok"
    try:
        exit_code = int(envelope.get("exit_code", 0))
    except (TypeError, ValueError):
        exit_code = 0

    raw_meta = envelope.get("meta")
    meta_in = raw_meta if isinstance(raw_meta, dict) else {}
    try:
        declared_total = int(meta_in.get("findings_total", len(raw_findings)))
    except (TypeError, ValueError):
        declared_total = len(raw_findings)
    total = max(len(raw_findings), max(0, declared_total))

    candidates = []
    for item in raw_findings[:max_items]:
        shrunk, _changed = _shrink(item)
        candidates.append(shrunk)

    data_value = envelope.get("data")
    if data_value is not None:
        data_value, _changed = _shrink(data_value)

    meta_details: dict[str, Any] = {}
    for key, value in meta_in.items():
        if key in ("findings_total", "findings_returned", "truncated",
                   "tokens_estimate", "token_method"):
            continue
        shrunk, _changed = _shrink(value)
        meta_details[str(key)] = shrunk

    core_keys = {
        "schema", "tool", "status", "exit_code", "summary",
        "findings", "data", "meta", "error", "hint",
    }
    extras: dict[str, Any] = {}
    for key, value in envelope.items():
        if key in core_keys:
            continue
        shrunk, _changed = _shrink(value)
        extras[str(key)] = shrunk

    raw_error = envelope.get("error")
    error_text = _first_line(str(raw_error)) if raw_error is not None else ""
    raw_summary = envelope.get("summary")
    base_summary = raw_summary.strip() if isinstance(raw_summary, str) else ""
    if not base_summary:
        base_summary = f"{tool}: {status}"
    suffix = " (truncated by server)"
    summary_limit = max(0, MAX_STRING_CHARS - len(suffix))
    if len(base_summary) > summary_limit:
        base_summary = base_summary[: max(0, summary_limit - 1)] + ("…" if summary_limit else "")
    summary_text = base_summary + suffix
    server_hint = (
        f"Output exceeded the MCP server limits (max_items={max_items}, "
        f"max_chars={max_chars}) and was trimmed. Raise --max-items / "
        "--max-chars or narrow the request for more."
    )

    def make(
        items: list[Any],
        *,
        include_data: bool,
        include_extras: bool,
        include_meta_details: bool,
        summary: str = summary_text,
        hint: str = server_hint,
    ) -> dict[str, Any]:
        meta: dict[str, Any] = {
            "findings_total": total,
            "findings_returned": len(items),
            "truncated": True,
        }
        if include_meta_details:
            meta.update(meta_details)
        result: dict[str, Any] = {
            "schema": SCHEMA,
            "tool": tool,
            "status": status,
            "exit_code": exit_code,
            "summary": summary,
            "findings": items,
            "data": data_value if include_data else None,
            "meta": meta,
        }
        if include_extras:
            result.update(extras)
        if error_text:
            result["error"] = error_text
        if hint:
            result["hint"] = hint
        return result

    def fits(candidate: dict[str, Any]) -> bool:
        return len(compact_json(candidate)) <= max_chars - _TOKENS_RESERVE

    include_data = data_value is not None
    include_extras = bool(extras)
    include_meta_details = bool(meta_details)
    base = make(
        candidates,
        include_data=include_data,
        include_extras=include_extras,
        include_meta_details=include_meta_details,
    )
    if not fits(base) and include_data:
        include_data = False
        base = make(
            candidates,
            include_data=False,
            include_extras=include_extras,
            include_meta_details=include_meta_details,
        )
    if not fits(base) and include_extras:
        include_extras = False
        base = make(
            candidates,
            include_data=include_data,
            include_extras=False,
            include_meta_details=include_meta_details,
        )
    if not fits(base) and include_meta_details:
        include_meta_details = False
        base = make(
            candidates,
            include_data=include_data,
            include_extras=False,
            include_meta_details=False,
        )
    if not fits(base):
        lo, hi = 0, len(candidates)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            trial = make(
                candidates[:mid],
                include_data=False,
                include_extras=False,
                include_meta_details=False,
            )
            if fits(trial):
                lo = mid
            else:
                hi = mid - 1
        base = make(
            candidates[:lo],
            include_data=False,
            include_extras=False,
            include_meta_details=False,
        )
    if not fits(base):
        # Very small --max-chars: shorten the remaining text fields.
        for limit in (120, 40, 0):
            if limit:
                trimmed = base_summary[: max(0, limit - len(suffix))] + suffix
            else:
                trimmed = suffix.strip()
            trial = make(
                [],
                include_data=False,
                include_extras=False,
                include_meta_details=False,
                summary=trimmed,
                hint="Truncated to fit --max-chars; narrow the request.",
            )
            if fits(trial):
                base = trial
                break

    encoded = compact_json(base)
    tokens, method = estimate_tokens(encoded)
    base["meta"]["tokens_estimate"] = tokens
    base["meta"]["token_method"] = method
    for key in ("hint", "summary", "error"):
        if len(compact_json(base)) <= max_chars:
            break
        if key not in base:
            continue
        over = len(compact_json(base)) - max_chars
        text = str(base.get(key, ""))
        keep = len(text) - over - 1
        if keep <= 0:
            base.pop(key, None)
        else:
            base[key] = text[:keep] + "…"
    if len(compact_json(base)) > max_chars:
        # Last resort for an unusually tight --max-chars: drop token metadata.
        base["meta"].pop("tokens_estimate", None)
        base["meta"].pop("token_method", None)
    return base


def emit(result: dict, stream: Optional[TextIO] = None) -> None:
    """Write one compact JSON line to the stream (stdout by default)."""
    out = stream if stream is not None else sys.stdout
    out.write(compact_json(result) + "\n")


def parse_json_output(stdout: str) -> tuple[Any, bool]:
    """Extract the last valid JSON document from mixed tool stdout.

    Returns (payload, True) when a JSON object/array was found, otherwise
    (None, False). Tools that print banners before their JSON report still
    work; plain-text output falls back to an error-free text payload.
    """
    if not stdout or not stdout.strip():
        return None, False
    stripped = stdout.strip()
    try:
        return json.loads(stripped), True
    except (ValueError, TypeError):
        pass

    decoder = json.JSONDecoder()
    lines = stdout.splitlines(keepends=True)
    offset = 0
    starts: list[int] = []
    for line in lines:
        if line.lstrip()[:1] in ("{", "["):
            starts.append(offset + (len(line) - len(line.lstrip())))
        offset += len(line)
    for start in reversed(starts):
        try:
            obj, end = decoder.raw_decode(stdout, start)
        except ValueError:
            continue
        if stdout[end:].strip() == "":
            return obj, True
    return None, False
