"""Local-first project analysis and CLI."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

__version__ = "0.1.0"


def num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("expected finite number")
    return float(value)


def integer(value, lo, hi):
    if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
        raise ValueError(f"expected integer between {lo} and {hi}")
    return value


def rows(data, key):
    value = data[key]
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise ValueError(f"{key} must be a list of objects")
    return value


def report(ok, summary, details):
    return {"schema_version": 1, "ok": bool(ok), "summary": summary, "details": details}


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


PROJECT = "EnvKeyAtlas"
TAGLINE = "Audit Python environment-variable key usage without reading any values."


def analyze(data, base_dir):
    import ast

    def keys(rr):
        if (
            not isinstance(rr, list)
            or any(not isinstance(x, str) or not x for x in rr)
            or len(set(rr)) != len(rr)
        ):
            raise ValueError("invalid keys")
        return set(rr)

    required = keys(data["required"])
    optional = keys(data["optional"])
    files = keys(data["files"])
    base = base_dir.resolve()
    if required & optional or not files:
        raise ValueError("invalid contract")
    uses = []
    issues = []
    known = set()

    def dotted(x):
        if isinstance(x, ast.Name):
            return x.id
        if isinstance(x, ast.Attribute):
            return dotted(x.value) + "." + x.attr
        return ""

    for p in sorted(files):
        if any(x in p for x in ("\\", ":")) or any(x in ("", ".", "..") for x in p.split("/")):
            raise ValueError("unsafe file")
        path = (base / p).resolve()
        if not path.is_relative_to(base) or path.stat().st_size > 2_000_000:
            raise ValueError("unsafe file")
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        for node in ast.walk(tree):
            arg = None
            strict = False
            if isinstance(node, ast.Call) and dotted(node.func) in ("os.getenv", "os.environ.get"):
                arg = (
                    node.args[0]
                    if node.args
                    else next((k.value for k in node.keywords if k.arg == "key"), None)
                )
            elif (
                isinstance(node, ast.Subscript)
                and isinstance(node.ctx, ast.Load)
                and dotted(node.value) == "os.environ"
            ):
                arg = node.slice
                strict = True
            else:
                continue
            if not isinstance(arg, ast.Constant) or not isinstance(arg.value, str):
                issues.append({"file": p, "line": node.lineno, "reason": "dynamic_key"})
                continue
            k = arg.value
            known.add(k)
            uses.append({"file": p, "line": node.lineno, "key": k, "strict": strict})
            if k not in required | optional:
                issues.append(
                    {"file": p, "line": node.lineno, "key": k, "reason": "undeclared_key"}
                )
            elif strict and k in optional:
                issues.append(
                    {
                        "file": p,
                        "line": node.lineno,
                        "key": k,
                        "reason": "optional_read_as_required",
                    }
                )
    return report(
        not issues,
        {
            "files": len(files),
            "keys": len(known),
            "violations": len(issues),
            "unused_declared": len((required | optional) - known),
        },
        {"uses": uses, "violations": issues, "unused": sorted((required | optional) - known)},
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=TAGLINE)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("input", type=Path, help="UTF-8 JSON input")
    parser.add_argument("--json", action="store_true", help="machine-readable JSON")
    ns = parser.parse_args(argv)
    try:
        data = json.loads(
            ns.input.read_text(encoding="utf-8"),
            object_pairs_hook=_object,
            parse_constant=_constant,
        )
        if not isinstance(data, dict):
            raise ValueError("input must be JSON object")
        result = analyze(data, ns.input.parent)
        rendered = json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2)
    except (ValueError, KeyError, TypeError, OverflowError, OSError, SyntaxError) as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 2
    if ns.json:
        print(rendered)
    else:
        print(f"{PROJECT}  |  {'PASS' if result['ok'] else 'REVIEW'}")
        for key, val in result["summary"].items():
            print(f"  {key:<26} {val}")
        print("  use --json for diagnostic details")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
