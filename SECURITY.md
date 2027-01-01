# Security policy

## Reporting privately

Send a private report to [ivesacigegov85@gmail.com](mailto:ivesacigegov85@gmail.com)
with the subject `ReviewHawk security report`. Include the version or commit, affected
command or workflow, impact and a minimal sanitized example. Omit credentials, live
tokens, private patches and unrelated personal details. Please avoid public issues
or pull requests containing sensitive details.

The latest stable release is the primary target for fixes. Include the exact version
if an earlier release is affected. The maintainer can coordinate disclosure and
release timing with the reporter.

## Handling untrusted diffs

- Use the [read-only workflow](README.md#github-actions) first. Keep the job token
  read-only unless a job intentionally publishes a comment or applies labels.
- Treat paths, reports, AI text and label names as untrusted input. Quote shell
  variables, pass outputs through environment variables and review changes to workflows.
- Pin Actions to reviewed commits when required by your policy. Never execute code
  from an untrusted checkout in a privileged job. Keep fork reviews on `pull_request`.
- Treat the raw patch, generated reports and logs as potentially sensitive.
  The heuristic credential check omits matched values. It does not sanitize the raw
  patch or guarantee that an external provider's answer contains no sensitive data.

## Optional AI provider

The CLI reads `OPENAI_API_KEY` from the environment. Use `--no-ai` for a local review,
and leave the Action's `openai-api-key` blank to disable remote calls. When enabled,
up to 60,000 characters of the original diff may be sent to the selected provider.
Use a trusted HTTPS endpoint and keep sensitive changes offline.

Starting in v0.2.0, the Action requests at most one review per run. Matching an ignored
old or new path skips the entire request. The outgoing text is also checked for credentials,
including in context and deletions. This screening is heuristic and may miss confidential
data. The CLI's SARIF mode always runs offline. Provider output is shown as literal text in
Markdown. Treat all generated files as sensitive when deciding where to upload them.

Earlier tags can transmit ignored files and make two requests. Upgrade before enabling AI.

If a real credential appears in a diff, revoke or rotate it through its provider.
Removing it from the latest commit alone does not revoke it.

[Configuration](docs/configuration.md) · [README](README.md)
