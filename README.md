<p align="center">
  <img src="docs/brand/hero.png" alt="ai-pr-review-action — OpenAI / Anthropic 互換のモデルで Pull Request をレビューし、日本語で行コメントを付ける GitHub Action" width="100%">
</p>

<p align="center"><b>OpenAI / Anthropic 互換のモデルで Pull Request をレビューし、日本語で行コメントを付ける GitHub Action</b></p>

<p align="center">
  <a href="https://github.com/Jclaw-AI/ai-pr-review-action/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/Jclaw-AI/ai-pr-review-action/ci.yml?branch=main&style=for-the-badge&label=CI&labelColor=0A0D14&color=00D2FF"></a>
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/License-MIT-2E5BFF?style=for-the-badge&labelColor=0A0D14"></a>
  <a href="https://apirouter.jp/register?utm_source=github&utm_medium=readme&utm_campaign=ai-pr-review-action"><img alt="Powered by APIRouter" src="https://img.shields.io/badge/Powered_by-APIRouter-2E5BFF?style=for-the-badge&labelColor=0A0D14"></a>
  <a href="https://jclawai.net"><img alt="JClawAI" src="https://img.shields.io/badge/JClawAI-open_source-00D2FF?style=for-the-badge&labelColor=0A0D14"></a>
</p>

<p align="center"><b>日本語</b> · <a href="README.en.md">English</a> · <a href="#クイックスタート">クイックスタート</a> · <a href="https://jclawai.net">jclawai.net</a></p>

## 特長

- **問題のある行に、直接コメントします。** 差分の行番号を付けてモデルに渡し、指摘を Pull Request のレビューとして該当行に投稿します。行に置けない指摘は、レビューの本文にまとめます。
- **日本語でレビューします。** 英語・中国語にも切り替えられます。
- **好きなモデルを使えます。** OpenAI 互換（Chat Completions）と Anthropic 互換（Messages）の両方に対応し、接続先とモデルは設定で変えられます。
- **本当に直すべき点だけを指摘します。** バグ、セキュリティ、データ消失、性能の問題を P0〜P2 の優先度で示し、書式や命名の好みにはコメントしません。
- **依存ゼロ。** Python の標準ライブラリだけで動くので、GitHub ホストランナーに何もインストールしません。
- **安全な既定値。** `pull_request` イベントで動き、fork からの PR はレビューせずにスキップします（そもそもシークレットも渡りません）。同じコミットを二重にレビューしません。

## 技術的なポイント

- **依存ゼロの composite action。** Python の標準ライブラリ（`urllib`・`json`・`fnmatch`）だけで書いているので、`pip install` もコンテナのビルドもありません。起動が速く、サプライチェーン経由で攻撃される余地も小さくなります。
- **差分の行番号を自前で対応付けます。** unified diff を解析して、新しい側の各行に行番号を付けてからモデルに渡します。差分に含まれる行の集合を持っておき、モデルが示した行がその中にあるときだけ行コメント（範囲の指摘は複数行コメント）にします。git が日本語ファイル名に付ける八進エスケープも元に戻すので、パスがずれません。
- **うまくいかなくても指摘は捨てません。** GitHub が行の位置を 422 で拒否したら、すべての指摘をレビュー本文に移して投稿し直します。JSON モード（`response_format`）に対応していない互換 API が 400 を返したら、その指定を外して再試行します。回答に前置きやコードフェンスが付いていても、JSON を取り出して使います。
- **同じコミットを二度レビューしません。** レビュー本文に `<!-- ai-pr-review head:{sha} -->` を埋め込み、同じ head コミットではモデルを呼びません。再実行しても API 料金はかかりません。P0 の件数も一緒に記録するので、`fail-on-p0` のジョブを再実行しても結果は変わりません。
- **大きな PR でも上限を守ります。** `max-diff-chars` に収まるところまでファイル単位で詰め、入らなかったファイルは「未レビュー」として本文に明記します（最初のファイルだけで上限を超える場合は、行の切れ目で切って「一部のみレビュー」と書きます）。黙って一部だけを見ることはしません。

## クイックスタート

1. リポジトリの **Settings → Secrets and variables → Actions** で、シークレット `AI_REVIEW_API_KEY`（API キー）と変数 `AI_REVIEW_MODEL`（モデル名）を登録します。
2. `.github/workflows/ai-review.yml` を作ります：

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
          language: ja
```

Pull Request を作ると、数十秒〜数分でレビューが付きます。

## 入力

| 名前 | 必須 | 既定値 | 説明 |
|---|---|---|---|
| `api-key` | ✓ | | モデル提供元の API キー（シークレットに保存） |
| `model` | ✓ | | モデル名 |
| `api-format` | | `openai` | `openai`（Chat Completions 互換）または `anthropic`（Messages 互換） |
| `base-url` | | 公式エンドポイント | API の接続先。省略時は `api-format` に応じて OpenAI か Anthropic の公式 API |
| `language` | | `ja` | レビューの言語：`ja` / `en` / `zh` |
| `max-priority` | | `2` | 報告する優先度の下限：`0`（重大のみ）/ `1`（要対応まで）/ `2`（改善提案まで） |
| `exclude` | | ロックファイル、`dist/*` など | レビューしないファイルの glob（カンマか改行区切り） |
| `instructions` | | | このリポジトリ固有のレビュー観点（コーディング規約、特に注意すべき点など） |
| `max-diff-chars` | | `120000` | モデルに送る差分の上限。収まらなかったファイルは「未レビュー」（または「一部のみレビュー」）として本文に列挙 |
| `fail-on-p0` | | `false` | P0（重大）の指摘があればジョブを失敗させる（同じコミットで再実行しても失敗のまま） |
| `github-token` | | `${{ github.token }}` | PR の読み取りとレビュー投稿に使うトークン |

## API の設定

OpenAI 互換・Anthropic 互換の API ならどれでも使えます。`api-format` と `base-url` で接続先を指定します。

```yaml
      - uses: Jclaw-AI/ai-pr-review-action@v1
        with:
          api-key: ${{ secrets.AI_REVIEW_API_KEY }}
          model: ${{ vars.AI_REVIEW_MODEL }}
          # OpenAI 互換（Chat Completions）
          api-format: openai
          base-url: https://apirouter.jp/v1
          # Anthropic 互換（Messages）の場合
          # api-format: anthropic
          # base-url: https://apirouter.jp
```

APIRouter はどちらの形式にも対応しています。`api-format: anthropic` のときは、`base-url` の末尾に `/v1` を付けても付けなくても動きます（`/v1/messages` を自動で補います）。`base-url` を省略すると、OpenAI か Anthropic の公式 API に接続します。

## Powered by APIRouter

このリポジトリの開発・テスト・デモで使っている AI API は、すべて [APIRouter](https://apirouter.jp/register?utm_source=github&utm_medium=readme&utm_campaign=ai-pr-review-action) が提供しています。OpenAI 形式と Anthropic 形式の主要なテキスト生成モデルを、1 つのキーでまとめて呼び出せます。

APIRouter は JClawAI を運営するチームが提供しているサービスです。ai-pr-review-action 自体は OpenAI / Anthropic 互換の API ならどれでも動くので、公式 API やほかの互換サービスもそのまま使えます。

## セキュリティについて

- 差分と PR のタイトル・説明が、設定した API に送られます。社外に出せないコードのリポジトリでは、送信先の利用規約を確認してください。
- `pull_request_target` では使わないでください。fork からの PR のコードを、シークレットを持った状態で扱うことになります。
- 必要な権限は `contents: read` と `pull-requests: write` だけです。

## 開発

```bash
python3 -m unittest discover -s tests -v
```

`tests/test_e2e.py` は、GitHub API とモデル API のローカルな偽サーバーを立てて、差分の取得からレビュー投稿までを通しで確かめます。

## コントリビュート

Issue や Pull Request を歓迎します（日本語・英語どちらでも）。[CONTRIBUTING.md](CONTRIBUTING.md) をご覧ください。

## ライセンス

[MIT](LICENSE)

---

<a href="https://jclawai.net">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/logotype-dark-bg.svg">
    <img alt="JClawAI" src="docs/brand/logotype.svg" width="140">
  </picture>
</a>

JClawAI は、日本の AI 開発者とアプリ開発者のためのオープンソースコミュニティです。現場で使っているツールを、そのまま公開しています。 → [jclawai.net](https://jclawai.net)
