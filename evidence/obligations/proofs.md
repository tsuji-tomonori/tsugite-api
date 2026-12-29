# 命題と独立再検査

実装 `efe551ce67f077deb54b6862be69cebf3a6d9f6c`　比較元 `868820e7abdc147957b6d43361b1a26ba8459dbf`　基準一致
固定した具体例を確認。任意長の有限操作列について証明した一般定理は 3 件。
公開定理の型は基準の命題と同じ定数を参照する。Lean 4.30.0 の leanchecker を通し、別のプロセスでビルド結果から依存先をたどり、Lean4Lean の空の環境から再検査した。依存版、各命題と証明のハッシュ、宣言一覧は[検査記録](proofs.json)を参照。

## 保証の範囲

信頼するものは比較元の定義、LeanとLean4Leanの実装、オブジェクトの読取機能とCIの実行環境。許可する公理は propext、Quot.sound、Classical.choice。モデルは有限列の確定順を入力とする。実装、認証、直列化、実際の送信とDBの動作は実装再生と競合試験で確認する。

### [REQ-066/AC-01/administrators.handoverTest](REQ-066.md)　`lastAdmin : AdminSafety`

有効管理者の初回登録後に、権限を持つ人が登録済みの相手を追加・解除する。外部名簿の独立した変更を除く。

型一致・再検査成功　174 宣言。使用公理　Quot.sound, propext。

### [REQ-027/AC-01/grants.handoffTest](REQ-027.md)　`noForward : ForwardSafety`

申請版と利用対象（商品・プロジェクト・環境）を固定し、同じ版の取消確定を最終確認で観測する。確認後の送信との原子性を含めない。

型一致・再検査成功　250 宣言。使用公理　Quot.sound, propext。

### [REQ-047/AC-02/grants.reapplyTest](REQ-047.md)　`onlyOnce : ReviewSafety`

申請版は一意で再利用しない。承認・却下の確定順で履歴を数える。DBと外部通知の同時確定を含めない。

型一致・再検査成功　190 宣言。使用公理　Quot.sound, propext。

## 再現手順

Ubuntu x86_64、Git、curl、zstd、Pythonを使う。

```sh
BASE_SHA=868820e7abdc147957b6d43361b1a26ba8459dbf bash tests/formal/proofs/check.sh
```

仕様を変える場合は証明から分けて定義を提出し、影響する各要件と命題名をPRに「命題更新：REQ-066/AC-01 lastAdmin 理由」の書式で記す。共通ファイルを変更する場合は全命題を照合する。

## Python変換の試行

REQ-066 AC-01　[試行結果](translation.json)　見送り　0.32619 秒。最初の拒否　`REJECT line 2: set displays (Set)`。

Compare は単一比較に対応。Set は未対応。実装から抽出した式に引数とreturnを補い、集合や比較を置換しない。認証、DB、HTTP例外は抽出範囲外。
変換が拒否されたためLeanモジュールは未生成。値・例外の差分試験なし。変換器の正しさと変換後の定理は未証明。
セット型・等価比較の意味論と差分試験を追加するか、所属確認済みの要素数に判定を分離し同値性を検査する必要がある。専用CPythonと4ファイルの版管理を伴うため、本番変更と全PRでの実行は見送る。

Lean 4.30.0を使い、リポジトリ直下で実行する。変換器は指定コミットの4ファイルだけを取得し、ハッシュを照合して一時ディレクトリで起動する。

```sh
uv python install 3.12.16
uv run --locked --all-packages python -m tests.formal.proofs.flight
```
