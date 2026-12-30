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
            return analyze(example(), path.parent)["details"]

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
