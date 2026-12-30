"""Regressions for aliased reads."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import dedent

from envkeyatlas import analyze

ROOT = Path(__file__).resolve().parents[1] / "examples"


def example(name="aliased_reads"):
    return json.loads((ROOT / (name + ".json")).read_text(encoding="utf-8"))


class AliasedReadsTests(unittest.TestCase):
    def test_published_report_and_input_stability(self):
        data = example()
        self.assertEqual(analyze(data, ROOT), example("aliased_reads.report"))
        self.assertEqual(data, example())

    def scan(self, source):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "imports.py"
            path.write_text(dedent(source), encoding="utf8")
            config = example()
            config["optional"].append("TOKEN")
            return analyze(config, path.parent)["details"]

    def test_three_alias_forms_and_required_access(self):
        got = analyze(example(), ROOT)
        self.assertEqual(got["summary"]["keys"], 3)
        self.assertEqual(got["details"]["violations"][0]["key"], "ENDPOINT")
        self.assertEqual(analyze(dict(example(), follow_imports=False), ROOT)["summary"]["keys"], 0)

    def test_scope_and_parameter_shadowing(self):
        details = self.scan("""
    from os import getenv as read
    def f(read):
        read('IGNORE')
    def g():
        import os as platform
        platform.environ.get('MODE')
    read('REGION')
    read = object()
    read('OTHER')
    """)
        self.assertEqual(sorted(v["key"] for v in details["uses"]), ["MODE", "REGION"])

    def test_comprehension_scope_and_dynamic_reads(self):
        details = self.scan("""
    import os as api
    [api.getenv('IGNORE') for api in sources]
    api.getenv(dynamic)
    api.getenv(key='REGION')
    raise RuntimeError('never execute')
    """)
        self.assertEqual([v["key"] for v in details["uses"]], ["REGION"])
        self.assertEqual(details["violations"][0]["reason"], "dynamic_key")

    def test_unrelated_imports_and_invalid_mode(self):
        self.assertEqual(self.scan("from another import getenv as g\ng('X')")["uses"], [])
        with self.assertRaises(ValueError):
            analyze(dict(example(), follow_imports=1), ROOT)

    def test_rebinding_reads_the_old_alias_once_before_shadowing(self):
        for assignment in (
            "env = env['TOKEN']",
            "env = other = env['TOKEN']",
            "env, other = env['TOKEN'], 1",
            "env: str = env['TOKEN']",
            "(env := env['TOKEN'])",
            "env += env['TOKEN']",
            "for env in env['TOKEN']: pass",
        ):
            with self.subTest(assignment=assignment):
                details = self.scan(f"from os import environ as env\n{assignment}\nenv['IGNORE']\n")
                self.assertEqual([u["key"] for u in details["uses"]], ["TOKEN"])
                self.assertEqual(
                    details["violations"],
                    [
                        {
                            "file": "imports.py",
                            "line": 2,
                            "key": "TOKEN",
                            "reason": "optional_read_as_required",
                        }
                    ],
                )

    def test_decorators_and_defaults_see_the_enclosing_import(self):
        for definition in (
            "@route(cfg.environ['TOKEN'])\ndef f(): pass",
            "@route(cfg.environ['TOKEN'])\nasync def f(cfg): return cfg.environ['IGNORE']",
            "@route(cfg.environ['TOKEN'])\ndef cfg(): pass",
            "@route(cfg.environ['TOKEN'])\nclass C:\n    cfg = None",
            "def cfg(key=cfg.environ['TOKEN']): return cfg.environ['IGNORE']",
            "def f(cfg: cfg.environ['TOKEN']): return cfg.environ['IGNORE']",
        ):
            with self.subTest(definition=definition):
                details = self.scan(f"import os as cfg\n{definition}\n")
                self.assertEqual([u["key"] for u in details["uses"]], ["TOKEN"])
                self.assertEqual(details["violations"][0]["line"], 2)
                self.assertEqual(details["violations"][0]["reason"], "optional_read_as_required")

    def test_annotation_without_assignment_preserves_module_binding(self):
        details = self.scan("""
            from os import environ as env
            env: object
            env['TOKEN']
            env = {}
            env['IGNORE']
            from os import environ as env
            env.get('REGION')
        """)
        self.assertEqual([u["key"] for u in details["uses"]], ["TOKEN", "REGION"])

    def test_only_augmented_subscript_writes_also_read(self):
        details = self.scan("""
            from os import environ as env
            env['WRITE'] = 'ok'
            env['TOKEN'] += 'suffix'
            del env['DELETE']
        """)
        self.assertEqual([u["key"] for u in details["uses"]], ["TOKEN"])
        self.assertEqual(details["violations"][0]["reason"], "optional_read_as_required")

    def test_method_body_looks_past_the_class_namespace(self):
        details = self.scan("""
            import os as cfg
            class Handler:
                cfg = object()
                @route(cfg.environ['IGNORE'])
                def run(self):
                    return cfg.environ['TOKEN']
            class Other:
                import os as local
                def run(self):
                    return local.environ['IGNORE']
        """)
        self.assertEqual([u["key"] for u in details["uses"]], ["TOKEN"])
