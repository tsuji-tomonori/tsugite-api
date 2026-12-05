<!-- task docs:infra で生成 -->

# API・Lambda別の運用ログ

[ポータルAPI](#portal) · [Lambda関数](#functions) · [商品API](#products) · [ログ項目と値域](../logging.md)

イベント名に続くリンク先には出力条件と記録項目があります。表は条件分岐を含む出力候補です。CloudWatch Logsでは `event`、`method`、`route` で絞り込み、`request_id` または `trace_id` で同じ処理を追跡できます。

<a id="portal"></a>

## ポータルAPI

APIに到達するとミドルウェアが応答を記録します。商品転送の認可はAPI Gatewayから先に実行され、拒否時は認可Lambdaで処理が終了します。依存ライブラリのログは関数別の表にまとめています。

| メソッド・経路 | 操作 | 利用環境 | API内のイベント・出力箇所 | 前段の認可イベント・出力箇所 |
| --- | --- | --- | --- | --- |
| GET `/api/access-logs` | API呼び出し履歴を検索する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/access-logs/detail` | リクエスト識別子からAPI呼び出しの詳細を取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/access-logs/dimensions` | 閲覧できるアクセスログのAPIと利用プロジェクトを一覧する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/access-logs/download` | API呼び出し履歴をファイルに出力する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/alerts` | 呼び出し件数の監視ルールを一覧する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/alerts` | 呼び出し件数の通知・停止条件を設定する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/apis` | カタログのAPIを検索する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/apis` | APIをカタログに登録する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| DELETE `/api/apis/{key}` | APIをカタログから削除する（論理削除） | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/apis/{key}` | APIの詳細と公開仕様を取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/apis/{key}` | APIの登録内容を更新する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/apis/{key}/change-preview` | 編集案で終了する環境別の利用権と申請、OpenAPIの差分を確認する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/apis/{key}/operation-policy` | APIの利用者別操作権限を確認する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/apis/{key}/operation-policy` | APIの利用者別操作権限を設定する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/apis/{key}/policy` | APIの公開範囲と申請の承認条件を確認する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/apis/{key}/policy` | APIの公開範囲と申請の承認条件を設定する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/apis/{key}/publication` | APIの公開・掲載取り下げを切り替える | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/apis/{key}/publication-decisions` | 公開申請の現在の段階を承認または却下する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/apis/{key}/requests` | 特定の環境でのAPI利用を申請する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/apis/{key}/suspension` | 管理者が対象APIの呼び出しを全環境で停止または再開する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/apis/{key}/traffic-limits` | 商品に設定された環境別の共有送信枠を取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/apis/{key}/traffic-limits/{environment}` | 商品の環境別の共有送信枠を設定または解除する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/audit` | 監査履歴を検索する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| DELETE `/api/auth/session` | ブラウザーの画面用セッションを終了する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/auth/session` | ログインしたブラウザーに画面用セッションを発行する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/auth/token` | クライアント認証情報をアクセストークンに交換する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/catalog-interest` | 商品ごとの閲覧人数・回数とチャット検索の質問を確認する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/catalog-page` | カタログのAPIをページ単位で取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/chat` | チャットの回答を取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/chat` | チャットの質問を受け付ける | 本番 | `chat.model_unavailable` [chat_jobs.py:165](../../../packages/backend/src/app/core/chat_jobs.py#L165)<br>`http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/config` | ポータルのログイン設定を取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/credential-limits/{kind}/{key}` | API・組織単位のトークン有効期間上限を確認する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/credential-limits/{kind}/{key}` | API・組織単位のトークン有効期間上限を設定する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/credentials` | 利用条件を指定して認証情報を発行する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/credentials/options` | 認証情報の発行時に選べる対象と上限を取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/credentials/{key_id}/rotate` | クライアントシークレットを再発行する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/credentials/{key_id}/token` | ポータルから短期アクセストークンを取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/credentials/{key_id}/token-exchange` | 利用者のログイン情報を選択した認証情報の短期トークンに交換する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/dashboard` | ダッシュボードの件数を集計する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/definition-preview` | 商品に掲載するOpenAPI定義を検証する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/demo/{persona}` | デモ利用者としてログインする | デモ限定 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/health` | サービスの稼働状態を確認する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/inquiries` | 問い合わせ履歴を取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/inquiries` | 運営への問い合わせを送信する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/inquiries/{inquiry_id}/confirmation` | 問い合わせ本人が回答を確認して完了する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/inquiries/{inquiry_id}/reply` | 問い合わせに回答する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/inquiry-board` | タスクボードの問い合わせを状態別に同時取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| DELETE `/api/invoke/{key}/{environment}/{project}/{tail}` | 接続先APIにDELETEリクエストを転送する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | `invoke.authorization` [authorizer.py:34](../../../packages/api-auth/src/api_auth/authorizer.py#L34)、[authorizer.py:38](../../../packages/api-auth/src/api_auth/authorizer.py#L38)、[authorizer.py:40](../../../packages/api-auth/src/api_auth/authorizer.py#L40) |
| GET `/api/invoke/{key}/{environment}/{project}/{tail}` | 接続先APIにGETリクエストを転送する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | `invoke.authorization` [authorizer.py:34](../../../packages/api-auth/src/api_auth/authorizer.py#L34)、[authorizer.py:38](../../../packages/api-auth/src/api_auth/authorizer.py#L38)、[authorizer.py:40](../../../packages/api-auth/src/api_auth/authorizer.py#L40) |
| PATCH `/api/invoke/{key}/{environment}/{project}/{tail}` | 接続先APIにPATCHリクエストを転送する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | `invoke.authorization` [authorizer.py:34](../../../packages/api-auth/src/api_auth/authorizer.py#L34)、[authorizer.py:38](../../../packages/api-auth/src/api_auth/authorizer.py#L38)、[authorizer.py:40](../../../packages/api-auth/src/api_auth/authorizer.py#L40) |
| POST `/api/invoke/{key}/{environment}/{project}/{tail}` | 接続先APIにPOSTリクエストを転送する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | `invoke.authorization` [authorizer.py:34](../../../packages/api-auth/src/api_auth/authorizer.py#L34)、[authorizer.py:38](../../../packages/api-auth/src/api_auth/authorizer.py#L38)、[authorizer.py:40](../../../packages/api-auth/src/api_auth/authorizer.py#L40) |
| PUT `/api/invoke/{key}/{environment}/{project}/{tail}` | 接続先APIにPUTリクエストを転送する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | `invoke.authorization` [authorizer.py:34](../../../packages/api-auth/src/api_auth/authorizer.py#L34)、[authorizer.py:38](../../../packages/api-auth/src/api_auth/authorizer.py#L38)、[authorizer.py:40](../../../packages/api-auth/src/api_auth/authorizer.py#L40) |
| GET `/api/key-assets` | 認証情報の対象に選べるAPIを一覧する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/keys` | 発行済みの認証情報を一覧する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/keys` | 従来方式のAPIキーを発行する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| DELETE `/api/keys/{key}` | 認証情報を失効させる | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/managed-grants` | 管理する商品の利用権と担当組織で利用中の権限を一覧する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/management-targets` | 監視対象に指定できるAPIの利用先を一覧する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/me` | ログイン中の利用者の所属と権限を確認する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/me/profile` | 本人の利用者プロフィールを取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PATCH `/api/me/profile` | 本人の氏名と表示名を更新する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/members` | ポータルの利用者を一覧する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/members` | ポータルに利用者を招待する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| DELETE `/api/members/{subject}` | ポータルの利用者を削除する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/members/{subject}/admin-role` | 利用者の管理者ロールを更新する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/members/{subject}/profile` | 管理者が指定した利用者のプロフィールを取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PATCH `/api/members/{subject}/profile` | 管理者が指定した利用者の氏名と表示名を更新する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/metric-dimensions` | 利用統計を絞り込めるAPIとプロジェクトを一覧する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/metrics` | 時間帯別の呼び出し件数と応答時間を集計する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/metrics/monthly` | 環境別の月間p95応答時間と呼び出し件数を取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/notifications` | 受信した通知を一覧する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/notifications` | 利用者に通知を送る | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/notifications/count` | 未読の通知件数を取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/notifications/{key}/read` | 通知を既読にする | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/publication-policy` | 提供ガイドラインと公開に必要な承認順を取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/publication-policy` | 管理者が提供ガイドラインと今後の公開申請の承認順を設定する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/publication-requests` | 自分が現在審査できる公開申請を一覧する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/requests` | APIの利用申請を一覧する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/requests/{key}/{project}/{environment}` | プロジェクトの利用申請を承認・却下・取り下げ・取消する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/requests/{key}/{project}/{environment}/{principal}` | 個人の利用申請を承認・却下・取り下げ・取消する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/review-flow-trial` | 未保存の承認フローを実際の段階・担当判定で試行する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/tag-preview` | 入力中の商品情報から登録前にタグ候補を取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/task-assignment` | 審査段階の担当候補を取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/task-assignment` | 審査段階のプロジェクト担当者を設定または解除する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/task-reviews` | 自分が手動で審査した段階を新しい順に取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/tasks/{task_key}` | 共有キーから閲覧可能なタスクの詳細を取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/workspace` | 組織の構成と利用者の所属を確認する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| DELETE `/api/workspace/memberships` | 利用者の所属を解除する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/workspace/memberships` | 利用者の所属・役職・管理権限を設定する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/workspace/metadata/{key}` | メタデータ項目の表示名と選択肢の公開範囲を設定する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/workspace/product-tags` | 商品の公開時に使う分類タグと代表語を設定する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| DELETE `/api/workspace/units/{key}` | 未使用の部署・プロジェクトを削除する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/workspace/units/{key}` | 部署・プロジェクトを登録または更新する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| PUT `/api/workspace/units/{key}/state` | 部署・プロジェクトの利用を停止または再開する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| POST `/api/workspace/units/{key}/transfer` | 関連する所属と利用設定を既存の組織へ移管し、移管元を廃止する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |
| GET `/api/workspace/units/{key}/usage` | 部署・プロジェクトの所属者とAPI利用実績を取得する | 本番 | `http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) | — |

<a id="functions"></a>

## Lambda関数

関数のリンク先で配備設定を確認できます。対象はアプリケーションが出力する構造化ログです。AWSランタイムとAPI Gatewayのアクセスログは別に記録されます。

| 関数（Nameタグ） | 用途 | ハンドラー | イベント・出力箇所 |
| --- | --- | --- | --- |
| [TsugiteApi-Bindings-ProductionSample](component-Bindings.md#r-bindingsproductionsample181511eb) | 本番環境でサンプル商品のAPIを実行する。 | `sample_api.main.handler` | `dependency.log` [__init__.py:125](../../../packages/logging/src/tsugite_logging/__init__.py#L125)<br>`http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| [TsugiteApi-Bindings-Sample](component-Bindings.md#r-sample9dacd4de) | 試用環境でサンプル商品のAPIを実行する。 | `sample_api.main.handler` | `dependency.log` [__init__.py:125](../../../packages/logging/src/tsugite_logging/__init__.py#L125)<br>`http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| [TsugiteApi-Bindings-StagingSample](component-Bindings.md#r-bindingsstagingsample55f4fe1f) | 準本番環境でサンプル商品のAPIを実行する。 | `sample_api.main.handler` | `dependency.log` [__init__.py:125](../../../packages/logging/src/tsugite_logging/__init__.py#L125)<br>`http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| [TsugiteApi-CDKBucketDeployment512MiB](component-Portal.md#r-customcdkbucketdeployment8693bb64968944b69aafb0cc9eb8756c512mib6723fb92) | ポータルの配布物をS3に同期する。 | `index.handler` | リポジトリ外の実装 |
| [TsugiteApi-Chat-Decision](component-Chat.md#r-chatdecision5371bbb2) | 問い合わせの意図を判定する。 | `decision.handler` | `dependency.log` [__init__.py:125](../../../packages/logging/src/tsugite_logging/__init__.py#L125)<br>`model.complete` [model_runtime.py:24](../../../packages/model/src/model_runtime.py#L24)<br>`model.failure` [model_runtime.py:24](../../../packages/model/src/model_runtime.py#L24) |
| [TsugiteApi-Chat-Generate](component-Chat.md#r-chatgeneratea82a2061) | 検索結果をもとにチャットの回答を生成する。 | `completion.handler` | `dependency.log` [__init__.py:125](../../../packages/logging/src/tsugite_logging/__init__.py#L125)<br>`model.complete` [model_runtime.py:24](../../../packages/model/src/model_runtime.py#L24)<br>`model.failure` [model_runtime.py:24](../../../packages/model/src/model_runtime.py#L24) |
| [TsugiteApi-Chat-Tool](component-Chat.md#r-chattool7cafc729) | 問い合わせに適したツールを選ぶ。 | `completion.handler` | `dependency.log` [__init__.py:125](../../../packages/logging/src/tsugite_logging/__init__.py#L125)<br>`model.complete` [model_runtime.py:24](../../../packages/model/src/model_runtime.py#L24)<br>`model.failure` [model_runtime.py:24](../../../packages/model/src/model_runtime.py#L24) |
| [TsugiteApi-Chat-Worker](component-Chat.md#r-chatworker936aca13) | チャット要求を非同期で処理し、判定・ツール選択・回答生成を呼び分ける。 | `app.core.chat_jobs.handler` | `chat.agent` [chat_jobs.py:224](../../../packages/backend/src/app/core/chat_jobs.py#L224)<br>`chat.job_skipped` [chat_jobs.py:208](../../../packages/backend/src/app/core/chat_jobs.py#L208)<br>`chat.model_unavailable` [chat_jobs.py:165](../../../packages/backend/src/app/core/chat_jobs.py#L165)<br>`chat.worker_error` [chat_jobs.py:191](../../../packages/backend/src/app/core/chat_jobs.py#L191)、[chat_jobs.py:229](../../../packages/backend/src/app/core/chat_jobs.py#L229)、[chat_jobs.py:240](../../../packages/backend/src/app/core/chat_jobs.py#L240)<br>`dependency.log` [__init__.py:125](../../../packages/logging/src/tsugite_logging/__init__.py#L125) |
| [TsugiteApi-Database-Migration](component-Database.md#r-migrationc13a4580) | 配備するアプリに合わせてデータベースのスキーマを更新する。 | `app.migrate.handler` | `dependency.log` [__init__.py:125](../../../packages/logging/src/tsugite_logging/__init__.py#L125)<br>`schema.migration` [migrate.py:25](../../../packages/backend/src/app/migrate.py#L25)<br>`schema.migration_failed` [migrate.py:33](../../../packages/backend/src/app/migrate.py#L33) |
| [TsugiteApi-Database-SchemaProvider-framework-onEvent](component-Database.md#r-schemaproviderframeworkonevent33cc9cf6) | CloudFormationの要求を移行関数に渡し、結果を返す。 | `framework.onEvent` | リポジトリ外の実装 |
| [TsugiteApi-Runtime-Access](component-Runtime.md#r-access9901b1ff) | 商品APIの認証情報と利用権を検査する。 | `api_auth.authorizer.handler` | `dependency.log` [__init__.py:125](../../../packages/logging/src/tsugite_logging/__init__.py#L125)<br>`invoke.authorization` [authorizer.py:34](../../../packages/api-auth/src/api_auth/authorizer.py#L34)、[authorizer.py:38](../../../packages/api-auth/src/api_auth/authorizer.py#L38)、[authorizer.py:40](../../../packages/api-auth/src/api_auth/authorizer.py#L40) |
| [TsugiteApi-Runtime-Api](component-Runtime.md#r-apif70053cd) | ポータルの業務処理と承認済みの商品APIの呼び出しを実行する。 | `app.main.handler` | `chat.model_unavailable` [chat_jobs.py:165](../../../packages/backend/src/app/core/chat_jobs.py#L165)<br>`dependency.log` [__init__.py:125](../../../packages/logging/src/tsugite_logging/__init__.py#L125)<br>`http.access` [request_logs.py:78](../../../packages/backend/src/app/core/request_logs.py#L78) |

<a id="products"></a>

## 商品API

Lambda経由の呼び出しでは、商品をマウントしたアプリのミドルウェアが応答を記録します。経路は環境のベースパスからの相対パスです。

| メソッド・経路 | 操作 | イベント・出力箇所 |
| --- | --- | --- |
| GET `/bundle-recipes/bundle-series` | セット構成をシリーズ別に集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/bundle-recipes/bundle-sizes` | 同梱点数の最小値と最大値を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/bundle-recipes/bundles` | セット構成を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/bundle-recipes/bundles/{bundle_code}` | セット構成の明細を照会 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/bundle-recipes/compact-bundles` | 同梱点数が指定値以下のセット構成を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/bundle-recipes/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/business-calendar/calendar` | 営業日を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/business-calendar/calendar/next` | 指定日以降で最初の営業日を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/business-calendar/calendar/{business_date}` | 営業日の詳細を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/business-calendar/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/business-calendar/offices` | 事業所ごとの営業日件数を集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/business-calendar/opening-hours` | 営業時間の合計を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/count-variances/count-sectors` | 棚卸し差異を保管区画別に集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/count-variances/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/count-variances/minor-variances` | 棚卸差異数が指定値以下の棚卸し差異を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/count-variances/variance-spread` | 棚卸差異数の最小値と最大値を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/count-variances/variances` | 棚卸し差異を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/count-variances/variances/{count_id}` | 棚卸し差異の明細を照会 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/counter-holds/expiring-holds` | 保管残日数が指定値以下の店頭取り置きを取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/counter-holds/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/counter-holds/hold-retention` | 保管残日数の最小値と最大値を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/counter-holds/holds` | 店頭取り置きを一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/counter-holds/holds/{hold_id}` | 店頭取り置きの明細を照会 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/counter-holds/pickup-counters` | 店頭取り置きを受取窓口別に集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/emergency-dispatch/dispatch-depots` | 緊急交換手配を派遣拠点別に集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/emergency-dispatch/dispatch-times` | 到着予定分数の最小値と最大値を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/emergency-dispatch/dispatches` | 緊急交換手配を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/emergency-dispatch/dispatches/{dispatch_id}` | 緊急交換手配の明細を照会 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/emergency-dispatch/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/emergency-dispatch/nearby-dispatches` | 到着予定分数が指定値以下の緊急交換手配を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/exchange-rates/currency-regions` | 地域ごとの為替レート件数を集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/exchange-rates/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/exchange-rates/rate-range` | 円換算レートの範囲を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/exchange-rates/rates` | 為替レートを一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/exchange-rates/rates-below` | 円換算レートが上限以下の為替レートを取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/exchange-rates/rates/{currency}` | 為替レートの詳細を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/items` | 商品を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/items/{sku}` | 商品の詳細を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/library-loans/due-soon` | 返却までの日数が上限以下の貸出を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/library-loans/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/library-loans/library-branches` | 図書館ごとの貸出件数を集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/library-loans/loan-periods` | 返却までの日数の範囲を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/library-loans/loans` | 貸出を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/library-loans/loans/{loan_id}` | 貸出の詳細を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/low-stock` | 在庫数が上限以下の商品を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/meeting-rooms/buildings` | 建物ごとの会議室件数を集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/meeting-rooms/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/meeting-rooms/room-capacity` | 定員の合計を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/meeting-rooms/rooms` | 会議室を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/meeting-rooms/rooms/{room_id}` | 会議室の詳細を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/meeting-rooms/small-rooms` | 定員が上限以下の会議室を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/museum-collection/collection-period` | 制作年の範囲を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/museum-collection/early-works` | 制作年が上限以下の収蔵品を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/museum-collection/exhibits` | 収蔵品を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/museum-collection/exhibits/{accession}` | 収蔵品の詳細を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/museum-collection/galleries` | 展示室ごとの収蔵品件数を集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/museum-collection/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/packing-cartons/carton-loads` | 耐荷重キログラムの最小値と最大値を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/packing-cartons/carton-materials` | 梱包箱規格を材質別に集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/packing-cartons/cartons` | 梱包箱規格を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/packing-cartons/cartons/{carton_code}` | 梱包箱規格の明細を照会 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/packing-cartons/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/packing-cartons/light-duty-cartons` | 耐荷重キログラムが指定値以下の梱包箱規格を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/parcel-tracking/delivery-statuses` | 配送状況ごとの荷物件数を集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/parcel-tracking/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/parcel-tracking/light-parcels` | 重量（g）が上限以下の荷物を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/parcel-tracking/parcels` | 荷物を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/parcel-tracking/parcels/{parcel}` | 荷物の詳細を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/parcel-tracking/shipment-weight` | 重量（g）の合計を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/pick-waves/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/pick-waves/pick-zones` | ピッキング指示を担当ゾーン別に集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/pick-waves/short-waves` | 未完了行数が指定値以下のピッキング指示を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/pick-waves/wave-workloads` | 未完了行数の最小値と最大値を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/pick-waves/waves` | ピッキング指示を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/pick-waves/waves/{wave_id}` | ピッキング指示の明細を照会 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/power-meters/energy-total` | 消費電力量（kWh）の合計を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/power-meters/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/power-meters/low-usage` | 消費電力量（kWh）が上限以下の電力計を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/power-meters/meter-sites` | 設置場所ごとの電力計件数を集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/power-meters/meters` | 電力計を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/power-meters/meters/{meter_id}` | 電力計の詳細を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/presale-quotas/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/presale-quotas/limited-presales` | 予約可能数が指定値以下の予約販売枠を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/presale-quotas/presale-campaigns` | 予約販売枠をキャンペーン別に集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/presale-quotas/presale-capacities` | 予約可能数の最小値と最大値を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/presale-quotas/presales` | 予約販売枠を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/presale-quotas/presales/{presale_id}` | 予約販売枠の明細を照会 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/purchase-orders/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/purchase-orders/ordered-units` | 数量の合計を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/purchase-orders/orders` | 発注を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| POST `/purchase-orders/orders` | 見本の仕入先で発注結果を試算 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/purchase-orders/orders/{order_id}` | 発注の詳細を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/purchase-orders/suppliers` | 仕入先ごとの発注件数を集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/rail-services/delay-range` | 遅延時間（分）の範囲を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/rail-services/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/rail-services/on-time-services` | 遅延時間（分）が上限以下の列車を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/rail-services/rail-lines` | 路線ごとの列車件数を集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/rail-services/trains` | 列車を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/rail-services/trains/{train_id}` | 列車の詳細を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/receipt-inspections/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/receipt-inspections/inspection-defects` | 不良数の最小値と最大値を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/receipt-inspections/inspection-docks` | 入荷検品を荷受口別に集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/receipt-inspections/inspections` | 入荷検品を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/receipt-inspections/inspections/{inspection_id}` | 入荷検品の明細を照会 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/receipt-inspections/low-defect-lots` | 不良数が指定値以下の入荷検品を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/return-grading/appraisals` | 返品査定を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/return-grading/appraisals/{return_id}` | 返品査定の明細を照会 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/return-grading/budget-resales` | 再販価格が指定値以下の返品査定を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/return-grading/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/return-grading/resale-prices` | 再販価格の最小値と最大値を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/return-grading/return-grades` | 返品査定を査定区分別に集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/service-intervals/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/service-intervals/service-interval-range` | 交換までの運転時間の最小値と最大値を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/service-intervals/service-plans` | 定期点検計画を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/service-intervals/service-plans/{plan_id}` | 定期点検計画の明細を照会 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/service-intervals/service-workshops` | 定期点検計画を整備部署別に集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/service-intervals/upcoming-services` | 交換までの運転時間が指定値以下の定期点検計画を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/shelf-replenishment/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/shelf-replenishment/refill-aisles` | 売場補充指示を売場別に集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/shelf-replenishment/refill-volumes` | 補充予定数の最小値と最大値を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/shelf-replenishment/refills` | 売場補充指示を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/shelf-replenishment/refills/{refill_id}` | 売場補充指示の明細を照会 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/shelf-replenishment/small-refills` | 補充予定数が指定値以下の売場補充指示を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/stock-total` | 在庫数の合計を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/store-directory/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/store-directory/seat-capacity` | 座席数の合計を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/store-directory/service-areas` | 市区町村ごとの店舗件数を集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/store-directory/small-stores` | 座席数が上限以下の店舗を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/store-directory/stores` | 店舗を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/store-directory/stores/{store_code}` | 店舗の詳細を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/warehouse-stock/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/warehouse-stock/items` | 商品を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/warehouse-stock/items/{sku}` | 商品の詳細を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/warehouse-stock/low-stock` | 在庫数が上限以下の商品を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/warehouse-stock/stock-total` | 在庫数の合計を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/warehouse-stock/warehouses` | 倉庫ごとの商品件数を集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/warehouses` | 倉庫ごとの商品件数を集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/weather-stations/dry-stations` | 降水量（mm）が上限以下の降水観測を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/weather-stations/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/weather-stations/observations` | 降水観測を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/weather-stations/observations/{station_id}` | 降水観測の詳細を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/weather-stations/rainfall-range` | 降水量（mm）の範囲を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/weather-stations/river-basins` | 流域ごとの降水観測件数を集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/web-assortments/expiring-listings` | 公開日数が指定値以下の掲載枠を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/web-assortments/health` | データベースの稼働状態を確認 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/web-assortments/listing-channels` | 掲載枠を販売チャネル別に集計 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/web-assortments/listing-periods` | 公開日数の最小値と最大値を取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/web-assortments/listings` | 掲載枠を一覧で取得 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
| GET `/web-assortments/listings/{listing_id}` | 掲載枠の明細を照会 | `http.access` [main.py:96](../../../packages/sample_api/src/sample_api/main.py#L96) |
