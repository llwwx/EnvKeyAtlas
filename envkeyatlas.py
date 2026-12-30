"""Audit Python environment-variable key usage without reading any values."""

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


def _imports(tree):
    """Resolve direct imports at each read, without importing the inspected file."""
    import ast
    from contextlib import contextmanager

    names = {}
    augmented = set()

    class Bindings(ast.NodeVisitor):
        def __init__(self):
            self.scope = {}
            self.enclosing = None

        @contextmanager
        def nested(self, *, is_class=False):
            # Method bodies and comprehensions skip the class namespace.
            parent, enclosing = self.scope, self.enclosing
            source = parent if enclosing is None else enclosing
            self.scope = source.copy()
            self.enclosing = source if is_class else None
            try:
                yield
            finally:
                self.scope, self.enclosing = parent, enclosing

        def visit_Import(self, node):
            for alias in node.names:
                name = alias.asname or alias.name.split(".")[0]
                self.scope[name] = "os" if alias.name == "os" else ""

        def visit_ImportFrom(self, node):
            for alias in node.names:
                source = ""
                if node.module == "os" and node.level == 0 and alias.name in ("getenv", "environ"):
                    source = "os." + alias.name
                self.scope[alias.asname or alias.name] = source

        def visit_Name(self, node):
            if isinstance(node.ctx, ast.Load):
                names[node] = self.scope.get(node.id, "")
            else:
                self.scope.pop(node.id, None)

        def visit_Assign(self, node):
            # AST field order puts the targets first, unlike Python evaluation.
            self.visit(node.value)
            for target in node.targets:
                self.visit(target)

        def visit_NamedExpr(self, node):
            self.visit(node.value)
            self.visit(node.target)

        def visit_AnnAssign(self, node):
            if node.value is not None:
                self.visit(node.value)
            if node.value is not None or not isinstance(node.target, ast.Name):
                self.visit(node.target)
            self.visit(node.annotation)

        def visit_AugAssign(self, node):
            if isinstance(node.target, ast.Name):
                self.visit_NamedExpr(node)
                return
            if isinstance(node.target, ast.Subscript):
                augmented.add(node.target)
            self.visit(node.target)
            self.visit(node.value)

        def visit_For(self, node):
            self.visit(node.iter)
            self.visit(node.target)
            for item in [*node.body, *node.orelse]:
                self.visit(item)

        visit_AsyncFor = visit_For

        def visit_FunctionDef(self, node):
            # Decorators, default values and annotations see the enclosing names.
            for decorator in getattr(node, "decorator_list", ()):
                self.visit(decorator)
            args = node.args
            params = [*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg]
            for value in [
                *args.defaults,
                *args.kw_defaults,
                *params,
                getattr(node, "returns", None),
            ]:
                if value is not None:
                    self.visit(value)
            if hasattr(node, "name"):
                self.scope.pop(node.name, None)
            with self.nested():
                for arg in params:
                    if arg:
                        self.scope.pop(arg.arg, None)
                for item in node.body if isinstance(node.body, list) else [node.body]:
                    self.visit(item)

        visit_AsyncFunctionDef = visit_FunctionDef
        visit_Lambda = visit_FunctionDef

        def visit_ClassDef(self, node):
            for item in [*node.decorator_list, *node.bases, *node.keywords]:
                self.visit(item)
            with self.nested(is_class=True):
                for item in node.body:
                    self.visit(item)
            self.scope.pop(node.name, None)

        def visit_ListComp(self, node):
            # Only the first iterable is evaluated in the enclosing namespace.
            self.visit(node.generators[0].iter)
            with self.nested():
                for i, part in enumerate(node.generators):
                    if i:
                        self.visit(part.iter)
                    self.visit(part.target)
                    for condition in part.ifs:
                        self.visit(condition)
                for item in (
                    [node.key, node.value] if isinstance(node, ast.DictComp) else [node.elt]
                ):
                    self.visit(item)

        visit_GeneratorExp = visit_ListComp
        visit_SetComp = visit_ListComp
        visit_DictComp = visit_ListComp

    Bindings().visit(tree)
    return names, augmented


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

    follow = data.get("follow_imports", False)
    if not isinstance(follow, bool):
        raise ValueError("follow_imports must be boolean")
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
            return names.get(x, "") if follow else x.id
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
        names, augmented = _imports(tree) if follow else ({}, set())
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
                and (isinstance(node.ctx, ast.Load) or node in augmented)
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
    except (
        ValueError,
        KeyError,
        TypeError,
        OverflowError,
        OSError,
        SyntaxError,
        RecursionError,
    ) as exc:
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
