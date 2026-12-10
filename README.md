<!-- task docs:entrypoints で生成 -->

# 継手API

社内APIを探し、利用を申請し、承認されたAPIを呼び出すためのカタログです。

uv を用意し、リポジトリのルートで実行します。

```sh
uv tool install go-task-bin==3.54.0
task setup
task demo
```

[要件一覧](docs/requirements/index.md) · [設計書](docs/generated/README.md) · [開発ルール](docs/generated/dev-rules/definition-of-done.md#開発要件ごとの完了条件) · [配備の初回設定](deploy/README.md) · [検証証跡](https://github.com/tsuji-tomonori/tsugite-api/blob/evidence/evidence/report.md)
