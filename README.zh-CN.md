# ReviewHawk 🦅

[![CI](https://github.com/ivesacigegov85-prog/reviewhawk/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ivesacigegov85-prog/reviewhawk/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

**面向开源维护者的 PR 审查自动化工具。** ReviewHawk 读取 Pull Request
的 diff，生成结构化的初审报告：启发式检查、带理由的风险评分、标签建议，
以及可选的 AI 审查。它的目标是替维护者省下分流时间，而不是取代人工判断。

核心只依赖 **Python 3.10+ 标准库**：运行 CLI 和测试套件都不需要 pip
安装任何包。

> [Marketplace 上的 v0.1.1](https://github.com/marketplace/actions/reviewhawk-pr-review) 已可使用。
> 难免有粗糙之处，欢迎提 Issue。

## 功能

- **统一 diff 解析器** — 文件、hunk、带行号的新增/删除行、二进制文件与
  重命名检测。
- **启发式检查**（针对新增行）：
  - TODO/FIXME/HACK 标记
  - 遗留调试输出（`print`、`console.log`、`debugger`、`pdb`）
  - 疑似硬编码密钥（只报告位置，绝不回显密钥值）
  - 超长行、过大的 PR
  - 改了源码却没改测试、删除测试文件
- **风险评分** — 按文件和整体给出低/中/高等级，每一分都有理由。
- **标签建议** — `size/S|M|L|XL`、`needs-tests`、`security-review`、
  `documentation`、`dependencies`、`ci`。
- **可选 AI 审查** — 通过任意 OpenAI 兼容的 chat completions 接口。
  没有 key 时完全离线运行；API 失败时自动降级为纯启发式并在报告中注明。
- **Issue 分流** — 按关键词分类为 `bug`、`enhancement`、`documentation`、
  `question`、`security`，附置信度。
- **GitHub Action** — 输出报告路径、风险等级和建议标签。示例工作流负责发布评论和应用标签。

## 快速开始

```bash
git clone https://github.com/ivesacigegov85-prog/reviewhawk.git
cd reviewhawk

# 审查一个 patch 文件（Markdown 报告输出到终端）
python -m reviewhawk review --diff examples/sample.patch

# 或把 git diff 管道进来
git diff main...HEAD | python -m reviewhawk review --diff -

# JSON 输出，便于工具集成
python -m reviewhawk review --diff change.patch --format json

# 给 Issue 分类
python -m reviewhawk triage --title "保存时崩溃" --body "附 traceback"
```

[`examples/sample-report.md`](examples/sample-report.md) 是用
[`examples/sample.patch`](examples/sample.patch) 生成的示例报告。

## GitHub Action

把 [`examples/reviewhawk.yml`](examples/reviewhawk.yml) 复制到你仓库的
`.github/workflows/reviewhawk.yml`。它会在每个 PR 上运行，发布（或更新）
一条 ReviewHawk 评论，并打上建议标签。

所需权限：`contents: read`、`pull-requests: write`。

来自 Fork 或 Dependabot 的 PR 仅显示摘要。只读用法见 [英文快速开始](README.md#github-actions)。
如需启用 AI，先阅读 [安全说明](SECURITY.md)，为可信内容配置 `OPENAI_API_KEY` 仓库密钥，
再启用示例中的 `openai-api-key` 输入。v0.1.1 可能对同一份 diff 请求两次，当前分支已合并为一次。

## CLI 参考

```
python -m reviewhawk review --diff <path|-> [--format markdown|json]
                            [--output <path>] [--config <path>]
                            [--no-ai] [--fail-on never|medium|high]
python -m reviewhawk triage --title <text> [--body <text>]
                            [--format text|json]
```

退出码：`0` 成功，`1` 风险达到 `--fail-on` 阈值，`2` 用法或 I/O 错误。

## 配置

Python 3.11 及以上支持 `reviewhawk.toml`，3.10 使用默认配置。命令行从当前目录读取配置，
Action 需要先检出配置文件，再通过 `config` 指定路径。

```toml
[reviewhawk]
max_line_length = 120
large_pr_lines = 500
ignore_paths = ["vendor/*", "*.min.js"]
disabled_checks = ["long-line"]

[reviewhawk.labels]
needs_tests = "tests-needed"
security_review = "security-review"
```

检查 ID：`todo-marker`、`debug-print`、`possible-secret`、`long-line`、
`large-pr`、`missing-tests`、`deleted-tests`、`binary-file`。

## AI 审查模式

通过环境变量配置（切勿把 key 提交进仓库）：

| 变量 | 用途 | 默认值 |
| --- | --- | --- |
| `OPENAI_API_KEY` | 启用 AI 审查 | 未设置（离线模式） |
| `REVIEWHAWK_MODEL` | 模型名 | `gpt-4o-mini` |
| `OPENAI_BASE_URL` | OpenAI 兼容接口地址 | `https://api.openai.com/v1` |

diff（截断至 6 万字符）会发送到你配置的接口。调用失败时报告会注明并
降级为纯启发式。

## 开发

[使用指南](docs/usage.md) · [架构说明](docs/architecture.md) · [配置参考](docs/configuration.md) · [开发与发布](docs/development.md)

```bash
python -m unittest discover -s tests -v
```

## 路线图

- [ ] 针对具体行号的内联审查评论（GitHub reviews API）
- [ ] 分语言检查包（Go、Rust、TypeScript）
- [ ] 可配置的风险权重
- [ ] Issue 分流的 GitHub Action 模式
- [ ] SARIF 输出，接入代码扫描面板

## 参与贡献

见 [CONTRIBUTING.md](CONTRIBUTING.md)。特别欢迎 bug 报告、检查项建议和
误报案例。

## 许可证

[MIT](LICENSE)
