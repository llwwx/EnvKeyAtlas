# EnvKeyAtlas

**Audit Python environment-variable key usage without reading any values.**

![Actual fixture results](assets/demo.svg)

[中文说明](README.zh-CN.md) · [Input examples](examples/) · [Tests](tests/) · [License](LICENSE)

## Why

Parse Python source AST and detect literal os.getenv, os.environ.get and os.environ['KEY'] reads. Distinguish defaulted/optional and required access, compare keys against declared contract, flag dynamic keys for review.

## Quick start

Python 3.11+, no runtime dependencies, GPU, API keys, or network calls.

```bash
python -m pip install .
envkeyatlas examples/clean.json
envkeyatlas examples/flagged.json --json
```

Or run without installing: `python envkeyatlas.py examples/clean.json`.

## Input contract

files relative Python paths; required and optional unique key lists; supports explicit os references only (no aliased imports). Does not access process environment. See [clean](examples/clean.json) and [flagged](examples/flagged.json).
The analysis API returns a JSON-serializable report with `schema_version`, `ok`, `summary`, and `details`.

```python
import json
from pathlib import Path
from envkeyatlas import analyze

path = Path("examples/clean.json")
result = analyze(json.loads(path.read_text(encoding="utf-8")), path.parent)
print(result["summary"])
```

## Real outputs (synthetic inputs)

### Clean fixture

```text
files: 1
keys: 2
violations: 0
unused_declared: 0
exit: 0
```
### Flagged fixture

```text
files: 1
keys: 2
violations: 2
unused_declared: 0
exit: 1
```


Exit codes: **0** means policy passed, **1** means valid input flagged a policy failure, **2** means invalid input.
Use `--json` for automation; reports are also committed in `examples/`.

## Limits

Static pattern coverage only. Dynamic or aliased lookups, wrappers, shell dotenv and indirect environment use are outside scope. No secret values read or printed.

## Development

```bash
python -m unittest discover -s tests -v
python -m pip install build
python -m build
```

The workflow tests Linux, Windows, and macOS after installing a built wheel. See [CONTRIBUTING](CONTRIBUTING.md).
No remote services or physical devices are required. Licensed 0BSD.
