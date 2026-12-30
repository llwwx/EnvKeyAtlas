<div align="center">

<img src="assets/banner.svg" alt="EnvKeyAtlas · Three environment lookups with one strict subscript read" width="100%">

**Audit Python environment variable reads against required and optional keys without executing the source files.**

**English** · [简体中文](README.zh-CN.md) · [Actions](https://github.com/llwwx/EnvKeyAtlas/actions/workflows/ci.yml)

[Quick start](#quick-start) · [Integration](#integration) · [Input and output](#input-and-output) · [CLI reference](#cli-reference) · [Development](#development)

</div>

Before shipping a sample environment file, check whether a missing optional setting would stop startup. Follow the import alias to the precise read site.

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

This mode follows direct `os`, `os.getenv` and `os.environ` imports in source order, including aliases. It recognizes basic parameter shadowing, rebinding and local imports. It checks the right side of `env = env["TOKEN"]` before replacing the alias. Decorators and defaults use enclosing names. An update such as `env["TOKEN"] += suffix` reads the existing key, while a plain write does not. The default mode keeps literal `os` patterns. Star imports, control-flow-dependent bindings and arbitrary wrapper functions need review. Key names and locations appear in reports. No environment values are fetched.

<img src="assets/demo.svg" alt="aliased_reads.json · EnvKeyAtlas terminal output and exit 1" width="100%">

## Why EnvKeyAtlas?

- A new variable goes undocumented.
- A required key is never read.
- A renamed key survives in the deployment guide.

<img src="assets/concept.svg" alt="Three environment lookups with one strict subscript read" width="100%">

Lines 7 and 8 call `getenv`. Line 9 uses **bracket access** through the `env` alias, which expects the optional key `ENDPOINT` to exist. The audit reads no environment values.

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

## How it works

Inspect the Python syntax tree for `os.getenv`, `os.environ.get` and reads such as `os.environ["KEY"]`. A dynamic or undeclared key is a violation. Reading an optional key through a required subscript also fails. An unused declaration appears separately and does not fail the check.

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

`files` lists one or more distinct relative paths to UTF-8 Python sources under the input directory. Use forward slashes, no `.` or `..` path components, and at most 2,000,000 bytes per file. The `required` and `optional` lists must contain unique nonempty strings with no overlap.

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

By default, the matcher recognizes direct `os` references. Enable `follow_imports` for direct imports and aliases. Review wrappers, dynamic access and shell or dotenv configuration separately. The scanner reads source code without running it or reading environment values.

## Development

<img src="assets/badges.svg" alt="Python 3.11+, no dependencies, v0.1.0, Ruff 0.17.8, 0BSD" height="22">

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
