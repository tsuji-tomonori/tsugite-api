# **開発者**は、**ポータル**を**配備**するとき、**API**を単一の入口で提供できる
<!-- REQ-076 -->

## 背景

ポータルはAWS内で画面・認証・API・データベースを運用する。

## なぜ必要か

アクセスの入口を集約し、利用の少ない時間帯に常時稼働の費用を増やさないため。

## 決めた方針

<!-- AC-01 -->
CloudFrontを入口とし、非公開S3、API Gateway、Lambda、Cognito、Aurora DSQLを利用する。従量課金を基本とし、NATゲートウェイを必要としない構成にする。

> 実装検証 test_access_boundaries test_cost_drivers_are_bounded test_portal_origin_with_valid_access_token test_gateway_authorizer_rechecks_each_invocation — CloudFrontとオリジンの制限は合成テンプレートと実ハンドラーで確認する。

### 受入テスト

- 配備後テスト `tests/e2e/deployed/test_origin_boundary.py::test_deployed_origin_boundary`
- 配備後テスト `tests/e2e/deployed/test_portal.py::test_public_cloudfront_api`
- 配備後テスト `tests/e2e/deployed/test_portal.py::test_authenticated_origin_boundary`

- 受入テスト `packages/infra/tests/test_stack.py::test_access_boundaries`
- 受入テスト `packages/infra/tests/test_cost.py::test_cost_drivers_are_bounded`
- 受入テスト `packages/backend/tests/test_auth.py::test_portal_origin_with_valid_access_token`
- 受入テスト `packages/backend/tests/test_gateway_event.py::test_gateway_authorizer_rechecks_each_invocation`

配備後は、同じスタックのヘルスチェックが CloudFront 経由で 200、API Gateway 直アクセスで入口拒否の 403 になることを Deploy to AWS で確認する。さらに `tests/e2e/deployed/test_portal.py::test_authenticated_origin_boundary` は、MFA後の同じアクセストークンで `GET /api/me` を呼び、CloudFront の 200 と専用利用者の本人情報、API Gateway の入口拒否の 403 を照合する。

## 却下した方針

外部SaaSや常時稼働するNATゲートウェイを前提とする構成は採用しない。

### 変更履歴

- 2026-11-25 有効な利用者認証情報があっても配信元を確認することを保証するため、正規経路と直アクセスを比較する検証を追加した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。

- 2026-11-28 単一入口の保証を、配備先で正規の利用者トークンを使った本人照会でも検証する。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 配備した入口で実行する匿名・認証済みのテストを区別し、専用利用者での直接アクセス拒否まで追跡する。
- 2026-11-29 利用者の入口は従来どおりCloudFrontとし、別のサンプル提供元GatewayはIAM署名付き接続に限定する。
- 2026-11-30 非同期索引の有効化を待てるように、配備時の移行関数だけ実行上限を900秒とし、APIと認証関数の60秒上限を引き続き検証する。
- 2026-12-01 個別ロググループのない関数も、障害通知用の共有グループで30日の保持期間を検証する。
- 2026-12-01 Lambdaの共通ロググループ1個を30日、独立した2つのHTTPアクセスログを90日保持する構成を検査する。
- 2026-12-02 MFA後に発行されたブラウザーCookieを含めて正規の本人照会を検証する。
- 2026-12-03 AC-01 規則変更なし：画面、仕様、障害ログを含む配備対象の全バケットで、公開防止・保存時暗号化・非TLS通信の拒否を合成テンプレートから検査する。
- 2026-12-04 AC-01 規則変更なし：配備スタックの閲覧者・オリジンの暗号設定を台帳の評価済み設定と照合する。
- 2026-12-05 単一入口構成の共通受入テストで、入口鍵と署名鍵の件数も月額500円の費用前提と照合する。
- 2026-12-05 通知処理の再帰を防ぐ専用の診断ロググループを追加し、業務ログと同じ30日で失効することを配備テンプレートで検証する。
- 2026-12-23 CDK共通試験に空の互換下限を入力し、既存の入口、暗号化、費用の判定を続ける。
