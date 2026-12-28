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
動画・字幕・索引は非公開です。リポジトリや公開用の証跡には追加しないでください。

### 配備と発行の確認

PRの `guide-preview` では変更した業務を試写します。共通部や影響範囲が不明な場合は全編を生成します。
main への配備後と定期検査後は [Guide videos](.github/workflows/guide-videos.yml) が全編を生成します。
同じコミットの配備と配備後試験、配信中の画面との一致、隔離環境での三役の再生を確認してから非公開で発行します。
発行後はCloudFrontの画面と非公開の索引・第04・09・17編を読み戻し、隔離環境で利用者・提供者・管理者の開始位置と字幕を再確認します。
`playback` は配備先で専用の利用者アカウントから第04編の再生と第09・17編の取得拒否を確認します。本番の画面は撮影しません。
失敗時は実行サマリーで失敗した段階、対象コミット、生成時間と容量を確認し、同じ版が配備中なら失敗したジョブを再実行します。
切り戻しの指定中は動画を発行しません。動画の保存期限は45日、アクセスログの保存期限は7日です。

### マージ時の動画をまとめて取得する

main へのマージ後は、配備と発行を確認した全編を GitHub Packages（GHCR）にも非公開で保存します。
`Guide videos` の `package` ジョブが[専用の非公開リポジトリ](deploy/README.md#操作動画の保存先)へ処理を依頼します。
初回の `format-v1` は非公開設定を確認するための空の版です。
動画のタグは `sha-<コミットの40桁>-<Guide videos の実行ID>-<試行番号>` です。
保存後に全ファイルを読み戻し、非公開設定、匿名取得の拒否、タグと内容の一致を確認した結果を実行サマリーに記録します。
定期検査では GHCR に動画を追加せず、専用の発行元で45日経過した動画版を整理します。

閲覧権限のある方は GitHub の Packages で、保存用リポジトリと同名のパッケージを開きます。
ORAS で取得するには、タグを除いたパッケージ名（ホスト・所有者を含む）を `PACKAGE`、対象のタグを `TAG` に設定します。
次のコマンドでは GitHub の利用者名と `read:packages` 権限の個人用アクセストークン（classic）を入力します。
トークンはこの取得に限って標準入力で渡します。

```bash
(
  set -eu
  umask 077
  dest=$(mktemp -d)
  read -rp "GitHub 利用者名 " account
  read -rsp "アクセストークン " token
  echo
  printf '%s' "$token" | oras pull --username "$account" --password-stdin --output "$dest" "$PACKAGE:$TAG"
  echo "$dest"
)
```

各編の MP4、日本語字幕、チャプターと全体の `index.json` を取得できます。ポータルでの視聴には GHCR の認証は不要です。

[要件一覧](docs/requirements/index.md) · [設計書](docs/generated/README.md) · [開発ルール](docs/dev-rules/README.md) · [配備の初回設定](deploy/README.md) · [検証証跡](https://github.com/tsuji-tomonori/tsugite-api/blob/evidence/evidence/report.md)
