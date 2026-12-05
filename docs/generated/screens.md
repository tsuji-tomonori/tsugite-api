<!-- task docs:screens で生成 -->

# 画面仕様書

ログイン後の56画面をナビゲーションの分類順に掲載します。URLの末尾の `…` には対象を指定するパスが続きます。操作例にはポータル内のガイドのパスと手順番号、画面定義へのリンクを示します。

## ログイン

未ログイン時はポータルの入口にログイン画面を表示します。社内アカウントでの認証手順は次のとおりです。

| 状態 | 案内 | 操作 |
| --- | --- | --- |
| 継手APIにログイン | 社内アカウントでAPIポータルにログインしてください。 | ログイン |
| 初回パスワードの変更 | 次回から使用するパスワードを設定してください。 | パスワードを設定 |
| 認証アプリの登録 | 認証アプリでQRコードを読み取り、アプリに表示される6桁の確認コードを入力してください。 | 登録してログイン |
| 本人確認 | 認証アプリに表示された6桁のコードを入力してください。 | 確認してログイン |
| 登録の完了 | 認証アプリの確認が済みました。ログインを完了してください。 | ログインを完了 |
| パスワードの再設定 | ユーザー名を入力すると、登録した連絡先に確認コードが届きます。 | 確認コードを送信 |
| 新しいパスワードの設定 | 届いた確認コードと、新しいパスワードを入力してください。 | パスワードを再設定 |

## APIを探す

<a name="screen-catalog"></a>

### APIカタログ　`#/catalog`

- 主操作　条件に合う商品の詳細を開く。
- メニュー　APIカタログ
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/discover/catalog.py) · [描画](../../packages/frontend/src/web_app/components/catalog.py#L22)
- 初期読込　[条件と閲覧権限に合う商品を取得する。](../../packages/frontend/src/web_app/actions/catalog.py#L38)

**関連する操作例**

- ［APIカタログ］の［キーワードで検索］に用途や操作名を入力します。環境を絞る場合は［詳細な検索条件］で［提供環境］を選び、［検索］を押します。 APIを探して利用を申請する・手順1（`#/guide/apply`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/catalog.py)
- 一覧のAPI名を開き、［API仕様］の操作一覧で目的の操作があることを確認します。 APIを探して利用を申請する・手順2（`#/guide/apply`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/catalog.py)

<a name="screen-api/"></a>

### APIの詳細　`#/api/…`

- 主操作　利用対象ごとに、未申請は利用申請、承認待ちは審査状況、承認済みは試行、却下後は再申請へ進む。複数の対象で権限・状態が異なる場合は対象ごとに案内する。提供一覧から来た担当者は商品の編集または公開申請に進む。
- 親画面　`#/catalog`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py) · [描画](../../packages/frontend/src/web_app/components/listing_detail.py#L198)
- 初期読込　[詳細・権限・利用申請を読み込む。](../../packages/frontend/src/web_app/actions/listing_data.py#L74)

**関連する操作例**

- APIの詳細で［利用申請へ進む］を押します。 APIを探して利用を申請する・手順3（`#/guide/apply`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py)
- ［API仕様］の［API操作一覧］で使いたいメソッドとパスを選び、必須パラメータとレスポンスを確認します。 API仕様からリクエストを送る・手順2（`#/guide/invoke`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py)
- 右側の欄で利用環境を確認し、SKUなどの必須項目を入力します。 API仕様からリクエストを送る・手順3（`#/guide/invoke`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py)
- 利用できる認証情報がある場合は［認証して実行］を押します。 API仕様からリクエストを送る・手順4（`#/guide/invoke`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py)
- 認証情報がまだない場合は、同じ欄の［短期認証で呼び出す］を押します。個人APIキーが発行され、そのまま実行されます。 API仕様からリクエストを送る・手順5（`#/guide/invoke`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py)
- 公開範囲を限定するときは下書きで保存し、詳細画面の［公開範囲と承認ルール］を設定してから［公開申請する］を押します。 APIを下書き登録して公開する・手順6（`#/guide/publish`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py)
- ［公開範囲と承認ルール］を開きます。限定公開には［選択した所属だけ］を選び、公開先にチェックを入れます。 公開先を絞る・承認を自動化する・手順1（`#/guide/visibility`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py)
- 自動承認は申請者の部署または役職を指定します。人に判断を任せる場合は委任先の部署を選びます。部署の指定には子孫部署も含まれます。 公開先を絞る・承認を自動化する・手順2（`#/guide/visibility`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py)
- ［公開・承認条件を保存］を押します。 公開先を絞る・承認を自動化する・手順3（`#/guide/visibility`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py)
- ［利用者ごとの操作権限］を開き、人を選んで［権限を表示］を押します。 利用者ごとに参照だけを許可する・手順1（`#/guide/operations`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py)
- ［参照だけを選ぶ］を押し、許可したいメソッドとパスにチェックがあることを確認します。 利用者ごとに参照だけを許可する・手順2（`#/guide/operations`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py)
- ［選んだ操作を保存］を押します。すべて外して保存すると、その人の呼び出しが停止します。 利用者ごとに参照だけを許可する・手順3（`#/guide/operations`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py)
- ［提供するAPI］で対象のAPI名を開き、［内容を編集］を押します。 公開中のAPIの説明や仕様を変更する・手順1（`#/guide/edit`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py)
- 詳細で掲載状態と仕様を確認します。下書きに戻った場合は、［公開申請する］を押します。公開が承認されたら、利用権が終了した利用者に再申請を案内します。 公開中のAPIの説明や仕様を変更する・手順3（`#/guide/edit`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py)

<a name="screen-apply/"></a>

### 利用申請　`#/apply/…`

- 親画面　`#/catalog`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/discover/application.py) · [描画](../../packages/frontend/src/web_app/components/application.py#L19)
- 初期読込　[対象商品の申請条件を読み込む。](../../packages/frontend/src/web_app/pages/discover/application.py#L13)

**関連する操作例**

- 申請画面でプロジェクト、申請対象、環境を選びます。個人で使う場合は［自分だけ］を選びます。 APIを探して利用を申請する・手順4（`#/guide/apply`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/application.py)
- 利用説明を読み、規約がある場合は同意します。テスト実施IDなど指定された項目と利用目的を入力し、［申請する］を押します。 APIを探して利用を申請する・手順5（`#/guide/apply`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/application.py)

<a name="screen-chat"></a>

### チャット　`#/chat`

- メニュー　チャット
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/discover/chat.py) · [描画](../../packages/frontend/src/web_app/pages/discover/chat.py#L11)

<a name="screen-guide"></a>

### 使い方ガイド　`#/guide`

- メニュー　使い方ガイド
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/discover/guide.py) · [描画](../../packages/frontend/src/web_app/pages/discover/guide.py#L11)

<a name="screen-guide/"></a>

### ガイド記事と操作先を組み立てる　`#/guide/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/pages/discover/guide_article.py#L18)
- 親画面　`#/guide`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/discover/guide_article.py) · [描画](../../packages/frontend/src/web_app/pages/discover/guide_article.py#L24)

<a name="screen-home"></a>

### ホーム　`#/home`

- 主操作　本人に許可された作業の入口を選ぶ。兼務者は複数の業務を担当するため、役割別に入口を並べる。
- メニュー　ホーム
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/discover/home.py) · [描画](../../packages/frontend/src/web_app/components/home.py#L8)

## APIを使う

<a name="screen-console"></a>

### APIクライアント　`#/console`

- 主操作　選択した実行モードでリクエストを送る。
- メニュー　APIクライアント
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/consumer/api_client.py) · [描画](../../packages/frontend/src/web_app/components/console.py#L189)
- 初期読込　[利用できる申請と認証情報を読み込む。](../../packages/frontend/src/web_app/actions/console.py#L14)

<a name="screen-console-history"></a>

### 実行履歴　`#/console-history`

- 親画面　`#/console`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/consumer/console_history.py) · [描画](../../packages/frontend/src/web_app/components/request_history.py#L48)
- 初期読込　[利用できる申請と認証情報を読み込む。](../../packages/frontend/src/web_app/actions/console.py#L14)

<a name="screen-console/"></a>

### APIクライアント　`#/console/…`

- 親画面　`#/console`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/consumer/api_client_detail.py) · [描画](../../packages/frontend/src/web_app/components/console.py#L189)
- 初期読込　[利用できる申請と認証情報を読み込む。](../../packages/frontend/src/web_app/actions/console.py#L14)

<a name="screen-dashboard"></a>

### 利用状況　`#/dashboard`

- メニュー　利用状況
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/consumer/dashboard.py) · [描画](../../packages/frontend/src/web_app/components/dashboard.py#L14)
- 初期読込　[件数・時系列・直近ログを並行して取得する。](../../packages/frontend/src/web_app/pages/consumer/dashboard.py#L13)

<a name="screen-keys"></a>

### APIキー　`#/keys`

- メニュー　APIキー
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py) · [描画](../../packages/frontend/src/web_app/components/keys.py#L24)
- 初期読込　[所属・キー・対象商品を読み込む。](../../packages/frontend/src/web_app/pages/consumer/keys.py#L18)

**関連する操作例**

- ［APIキー］で［APIキーを作成］を開き、発行先プロジェクトを選んで［発行条件を確認］を押します。 短期トークン・アプリ・無人ジョブのAPIキーを発行する・手順1（`#/guide/credential`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py)
- 名前と認証方式を選びます。すぐに試すときは［短期Bearer］、ログインした人の権限で使うときは［アプリ（ユーザー委任）］を選びます。無人ジョブでは、管理権限のあるプロジェクトで［システム（無人実行）］を選びます。 短期トークン・アプリ・無人ジョブのAPIキーを発行する・手順2（`#/guide/credential`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py)
- 対象APIと操作、有効期限を選びます。［更新を開始できる経過時間（分）］には発行から何分後に更新できるかを入力します。 短期トークン・アプリ・無人ジョブのAPIキーを発行する・手順3（`#/guide/credential`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py)
- ［APIキーを発行］を押します。表示されたトークンやクライアントシークレットを保管してから表示を閉じます。 短期トークン・アプリ・無人ジョブのAPIキーを発行する・手順4（`#/guide/credential`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py)
- ［APIキー］を開き、［APIキー一覧］で名前と所有者を確認します。 発行済みのAPIキーの方式と利用範囲を確認する・手順1（`#/guide/keys`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py)
- 新しく発行したキーでは、表示された期限に合わせてアクセストークンを取得します。 発行済みのAPIキーの方式と利用範囲を確認する・手順2（`#/guide/keys`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py)
- 固定キー（旧方式）は発行から最長60分使えます。継続して呼び出す場合は［APIキーを作成］で新しいキーを発行してください。 発行済みのAPIキーの方式と利用範囲を確認する・手順3（`#/guide/keys`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py)
- 短期Bearerでは［アクセストークンを取得・更新］を押します。更新開始前は現在の値、更新できる時点を過ぎると新しい値が表示されます。 認証情報を更新・失効する・手順1（`#/guide/rotate`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py)
- アプリ・システムのシークレットは［シークレットを更新］で変更します。確認後、新しい値を保管し、呼び出し元の設定を更新します。 認証情報を更新・失効する・手順2（`#/guide/rotate`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py)
- 利用を終了する場合は、対象を再確認して［APIキーを失効］を押し、確認画面で確定します。 認証情報を更新・失効する・手順3（`#/guide/rotate`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py)

<a name="screen-keys/create"></a>

### APIキーを作成　`#/keys/create`

- 親画面　`#/keys`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/consumer/key_create.py) · [描画](../../packages/frontend/src/web_app/pages/consumer/key_create.py#L22)
- 初期読込　[発行先の表示名を取得する。](../../packages/frontend/src/web_app/pages/consumer/key_create.py#L12)

<a name="screen-logs"></a>

### アクセスログ　`#/logs`

- メニュー　アクセスログ
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/consumer/access_logs.py) · [描画](../../packages/frontend/src/web_app/components/logs.py#L33)
- 初期読込　[閲覧範囲を確認して一覧を読み込む。](../../packages/frontend/src/web_app/actions/logs.py#L51)

**関連する操作例**

- ［アクセスログ］の［検索条件］を開き、期間やHTTPステータスを選びます。［日時指定（UTC）］を選ぶ場合はUTCで入力します。 エラーになった呼び出しをログから調べる・手順1（`#/guide/logs`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/access_logs.py)
- 実行結果にリクエストIDがあれば［照合するリクエストID］に入力します。［条件を適用］を押すと一覧が更新されます。 エラーになった呼び出しをログから調べる・手順2（`#/guide/logs`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/access_logs.py)
- 一覧の記録時刻は端末時刻です。該当行を開くと、開始・応答時刻（端末時刻とUTC）、処理時間、結果、識別子を確認できます。 エラーになった呼び出しをログから調べる・手順3（`#/guide/logs`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/access_logs.py)

<a name="screen-logs/"></a>

### アクセスログ詳細　`#/logs/…`

- 親画面　`#/logs`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/consumer/access_log_detail.py) · [描画](../../packages/frontend/src/web_app/components/logs.py#L110)
- 初期読込　[遷移先のリクエスト一件を読み込む。](../../packages/frontend/src/web_app/actions/logs.py#L78)

## APIを提供する

<a name="screen-inbox"></a>

### 届いた申請　`#/inbox`

利用目的と環境を確認し、チームに届いた申請を判断します。

- メニュー　届いた申請
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/provider/incoming_requests.py) · [描画](../../packages/frontend/src/web_app/components/requests.py#L149)
- 初期読込　[提出済みまたは受信した申請を取得する。](../../packages/frontend/src/web_app/actions/requests.py#L56)

**関連する操作例**

- ［届いた申請］を開き、［承認待ち］の行で申請者、プロジェクト、環境、利用目的・規約への同意・入力された許可IDを確認します。 届いた申請を承認・却下する・手順1（`#/guide/review`） · [画面定義](../../packages/frontend/src/web_app/pages/provider/incoming_requests.py)
- ［承認・却下理由］を入力します。［承認］を押すと次の承認先に届き、最終承認で利用が始まります。［却下］を押した場合は、確認画面で対象のAPIを確かめて却下します。 届いた申請を承認・却下する・手順2（`#/guide/review`） · [画面定義](../../packages/frontend/src/web_app/pages/provider/incoming_requests.py)
- ［利用中］の行で［取消理由］を入力し、［権限を取り消す］を押します。確認画面で対象のAPIを確かめて取り消します。 届いた申請を承認・却下する・手順3（`#/guide/review`） · [画面定義](../../packages/frontend/src/web_app/pages/provider/incoming_requests.py)

<a name="screen-inventory"></a>

### 提供するAPI　`#/inventory`

- 主操作　担当商品の詳細を開く。新規提供に限り登録へ進む。
- メニュー　提供するAPI
- 閲覧権限　[provider](apis/authorization.md#provider)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/provider/inventory.py) · [描画](../../packages/frontend/src/web_app/components/catalog.py#L22)
- 初期読込　[条件と閲覧権限に合う商品を取得する。](../../packages/frontend/src/web_app/actions/catalog.py#L38)
- 見出しの操作　[提供APIの一覧から新規登録に進むボタンを表示する。](../../packages/frontend/src/web_app/pages/provider/inventory.py#L10)

**関連する操作例**

- ［提供するAPI］で［APIを登録］を押します。 APIを下書き登録して公開する・手順1（`#/guide/publish`） · [画面定義](../../packages/frontend/src/web_app/pages/provider/inventory.py)

<a name="screen-edit/"></a>

### 掲載内容を編集　`#/edit/…`

- 親画面　`#/inventory`
- 閲覧権限　[provider](apis/authorization.md#provider)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/provider/api_edit.py) · [描画](../../packages/frontend/src/web_app/components/listing_editor.py#L252)
- 初期読込　[詳細・権限・利用申請を読み込む。](../../packages/frontend/src/web_app/actions/listing_data.py#L74)

<a name="screen-register"></a>

### APIを登録　`#/register`

- 親画面　`#/inventory`
- 閲覧権限　[provider](apis/authorization.md#provider)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/provider/api_register.py) · [描画](../../packages/frontend/src/web_app/components/listing_editor.py#L252)
- 初期読込　[編集で選択できる部署とプロジェクトを取得する。](../../packages/frontend/src/web_app/actions/listing_editor.py#L168)

**関連する操作例**

- API名と用途を入力します。 APIを下書き登録して公開する・手順2（`#/guide/publish`） · [画面定義](../../packages/frontend/src/web_app/pages/provider/api_register.py)
- ［API識別名］には、呼び出しURLに使う一意な名前（例：stock-lookup）を入力します。 APIを下書き登録して公開する・手順3（`#/guide/publish`） · [画面定義](../../packages/frontend/src/web_app/pages/provider/api_register.py)
- 基本版（検証）・準本番・本番から提供する接続先を選び、環境別の説明、規約、申請項目、承認順を設定します。 APIを下書き登録して公開する・手順4（`#/guide/publish`） · [画面定義](../../packages/frontend/src/web_app/pages/provider/api_register.py)
- OpenAPI 3.0・3.1・3.2のYAMLまたはJSON（500KB以内）を選びます。JSONはYAMLに変換されます。指摘された項目を修正し、検証結果を確認します。変更内容を記入し、［保存して公開申請］または［下書きを保存］を押します。 APIを下書き登録して公開する・手順5（`#/guide/publish`） · [画面定義](../../packages/frontend/src/web_app/pages/provider/api_register.py)
- 名称、説明、接続先、仕様を編集します。［変更の影響を確認］で再申請が必要な範囲を確認してから［変更を保存］を押します。 公開中のAPIの説明や仕様を変更する・手順2（`#/guide/edit`） · [画面定義](../../packages/frontend/src/web_app/pages/provider/api_register.py)

<a name="screen-version-retirement/"></a>

### 旧版の提供終了を予約　`#/version-retirement/…`

- 親画面　`#/inventory`
- 閲覧権限　[provider](apis/authorization.md#provider)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/provider/version_retirement.py) · [描画](../../packages/frontend/src/web_app/components/version_retirement.py#L36)
- 初期読込　[対象商品の現在の版と終了予定を取得する。](../../packages/frontend/src/web_app/components/version_retirement.py#L13)

## タスク

<a name="screen-inquiries"></a>

### 問い合わせ　`#/inquiries`

- メニュー　問い合わせ
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/tasks/inquiries.py) · [描画](../../packages/frontend/src/web_app/components/inquiries.py#L15)
- 初期読込　[表示中の問い合わせ一覧を取得する。](../../packages/frontend/src/web_app/actions/inquiries.py#L38)

<a name="screen-inquiries/create"></a>

### 新しい問い合わせ　`#/inquiries/create`

- 親画面　`#/inquiries`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/tasks/inquiry_create.py) · [描画](../../packages/frontend/src/web_app/pages/tasks/inquiry_create.py#L10)

<a name="screen-mine"></a>

### 自分の申請　`#/mine`

利用申請のステータスと承認経路を確認できます。

- メニュー　自分の申請
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/tasks/my_requests.py) · [描画](../../packages/frontend/src/web_app/components/requests.py#L27)
- 初期読込　[提出済みまたは受信した申請を取得する。](../../packages/frontend/src/web_app/actions/requests.py#L56)

**関連する操作例**

- 対象のAPIと環境を探し、ステータス欄で現在の段階と担当を確認します。 申請の結果を確認する・取り下げる・手順1（`#/guide/status`） · [画面定義](../../packages/frontend/src/web_app/pages/tasks/my_requests.py)
- ［承認経路］を開くと、申請時の順番に沿って、各段階の担当・状態・判断理由を確認できます。 申請の結果を確認する・取り下げる・手順2（`#/guide/status`） · [画面定義](../../packages/frontend/src/web_app/pages/tasks/my_requests.py)
- ［利用中］なら［APIを開く］で詳細に移ります。［却下］なら判断理由を確認します。 申請の結果を確認する・取り下げる・手順3（`#/guide/status`） · [画面定義](../../packages/frontend/src/web_app/pages/tasks/my_requests.py)
- 承認待ちの行で［取下げ理由］を入力し、［申請を取り下げる］を押します。確認画面で対象のAPIを確かめて取り下げます。 申請の結果を確認する・取り下げる・手順4（`#/guide/status`） · [画面定義](../../packages/frontend/src/web_app/pages/tasks/my_requests.py)
- ［自分の申請］の［利用中］の行から［APIを開く］を押します。 API仕様からリクエストを送る・手順1（`#/guide/invoke`） · [画面定義](../../packages/frontend/src/web_app/pages/tasks/my_requests.py)

<a name="screen-notifications"></a>

### 通知　`#/notifications`

- メニュー　通知
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/tasks/notifications.py) · [描画](../../packages/frontend/src/web_app/components/notifications.py#L41)
- 初期読込　[通知先と受信一覧を読み込む。](../../packages/frontend/src/web_app/pages/tasks/notifications.py#L13)

**関連する操作例**

- ［通知］→［利用者に通知を送る］を開きます。 利用プロジェクトへお知らせを送る・手順1（`#/guide/notice`） · [画面定義](../../packages/frontend/src/web_app/pages/tasks/notifications.py)
- 送信先を確認し、件名と本文を入力して［通知を送信］を押します。 利用プロジェクトへお知らせを送る・手順2（`#/guide/notice`） · [画面定義](../../packages/frontend/src/web_app/pages/tasks/notifications.py)

<a name="screen-notifications/create"></a>

### 利用者に通知を送る　`#/notifications/create`

- 親画面　`#/notifications`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/tasks/notice_create.py) · [描画](../../packages/frontend/src/web_app/components/notifications.py#L80)
- 初期読込　[管理できる申請を取得する。](../../packages/frontend/src/web_app/actions/management_targets.py#L18)

<a name="screen-tasks"></a>

### タスクボード　`#/tasks`

- メニュー　自分の対応待ち
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/tasks/task_board.py) · [描画](../../packages/frontend/src/web_app/components/task_board.py#L144)
- 初期読込　[閲覧者に許可された申請と問い合わせを一緒に取得する。](../../packages/frontend/src/web_app/actions/task_board.py#L14)

<a name="screen-tasks/"></a>

### タスク詳細　`#/tasks/…`

- 主操作　現在の段階で担当する操作を選ぶ。承認と却下では結果が異なるため、却下時は理由と対象を確認する。
- 親画面　`#/tasks`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/tasks/task_detail.py) · [描画](../../packages/frontend/src/web_app/components/task_board.py#L111)
- 初期読込　[直接開いたタスクを現在の閲覧権限で取得する。](../../packages/frontend/src/web_app/actions/task_board.py#L34)

## 組織・管理

<a name="screen-alerts"></a>

### アラート　`#/alerts`

- メニュー　アラート
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/alerts.py) · [描画](../../packages/frontend/src/web_app/components/alerts.py#L41)
- 初期読込　[設定可能な対象と現在のルールを読み込む。](../../packages/frontend/src/web_app/pages/organization/alerts.py#L13)

**関連する操作例**

- ［アラート］の［利用件数のアラートを設定］を開き、対象の利用申請と集計期間を選び、［しきい値（件）］を入力します。 呼び出し回数が上限に達したら通知する・手順1（`#/guide/alerts`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/alerts.py)
- 通知だけなら［通知する］を選びます。次の集計期間まで呼び出しを止めるには［通知し、次の期間まで停止］を選びます。 呼び出し回数が上限に達したら通知する・手順2（`#/guide/alerts`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/alerts.py)
- ［ルールを保存］を押します。保存時にカウンターがリセットされます。 呼び出し回数が上限に達したら通知する・手順3（`#/guide/alerts`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/alerts.py)

<a name="screen-alerts/create"></a>

### 利用件数のアラートを設定　`#/alerts/create`

- 親画面　`#/alerts`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/alert_create.py) · [描画](../../packages/frontend/src/web_app/components/alerts.py#L65)
- 初期読込　[管理できる申請を取得する。](../../packages/frontend/src/web_app/actions/management_targets.py#L18)

<a name="screen-attributes/"></a>

### 属性値の画面を定義する　`#/attributes/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L22)
- メニュー　[閲覧者に応じて項目を生成](../../packages/frontend/src/web_app/actions/workspace.py#L31)
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/attributes.py) · [描画](../../packages/frontend/src/web_app/components/workspace.py#L118)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L40)

<a name="screen-audit"></a>

### 業務操作履歴　`#/audit`

- メニュー　業務操作履歴
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/operation_history.py) · [描画](../../packages/frontend/src/web_app/components/audit.py#L35)
- 初期読込　[現在のページの操作履歴を取得する。](../../packages/frontend/src/web_app/pages/organization/operation_history.py#L11)

**関連する操作例**

- ［業務操作履歴］の［検索条件］を開き、［操作］で［承認］や［掲載内容変更］などを選んで［絞り込む］を押します。 誰が承認・変更したかを業務操作履歴で確認する・手順1（`#/guide/audit`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/operation_history.py)
- 特定の呼び出しを追う場合は、実行結果のリクエストIDも入力します。 誰が承認・変更したかを業務操作履歴で確認する・手順2（`#/guide/audit`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/operation_history.py)
- 一覧の記録時刻（端末時刻）、操作した人、対象のAPIと環境を確認します。検索条件に合う履歴を保存するには［ダウンロード］を押します。 誰が承認・変更したかを業務操作履歴で確認する・手順3（`#/guide/audit`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/operation_history.py)

<a name="screen-audit-logs"></a>

### 監査履歴　`#/audit-logs`

- メニュー　監査履歴
- 閲覧権限　[audit](apis/authorization.md#audit)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/audit_logs.py) · [描画](../../packages/frontend/src/web_app/pages/organization/audit_logs.py#L11)
- 初期読込　[閲覧範囲を確認して一覧を読み込む。](../../packages/frontend/src/web_app/actions/logs.py#L51)

<a name="screen-audit-logs/"></a>

### 監査履歴詳細　`#/audit-logs/…`

- 親画面　`#/audit-logs`
- 閲覧権限　[audit](apis/authorization.md#audit)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/audit_log_detail.py) · [描画](../../packages/frontend/src/web_app/components/logs.py#L110)
- 初期読込　[遷移先のリクエスト一件を読み込む。](../../packages/frontend/src/web_app/actions/logs.py#L78)

<a name="screen-catalog-interest"></a>

### 商品利用状況　`#/catalog-interest`

- メニュー　商品利用状況
- 閲覧権限　[interest](apis/authorization.md#interest)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/catalog_interest.py) · [描画](../../packages/frontend/src/web_app/components/catalog_interest.py#L47)
- 初期読込　[商品利用状況を初期条件で表示する。](../../packages/frontend/src/web_app/components/catalog_interest.py#L37)

<a name="screen-departments"></a>

### 部署　`#/departments`

- メニュー　部署
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/departments.py) · [描画](../../packages/frontend/src/web_app/pages/organization/departments.py#L11)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L40)

<a name="screen-departments/"></a>

### 部署詳細画面の部品とルートを定義する　`#/departments/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L22)
- 親画面　`#/departments`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/department_detail.py) · [描画](../../packages/frontend/src/web_app/components/workspace.py#L118)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L40)

<a name="screen-departments/create"></a>

### 部署の作成画面を組み立てる　`#/departments/create`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L22)
- 親画面　`#/departments`
- 閲覧権限　[admin](apis/authorization.md#admin)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/department_create.py) · [描画](../../packages/frontend/src/web_app/components/workspace.py#L118)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L40)

<a name="screen-departments/edit/"></a>

### 部署の編集画面を組み立てる　`#/departments/edit/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L22)
- 親画面　`#/departments`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/department_edit.py) · [描画](../../packages/frontend/src/web_app/pages/organization/department_edit.py#L11)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L40)

<a name="screen-departments/member/"></a>

### 部署の所属設定画面を組み立てる　`#/departments/member/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L22)
- 親画面　`#/departments`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/department_membership.py) · [描画](../../packages/frontend/src/web_app/pages/organization/department_membership.py#L11)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L40)

<a name="screen-departments/monitor/"></a>

### 部署のモニタリング画面を組み立てる　`#/departments/monitor/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L22)
- 親画面　`#/departments`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/department_monitor.py) · [描画](../../packages/frontend/src/web_app/pages/organization/department_monitor.py#L11)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L40)

<a name="screen-workspace"></a>

### 部署一覧　`#/workspace`

- 親画面　`#/departments`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py) · [描画](../../packages/frontend/src/web_app/components/workspace.py#L118)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L40)

**関連する操作例**

- ［部署一覧］で［部署を作成］を押します。 部署を作り、メンバーとリーダーを割り当てる・手順1（`#/guide/organization`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py)
- 作成画面で名称と識別子を入力します。親部署がある場合は選んでから［保存］を押します。プロジェクトは［プロジェクト］から作成します。 部署を作り、メンバーとリーダーを割り当てる・手順2（`#/guide/organization`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py)
- 詳細で［メンバーを追加］を開きます。候補に人が見当たらないときは［登録ユーザーを読み込む］を押します。 部署を作り、メンバーとリーダーを割り当てる・手順3（`#/guide/organization`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py)
- ユーザー、役職、管理権限を選び、［所属を保存］を押します。兼務なら所属先ごとに保存します。 部署を作り、メンバーとリーダーを割り当てる・手順4（`#/guide/organization`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py)
- ［部署］または［プロジェクト］の一覧から名称を開き、［アクセストークンの上限を設定］を押します。 部署やプロジェクトのトークン有効期限を制限する・手順1（`#/guide/limits`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py)
- ［上位設定の上限］を確認し、［この範囲の上限（分）］に上限以下の分数を入力します。上位設定を継承する場合は空欄にします。 部署やプロジェクトのトークン有効期限を制限する・手順2（`#/guide/limits`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py)
- ［有効期限の上限を保存］を押します。 部署やプロジェクトのトークン有効期限を制限する・手順3（`#/guide/limits`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py)
- ［部署］または［プロジェクト］から名称を開きます。［モニタリング］で対象者と利用件数を確認し、［詳細に戻る］を押します。 部署・プロジェクト単位で利用を停止・再開する・手順1（`#/guide/suspend`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py)
- ［利用を停止］を押し、確認画面で対象を照合して確定します。 部署・プロジェクト単位で利用を停止・再開する・手順2（`#/guide/suspend`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py)
- 再開する場合は同じ対象の［利用を再開］を押して確定します。 部署・プロジェクト単位で利用を停止・再開する・手順3（`#/guide/suspend`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py)

<a name="screen-managed-grants"></a>

### 利用権限の管理　`#/managed-grants`

提供するAPIと担当組織で利用中の権限を確認し、理由を記録して取り消せます。

- メニュー　利用権限の管理
- 閲覧権限　[manage_grants](apis/authorization.md#manage_grants)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/managed_grants.py) · [描画](../../packages/frontend/src/web_app/components/managed_grants.py#L21)
- 初期読込　[現在の所属で取り消せる承認済み利用権を取得する。](../../packages/frontend/src/web_app/components/managed_grants.py#L16)

<a name="screen-members"></a>

### ユーザー管理　`#/members`

- 主操作　対象者を検索して詳細を開く。
- メニュー　ユーザー管理
- 閲覧権限　[admin](apis/authorization.md#admin)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/members.py) · [描画](../../packages/frontend/src/web_app/components/members.py#L45)
- 初期読込　[管理者向けの利用者一覧を取得する。](../../packages/frontend/src/web_app/pages/organization/members.py#L14)

**関連する操作例**

- ［ユーザー管理］で［ユーザーを追加］を開き、ユーザー名として使うメールアドレスと氏名を入力します。 ユーザーを招待してログインできるようにする・手順1（`#/guide/member`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/members.py)
- 所属プロジェクトを選び、［追加する］を押します。 ユーザーを招待してログインできるようにする・手順2（`#/guide/member`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/members.py)
- ［登録ユーザー］で追加したアドレスと所属を確認します。 ユーザーを招待してログインできるようにする・手順3（`#/guide/member`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/members.py)

<a name="screen-member-profile/"></a>

### 利用者のプロフィール　`#/member-profile/…`

- 親画面　`#/members`
- 閲覧権限　[admin](apis/authorization.md#admin)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/member_profile.py) · [描画](../../packages/frontend/src/web_app/components/profile.py#L17)
- 初期読込　[対象者のプロフィールを取得する。](../../packages/frontend/src/web_app/actions/profile.py#L19)

<a name="screen-members/create"></a>

### ユーザーを追加　`#/members/create`

- 親画面　`#/members`
- 閲覧権限　[admin](apis/authorization.md#admin)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/member_invite.py) · [描画](../../packages/frontend/src/web_app/pages/organization/member_invite.py#L15)
- 初期読込　[招待時に選択できる所属先を取得する。](../../packages/frontend/src/web_app/pages/organization/member_invite.py#L10)

<a name="screen-members/manage/"></a>

### ユーザーの管理　`#/members/manage/…`

- 主操作　対象者の権限を確認して変更する。権限と在籍状態の変更は別々に確認する。
- 親画面　`#/members`
- 閲覧権限　[admin](apis/authorization.md#admin)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/member_management.py) · [描画](../../packages/frontend/src/web_app/components/members.py#L109)
- 初期読込　[詳細を開くたびに対象と管理者権限を再確認する。](../../packages/frontend/src/web_app/pages/organization/member_management.py#L12)

**関連する操作例**

- 対象の［権限・アカウントの詳細］を開き、［管理者権限を付与］を押します。担当を外すときは［管理者権限を剥奪］を押します。 ユーザーを招待してログインできるようにする・手順4（`#/guide/member`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/member_management.py)

<a name="screen-metadata"></a>

### 属性一覧　`#/metadata`

- メニュー　属性一覧
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/metadata.py) · [描画](../../packages/frontend/src/web_app/components/metadata.py#L19)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L40)

<a name="screen-metadata/"></a>

### メタデータ項目の設定　`#/metadata/…`

- 親画面　`#/metadata`
- 閲覧権限　[admin](apis/authorization.md#admin)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/metadata_editor.py) · [描画](../../packages/frontend/src/web_app/components/metadata.py#L106)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L40)

<a name="screen-metrics"></a>

### メトリクス　`#/metrics`

- メニュー　メトリクス
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/metrics.py) · [描画](../../packages/frontend/src/web_app/components/metrics.py#L27)
- 初期読込　[指定期間の時系列を取得する。](../../packages/frontend/src/web_app/pages/organization/metrics.py#L14)

**関連する操作例**

- ［メトリクス］の［検索条件］を開き、期間、対象API、表示指標、集計間隔を選び、［条件を適用］を押します。 呼び出し結果から調べる時間帯を選び、ログを確認する・手順1（`#/guide/metrics`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/metrics.py)
- エラーが最も多い時間帯（エラーがないときは最大応答時間の時間帯）の［この時間帯のログを開く］を押します。別の時間帯はグラフの棒を選ぶか、［データを表で確認］を開き、該当行の［ログを見る］を押します。 呼び出し結果から調べる時間帯を選び、ログを確認する・手順2（`#/guide/metrics`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/metrics.py)

<a name="screen-profile"></a>

### 自分のプロフィール　`#/profile`

- メニュー　自分のプロフィール
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/profile.py) · [描画](../../packages/frontend/src/web_app/components/profile.py#L17)
- 初期読込　[対象者のプロフィールを取得する。](../../packages/frontend/src/web_app/actions/profile.py#L19)

<a name="screen-projects"></a>

### プロジェクト　`#/projects`

- メニュー　プロジェクト
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/projects.py) · [描画](../../packages/frontend/src/web_app/pages/organization/projects.py#L11)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L40)

<a name="screen-projects/"></a>

### プロジェクト詳細画面の部品とルートを定義する　`#/projects/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L22)
- 親画面　`#/projects`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/project_detail.py) · [描画](../../packages/frontend/src/web_app/components/workspace.py#L118)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L40)

<a name="screen-projects/create"></a>

### プロジェクトの作成画面を組み立てる　`#/projects/create`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L22)
- 親画面　`#/projects`
- 閲覧権限　[admin](apis/authorization.md#admin)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/project_create.py) · [描画](../../packages/frontend/src/web_app/components/workspace.py#L118)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L40)

<a name="screen-projects/edit/"></a>

### プロジェクトの編集画面を組み立てる　`#/projects/edit/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L22)
- 親画面　`#/projects`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/project_edit.py) · [描画](../../packages/frontend/src/web_app/pages/organization/project_edit.py#L11)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L40)

<a name="screen-projects/member/"></a>

### プロジェクトの所属設定画面を組み立てる　`#/projects/member/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L22)
- 親画面　`#/projects`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/project_membership.py) · [描画](../../packages/frontend/src/web_app/pages/organization/project_membership.py#L11)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L40)

<a name="screen-projects/monitor/"></a>

### プロジェクトのモニタリング画面を組み立てる　`#/projects/monitor/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L22)
- 親画面　`#/projects`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/project_monitor.py) · [描画](../../packages/frontend/src/web_app/pages/organization/project_monitor.py#L11)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L40)
