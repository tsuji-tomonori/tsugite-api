# ポータルでAPIの接続先を指定する

［提供するAPI］の［APIを登録］で提供プロジェクトを選ぶ。提供する各環境で、登録済みの接続先、公開HTTPS、プライベートAPI Gatewayのいずれかを選ぶ。URLを指定する場合はステージがあれば末尾まで入力する。ベースパスがルートの商品では `/` を入力する。

| サンプル | 検証環境の接続先 | ベースパス | 操作 |
|---|---|---|---|
| 公開HTTP API | 提供プロジェクト `supply` の `stock-sandbox` | `/warehouse-stock` | `GET /items/TS-01` |
| プライベートREST API | `private-stock-sandbox` またはスタック出力 `PrivateSampleUrl` のURLをプライベート接続として指定 | `/warehouse-stock` | `GET /items/TS-01` |

公開サンプルの `PublicSampleUrl` には環境のパス（例 `/sandbox`）を加える。両方のサンプルに対応する商品仕様は [倉庫在庫のOpenAPI](../generated/sample-api/warehouse-stock.yaml)。保存して公開を申請し、公開承認と利用承認が完了したらAPIクライアントから呼び出す。正常時の応答は `{"sku":"TS-01","stock":12}`。

別チームのプライベートAPIを登録する場合、そのAPIのリソースポリシーでスタック出力 `PrivateUpstreamEndpointId` のVPCエンドポイントからのアクセスを許可する。ポータルに同一リージョンの標準URL `https://{api-id}.execute-api.{region}.amazonaws.com/{stage}` を入力する。提供元で別の認証も必須にしている場合はその認証との連携が必要。組み込みサンプルはIAM署名に対応する。

サンプルの基盤を用意する初回の配備後、商品ごとの登録・転送先変更はポータルから行える。接続先を変更した商品は再公開と利用者の再申請が必要になる。
