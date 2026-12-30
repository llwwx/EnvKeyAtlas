<div align="center">

<img src="assets/banner.zh-CN.svg" alt="EnvKeyAtlas · 三处环境变量查找中有一处下标强制读取" width="100%">

**静态核对 Python 读取的环境变量与必需、可选键声明，无需运行被审查的源码。**

[English](README.md) · **简体中文** · [持续集成](https://github.com/llwwx/EnvKeyAtlas/actions/workflows/ci.yml)

[快速开始](#快速开始) · [集成示例](#集成示例) · [输入与输出](#输入与输出) · [命令行参考](#命令行参考) · [开发验证](#开发验证)

</div>

发布环境配置示例前，可先核查可选配置缺失是否会阻止程序启动，再沿导入别名定位具体读取位置。

## 一分钟上手 · 审计别名形式的环境变量读取

[imports.py](examples/imports.py) 导入 `environ as env` 后使用 `env["ENDPOINT"]`。设置 `follow_imports: true` 即可发现本应可选的键被强制读取，全程无需执行该文件。

在仓库根目录使用 Python 3.11+，无需安装。

```bash
python envkeyatlas.py examples/aliased_reads.json --json
```

[完整输入](examples/aliased_reads.json) · [完整报告](examples/aliased_reads.report.json) · 退出码 `1` · `details.violations`

```json
[{"file": "imports.py", "line": 9, "key": "ENDPOINT", "reason": "optional_read_as_required"}]
```

此模式按源码顺序跟踪直接导入的 `os`、`os.getenv`、`os.environ` 及其别名，识别常见的参数遮蔽、重新绑定和局部导入。遇到 `env = env["TOKEN"]` 时，会先检查右侧读取，再替换别名。装饰器和默认参数使用外层名称。`env["TOKEN"] += suffix` 需要先读取原值，普通写入则不会计为读取。默认模式保留字面 `os` 匹配。星号导入、依赖控制流的绑定和任意包装函数仍需人工核对。报告列出键名和位置，不读取环境变量值。

<img src="assets/demo.zh-CN.svg" alt="aliased_reads.json 的终端结果及退出码 1" width="100%">

## 为什么用 EnvKeyAtlas

- 新增变量未登记。
- 声明必需的键从未被读取。
- 旧名称仍留在部署说明中。

<img src="assets/concept.zh-CN.svg" alt="三处环境变量查找中有一处下标强制读取" width="100%">

第 7、8 行调用 `getenv`。第 9 行通过别名 `env` 使用**下标访问**，要求可选键 `ENDPOINT` 必须存在。审查过程不读取环境变量值。

## 快速开始

在仓库根目录使用 **Python 3.11 或更高版本** 即可运行，只需标准库。

```bash
python envkeyatlas.py examples/clean.json
python -m pip install .
envkeyatlas examples/clean.json --json
```

下一条命令预期返回退出码 1。查看报告即可定位触发复核的原因。

```bash
envkeyatlas examples/flagged.json
```

## 工作原理

解析 Python 语法树，检查 `os.getenv`、`os.environ.get` 及 `os.environ["KEY"]` 等读取。动态键、未声明的键都属于违规。用要求键存在的下标方式读取可选键也会失败。未使用的声明单独列出，不影响通过。

## 集成示例

### 只改一处，验证判定边界

在内存中修改通过检查的样例，观察判定如何改变。原文件保持不变。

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

预期摘要

```json
{
  "files": 1,
  "keys": 2,
  "violations": 1,
  "unused_declared": 1
}
```

### 持续集成检查

安装后可在流水线中运行通过样例并保存 JSON 报告。将输入路径换成自己的文件即可执行相同检查。

```bash
envkeyatlas examples/clean.json --json > report.json
```

## 输入与输出

`files` 列出输入目录下至少一个 UTF-8 Python 源文件的相对路径，不得重复。使用正斜杠，不含 `.` 或 `..` 路径段，每个文件最多 2,000,000 字节。`required` 与 `optional` 的元素均为非空字符串，列表内不重复，两组之间不能重叠。

下表列出 [clean.json](examples/clean.json) 和 [flagged.json](examples/flagged.json) 的字段。括号内为集合大小，横线表示该样例未提供此字段。

| 输入字段 | clean | flagged |
| --- | --- | --- |
| `files` | 数组 (1) | 数组 (1) |
| `required` | 数组 (1) | 数组 (0) |
| `optional` | 数组 (1) | 数组 (1) |

报告包含版本 `schema_version`、布尔判定 `ok`、摘要 `summary` 和明细 `details`。以下为两份样例的实测摘要。

| 摘要字段 | clean | flagged |
| --- | --- | --- |
| `files` | `1` | `1` |
| `keys` | `2` | `2` |
| `violations` | `0` | `2` |
| `unused_declared` | `0` | `0` |

[clean.report.json](examples/clean.report.json) · [flagged.report.json](examples/flagged.report.json)

## 命令行参考

```text
envkeyatlas [-h] [--version] [--json] input
```

使用 `--json` 输出结构化报告，`--version` 查看版本，`-h` 显示帮助。

| 退出码 | 含义 |
| ---: | --- |
| 0 | 输入通过了所配置的检查。 |
| 1 | 输入有效，检查结果需要复核。请查看 `details`。 |
| 2 | 命令或输入有误。请查看标准错误流后再试。 |

## 适用范围与限制

默认识别显式 `os` 引用。启用 `follow_imports` 可识别直接导入及别名。封装函数、动态访问及 shell 或 dotenv 配置需另行检查。扫描只读源码，不执行文件，也不读取环境变量的值。

## 开发验证

<img src="assets/badges.zh-CN.svg" alt="Python 3.11+，零运行依赖，版本 0.1.0，Ruff 0.17.8，0BSD" height="22">

仓库的[工作流](.github/workflows/ci.yml)覆盖 Linux、Windows、macOS 和 Python 3.11、3.12。可在干净的环境中从仓库根目录用 Bash 复核。

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

[测试](tests/) · [贡献指南](CONTRIBUTING.md) · [更新记录](CHANGELOG.md)

## 许可证

[Zero-Clause BSD (0BSD)](LICENSE)
