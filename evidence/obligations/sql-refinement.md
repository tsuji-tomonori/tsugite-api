# 発行SQLから行集合への対応

実装 `efe551ce67f077deb54b6862be69cebf3a6d9f6c`　[SQL・引数位置・DDL・変換器・公理と実測](sql-refinement.json)　[生成した命題と証明](SqlBuild.lean)

任意の有限な行の列について再検査した命題 5 件。業務仕様と変換後の式、実DBを比較した合成入力は各DBで 11 件。実行時の値を保存せず、引数はコンパイル時の名前・位置・型のみ記録する。

## 保証の範囲

SELECT の射影、内部結合、AND、等値、1要素の IN、IS NULL と UPDATE の列代入を扱う。WHERE と ON は真だけを残す。NULL と値の比較は未知になるため、NULL 可能列は IS NULL と射影だけを受理する。結合は直積を絞り、同じ値も消さずに比較する。並び順と照合順序は差分試験で確認する。

文字列は等値で比較し、整数はDBに格納できる範囲とする。利用権と名簿は id が主キー。操作制限は商品版・環境・プロジェクト・本人が主キー。列型・NULL許容・複合キーをDDLに記録する。処理対象は認可済みで、キーの組立、状態名、更新前の版、次版と名簿のJSONは呼出元が正しく与える。取消理由が変わらない経路で、状態と版だけを更新する。

任意の行から業務上の選択結果を取り出し、更新は対象キー・件数・全列を含む更新後の行に写す。キーまたは版が一致する行がなければ全行が変化しない。権限拒否時のSQL未発行、書込失敗時のロールバックと再送は[操作別の観測](operations.md)と[競合試験](interleavings.md)で確認する。

SQLAlchemyから採取したSQLiteの文を使用する。PostgreSQLでは位置引数の記号だけを変更する。構文解析、式生成、ドライバー、DBエンジン、トランザクションの分離とDSQLの挙動は証明対象外。入力ハッシュと変換した比較式を再生成し、不一致や未対応の変更は該当する主張とともに検査を止める。

## [REQ-027/AC-01/grants.handoffTest](REQ-027.md)　lookup

`GET /api/invoke/{key}/{environment}/{project}/{tail:path}`　`test_grant_history[grants.handoffTest]`　[実行番号/文番号](operations.json)　5382/9、5382/21、5382/23

```sql
SELECT access_rights.id, access_rights.asset_id, access_rights.project, access_rights.environment, access_rights.applicant, access_rights.subject, access_rights.decision_note, access_rights.submission, access_rights.stage, access_rights.reason, access_rights.status, access_rights.revision, access_rights.approval_basis, access_rights.approval_request_id, access_rights.approval_revision FROM access_rights WHERE access_rights.id = ?
```

`SqlLookup`　362 宣言。公理　Quot.sound, propext。

- 引数 1　`pk_1` → `access_rights.id`　VARCHAR(140)

## [REQ-028/AC-06/test_active_entitlements_follow_effective_lifecycle](REQ-028.md)　holders

`PUT /api/apis/{key}/version-retirement/{environment}`　`test_active_entitlements_follow_effective_lifecycle`　[実行番号/文番号](operations.json)　60/10

```sql
SELECT access_rights.project, access_rights.subject FROM access_rights WHERE access_rights.asset_id = ? AND access_rights.environment = ? AND access_rights.status = ?
```

`SqlHolders`　343 宣言。公理　なし。

- 引数 1　`asset_id_1` → `access_rights.asset_id`　VARCHAR(32)
- 引数 2　`environment_1` → `access_rights.environment`　VARCHAR(16)
- 引数 3　`status_1` → `access_rights.status`　VARCHAR(16)

## [REQ-027/AC-01/grants.handoffTest](REQ-027.md)　rules

`GET /api/apis/{key}`　`test_grant_history[grants.handoffTest]`　[実行番号/文番号](operations.json)　5378/11、5381/11、5384/11

```sql
SELECT scoped_operation_rules.asset_id, scoped_operation_rules.environment, scoped_operation_rules.project, scoped_operation_rules.subject, scoped_operation_rules.ops, scoped_operation_rules.revision FROM scoped_operation_rules JOIN access_rights ON access_rights.asset_id = scoped_operation_rules.asset_id AND access_rights.project = scoped_operation_rules.project AND access_rights.environment = scoped_operation_rules.environment WHERE scoped_operation_rules.asset_id = ? AND scoped_operation_rules.subject = ? AND scoped_operation_rules.project IN (?) AND access_rights.status = ? AND access_rights.subject IS NULL ORDER BY scoped_operation_rules.project, scoped_operation_rules.environment
```

`SqlRules`　356 宣言。公理　なし。

- 引数 1　`asset_id_1` → `scoped_operation_rules.asset_id`　VARCHAR(32)
- 引数 2　`subject_1` → `scoped_operation_rules.subject`　VARCHAR(180)
- 引数 3　`project_1` → `scoped_operation_rules.project`　VARCHAR(64)
- 引数 4　`status_1` → `access_rights.status`　VARCHAR(16)

## [REQ-047/AC-02/grants.reapplyTest](REQ-047.md)　revoke

`POST /api/requests/{key}/{project}/{environment}`　`test_grant_history[grants.reapplyTest]`　[実行番号/文番号](operations.json)　5455/9

```sql
UPDATE access_rights SET status=?, revision=? WHERE access_rights.id = ? AND access_rights.revision = ?
```

`SqlRevoke`　563 宣言。公理　Classical.choice, Quot.sound, propext。

- 引数 1　`status` → `access_rights.status`　VARCHAR(16)
- 引数 2　`revision` → `access_rights.revision`　INTEGER
- 引数 3　`access_rights_id` → `access_rights.id`　VARCHAR(140)
- 引数 4　`access_rights_revision` → `access_rights.revision`　INTEGER

## [REQ-066/AC-01/administrators.handoverTest](REQ-066.md)　admins

`PUT /api/members/{subject}/admin-role`　`test_admin_role_handover[administrators.handoverTest]`　[実行番号/文番号](operations.json)　2527/8

```sql
UPDATE directory_tree SET units=?, revision=? WHERE directory_tree.id = ? AND directory_tree.revision = ?
```

`SqlAdmins`　550 宣言。公理　Classical.choice, Quot.sound, propext。

- 引数 1　`units` → `directory_tree.units`　TEXT
- 引数 2　`revision` → `directory_tree.revision`　INTEGER
- 引数 3　`directory_tree_id` → `directory_tree.id`　VARCHAR(12)
- 引数 4　`directory_tree_revision` → `directory_tree.revision`　INTEGER

## 差分試験と反例

- postgresql 17.12 (Debian 17.12-1.pgdg13+1)　正常 11 件、縮小した回帰試験 6 件が成功し、欠陥版で各検査式の失敗を確認。
- sqlite 3.54.1　正常 11 件、縮小した回帰試験 6 件が成功し、欠陥版で各検査式の失敗を確認。

| 欠陥 | 主張 | 期待件数 | 変換後 | 実DB |
| --- | --- | --- | --- | --- |
| environment | REQ-028/AC-06/test_active_entitlements_follow_effective_lifecycle | 0 | 0 | 1 |
| duplicates | REQ-027/AC-01/grants.handoffTest | 1 | 1 | 2 |
| null | REQ-027/AC-01/grants.handoffTest | 1 | 1 | 0 |
| stale | REQ-047/AC-02/grants.reapplyTest | 0 | 0 | 1 |
| stale_admin | REQ-066/AC-01/administrators.handoverTest | 0 | 0 | 1 |
| translation | REQ-028/AC-06/test_active_entitlements_follow_effective_lifecycle | 0 | 1 | 0 |

translation は発行SQLを固定し、変換器だけが環境を落とした反例。ほかはSQLだけを変更した。両DBの結果を照合し、最初の相違を残す合成行を保存した。

## 再現手順

[生成したpytest](test_generated_sql.py) と [観測](operations.json) を同じ場所に取得し、リポジトリ直下で次を実行する。SQL_INJECT=1 で欠陥を再現する。SQL_DATABASE は試験用PostgreSQLの接続先。省略時はメモリ上のSQLiteを使用する。

```sh
SQL_OPERATIONS=evidence/obligations/operations.json uv run --locked --all-packages python -m pytest -q evidence/obligations/test_generated_sql.py
```

全検査はCIの table-contracts と同じく、LeanとLean4Leanの設定後、TABLE_TEST_POSTGRES_URL に試験用の接続先を指定して実行する。

```sh
uv run --locked --all-packages python -m tests.support.operation_sql /tmp/operations.json
uv run --locked --all-packages python -m tests.formal.proofs.sql_check /tmp/operations.json
```

## 今回の証明対象外

対象の呼出元・操作・ケースに一致しない発行と、別の実行基盤を使う見本操作。これらのCRUDは操作別の実測で確認する。

- `DELETE /api/apis/{key}`　015e86849176de9a5c3b, 026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 572fa8b79a0022bdabad, 7215be9fad9cb1679cea, a07b68ce4c7d84e5d4cd, b86c3db33f09667a0473, f1f67f4bfaa2750aa92d, faacb4d44a6300242de0
- `DELETE /api/invoke/{key}/{environment}/{project}/{tail:path}`　026cccb9c5a1a80efd82, 0391bdc6f7e75372e0bc, 049354f025b532dcf0e4, 04d5bb6ae6bb9995611c, 0687f6a06eacb1d287bd, 0be3a68bdcfb578443de, 175f0c2fc842aadf1d96, 3744812174a1ecb9354e, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 67f7b2a1b301f695a6ec, 6a2a2296dfa741ad2ce2, 82b742b9276a1ac5aa7f, 8d44d2c5920f7fbf55a5, 8d8852613ec4ebbe93b4, 9009fae78c156e1ced90, b86c3db33f09667a0473, c3489f89a175d0bf19f0, cd17c97e8ceee37d266a
- `DELETE /api/keys/{key}`　026cccb9c5a1a80efd82, 13e54b026f43084f6d53, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 82b742b9276a1ac5aa7f
- `DELETE /api/members/{subject}`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 3ce5135c39459c5a51ca, 4536709bfd4ee4545117, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 51376f6c1df56f95cfcc, 76e5e2c0c55b106e871b, cfe0c9a465abd70d28c1, d5a4226a55fbf86a592d, e0bb5376d283de678b79, f405006171e571e30e0c
- `DELETE /api/workspace/memberships`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 334d8a385236574f58d6, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 56a92fdee4da57b49a83, bb0757da1553138297ea
- `DELETE /api/workspace/units/{key}`　026cccb9c5a1a80efd82, 052450c8031cd04f5ec3, 0a77b887b1c1a774cbc0, 0be3a68bdcfb578443de, 1416ce3b066c4eddb760, 175f0c2fc842aadf1d96, 1fada184cf630c380559, 2a75e132d03928101c39, 4536709bfd4ee4545117, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 5c69671a39a507aa8646, 71117eb03be3601ef5ba, 7adbf3afd9a79d2db692, b3de65f8b9b40c9b7882, ca6eb358d7596d83ee31, d86d85cf914cc6e39838, f3c27537947e1827bb1b, f405006171e571e30e0c, f659809b4229b1923814
- `GET /api/access-logs`　070e08af736f7d4b23ff, 097a569684d05d5443d0, 0eb9dfeeacaf118d2b0b, 1727ced8bedd74bc6171, 175f0c2fc842aadf1d96, 1fdd9132978ac0ef5ff3, 3771e4e60dc8152e8baf, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 7664370e96c30631edc7, 7fcee38b5b2734e156ac, 9268815bbd4c62e22e3b, 93e2651079a31003b3e7, c8d349c96753c107b858, cd743e09ba512a213264, fbf5052ebf210a2600f0
- `GET /api/access-logs/detail`　175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 9efa94047e39af4a3506, b0d55e50568cfe3a0cfa, b376c917427ea9265b2e, b84113edc416dadbf007, c7ed4fe7a73dfea1f4ff
- `GET /api/access-logs/dimensions`　175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 827784a21aea5c195b8d
- `GET /api/access-logs/download`　175f0c2fc842aadf1d96, 1fa731c83e243ee4d95c, 27efaba5caec646c9073, 4d42fdc9de834b8ef82b, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 6684c3e60452d8d7b0dc, 685553c3e251dc59230d, 7ca0ba09168f8d01bd72, a99031eb99beacdd5150, b2075e8c6428a7cb61b1, cb7d24bb806ab33e434d, e6028d4fbc8dca8f3f8f, ffea32ad27cd43f6c858
- `GET /api/alerts`　175f0c2fc842aadf1d96, 27feb851539541151cbf, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de
- `GET /api/apis`　0ccb2e4bf1f922701ece, 175f0c2fc842aadf1d96, 1997262c6f170ffb56d6, 4a2286fc644d5680d004, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 581bc3fd32bd68a125f8, 5db70fb730008e9e3656
- `GET /api/apis/{key}`　0be3a68bdcfb578443de, 175f0c2fc842aadf1d96, 2b9ef808217c89743dbf, 3ce5135c39459c5a51ca, 472991644aee4bd3a5cf, 499a149cddfa6c2844d8, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 60ce52589a5c77116795, 6e8a2640e9f039cc1d15, 71e7b70bb9122995b3d4, 8d633c3eda6a8c21ba19, 8f836d4f257b0e2e3d92, ac1b3ede229c188f406f, b47f43b3bb0a5b509cd0, b86c3db33f09667a0473, beb7db5cd8da35fa8d78, c6f4dbde5c44db2c945b, dfbd96075b796ec762f5, e7da660851aec4da7b14, f10850a58322f11205a7
- `GET /api/apis/{key}/operation-policy`　0a77b887b1c1a774cbc0, 0be3a68bdcfb578443de, 175f0c2fc842aadf1d96, 476fe4c5f6794c7fe062, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 8d44d2c5920f7fbf55a5, b86c3db33f09667a0473, c3c1b4ba5e64e36a6bbb, decbc66acda950daf037, e3bde17a0f88606252c8, f1f67f4bfaa2750aa92d, f3c27537947e1827bb1b
- `GET /api/apis/{key}/policy`　175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, b86c3db33f09667a0473
- `GET /api/apis/{key}/traffic-limits`　175f0c2fc842aadf1d96, 333fdd79b07b50f6fe29, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, b86c3db33f09667a0473
- `GET /api/audit`　0940d6751075d99c74d3, 15888bae01069778035f, 175f0c2fc842aadf1d96, 1bf00eda7d966d8eb440, 2a6b763e61780da98aee, 2e06d80304e3dc287a0e, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 51602307a284e74bd767, 5e54818afa3b91620d7a, 6b1019713acdf7441dc5, 90900a4e1dc18ddf8cac, cedef92fb54e37893a9e, f204ef8debdf698a19e3
- `GET /api/audit/stop-reason`　03057028791691c8093b, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 4f4a5d3eb60fbf02fd24, 79a161eec4d609bcece9, ee21db58e1327486995c
- `GET /api/catalog-interest`　0a77b887b1c1a774cbc0, 175f0c2fc842aadf1d96, 1b2966fa0ad582bb8dd3, 4adfcd581e584ad2a6f9, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 7a56ffe7eef7972d444c, beb7db5cd8da35fa8d78, c29aa4438e474bae7990, c4878c6e74c1e75583c7, c8d80a7a16f02e387706, e3bde17a0f88606252c8, e9421370dc6c86894f3b, ea4cdfc62b075ea68853, f3c27537947e1827bb1b
- `GET /api/catalog-page`　0336469fd5c9b5e19418, 0df2da4aee81d989bc55, 175f0c2fc842aadf1d96, 2685aed690e688a14540, 3383905499082030c61c, 47417c743b4b332b980d, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 56c61eac190bdc58a15b, 5d246604974b84066616, 6ad1a158706635d40638, 9d2b206caa7282e9f128, 9f941aebb876ee570d3c, b433a2dabe0fa5b46027, c5b9d55974c1c22ee224, c66a6bef2aa435da2465, c97383bb42a2009b20f6, fad32c99a043b9f5b5ec
- `GET /api/chat`　175f0c2fc842aadf1d96, 472991644aee4bd3a5cf, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, c97383bb42a2009b20f6
- `GET /api/credential-limits/{kind}/{key}`　0be3a68bdcfb578443de, 175f0c2fc842aadf1d96, 18a4a3000bb8ab7c72ce, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, b86c3db33f09667a0473
- `GET /api/credentials/options`　0112776a4efd34cab19c, 0a77b887b1c1a774cbc0, 0be3a68bdcfb578443de, 0e97356306ba414d6af0, 175f0c2fc842aadf1d96, 3a10b8b68d8f033a32c2, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 5525ec8957cb012c8dcd, 9259aa2c6a438ee342c1, adddce3c9f932fbc99e5, b4d0b0751f7ac549c86c, bca8f90dd6ac2691e978, d2e984a8036535be3149, d9452b12b9011408c81f, e3bde17a0f88606252c8, e4341ee73fdca3ffeb21, f3c27537947e1827bb1b
- `GET /api/dashboard`　175f0c2fc842aadf1d96, 27d63d55cc8d1da9291f, 2d4d259f84528073fd14, 479162de993b496830f0, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 7d17ded2e409ee6ffe1c, 853750d5f75a53fa36a6, 9fa57573fef5947614a7, ad8df2b988893d357cb0, baefa55d63d201d747be, c4b8860032058f4bb99e, c9f5a5038f345931a32e, db59b2508429460c0e48
- `GET /api/dashboard/active-entitlements`　0391bdc6f7e75372e0bc, 0be3a68bdcfb578443de, 175f0c2fc842aadf1d96, 422a9a2bb64f165fb00e, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, b2a184dd04255aebfa4d, d5ca253a2b9872eeb187
- `GET /api/guide-videos`　175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de
- `GET /api/guide-videos/{edition}`　175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de
- `GET /api/inquiries`　0e97356306ba414d6af0, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 5645584c9903681c394b, b37cdfef65148e90164f, beb7db5cd8da35fa8d78, c4878c6e74c1e75583c7, e3bde17a0f88606252c8
- `GET /api/inquiry-board`　175f0c2fc842aadf1d96, 344f3e49750ed9b60094, 47c4e4a43d6067b0ccb4, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 9b05d2d4eaad4ed67a99, eaea97db685fd3526176
- `GET /api/invoke/{key}/{environment}/{project}/{tail:path}`　026cccb9c5a1a80efd82, 0391bdc6f7e75372e0bc, 049354f025b532dcf0e4, 04d5bb6ae6bb9995611c, 0687f6a06eacb1d287bd, 0be3a68bdcfb578443de, 175f0c2fc842aadf1d96, 3744812174a1ecb9354e, 441c26aa37cc28f44f8f, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 67f7b2a1b301f695a6ec, 6a2a2296dfa741ad2ce2, 82b742b9276a1ac5aa7f, 8d44d2c5920f7fbf55a5, 8d8852613ec4ebbe93b4, 9009fae78c156e1ced90, b03a002d0076403b82bb, b86c3db33f09667a0473, b9a1c947743e383b30d4, c3489f89a175d0bf19f0, cd17c97e8ceee37d266a
- `GET /api/key-assets`　175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, bca8f90dd6ac2691e978
- `GET /api/keys`　038d97fd6f35d7a145ab, 175f0c2fc842aadf1d96, 198e2cd68c0ed7a93554, 2266e9b0223dd591ddb0, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, e376e93a0ab84aba0da1
- `GET /api/managed-grants`　0a77b887b1c1a774cbc0, 0e97356306ba414d6af0, 175f0c2fc842aadf1d96, 486871513112738d9cc5, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 5391a412a1f62fcd6235, 5960ef1e1334b3e8ef9c, 598f4a1494b91b9379d3, 67492f58f236ec54cdd6, 8181e3476ed5325364d9, e3bde17a0f88606252c8, f3c27537947e1827bb1b
- `GET /api/management-targets`　175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, aeff401aba28c6107e8c
- `GET /api/me`　175f0c2fc842aadf1d96, 472991644aee4bd3a5cf, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de
- `GET /api/me/profile`　175f0c2fc842aadf1d96, 3ce5135c39459c5a51ca, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de
- `GET /api/members`　175f0c2fc842aadf1d96, 4e143d607d1517a07ba6, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 5aeef5f82e25e5a669cc, 815e100bf2ba205087ae, 9d783797b2a91b3cbe5b, beb7db5cd8da35fa8d78, d6169c06b66279a654fc, e3bde17a0f88606252c8
- `GET /api/members/{subject}/profile`　175f0c2fc842aadf1d96, 3ce5135c39459c5a51ca, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de
- `GET /api/metric-dimensions`　175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, ae727b78c65dc5bd2e81
- `GET /api/metrics`　175f0c2fc842aadf1d96, 3e799fe6c8c743589e29, 478909a4ff9e6e4b8ad9, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 805941ce939fcebdac71, 8ca33d9d25d15f9c5f52, e5850093474df80db682, ef85bbd318cebbb84d71
- `GET /api/metrics/monthly`　175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, b8443ea98d633d81c2ba, d98c279dc2cd61734eca, ece5422d1b695354ebc3
- `GET /api/notifications`　095149d3f8cf0bbb3686, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 612b0094033eaf94704c, a3eea6915beff24e23ac, a9a486279e17f3122349, e53e6c0e533e84190b37, f3242c34441249adaeb7
- `GET /api/notifications/count`　01ca8f58564d1671f729, 175f0c2fc842aadf1d96, 1ba522c5b4a3e408d4d2, 1d555af26a9e2c9f760e, 1de7d7e48cff49e20113, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 7a05cf461ce0907258b8, 853750d5f75a53fa36a6, ad8df2b988893d357cb0
- `GET /api/provider-inquiries`　175f0c2fc842aadf1d96, 1964ffaeadf35e76954b, 251db4e0ae569802e594, 334d8a385236574f58d6, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 65542e41859b169f1ee5, 6e344c4c99dfbf1b089f, ad302a20f1ea7e2db711, f7c50fed3474b67f6c61, fb33d387371a13e7c706
- `GET /api/provider-inquiries/{inquiry_id}`　175f0c2fc842aadf1d96, 1964ffaeadf35e76954b, 251db4e0ae569802e594, 334d8a385236574f58d6, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 65542e41859b169f1ee5, b86c3db33f09667a0473, d81d126086e030dfa046, f7c50fed3474b67f6c61
- `GET /api/provider-inquiries/{inquiry_id}/assignment`　0e97356306ba414d6af0, 175f0c2fc842aadf1d96, 334d8a385236574f58d6, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 65542e41859b169f1ee5, b86c3db33f09667a0473, d81d126086e030dfa046, f7c50fed3474b67f6c61
- `GET /api/publication-policy`　175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de
- `GET /api/publication-requests`　175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 9f10702d6472118eca38
- `GET /api/requests`　0a87894b900cca5d0958, 0d2e3df447af1828697e, 0fe81ac577b86f656906, 175f0c2fc842aadf1d96, 214c232cb6c7052cee4f, 48a6b87b6ab8e425cbc2, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 51996ab051ae520c6177, 746a751311a78d395a1b, c9b8038271b216f67539, f0dd653a1ba9d1e37d85, fb72320a57621b9cef80
- `GET /api/task-assignment`　0a77b887b1c1a774cbc0, 0e97356306ba414d6af0, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 8d44d2c5920f7fbf55a5, b86c3db33f09667a0473, d6169c06b66279a654fc, f3c27537947e1827bb1b
- `GET /api/task-reviews`　175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, add02e46426bb0806ba2
- `GET /api/tasks/{task_key}`　099ad3a688e8dcf683c8, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 7e75f33a8d650bdacd4c, 800d389e81cad2f840cc, b4984bcf94402853f9d7, c5634a2608ea6f62f306
- `GET /api/workspace`　0a77b887b1c1a774cbc0, 0e97356306ba414d6af0, 175f0c2fc842aadf1d96, 23f72147ab17d4222deb, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 5aeef5f82e25e5a669cc, 6691bd5f20e13cbbe77d, 9d783797b2a91b3cbe5b, beb7db5cd8da35fa8d78, c4878c6e74c1e75583c7, e3bde17a0f88606252c8, f3c27537947e1827bb1b
- `GET /api/workspace/unit-summaries`　0a77b887b1c1a774cbc0, 0e97356306ba414d6af0, 175f0c2fc842aadf1d96, 196f6372ea46c367b73b, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, f3c27537947e1827bb1b, fe269ab9d571310289e0
- `GET /api/workspace/units/{key}/lifecycle-preview`　0391bdc6f7e75372e0bc, 052450c8031cd04f5ec3, 0687f6a06eacb1d287bd, 0a77b887b1c1a774cbc0, 0be3a68bdcfb578443de, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 53315f43f89ab44fbd95, 6b8b9cb56e8fcafa71c8, 71117eb03be3601ef5ba, 7adbf3afd9a79d2db692, 8d44d2c5920f7fbf55a5, ca6eb358d7596d83ee31, d86d85cf914cc6e39838, e3bde17a0f88606252c8, f3c27537947e1827bb1b, f659809b4229b1923814
- `GET /api/workspace/units/{key}/usage`　0a77b887b1c1a774cbc0, 0e97356306ba414d6af0, 0f2681d1991403500275, 175f0c2fc842aadf1d96, 4aa3d2ee12a641a7bb2e, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 6c6d0e3affa5af3aa0fe, 815e100bf2ba205087ae, 8ca072414c23720a98b3, a30938baeacb23025b4e, beb7db5cd8da35fa8d78, c4878c6e74c1e75583c7, cff99e58989d6963ed35, d1619d964c2ee2d37277, d31872fa5f057b4a6f99, d6169c06b66279a654fc, def95bf050df3bf2d880, e1c45220cf959fe89ba6, e3bde17a0f88606252c8, e8347cbb9027ee5ee9f7, f3c27537947e1827bb1b, f408d5da6a376127f307
- `PATCH /api/invoke/{key}/{environment}/{project}/{tail:path}`　026cccb9c5a1a80efd82, 0391bdc6f7e75372e0bc, 049354f025b532dcf0e4, 04d5bb6ae6bb9995611c, 0687f6a06eacb1d287bd, 0be3a68bdcfb578443de, 175f0c2fc842aadf1d96, 3744812174a1ecb9354e, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 67f7b2a1b301f695a6ec, 6a2a2296dfa741ad2ce2, 82b742b9276a1ac5aa7f, 8d44d2c5920f7fbf55a5, 8d8852613ec4ebbe93b4, 9009fae78c156e1ced90, b86c3db33f09667a0473, c3489f89a175d0bf19f0, cd17c97e8ceee37d266a
- `PATCH /api/me/profile`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 3ce5135c39459c5a51ca, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 51376f6c1df56f95cfcc, a5eec675dd601dfee642
- `PATCH /api/members/{subject}/profile`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 3ce5135c39459c5a51ca, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 51376f6c1df56f95cfcc, a5eec675dd601dfee642
- `POST /api/apis`　026cccb9c5a1a80efd82, 112fd53fef3b3470a69a, 175f0c2fc842aadf1d96, 1e1c7a4c727868b6777d, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 702ce03a8115a7e60950, 8113b03a2bdb7b177965, 9009fae78c156e1ced90, b86c3db33f09667a0473
- `POST /api/apis/{key}/change-preview`　175f0c2fc842aadf1d96, 2b9ef808217c89743dbf, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, b86c3db33f09667a0473
- `POST /api/apis/{key}/publication-decisions`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 42a27c992dc5d77e9311, 4c0ff97cf29521ee1af7, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 66b65c490167ff42ca51, 98a2cb91762660f16e66, b86c3db33f09667a0473, c47097430b74e68dec5f, d75a1008fd0e6815bbdf
- `POST /api/apis/{key}/requests`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 3ab16635f3980924ddfc, 4148405629f4635c76bf, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 664326d27a78ed7b41a0, 8d44d2c5920f7fbf55a5, a07b68ce4c7d84e5d4cd, b86c3db33f09667a0473, d9a05d97626e0de5d68c, deaa0a07589808eaf3ed, e3e51c94fbcaea011e09
- `POST /api/auth/token`　0112776a4efd34cab19c, 026cccb9c5a1a80efd82, 0be3a68bdcfb578443de, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 82b742b9276a1ac5aa7f, 876302de13f0b0534c36, 940a4d218a56665d76a3, aff9cf08c3ae3b841d88, b86c3db33f09667a0473
- `POST /api/chat`　175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 581bc3fd32bd68a125f8
- `POST /api/credentials`　0112776a4efd34cab19c, 026cccb9c5a1a80efd82, 0a77b887b1c1a774cbc0, 0be3a68bdcfb578443de, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 5525ec8957cb012c8dcd, 876302de13f0b0534c36, 9259aa2c6a438ee342c1, 940a4d218a56665d76a3, adddce3c9f932fbc99e5, bca8f90dd6ac2691e978, d2e984a8036535be3149, e3bde17a0f88606252c8, f277e18599c88136ddba, f3c27537947e1827bb1b
- `POST /api/credentials/{key_id}/rotate`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 82b742b9276a1ac5aa7f, 924675feaf9d4af7f1ee
- `POST /api/credentials/{key_id}/token`　0112776a4efd34cab19c, 026cccb9c5a1a80efd82, 0be3a68bdcfb578443de, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 5ebd9197d7c42535c76e, 82b742b9276a1ac5aa7f, 876302de13f0b0534c36, 940a4d218a56665d76a3, b86c3db33f09667a0473
- `POST /api/credentials/{key_id}/token-exchange`　0112776a4efd34cab19c, 026cccb9c5a1a80efd82, 0be3a68bdcfb578443de, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 5ebd9197d7c42535c76e, 82b742b9276a1ac5aa7f, 876302de13f0b0534c36, 940a4d218a56665d76a3, b86c3db33f09667a0473
- `POST /api/definition-preview`　175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de
- `POST /api/demo/{persona}`　1e1c7a4c727868b6777d
- `POST /api/inquiries`　175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 800d389e81cad2f840cc, 9d227dcea145c13b3cc0
- `POST /api/invoke/{key}/{environment}/{project}/{tail:path}`　026cccb9c5a1a80efd82, 0391bdc6f7e75372e0bc, 049354f025b532dcf0e4, 04d5bb6ae6bb9995611c, 0687f6a06eacb1d287bd, 0be3a68bdcfb578443de, 175f0c2fc842aadf1d96, 3744812174a1ecb9354e, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 67f7b2a1b301f695a6ec, 6a2a2296dfa741ad2ce2, 82b742b9276a1ac5aa7f, 8d44d2c5920f7fbf55a5, 8d8852613ec4ebbe93b4, 9009fae78c156e1ced90, b86c3db33f09667a0473, c3489f89a175d0bf19f0, cd17c97e8ceee37d266a
- `POST /api/keys`　026cccb9c5a1a80efd82, 0b5c57581a66b4407a87, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, bb9704ef19ede1b8fe9b, f277e18599c88136ddba
- `POST /api/members`　175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 51376f6c1df56f95cfcc, 82b97e729f11312b1dbb, a07b68ce4c7d84e5d4cd, e0bb5376d283de678b79
- `POST /api/notifications`　026cccb9c5a1a80efd82, 04d5bb6ae6bb9995611c, 175f0c2fc842aadf1d96, 42dc8bd9f475e517df5b, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, b86c3db33f09667a0473
- `POST /api/provider-inquiries`　175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, b86c3db33f09667a0473, d81d126086e030dfa046, ed49f17b09b1436be8a7
- `POST /api/requests/{key}/{project}/{environment}`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 4fbda70685c29dd08fbb, 58e14b228f36858614fe, 8d44d2c5920f7fbf55a5, 94c8b06d186c3a38a077, 982f56d3c78f241b398c, ad45943e8c9be9fbe699, af80602613ffb4a199b9, b03a002d0076403b82bb, b86c3db33f09667a0473, bfcd6be666b3dbc95a75, eb52d62653a4fe475805, f762dbd3ae3b0df18efd, faacb4d44a6300242de0
- `POST /api/requests/{key}/{project}/{environment}/{principal}`　026cccb9c5a1a80efd82, 0a77b887b1c1a774cbc0, 175f0c2fc842aadf1d96, 48a6b87b6ab8e425cbc2, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 58e14b228f36858614fe, 68300aa2dd74a0f86f50, 8d44d2c5920f7fbf55a5, 94c8b06d186c3a38a077, 982f56d3c78f241b398c, ad45943e8c9be9fbe699, af80602613ffb4a199b9, b86c3db33f09667a0473, e28b6e8d1d934d64b732, f3c27537947e1827bb1b, f762dbd3ae3b0df18efd, faacb4d44a6300242de0
- `POST /api/review-flow-trial`　0a77b887b1c1a774cbc0, 175f0c2fc842aadf1d96, 23f72147ab17d4222deb, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 9d783797b2a91b3cbe5b, beb7db5cd8da35fa8d78, e3bde17a0f88606252c8, f3c27537947e1827bb1b
- `POST /api/tag-preview`　175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de
- `POST /api/workspace/units/{key}/transfer`　026cccb9c5a1a80efd82, 0391bdc6f7e75372e0bc, 052450c8031cd04f5ec3, 0687f6a06eacb1d287bd, 0be3a68bdcfb578443de, 175f0c2fc842aadf1d96, 2487c5f2186c0b319993, 2a75e132d03928101c39, 4536709bfd4ee4545117, 4cf61d02329e814029f9, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 55fc65d5ed32d870a8e8, 56a92fdee4da57b49a83, 572fa8b79a0022bdabad, 5c69671a39a507aa8646, 5d2fa1c51a8e41c61740, 6105d2e144dffc26ab59, 6634b155fd35b35de433, 6b8b9cb56e8fcafa71c8, 71117eb03be3601ef5ba, 71f4d2a476aafce7aa2d, 7adbf3afd9a79d2db692, 8d44d2c5920f7fbf55a5, 93febc70c83c6e72e5d7, a16aa50c8a16e86c0539, b3de65f8b9b40c9b7882, bb0757da1553138297ea, c2ccb78f2a63c76134f6, c47097430b74e68dec5f, c6d782d5277261eaa018, c725160cae96d03dc1b4, ca6eb358d7596d83ee31, d86d85cf914cc6e39838, deaa0a07589808eaf3ed, eb52d62653a4fe475805, f405006171e571e30e0c, f659809b4229b1923814
- `PUT /api/alerts`　026cccb9c5a1a80efd82, 0687f6a06eacb1d287bd, 0cca17fd800fe102445b, 175f0c2fc842aadf1d96, 1dfd5184a36ce8317a4f, 2487c5f2186c0b319993, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 80c5f578f4d54c30dc5c, 8e44bb86b47a44cb0475, 9f55317bd45118293d74, b86c3db33f09667a0473, c7e22ef4a7971992551c, f7a929ed9a51c8f75125, fb30db1ce356cea04165
- `PUT /api/apis/{key}`　026cccb9c5a1a80efd82, 0773a1f1a0c537c9b88e, 175f0c2fc842aadf1d96, 1e1c7a4c727868b6777d, 2253f3ea23b45aca91f8, 42a27c992dc5d77e9311, 4c0ff97cf29521ee1af7, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 57e46895bd40d047de14, 5bc622c3cd43298d9945, 66b65c490167ff42ca51, 8113b03a2bdb7b177965, 9009fae78c156e1ced90, 93febc70c83c6e72e5d7, 98a2cb91762660f16e66, a07b68ce4c7d84e5d4cd, ab7d0f7903d6fb679567, b86c3db33f09667a0473, bbaa80151eaf9197a780, c47097430b74e68dec5f, d75a1008fd0e6815bbdf, ec21f0de01df7775589f, f1f67f4bfaa2750aa92d, faacb4d44a6300242de0
- `PUT /api/apis/{key}/operation-policy`　026cccb9c5a1a80efd82, 0391bdc6f7e75372e0bc, 0a77b887b1c1a774cbc0, 0be3a68bdcfb578443de, 1416ce3b066c4eddb760, 175f0c2fc842aadf1d96, 1fada184cf630c380559, 2a75e132d03928101c39, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 5c69671a39a507aa8646, 71f4d2a476aafce7aa2d, 8d44d2c5920f7fbf55a5, 94986c2c1b958915c57f, b3de65f8b9b40c9b7882, b86c3db33f09667a0473, e3bde17a0f88606252c8, edb19b3bd41d1abd6b74, f1f67f4bfaa2750aa92d, f3c27537947e1827bb1b
- `PUT /api/apis/{key}/policy`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 6105d2e144dffc26ab59, b86c3db33f09667a0473
- `PUT /api/apis/{key}/publication`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 98a2cb91762660f16e66, b86c3db33f09667a0473, c47097430b74e68dec5f
- `PUT /api/apis/{key}/suspension`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 2f2aec61217a9ff570b3, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, aaef4724490a71ac263d, b86c3db33f09667a0473
- `PUT /api/apis/{key}/traffic-limits/{environment}`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 2b1851668271fd7d7574, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 58b03a766ee0cdd97437, 82e2a7583f9d21d69c84, 8d8852613ec4ebbe93b4, b86c3db33f09667a0473
- `PUT /api/apis/{key}/version-retirement/{environment}`　026cccb9c5a1a80efd82, 04d5bb6ae6bb9995611c, 175f0c2fc842aadf1d96, 24da6943f4e20e31ba21, 383d01913c9bc2d5a686, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 9009fae78c156e1ced90, b1f0acdf2964d65a1f15, b86c3db33f09667a0473
- `PUT /api/credential-limits/{kind}/{key}`　026cccb9c5a1a80efd82, 0be3a68bdcfb578443de, 175f0c2fc842aadf1d96, 18a4a3000bb8ab7c72ce, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 91d5ce0f70cd168e7511, b3de65f8b9b40c9b7882, b86c3db33f09667a0473, f5afb7a81e10335ff8a2
- `PUT /api/inquiries/{inquiry_id}/confirmation`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 800d389e81cad2f840cc, 8aa03ef393e77089fe3d
- `PUT /api/inquiries/{inquiry_id}/reply`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 71e845a34d895d00a3e1, 800d389e81cad2f840cc
- `PUT /api/invoke/{key}/{environment}/{project}/{tail:path}`　026cccb9c5a1a80efd82, 0391bdc6f7e75372e0bc, 049354f025b532dcf0e4, 04d5bb6ae6bb9995611c, 0687f6a06eacb1d287bd, 0be3a68bdcfb578443de, 175f0c2fc842aadf1d96, 3744812174a1ecb9354e, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 67f7b2a1b301f695a6ec, 6a2a2296dfa741ad2ce2, 82b742b9276a1ac5aa7f, 8d44d2c5920f7fbf55a5, 8d8852613ec4ebbe93b4, 9009fae78c156e1ced90, b86c3db33f09667a0473, c3489f89a175d0bf19f0, cd17c97e8ceee37d266a
- `PUT /api/members/{subject}/admin-role`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 4536709bfd4ee4545117, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, c4878c6e74c1e75583c7, f405006171e571e30e0c
- `PUT /api/notifications/{key}/read`　175f0c2fc842aadf1d96, 30f3ce13807bd65a813a, 3b57b3f5dfa593f6aa88, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 685f012f56fc48e4acc5, 6c741148d3bcd2d4a48c, c2a22a80fca6992d443d
- `PUT /api/provider-inquiries/{inquiry_id}/assignment`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 1964ffaeadf35e76954b, 251db4e0ae569802e594, 334d8a385236574f58d6, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 65542e41859b169f1ee5, b5647cd9ba12d51d6840, b86c3db33f09667a0473, d81d126086e030dfa046, f7c50fed3474b67f6c61
- `PUT /api/provider-inquiries/{inquiry_id}/confirmation`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 18ca3a4eb26147d3db26, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, d81d126086e030dfa046
- `PUT /api/provider-inquiries/{inquiry_id}/reply`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 334d8a385236574f58d6, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 62ebcb9c6d7cc12a75dd, 65542e41859b169f1ee5, b86c3db33f09667a0473, d81d126086e030dfa046, f7c50fed3474b67f6c61
- `PUT /api/publication-policy`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 1e1c7a4c727868b6777d, 4536709bfd4ee4545117, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, f405006171e571e30e0c
- `PUT /api/task-assignment`　026cccb9c5a1a80efd82, 0a77b887b1c1a774cbc0, 0e97356306ba414d6af0, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 55fc65d5ed32d870a8e8, 8d44d2c5920f7fbf55a5, b86c3db33f09667a0473, c47097430b74e68dec5f, d6169c06b66279a654fc, f3c27537947e1827bb1b
- `PUT /api/workspace/memberships`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 334d8a385236574f58d6, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 56a92fdee4da57b49a83, bb0757da1553138297ea, bff9b3e535ea52bb9586, d5fd27f11b7b4ee05522
- `PUT /api/workspace/metadata/{key}`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 4536709bfd4ee4545117, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, f405006171e571e30e0c
- `PUT /api/workspace/product-tags`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 4536709bfd4ee4545117, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, f405006171e571e30e0c
- `PUT /api/workspace/units/{key}`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 4536709bfd4ee4545117, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, f405006171e571e30e0c
- `PUT /api/workspace/units/{key}/state`　026cccb9c5a1a80efd82, 175f0c2fc842aadf1d96, 4536709bfd4ee4545117, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, aaef4724490a71ac263d, f405006171e571e30e0c
- `api_auth.authorizer.authorize_event`　026cccb9c5a1a80efd82, 0391bdc6f7e75372e0bc, 0be3a68bdcfb578443de, 175f0c2fc842aadf1d96, 4f1b59ed7c81cb90bcc9, 4f3b953799fb1153d8de, 6a2a2296dfa741ad2ce2, 82b742b9276a1ac5aa7f, 8d44d2c5920f7fbf55a5, 9009fae78c156e1ced90, b86c3db33f09667a0473, cd17c97e8ceee37d266a
- `app.migrate.install_catalog_sample`　026cccb9c5a1a80efd82, 112fd53fef3b3470a69a, 42a27c992dc5d77e9311, 66b65c490167ff42ca51, 8113b03a2bdb7b177965, b86c3db33f09667a0473
- `sync_member_emails.sync`　175f0c2fc842aadf1d96, 3ce5135c39459c5a51ca, 51376f6c1df56f95cfcc, 9af7f769f3ac06416dc0
- `bundle-recipes/below_limit_compact_bundles_get`　見本
- `bundle-recipes/by_series_bundle_series_get`　見本
- `bundle-recipes/detail_bundles__bundle_code__get`　見本
- `bundle-recipes/health_health_get`　見本
- `bundle-recipes/list_bundles_bundles_get`　見本
- `bundle-recipes/piece_count_summary_bundle_sizes_get`　見本
- `business-calendar/by_office_offices_get`　見本
- `business-calendar/detail_calendar__business_date__get`　見本
- `business-calendar/health_health_get`　見本
- `business-calendar/hours_summary_opening_hours_get`　見本
- `business-calendar/list_calendar_calendar_get`　見本
- `business-calendar/next_day_calendar_next_get`　見本
- `count-variances/below_limit_minor_variances_get`　見本
- `count-variances/by_sector_count_sectors_get`　見本
- `count-variances/detail_variances__count_id__get`　見本
- `count-variances/health_health_get`　見本
- `count-variances/list_variances_variances_get`　見本
- `count-variances/variance_units_summary_variance_spread_get`　見本
- `counter-holds/below_limit_expiring_holds_get`　見本
- `counter-holds/by_counter_pickup_counters_get`　見本
- `counter-holds/days_left_summary_hold_retention_get`　見本
- `counter-holds/detail_holds__hold_id__get`　見本
- `counter-holds/health_health_get`　見本
- `counter-holds/list_holds_holds_get`　見本
- `emergency-dispatch/below_limit_nearby_dispatches_get`　見本
- `emergency-dispatch/by_depot_dispatch_depots_get`　見本
- `emergency-dispatch/detail_dispatches__dispatch_id__get`　見本
- `emergency-dispatch/eta_minutes_summary_dispatch_times_get`　見本
- `emergency-dispatch/health_health_get`　見本
- `emergency-dispatch/list_dispatches_dispatches_get`　見本
- `exchange-rates/below_limit_rates_below_get`　見本
- `exchange-rates/by_region_currency_regions_get`　見本
- `exchange-rates/detail_rates__currency__get`　見本
- `exchange-rates/health_health_get`　見本
- `exchange-rates/list_rates_rates_get`　見本
- `exchange-rates/rate_summary_rate_range_get`　見本
- `library-loans/below_limit_due_soon_get`　見本
- `library-loans/by_branch_library_branches_get`　見本
- `library-loans/days_remaining_summary_loan_periods_get`　見本
- `library-loans/detail_loans__loan_id__get`　見本
- `library-loans/health_health_get`　見本
- `library-loans/list_loans_loans_get`　見本
- `meeting-rooms/below_limit_small_rooms_get`　見本
- `meeting-rooms/by_building_buildings_get`　見本
- `meeting-rooms/capacity_summary_room_capacity_get`　見本
- `meeting-rooms/detail_rooms__room_id__get`　見本
- `meeting-rooms/health_health_get`　見本
- `meeting-rooms/list_rooms_rooms_get`　見本
- `museum-collection/below_limit_early_works_get`　見本
- `museum-collection/by_gallery_galleries_get`　見本
- `museum-collection/detail_exhibits__accession__get`　見本
- `museum-collection/health_health_get`　見本
- `museum-collection/list_exhibits_exhibits_get`　見本
- `museum-collection/year_summary_collection_period_get`　見本
- `packing-cartons/below_limit_light_duty_cartons_get`　見本
- `packing-cartons/by_material_carton_materials_get`　見本
- `packing-cartons/detail_cartons__carton_code__get`　見本
- `packing-cartons/health_health_get`　見本
- `packing-cartons/list_cartons_cartons_get`　見本
- `packing-cartons/load_kg_summary_carton_loads_get`　見本
- `parcel-tracking/below_limit_light_parcels_get`　見本
- `parcel-tracking/by_status_delivery_statuses_get`　見本
- `parcel-tracking/detail_parcels__parcel__get`　見本
- `parcel-tracking/health_health_get`　見本
- `parcel-tracking/list_parcels_parcels_get`　見本
- `parcel-tracking/weight_grams_summary_shipment_weight_get`　見本
- `pick-waves/below_limit_short_waves_get`　見本
- `pick-waves/by_zone_pick_zones_get`　見本
- `pick-waves/detail_waves__wave_id__get`　見本
- `pick-waves/health_health_get`　見本
- `pick-waves/list_waves_waves_get`　見本
- `pick-waves/open_lines_summary_wave_workloads_get`　見本
- `power-meters/below_limit_low_usage_get`　見本
- `power-meters/by_site_meter_sites_get`　見本
- `power-meters/detail_meters__meter_id__get`　見本
- `power-meters/health_health_get`　見本
- `power-meters/kwh_summary_energy_total_get`　見本
- `power-meters/list_meters_meters_get`　見本
- `presale-quotas/below_limit_limited_presales_get`　見本
- `presale-quotas/by_campaign_presale_campaigns_get`　見本
- `presale-quotas/detail_presales__presale_id__get`　見本
- `presale-quotas/health_health_get`　見本
- `presale-quotas/list_presales_presales_get`　見本
- `presale-quotas/remaining_slots_summary_presale_capacities_get`　見本
- `purchase-orders/by_supplier_suppliers_get`　見本
- `purchase-orders/detail_orders__order_id__get`　見本
- `purchase-orders/health_health_get`　見本
- `purchase-orders/list_orders_orders_get`　見本
- `purchase-orders/preview_order_orders_post`　見本
- `purchase-orders/units_summary_ordered_units_get`　見本
- `rail-services/below_limit_on_time_services_get`　見本
- `rail-services/by_line_rail_lines_get`　見本
- `rail-services/delay_minutes_summary_delay_range_get`　見本
- `rail-services/detail_trains__train_id__get`　見本
- `rail-services/health_health_get`　見本
- `rail-services/list_trains_trains_get`　見本
- `receipt-inspections/below_limit_low_defect_lots_get`　見本
- `receipt-inspections/by_dock_inspection_docks_get`　見本
- `receipt-inspections/defect_count_summary_inspection_defects_get`　見本
- `receipt-inspections/detail_inspections__inspection_id__get`　見本
- `receipt-inspections/health_health_get`　見本
- `receipt-inspections/list_inspections_inspections_get`　見本
- `return-grading/below_limit_budget_resales_get`　見本
- `return-grading/by_grade_return_grades_get`　見本
- `return-grading/detail_appraisals__return_id__get`　見本
- `return-grading/health_health_get`　見本
- `return-grading/list_appraisals_appraisals_get`　見本
- `return-grading/resale_yen_summary_resale_prices_get`　見本
- `sample-root/below_limit_low_stock_get`　見本
- `sample-root/by_warehouse_warehouses_get`　見本
- `sample-root/detail_items__sku__get`　見本
- `sample-root/health_health_get`　見本
- `sample-root/list_items_items_get`　見本
- `sample-root/stock_summary_stock_total_get`　見本
- `sample/HEAD /`　見本
- `service-intervals/below_limit_upcoming_services_get`　見本
- `service-intervals/by_workshop_service_workshops_get`　見本
- `service-intervals/detail_service_plans__plan_id__get`　見本
- `service-intervals/health_health_get`　見本
- `service-intervals/list_service_plans_service_plans_get`　見本
- `service-intervals/remaining_hours_summary_service_interval_range_get`　見本
- `shelf-replenishment/below_limit_small_refills_get`　見本
- `shelf-replenishment/by_aisle_refill_aisles_get`　見本
- `shelf-replenishment/detail_refills__refill_id__get`　見本
- `shelf-replenishment/health_health_get`　見本
- `shelf-replenishment/list_refills_refills_get`　見本
- `shelf-replenishment/refill_units_summary_refill_volumes_get`　見本
- `store-directory/below_limit_small_stores_get`　見本
- `store-directory/by_city_service_areas_get`　見本
- `store-directory/detail_stores__store_code__get`　見本
- `store-directory/health_health_get`　見本
- `store-directory/list_stores_stores_get`　見本
- `store-directory/seats_summary_seat_capacity_get`　見本
- `warehouse-stock/below_limit_low_stock_get`　見本
- `warehouse-stock/by_warehouse_warehouses_get`　見本
- `warehouse-stock/detail_items__sku__get`　見本
- `warehouse-stock/health_health_get`　見本
- `warehouse-stock/list_items_items_get`　見本
- `warehouse-stock/stock_summary_stock_total_get`　見本
- `weather-stations/below_limit_dry_stations_get`　見本
- `weather-stations/by_basin_river_basins_get`　見本
- `weather-stations/detail_observations__station_id__get`　見本
- `weather-stations/health_health_get`　見本
- `weather-stations/list_observations_observations_get`　見本
- `weather-stations/rain_mm_summary_rainfall_range_get`　見本
- `web-assortments/below_limit_expiring_listings_get`　見本
- `web-assortments/by_channel_listing_channels_get`　見本
- `web-assortments/detail_listings__listing_id__get`　見本
- `web-assortments/health_health_get`　見本
- `web-assortments/list_listings_listings_get`　見本
- `web-assortments/visible_days_summary_listing_periods_get`　見本
