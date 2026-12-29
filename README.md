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

配備済みのポータルで「使い方ガイド」を開き、記事の「手順○から動画を見る」を押すと、その場面で止まった動画が開きます。
業務画面のナビゲーションにある「この画面の動画」からも、該当する業務を選べます。
動画にフォーカスを移した後はスペースで再生・停止、左右キーで5秒移動、Escで元の操作に戻ります。
「業務の流れを役割別に確認する」には、本人が視聴できる短編と通し版の入口があります。
配備直後などで動画がないときは、記事の文章と画面例をご利用ください。

### 隔離環境での生成

Chromium、FFmpeg（libx264 と ffprobe）、Fontconfig、Noto Sans CJK JP を用意します。
次のコマンドは新規の隔離データベースを使って、検索・申請、審査、実行を試写します。

```sh
uv run --locked --all-packages playwright install chromium
task guide:videos -- --chapters 4 9 7
```

全20業務と役割別・全体の通し版は `task guide:videos` で生成します。
`build/guide-videos` の実行別フォルダーに MP4、字幕とチャプターの WebVTT、時刻索引 `index.json` を保存します。
再生位置は `videos` の各版の `steps` から手順名で引きます。各動画の先頭からのミリ秒です。
通し版の章の先頭は `starts` で確認できます。第12編と提供者の通し版には管理者の審査場面を除いた提供者専用版もあります。
`requirements` には対応する受入試験と参考場面を記録します。要件の合否は試験証跡で確認してください。
撮影素材や試写版をソース管理や公開用の証跡に含めないでください。公開するのは、隔離環境の架空データを使い、配備と再生を確認したマージ版のZIPだけです。

### 配備と発行の確認

PRの `guide-preview` では変更した業務を試写します。共通部や影響範囲が不明な場合は全編を生成します。
main への配備後と定期検査後は [Guide videos](.github/workflows/guide-videos.yml) が全編を生成します。
同じコミットの配備と配備後試験、配信中の画面との一致、隔離環境での三役の再生を確認してから非公開で発行します。
発行後はCloudFrontの画面と非公開の索引・第04・09・17編を読み戻し、隔離環境で利用者・提供者・管理者の開始位置と字幕を再確認します。
`playback` は配備先で専用の利用者アカウントから第04編の再生と第09・17編の取得拒否を確認します。本番の画面は撮影しません。
失敗時は実行サマリーで失敗した段階、対象コミット、生成時間と容量を確認し、同じ版が配備中なら失敗したジョブを再実行します。
切り戻しの指定中は動画を発行しません。ポータル配信用の動画は45日、アクセスログは7日で保存期限を迎えます。

### マージ時の動画をまとめて取得する

[最新版の操作動画をダウンロード（ZIP）](https://github.com/tsuji-tomonori/tsugite-api/releases/latest/download/tsugite-guide-videos.zip) · [過去のリリース](https://github.com/tsuji-tomonori/tsugite-api/releases)

main へのマージ後、配備先の再生確認まで成功すると、`Guide videos` の `release` ジョブが GitHub Releases に通常リリースを作ります。
GitHub へのログインは不要です。各リリースの「Assets」から `tsugite-guide-videos.zip` を取得し、展開してから開いてください。

- 全体の流れは `all.mp4`、個別の業務は `01.mp4` ～ `20.mp4` で確認できます。
- 役割別の通し版は `consumer.mp4`、`provider.mp4`、`leader.mp4`、`auditor.mp4`、`admin.mp4` です。提供者の操作だけを追う場合は `provider-only.mp4` または `12-provider.mp4` を開きます。
- 各動画には日本語字幕 `.ja.vtt` とチャプター `.chapters.vtt` があり、`index.json` から手順や要件ごとの位置を引けます。

ZIPは管理者編を含めて一般公開します。ポータルでは引き続きログインした人の役割に応じて再生範囲を制限します。
タグは `guide-videos-<マージコミットの40桁>` です。公開後に認証なしでZIPを取り直し、タグ、SHA-256、全ファイルを照合します。
同じコミットの再実行では公開済みのZIPを上書きしません。PRの試写と定期検査ではリリースを作成せず、ポータルの保存期限で公開版を削除しません。

[要件一覧](docs/requirements/index.md) · [設計書](docs/generated/README.md) · [開発ルール](docs/dev-rules/README.md) · [配備の初回設定](deploy/README.md) · [検証証跡](https://github.com/tsuji-tomonori/tsugite-api/blob/evidence/evidence/report.md)
