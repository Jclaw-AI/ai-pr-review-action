<p align="center">
  <img src="docs/brand/hero.png" alt="ai-pr-review-action — GitHub Action that reviews pull requests with any OpenAI- or Anthropic-compatible model and comments inline in Japanese" width="100%">
</p>

<p align="center"><b>GitHub Action that reviews pull requests with any OpenAI- or Anthropic-compatible model and comments inline in Japanese</b></p>

<p align="center">
  <a href="https://github.com/Jclaw-AI/ai-pr-review-action/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/Jclaw-AI/ai-pr-review-action/ci.yml?branch=main&style=for-the-badge&label=CI&labelColor=0A0D14&color=00D2FF"></a>
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/License-MIT-2E5BFF?style=for-the-badge&labelColor=0A0D14"></a>
  <a href="https://apirouter.jp/register?utm_source=github&utm_medium=readme&utm_campaign=ai-pr-review-action"><img alt="Powered by APIRouter" src="https://img.shields.io/badge/Powered_by-APIRouter-2E5BFF?style=for-the-badge&labelColor=0A0D14"></a>
  <a href="https://jclawai.net"><img alt="JClawAI" src="https://img.shields.io/badge/JClawAI-open_source-00D2FF?style=for-the-badge&labelColor=0A0D14"></a>
</p>

<p align="center"><a href="README.md">日本語</a> · <b>English</b> · <a href="#quick-start">Quick start</a> · <a href="https://jclawai.net">jclawai.net</a></p>

## Features

- **Comments land on the lines that need them.** The diff is sent to the model with line numbers, and findings are posted as a pull request review on the affected lines. Findings that can't be placed on a line go into the review body.
- **Reviews in Japanese by default**, with English and Chinese available.
- **Bring your own model.** Works with OpenAI-compatible (Chat Completions) and Anthropic-compatible (Messages) APIs; the endpoint and model are configurable.
- **Only what's worth fixing.** Bugs, security, data loss and performance issues, ranked P0 to P2. No comments on formatting or naming taste.
- **Zero dependencies.** Python standard library only, so nothing is installed on GitHub-hosted runners.
- **Safe defaults.** Runs on `pull_request`; pull requests from forks are skipped without a review (they get no secrets anyway). The same commit is never reviewed twice.

## Under the hood

- **A composite action with zero dependencies.** It is written against the Python standard library only (`urllib`, `json`, `fnmatch`): no `pip install`, no container build. It starts fast and leaves little room for supply-chain attacks.
- **Its own diff-to-line mapping.** The unified diff is parsed and every line on the new side is numbered before it goes to the model. The action keeps the set of lines present in the diff and turns a finding into an inline comment (a multi-line comment for ranges) only when the model cites one of them. Git's octal escaping of non-ASCII file names, Japanese ones included, is decoded so paths always match.
- **Findings are never dropped.** If GitHub rejects a line position with 422, every finding moves into the review body and the review is posted again. If a compatible API answers 400 because it does not support JSON mode (`response_format`), the request is retried without it. JSON is extracted even when the answer comes with a preamble or code fences.
- **No commit is reviewed twice.** The review body carries `<!-- ai-pr-review head:{sha} -->`, and the model is not called again for the same head commit, so re-runs cost nothing. The P0 count is recorded too, so re-running a `fail-on-p0` job gives the same result.
- **Large pull requests stay within budget.** Files are packed whole up to `max-diff-chars`; files that do not fit are listed in the body as not reviewed (a first file that alone exceeds the limit is cut at a line boundary and marked as partly reviewed). It never quietly reviews only part of a change.

## Quick start

1. In **Settings → Secrets and variables → Actions**, add the secret `AI_REVIEW_API_KEY` (your API key) and the variable `AI_REVIEW_MODEL` (the model name).
2. Add `.github/workflows/ai-review.yml`:

```yaml
name: ai-review

on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]

permissions:
  contents: read
  pull-requests: write

concurrency:
  group: ai-review-${{ github.event.pull_request.number }}
  cancel-in-progress: true

jobs:
  review:
    if: github.event.pull_request.draft == false
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: Jclaw-AI/ai-pr-review-action@v1
        with:
          api-key: ${{ secrets.AI_REVIEW_API_KEY }}
          model: ${{ vars.AI_REVIEW_MODEL }}
          language: en
```

Open a pull request and the review arrives within a few seconds to a few minutes.

## Inputs

| Name | Required | Default | Description |
|---|---|---|---|
| `api-key` | ✓ | | API key for the model provider (store it as a secret) |
| `model` | ✓ | | Model name |
| `api-format` | | `openai` | `openai` (Chat Completions compatible) or `anthropic` (Messages compatible) |
| `base-url` | | official endpoint | API base URL; defaults to the official OpenAI or Anthropic API for the chosen format |
| `language` | | `ja` | Review language: `ja`, `en` or `zh` |
| `max-priority` | | `2` | Lowest priority to report: `0` (critical), `1` (should fix) or `2` (suggestions) |
| `exclude` | | lock files, `dist/*`, … | Globs of files to skip (comma- or newline-separated) |
| `instructions` | | | Repository-specific review instructions |
| `max-diff-chars` | | `120000` | Upper bound on the diff sent to the model; files that do not fit are listed in the review as not reviewed (or only partly reviewed) |
| `fail-on-p0` | | `false` | Fail the job when a P0 (critical) issue is reported (re-running on the same commit keeps it failed) |
| `github-token` | | `${{ github.token }}` | Token used to read the pull request and post the review |

## API setup

Any OpenAI- or Anthropic-compatible API works. Point at it with `api-format` and `base-url`.

```yaml
      - uses: Jclaw-AI/ai-pr-review-action@v1
        with:
          api-key: ${{ secrets.AI_REVIEW_API_KEY }}
          model: ${{ vars.AI_REVIEW_MODEL }}
          # OpenAI-compatible (Chat Completions)
          api-format: openai
          base-url: https://apirouter.jp/v1
          # or Anthropic-compatible (Messages)
          # api-format: anthropic
          # base-url: https://apirouter.jp
```

APIRouter supports both formats. With `api-format: anthropic`, `base-url` works with or without a trailing `/v1` (`/v1/messages` is added for you). Leave `base-url` out to use the official OpenAI or Anthropic API.

## Powered by APIRouter

Every AI API this repository uses in development, testing and demos is provided by [APIRouter](https://apirouter.jp/register?utm_source=github&utm_medium=readme&utm_campaign=ai-pr-review-action): the major text-generation models, in both OpenAI and Anthropic formats, through one key.

APIRouter is run by the team behind JClawAI. ai-pr-review-action works with any OpenAI- or Anthropic-compatible API, so official APIs and other compatible services work just as well.

## Security

- The diff and the pull request title and description are sent to the API you configure. Check that provider's terms for repositories whose code must not leave your organization.
- Do not run it on `pull_request_target`, which would handle code from forks while holding your secrets.
- It needs only `contents: read` and `pull-requests: write`.

## Development

```bash
python3 -m unittest discover -s tests -v
```

`tests/test_e2e.py` runs the whole flow, from fetching the diff to posting the review, against local fakes of the GitHub API and a model API.

## Contributing

Issues and pull requests are welcome, in Japanese or English. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)

---

<a href="https://jclawai.net">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/logotype-dark-bg.svg">
    <img alt="JClawAI" src="docs/brand/logotype.svg" width="140">
  </picture>
</a>

JClawAI is an open-source community for AI developers and app builders in Japan. We publish the tools we use in our own work, as they are. → [jclawai.net](https://jclawai.net)
