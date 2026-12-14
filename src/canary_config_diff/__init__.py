"""canary-config-diff: semantic config diff that ignores comments, key order and
formatting noise — and reports only changes that alter effective behaviour.
Zero dependency. Supports dotenv, simple KEY=VALUE, and flat JSON.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field


@dataclass
class Change:
    kind: str       # added | removed | changed | unchanged
    key: str
    before: str
    after: str
    behaviour_impact: bool

    def as_dict(self) -> dict:
        return {"kind": self.kind, "key": self.key, "before": self.before,
                "after": self.after, "behaviour_impact": self.behaviour_impact}


@dataclass
class Diff:
    path_a: str
    path_b: str
    changes: list[Change] = field(default_factory=list)
    noise_suppressed: int = 0
    notes: list[str] = field(default_factory=list)

    @property
    def impactful(self) -> list[Change]:
        return [c for c in self.changes if c.behaviour_impact]

    def as_dict(self) -> dict:
        return {"path_a": self.path_a, "path_b": self.path_b,
                "impactful_count": len(self.impactful),
                "noise_suppressed": self.noise_suppressed,
                "changes": [c.as_dict() for c in self.changes], "notes": self.notes}


# Keys whose value changes never affect runtime behaviour in typical stacks.
NOISE_KEYS = {"generated_at", "last_modified", "build_id", "timestamp", "version_stamp"}


def parse_config(text: str, *, fmt: str = "auto") -> dict[str, str]:
    """Parse into a flat string->string map. Comments and blank lines dropped."""
    if fmt == "auto":
        stripped = text.lstrip()
        fmt = "json" if stripped.startswith("{") else "kv"
    if fmt == "json":
        doc = json.loads(text)
        return {str(k): _scalar(v) for k, v in _flatten(doc).items()}
    result: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("//"):
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().lstrip("export ").strip()
        value = value.strip().strip('"').strip("'")
        result[key] = value
    return result


def _flatten(doc: dict, prefix: str = "") -> dict[str, object]:
    out: dict[str, object] = {}
    for k, v in doc.items():
        full = f"{prefix}.{k}" if prefix else str(k)
        if isinstance(v, dict):
            out.update(_flatten(v, full))
        else:
            out[full] = v
    return out


def _scalar(v: object) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return ""
    return str(v)


def compare(a: dict[str, str], b: dict[str, str], *,
            path_a: str = "a", path_b: str = "b") -> Diff:
    diff = Diff(path_a=path_a, path_b=path_b)
    for key in sorted(set(a) | set(b)):
        in_a, in_b = key in a, key in b
        va, vb = a.get(key, ""), b.get(key, "")
        if in_a and in_b and va == vb:
            continue
        if not in_a:
            kind = "added"
        elif not in_b:
            kind = "removed"
        else:
            kind = "changed"
        impact = key not in NOISE_KEYS and not _is_equivalent(va, vb)
        if not impact:
            diff.noise_suppressed += 1
        diff.changes.append(Change(kind, key, va, vb, impact))
    if not diff.impactful:
        diff.notes.append("no behaviour-impacting change; differences were noise or metadata only")
    else:
        diff.notes.append(
            "behaviour_impact is heuristic: review each key in context; "
            "a 'changed' flag means the raw value differs and the key is not a known noise field"
        )
    return diff


def _is_equivalent(a: str, b: str) -> bool:
    """Normalise superficial differences: case on booleans, surrounding quotes, trailing slash."""
    def norm(s: str) -> str:
        s = s.strip().lower()
        if s in ("true", "yes", "1", "on"):
            return "true"
        if s in ("false", "no", "0", "off"):
            return "false"
        return s.rstrip("/")
    return norm(a) == norm(b)
