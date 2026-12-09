<!-- task docs:crypto で生成 -->

# 継手APIの暗号技術台帳

公式資料の照合日 2026-12-04。AWS は12月2日の共同声明で移行の加速を支持した。NIST IR 8547 最終版は、NIST 基準上の従来型 RSA 署名を2030年末以降は非推奨、2035年末以降は使用不可とする方針を示す。継手APIの切替日は、各発行者・接続先の対応と受入試験に基づいて決める。

対象はログイン・API呼び出し用の資格情報と CloudFront の配信経路。設定値は対象リビジョンのコードと固定版CDKの合成結果から取得する。通信ごとの交渉結果は未計測。

## Cognito が発行するアクセストークン

ポータル利用者とシステムクライアントを識別する。Cognito が署名し、継手APIが発行元の JWKS から kid に対応する公開鍵を選び、署名とクレームを検証する。

| 項目 | 内容 |
| --- | --- |
| 実装・設定 | `jwt.decode ['RS256']（鍵 keyset(issuer).get_signing_key_from_jwt(token).key）` |
| 移行対象・判断 | 公開鍵署名の移行対象。ML-DSA（FIPS 204）と SLH-DSA（FIPS 205）は署名標準。ML-KEM（FIPS 203）は鍵確立用。 |
| AWS 側の依存 | Cognito User Pools が公表する署名方式は RS256。新しい署名・JWK の形式、鍵更新と旧鍵の公開期間は発行者に依存する。AWS 全体の移行表明からサービス固有の提供日を推定できない。 |
| 変更容易性・影響 | 難。発行者の提供開始後、PyJWT と暗号ライブラリの対応を確認し、許可方式を明示して検証側を先行配備する。旧トークンの有効期限と JWKS キャッシュを考慮して旧方式を終了する。 |
| 実装原本 | [identify](../../../packages/backend/src/app/core/auth.py#L82)、[keyset](../../../packages/backend/src/app/core/auth.py#L52) |
| 既存の回帰テスト | [test_people_and_machines](../../../packages/backend/tests/test_auth.py#L79)、[test_invalid_token](../../../packages/backend/tests/test_auth.py#L72) |
| 移行時の追加検証 | 新旧鍵の並行期間・期限後、未知の kid、署名方式の取り違え、改変署名を検証する。iss、client_id、token_use、scope の拒否条件も維持する。 |
| 公式資料 | [Cognito の検証仕様](https://docs.aws.amazon.com/cognito/latest/developerguide/amazon-cognito-user-pools-using-tokens-verifying-a-jwt.html)、[NIST IR 8547 最終版](https://csrc.nist.gov/pubs/ir/8547/final)、[FIPS 203・204・205](https://csrc.nist.gov/news/2024/postquantum-cryptography-fips-approved)、[AWS 共同声明](https://aws.amazon.com/blogs/security/accelerating-the-adoption-of-post-quantum-cryptography/) |

## ポータル発行の API 呼び出し用トークン

継手APIが tst_ で始まるトークンを発行し、呼び出し時に同じ秘密鍵で MAC を検証する。

| 項目 | 内容 |
| --- | --- |
| 実装・設定 | `jwt.encode 'HS256'（鍵 signer()）`<br>`jwt.decode ['HS256']（鍵 signer()）` |
| 移行対象・判断 | HS256 は HMAC-SHA-256。共通鍵 MAC として管理し、公開鍵署名の移行対象から外す。 |
| AWS 側の依存 | 方式はアプリが選択する。Secrets Manager が生成する鍵を Lambda の TOKEN_SIGNING_KEY に渡す。 |
| 変更容易性・影響 | 中。発行側・検証側と Lambda Authorizer を協調更新する。現行は単一鍵なので交換時には既発行トークンと同じ鍵を使うセッション結合が失効し得る。 |
| 実装原本 | [signer](../../../packages/backend/src/app/core/access_token.py#L21)、[resolve](../../../packages/backend/src/app/core/access_token.py#L54)、[invocation_actor](../../../packages/backend/src/app/apis/consumer/keys.py#L154)、[ApiRuntime](../../../packages/infra/src/components/runtime.py#L15) |
| 既存の回帰テスト | [test_issue_use_and_retire_credentials](../../../packages/backend/tests/test_required_credentials.py#L50)、[test_gateway_scoped_key_authorizer](../../../packages/backend/tests/test_gateway_event.py#L74) |
| 移行時の追加検証 | 鍵交換前後に双方の Lambda で発行・検証を通す。期限切れ、異なる iss/aud、鍵の世代変更、失効、改変トークンの拒否を確認する。 |
| 公式資料 | [NIST の MAC 分類](https://csrc.nist.gov/projects/message-authentication-codes)、[NIST IR 8547 最終版](https://csrc.nist.gov/pubs/ir/8547/final) |

## ログインしたブラウザーとセッションの結合

Cookie とアクセストークンの組を HMAC で照合する。ポータル発行トークンと鍵の取得元を共有する。

| 項目 | 内容 |
| --- | --- |
| 実装・設定 | `HMAC 'sha256' / access_token.signer の共有鍵` |
| 移行対象・判断 | 共通鍵 MAC。Cognito がトークンに使う公開鍵署名とは独立している。 |
| AWS 側の依存 | 鍵配布は API 呼び出し用トークンと共通。 |
| 変更容易性・影響 | 中。鍵や入力形式の変更は既存 Cookie に影響する。ローリング配備時は再ログインの扱いを決める。 |
| 実装原本 | [binding](../../../packages/backend/src/app/core/browser_session.py#L10)、[require_binding](../../../packages/backend/src/app/core/browser_session.py#L19) |
| 既存の回帰テスト | [test_browser_session_lifecycle](../../../packages/backend/tests/test_auth.py#L149) |
| 移行時の追加検証 | トークン更新と鍵切替を組み合わせ、正しいブラウザーでの継続、異なるブラウザーや古い Cookie の拒否を確認する。 |
| 公式資料 | [NIST の MAC 分類](https://csrc.nist.gov/projects/message-authentication-codes) |

## ローカルデモのログイン

デモ用の利用者を表す JWT をプロセス内の一時鍵で発行・検証する。

| 項目 | 内容 |
| --- | --- |
| 実装・設定 | `jwt.encode 'HS256'（鍵 _demo_key）`<br>`jwt.decode ['HS256']（鍵 _demo_key）` |
| 移行対象・判断 | 共通鍵 MAC。評価範囲はローカルデモ。 |
| AWS 側の依存 | AWS の署名サービスへの依存なし。Lambda ではデモが無効になる。 |
| 変更容易性・影響 | 容易。デモの発行・検証を同時に更新できる。プロセス再起動後は再ログインする。 |
| 実装原本 | [demo_token](../../../packages/backend/src/app/core/auth.py#L56)、[local_demo](../../../packages/backend/src/app/core/config.py#L16) |
| 既存の回帰テスト | [test_demo_disabled_on_lambda](../../../packages/backend/tests/test_catalog.py#L257) |
| 移行時の追加検証 | ローカルで発行したトークンの受付と、配備環境で同じトークンが拒否されることを確認する。 |
| 公式資料 | [NIST の MAC 分類](https://csrc.nist.gov/projects/message-authentication-codes) |

## 閲覧者から CloudFront への鍵交換

ブラウザーとエッジ間の通信を暗号化する。静的ファイルと API の HTTPS 制御を下表に示す。

| 項目 | 内容 |
| --- | --- |
| 実装・設定 | `既定 redirect-to-https / api/* https-only` |
| 移行対象・判断 | 優先して観測する区間。後から復号されるリスクに対し、TLS 1.3 で X25519MLKEM768 または SecP256r1MLKEM768 を交渉できる。 |
| AWS 側の依存 | CloudFront は既存ポリシーでもハイブリッド鍵交換に対応する。クライアントの TLS 実装・提示グループにも依存する。 |
| 変更容易性・影響 | 観測は容易。全接続での強制は別途評価が必要。HTTPS 化や TLS 1.3 の採用だけでは、接続ごとの鍵交換方式は確定しない。 |
| 実装原本 | [PortalDelivery](../../../packages/infra/src/components/delivery.py#L13) |
| 既存の回帰テスト | [test_access_boundaries](../../../packages/infra/tests/test_stack.py#L15)、[test_deployed_origin_boundary](../../../tests/e2e/deployed/test_origin_boundary.py#L12) |
| 移行時の追加検証 | 対応端末と従来端末で静的ページと API を開き、TLS バージョン、選択グループ、フォールバックを記録する。CloudFront-Viewer-TLS-Details の keyExchange が観測候補。 |
| 公式資料 | [CloudFront の閲覧者側 TLS](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/secure-connections-supported-viewer-protocols-ciphers.html)、[鍵交換の観測](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/adding-cloudfront-headers.html)、[FIPS 203・204・205](https://csrc.nist.gov/news/2024/postquantum-cryptography-fips-approved) |

## CloudFront のサーバー証明書

閲覧者が配信先の名前と証明書チェーンを検証する。

| 項目 | 内容 |
| --- | --- |
| 実装・設定 | `CloudFront 既定証明書 / 最低 TLS ポリシー 指定なし` |
| 移行対象・判断 | 証明書の公開鍵と署名チェーンは移行評価対象。ハイブリッド鍵交換が成立しても証明書の署名方式は別途確認する。 |
| AWS 側の依存 | 既定の *.cloudfront.net 証明書は AWS が管理する。AWS の仕様では既定証明書のセキュリティポリシーは TLSv1。これは実接続の TLS バージョンを表さない。 |
| 変更容易性・影響 | 難。既定証明書の鍵種別や発行チェーンはアプリで選択できない。独自ドメインへの移行には証明書、DNS、クライアント互換性の検証が伴う。 |
| 実装原本 | [PortalDelivery](../../../packages/infra/src/components/delivery.py#L13) |
| 既存の回帰テスト | [test_access_boundaries](../../../packages/infra/tests/test_stack.py#L15) |
| 移行時の追加検証 | 対象ホストの証明書チェーン、鍵種別、署名方式、名前照合を対応ブラウザーごとに記録する。 |
| 公式資料 | [CloudFront の証明書とポリシー](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesGeneral.html)、[鍵交換の観測](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/adding-cloudfront-headers.html)、[NIST IR 8547 最終版](https://csrc.nist.gov/pubs/ir/8547/final) |

## CloudFront から API Gateway オリジンへの TLS

エッジから execute-api への上流通信を保護する。配信コンポーネントの合成値には CDK の既定値も含む。

| 項目 | 内容 |
| --- | --- |
| 実装・設定 | `https-only / OriginSSLProtocols TLSv1.2` |
| 移行対象・判断 | オリジン接続を独立して評価する。現設定からハイブリッド鍵交換の成立は確認できない。 |
| AWS 側の依存 | CloudFront のオリジン側 TLS 仕様と API Gateway の受入方式の双方に依存する。閲覧者側の対応発表はこの区間を保証しない。 |
| 変更容易性・影響 | 中。両端と CDK が対応した後にオリジン設定を変更できる。互換性を失うと API 配信が失敗する。 |
| 実装原本 | [PortalDelivery](../../../packages/infra/src/components/delivery.py#L13) |
| 既存の回帰テスト | [test_access_boundaries](../../../packages/infra/tests/test_stack.py#L15)、[test_deployed_origin_boundary](../../../tests/e2e/deployed/test_origin_boundary.py#L12) |
| 移行時の追加検証 | 合成後の OriginSSLProtocols、配備後の CloudFront 経由 200、直アクセス 403 を確認する。実際の鍵交換はオリジン側の観測または AWS の区間別保証で確認する。 |
| 公式資料 | [オリジン側 TLS](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/secure-connections-supported-ciphers-cloudfront-to-origin.html) |

## CloudFront から非公開 S3 への配信

オリジンアクセス制御（OAC）が静的ファイルの取得要求を署名する。

| 項目 | 内容 |
| --- | --- |
| 実装・設定 | `s3 / always / sigv4` |
| 移行対象・判断 | SigV4 は共通鍵 MAC。TLS の鍵交換・証明書は別の評価対象で、この区間の PQC 利用は未確認。 |
| AWS 側の依存 | 署名と TLS 接続は CloudFront と S3 が管理する。OAC の always では S3 への通信に HTTPS を使う。 |
| 変更容易性・影響 | アプリでの変更余地は小さい。OAC・バケットポリシーの変更は静的配信の可用性に影響する。 |
| 実装原本 | [PortalDelivery](../../../packages/infra/src/components/delivery.py#L13)、[private_bucket](../../../packages/infra/src/components/storage.py#L10) |
| 既存の回帰テスト | [test_access_boundaries](../../../packages/infra/tests/test_stack.py#L15) |
| 移行時の追加検証 | 合成時の OAC 署名と配信先の対応、配備後の静的ファイル取得および S3 の匿名取得拒否を確認する。 |
| 公式資料 | [S3 オリジンアクセス制御](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html)、[SigV4 の仕様](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-create-signed-request.html) |

## バックエンドから AWS_IAM の商品 API へのリクエスト署名

実行ロールの資格情報を使い、対象リージョン・execute-api 宛てのリクエストを botocore で署名する。

| 項目 | 内容 |
| --- | --- |
| 実装・設定 | `SigV4（サービス 'execute-api'）` |
| 移行対象・判断 | 従来の SigV4 は HMAC-SHA-256。公開鍵署名の移行対象から外し、商品 API までの TLS は接続先ごとに評価する。 |
| AWS 側の依存 | IAM、API Gateway、botocore の署名仕様に依存する。 |
| 変更容易性・影響 | 中。呼び出し元と商品 API の認証設定を合わせる必要がある。 |
| 実装原本 | [sign_gateway_request](../../../packages/backend/src/app/integrations/upstream.py#L49) |
| 既存の回帰テスト | [test_sample_gateway_signed_forwarding](../../../packages/backend/tests/test_integrations.py#L152)、[test_sample_gateway_requires_signature](../../../tests/e2e/deployed/test_origin_boundary.py#L23) |
| 移行時の追加検証 | 商品への署名付き呼び出しと未署名の拒否を確認し、配信経路の変更で署名対象のホストやパスが変わっていないか照合する。 |
| 公式資料 | [SigV4 の仕様](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-create-signed-request.html) |
