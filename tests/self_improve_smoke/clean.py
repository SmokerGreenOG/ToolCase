"""Minimal clean module for the self-improve smoke fixture."""

import argparse
import json


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="CI smoke helper")
    parser.add_argument("--json", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    payload = {"status": "ok"}
    print(json.dumps(payload) if args.json else payload["status"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
