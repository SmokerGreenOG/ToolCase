#!/usr/bin/env python3
"""
license_checker.py — Controleert de MIT-licentie en maker-attributie van ToolCase.

Checkt:
  - LICENSE bestaat en bevat de MIT-licentietekst met de juiste copyrightvermelding
  - Rapporteert of tools de __maker__-vermelding en _protect-import hebben
    (informatief: de MIT-licentie verplicht alleen het behoud van de
    copyright- en toestemmingstekst in kopieën, niet dat elk bronbestand een
    maker-constante bevat)
"""

__maker__ = "SmokerGreenOG"

import _protect
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
EXPECTED_MAKER = "SmokerGreenOG"
EXPECTED_COPYRIGHT = "Copyright (c) 2026 SmokerGreenOG & Sabine"


def check_license() -> dict:
    """Validate that LICENSE contains the MIT license and copyright notice."""
    lic = ROOT / "LICENSE"
    if not lic.exists():
        return {"file": "LICENSE", "ok": False, "issues": ["LICENSE ontbreekt"]}
    text = lic.read_text(encoding="utf-8", errors="replace")
    issues = []
    if not text.lstrip().startswith("MIT License"):
        issues.append("LICENSE bevat geen MIT License-tekst")
    if EXPECTED_COPYRIGHT not in text:
        issues.append(f"Copyrightvermelding ontbreekt: {EXPECTED_COPYRIGHT}")
    if "Permission is hereby granted, free of charge" not in text:
        issues.append("MIT-toestemmingstekst ontbreekt")
    return {"file": "LICENSE", "ok": len(issues) == 0, "issues": issues}


def check_file(fp: Path) -> dict:
    """Report attribution metadata for a source file (informational)."""
    try:
        content = fp.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return {"file": str(fp), "error": "Cannot read"}

    has_maker = EXPECTED_MAKER in content
    has_protect = "_protect" in content

    is_tool = (
        fp.name.endswith(".py")
        and not fp.name.startswith("_")
        and not fp.name.startswith("test_")
        and fp.name not in ("__init__.py",)
    )

    issues = []
    if is_tool:
        if not has_maker:
            issues.append(f"Geen __maker__-vermelding ({EXPECTED_MAKER})")
        if not has_protect:
            issues.append("Geen 'import _protect'")

    return {
        "file": fp.name,
        "is_tool": is_tool,
        "has_maker": has_maker,
        "has_protect": has_protect,
        "issues": issues,
        "ok": True,
    }


def check_all() -> list[dict]:
    """Check LICENSE and collect attribution metadata for all source files."""
    results = [check_license()]
    for fp in sorted(ROOT.glob("*.py")):
        results.append(check_file(fp))
    return results


def main() -> None:
    """main."""
    parser = argparse.ArgumentParser(description="License Checker (MIT)")
    parser.add_argument(
        "target",
        nargs="?",
        default=None,
        help="Optional target path (default: ToolCase project root)",
    )
    parser.add_argument("--json", "-j", action="store_true")
    args = parser.parse_args()

    results = check_all()
    license_result = next((r for r in results if r["file"] == "LICENSE"), None)
    tools = [r for r in results if r.get("is_tool")]
    ok_count = sum(1 for r in tools if r.get("ok"))
    warn_count = sum(1 for r in tools if r.get("issues"))
    license_ok = bool(license_result and license_result.get("ok"))

    if args.json:
        print(
            json.dumps(
                {
                    "license": "MIT",
                    "license_ok": license_ok,
                    "license_issues": license_result.get("issues", []) if license_result else [],
                    "tools_checked": len(tools),
                    "ok": ok_count,
                    "attribution_warnings": warn_count,
                    "warning_details": [
                        {"file": r["file"], "issues": r.get("issues", [])}
                        for r in tools
                        if r.get("issues")
                    ],
                },
                indent=2,
            )
        )
    else:
        print()
        print("=" * 60)
        print(" 📜 LICENSE CHECKER (MIT)")
        print("=" * 60)
        if license_result:
            status = "✅ OK" if license_result.get("ok") else "❌ FAIL"
            print(f"   LICENSE:        {status}")
            for issue in license_result.get("issues", []):
                print(f"   ❌ {issue}")
        print(f"   Tools checked:  {len(tools)}")
        print(f"   Attribution:    {ok_count - warn_count}/{len(tools)} met maker-vermelding")
        print()
        for r in tools:
            if r.get("issues"):
                for issue in r["issues"]:
                    print(f"   ⚠  {r['file']}: {issue}")
        print()
        status = "❌ FAIL" if not license_ok else "✅ ALL OK"
        print(f"   Status: {status}")

    sys.exit(0 if license_ok else 1)


if __name__ == "__main__":
    main()
