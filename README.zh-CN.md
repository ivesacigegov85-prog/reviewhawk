# ReviewHawk 🦅

[![CI](https://github.com/ivesacigegov85-prog/reviewhawk/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ivesacigegov85-prog/reviewhawk/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

**面向开源维护者的 PR 审查自动化工具。** ReviewHawk 读取 Pull Request
的 diff，生成结构化的初审报告：启发式检查、带理由的风险评分、标签建议，
以及可选的 AI 审查。它的目标是替维护者省下分流时间，而不是取代人工判断。

核心只依赖 **Python 3.10+ 标准库**：运行 CLI 和测试套件都不需要 pip
安装任何包。

**v0.2.0 质量验证** · Pylint 10/10 · 语句覆盖率 100% · 分支覆盖率 100% · 支持 Python 3.10–3.15。

[下载 v0.2.0](https://github.com/ivesacigegov85-prog/reviewhawk/releases/tag/v0.2.0) ·
[质量实测与复现方法](docs/quality.md) · [示例审查报告](examples/sample-report.md) · [English](README.md)

**如何看分数**　项目质量指标越高越好。PR 报告中的风险分按发现的问题累加，越低越好，
总分没有上限。0–19 分为低风险，20–49 分为中风险，50 分起为高风险。

## 功能

- **统一 diff 解析器** — 支持多文件补丁、中文路径、精确行号、复制、重命名和二进制变更。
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
- **中英文 Issue 分流** — 按关键词分类为 `bug`、`enhancement`、`documentation`、
  `question`、`security`，附置信度。
- **GitHub Action** — 一次分析生成 Markdown、JSON 和 SARIF，输出风险分、等级和建议标签。

## 快速开始

```bash
git clone https://github.com/ivesacigegov85-prog/reviewhawk.git
cd reviewhawk

# 审查一个 patch 文件（Markdown 报告输出到终端）
python -m reviewhawk review --diff examples/sample.patch --no-ai

# 或把 git diff 管道进来
git diff --no-color main...HEAD | python -m reviewhawk review --diff - --no-ai

# JSON 输出，便于工具集成
python -m reviewhawk review --diff examples/sample.patch --no-ai --format json

# 导出新增行上的问题，供代码扫描工具读取
python -m reviewhawk review --diff examples/sample.patch --format sarif --output review.sarif

# 给 Issue 分类
python -m reviewhawk triage --title "保存时崩溃" --format json
```

[`examples/sample-report.md`](examples/sample-report.md) 是用
[`examples/sample.patch`](examples/sample.patch) 生成的示例报告。

## GitHub Action

从 [Marketplace](https://github.com/marketplace/actions/reviewhawk-pr-review) 查看已发布版本。
只需查看审查结果时，可使用[只读工作流](README.md#github-actions)，在 Actions 任务摘要中阅读报告。
如需自动评论和打标签，下面的示例已固定到 v0.2.0 对应的完整提交哈希。
把 [`examples/reviewhawk.yml`](examples/reviewhawk.yml) 复制到你仓库的
`.github/workflows/reviewhawk.yml`。它会在每个 PR 上运行，发布（或更新）
一条 ReviewHawk 评论，并打上建议标签。

所需权限：`contents: read`、`pull-requests: write`。

来自 Fork 或 Dependabot 的 PR 仅在任务摘要中显示报告。
如需启用 AI，先阅读 [安全说明](SECURITY.md)，为可信内容配置 `OPENAI_API_KEY` 仓库密钥，
再启用示例中的 `openai-api-key` 输入。v0.2.0 对每份 diff 最多请求一次。

`report-path` 指向适合评论的 Markdown。超长报告优先展示严重问题，完整结果见 `json-path`。
`sarif-path` 只列出能定位到新增行的发现。`risk-points` 和 `risk` 分别是风险分和风险等级。
这些路径均位于当前任务的运行环境中，Action 不会自动上传报告。

## CLI 参考

```
python -m reviewhawk review --diff <path|-> [--format markdown|json|sarif]
                            [--output <path>] [--config <path>]
                            [--no-ai] [--fail-on never|medium|high]
python -m reviewhawk triage --title <text> [--body <text>]
                            [--format text|json]
```

退出码为 `0` 表示成功，`1` 表示风险达到 `--fail-on` 阈值，`2` 表示参数、输入、配置或输出有误。

## 配置

Python 3.11 及以上支持 `reviewhawk.toml`，3.10 使用默认配置。命令行从当前目录读取配置，
Action 需要先检出可信版本的配置文件，再通过 `config` 指定路径。
显式指定的文件必须存在。阈值须为非负整数，标签不能含逗号或控制字符。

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

启用后，最多会发送 6 万字符的完整 diff 行。若变更含忽略路径，或待发送内容中发现疑似凭据，
整次审查留在本地。匹配规则可能漏检，敏感变更请使用 `--no-ai`。仅导出 SARIF 时始终离线。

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
- [x] SARIF 2.1.0 导出，可交给代码扫描工具处理

## 参与贡献

见 [CONTRIBUTING.md](CONTRIBUTING.md)。特别欢迎 bug 报告、检查项建议和
误报案例。

## 许可证

[MIT](LICENSE)
