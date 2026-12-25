"""CLI: canary-config-diff diff A B [--format text|json] [--fail-on-impact]"""
from __future__ import annotations

import argparse
import json
import sys

from . import Diff, compare, parse_config


def render_text(d: Diff) -> str:
    lines = [f"canary-config-diff: {len(d.changes)} change(s), "
             f"{len(d.impactful)} behaviour-impacting, {d.noise_suppressed} noise suppressed"]
    for c in d.changes:
        mark = "IMPACT" if c.behaviour_impact else "noise "
        lines.append(f"  {mark} {c.kind:8} {c.key}: {c.before!r} -> {c.after!r}")
    for note in d.notes:
        lines.append(f"note: {note}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="canary-config-diff")
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--format", choices=("text", "json"), default="text")
    ap.add_argument("--fail-on-impact", action="store_true")
    args = ap.parse_args(argv)

    try:
        with open(args.a, encoding="utf-8") as fh:
            cfg_a = parse_config(fh.read())
        with open(args.b, encoding="utf-8") as fh:
            cfg_b = parse_config(fh.read())
    except (OSError, ValueError) as exc:
        print(f"canary-config-diff: error: {exc}", file=sys.stderr)
        return 2
    diff = compare(cfg_a, cfg_b, path_a=args.a, path_b=args.b)

    if args.format == "json":
        print(json.dumps(diff.as_dict(), indent=2, ensure_ascii=False))
    else:
        print(render_text(diff))
    if args.fail_on_impact and diff.impactful:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
