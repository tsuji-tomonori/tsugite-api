<!-- task docs:entrypoints で生成 -->

# 継手API

社内APIを探し、利用を申請し、承認されたAPIを呼び出すためのカタログです。

uv を用意し、リポジトリのルートで実行します。

```sh
uv tool install go-task-bin==3.54.0
task setup
task demo
```

## 操作ガイドの動画

Chromium、FFmpeg（libx264 と ffprobe）、Fontconfig、Noto Sans CJK JP を用意します。
次のコマンドは新規の隔離データベースを使って、検索・申請、審査、実行を試写します。

```sh
uv run --locked --all-packages playwright install chromium
task guide:videos -- --chapters 4 9 7
```

全20業務と役割別・全体の通し版は `task guide:videos` で生成します。
`build/guide-videos` の実行別フォルダーに MP4、字幕とチャプターの WebVTT、時刻索引 `index.json` を保存します。
時刻は各短編の先頭からのミリ秒です。通し版では `videos` の `starts` を加算します。
`requirements` には対応する受入試験と参考場面を記録します。要件の合否は試験証跡で確認してください。
動画・字幕・索引は非公開です。リポジトリや公開用の証跡には追加しないでください。

[要件一覧](docs/requirements/index.md) · [設計書](docs/generated/README.md) · [開発ルール](docs/dev-rules/README.md) · [配備の初回設定](deploy/README.md) · [検証証跡](https://github.com/tsuji-tomonori/tsugite-api/blob/evidence/evidence/report.md)
