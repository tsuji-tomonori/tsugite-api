# 要件から実装を検証する

要件原本の「決めた方針」から参照される業務ケースをQuintで定義する。各モジュールの `init` と `step` は有限の状態遷移、`safe` は全到達状態で成立すべき条件、末尾が `Test` の `run` は実装でも必ず再生する具体的な操作列を表す。モデルの有限範囲は各ファイル内の値・前提条件で確認できる。

リポジトリ直下で次を実行する。Node.js 22・Java 21・プロジェクトのPythonとuvを使用する。初回はQuintのTLA+変換・TLCの配布物を取得する。

```sh
npm ci --prefix tests/formal --ignore-scripts --no-audit
bash tests/formal/check.sh
```

モデルを意図的に変えた場合は次のコマンドで期待状態を再生成する。差分と対応する要件原本を一緒にレビューする。

```sh
python3 tests/formal/generate.py --quint tests/formal/node_modules/.bin/quint --write
```

TLCは有限モデルの到達状態を検査する。別の工程で、Quintが出力したITFの日時・内部番号を取り除き、テスト用の操作と期待値をcases.jsonに保存する。Pythonの再生テストは業務関数またはFastAPIを呼び、観測結果を比較する。拒否時の転送有無は接続先の呼び出し回数でも確かめる。単体テストで扱う参照モデルと境界は各テストのfixtureに記述する。

Verifyのformal-verification成果物に用語・方針・再生テストの対応表（coverage.md）、TLCログ、再生JUnit、操作列を保存する。要件原本の受入テストは既存の要件別証跡にも掲載される。名前付きケースに加え、公開範囲・利用権・認証情報・メール同期・トークン交換・通知・利用上限・退職の各モデルで固定seedから8本ずつ、最大10操作の履歴を生成し、同じ実装ドライバーで再生する。探索した状態数はTLCログ、抽出した操作列はsamples.json、実装での成否はreplay.xmlで確認する。

## ドメインと不変条件の一覧を更新する

[ドメインと不変条件](../../docs/generated/formal/domains.md)は、`quint parse` のJSONとソースマップから生成する。モジュール直前の `///` の1行目にドメインの和名、2行目以降にモデルの対象を書く。TLCが検査する `val safe` の直前にも `///` で説明を書き、論理式が保証する範囲を記す。

固定版のQuintを準備した後、リポジトリ直下で `task docs:formal` を実行する。Verifyは毎回この一覧を再生成し、必須コメントの欠落やコミット済みの一覧との差分があれば失敗する。一覧とリンク先のQuint定義は **formal-verification** 成果物にも保存される。
