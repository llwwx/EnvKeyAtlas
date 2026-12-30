<div align="center">

<img src="assets/banner.svg" alt="EnvKeyAtlas · Audit Python environment-variable key usage without reading any values." width="100%">

**Audit Python environment-variable key usage without reading any values.**

<img src="assets/badges.svg" alt="Python 3.11+, no dependencies, v0.1.0, Ruff 0.17.8, 0BSD" height="22">

**English** · [简体中文](README.zh-CN.md) · [Actions](https://github.com/llwwx/EnvKeyAtlas/actions/workflows/ci.yml)

[Quick start](#quick-start) · [Integration](#integration) · [Input and output](#input-and-output) · [CLI reference](#cli-reference) · [Development](#development)

</div>

## One minute · Audit aliased environment lookups

[imports.py](examples/imports.py) imports `environ as env` and uses `env["ENDPOINT"]`. With `follow_imports: true`, the optional key is identified as a required read without executing that file.

Run from the checkout with Python 3.11+. No install needed.

```bash
python envkeyatlas.py examples/aliased_reads.json --json
```

[Input](examples/aliased_reads.json) · [Full report](examples/aliased_reads.report.json) · Exit `1` · `details.violations`

```json
[{"file": "imports.py", "line": 9, "key": "ENDPOINT", "reason": "optional_read_as_required"}]
```

This mode follows direct `os`, `os.getenv` and `os.environ` imports in source order, including aliases. It recognizes basic parameter shadowing, rebinding and local imports. The default mode keeps literal `os` patterns. Star imports, control-flow-dependent bindings and arbitrary wrapper functions need review. Key names and locations appear in reports. No environment values are fetched.

## Why EnvKeyAtlas?

- A new variable goes undocumented.
- A required key is never read.
- A renamed key survives in the deployment guide.

<img src="assets/concept.svg" alt="Compare clean and flagged examples · violations" width="100%">

## Quick start

Run the script directly from the checkout with **Python 3.11+**. The runtime uses only the standard library.

```bash
python envkeyatlas.py examples/clean.json
python -m pip install .
envkeyatlas examples/clean.json --json
```

The next command intentionally exits with code 1. Inspect the report to see why the example needs review.

```bash
envkeyatlas examples/flagged.json
```

<img src="assets/demo.svg" alt="EnvKeyAtlas terminal output for both fixtures, exit codes 0 and 1" width="100%">

## How it works

Parse Python source AST and detect literal os.getenv, os.environ.get and os.environ['KEY'] reads. Distinguish defaulted/optional and required access, compare keys against declared contract, flag dynamic keys for review.

## Integration

### A single change that triggers review

Modify the passing example in memory. The original file stays intact.

```python
import json
from pathlib import Path
from envkeyatlas import analyze

path = Path("examples/clean.json")
payload = json.loads(path.read_text(encoding="utf-8"))
assert analyze(payload, path.parent)["ok"]
payload["required"][0] = "MISSING"
report = analyze(payload, path.parent)
assert not report["ok"]
print(report["summary"])
```

Expected summary

```json
{
  "files": 1,
  "keys": 2,
  "violations": 1,
  "unused_declared": 1
}
```

### CI check

After installation, use a passing fixture for the job and save the JSON for inspection. Replace the path with your input to enforce the same check.

```bash
envkeyatlas examples/clean.json --json > report.json
```

## Input and output

files relative Python paths; required and optional unique key lists; direct os references are matched by default. Does not access process environment.

The table describes [clean.json](examples/clean.json) and [flagged.json](examples/flagged.json). Counts in parentheses give collection sizes. A dash marks an omitted field.

| Input field | clean | flagged |
| --- | --- | --- |
| `files` | array (1) | array (1) |
| `required` | array (1) | array (0) |
| `optional` | array (1) | array (1) |

The report contains `schema_version`, a boolean `ok`, measures in `summary` and supporting evidence in `details`.

| Summary field | clean | flagged |
| --- | --- | --- |
| `files` | `1` | `1` |
| `keys` | `2` | `2` |
| `violations` | `0` | `2` |
| `unused_declared` | `0` | `0` |

[clean.report.json](examples/clean.report.json) · [flagged.report.json](examples/flagged.report.json)

## CLI reference

```text
envkeyatlas [-h] [--version] [--json] input
```

Use `--json` for structured output, `--version` for the installed version and `-h` for help.

| Exit | Meaning |
| ---: | --- |
| 0 | The input passed the configured check. |
| 1 | A valid input needs review. Inspect `details`. |
| 2 | Usage or input error. Read stderr before retrying. |

## Scope and limits

Static pattern coverage only. Dynamic lookups, wrappers, shell dotenv and indirect environment use require manual review. No secret values read or printed.

## Development

The [workflow](.github/workflows/ci.yml) checks Python 3.11 and 3.12 on Linux, Windows and macOS. In a fresh environment, run these commands from the repository root in Bash.

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

[Tests](tests/) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

## License

[Zero-Clause BSD (0BSD)](LICENSE)
