<!-- task docs:screens で生成 -->

# 画面仕様書

ログイン後の58画面をナビゲーションの分類順に掲載します。URLの末尾の `…` には対象を指定するパスが続きます。操作例にはポータル内のガイドのパスと手順番号、画面定義へのリンクを示します。

## フロントエンドのソースの読み方

1. [配信HTML](../../packages/frontend/public/index.html) が `/vendor/pyscript/core.js` を読み込み、`/pyscript.json` を使って [Pythonの入口](../../packages/frontend/src/web_app/app.py)（配信時は `/app.py`）を起動します。入口はファイル末尾から読みます。
2. [初回描画](../../packages/frontend/src/web_app/runtime/portal_ui.py#L103)でアプリをマウントし、起動処理が設定と利用者を復元します。[共通レイアウト](../../packages/frontend/src/web_app/runtime/portal_shell.py#L143)が画面の描画関数を呼びます。
3. 各画面の「画面定義」で描画関数と初期読込関数を確認します。[URLに応じた読込](../../packages/frontend/src/web_app/routing/portal_navigation.py#L123)から初期値を、描画部品のフォームやボタンから[操作完了時の再描画](../../packages/frontend/src/web_app/runtime/portal_ui.py#L151)をたどれます。

ビルドは [CI設定](../../.github/workflows/main-quality.yml) の `uv run --locked --all-packages python packages/tools/packaging/build_frontend.py` です。[ビルド処理](../../packages/tools/packaging/build_frontend.py#L172)が公開ファイル、Pythonソース、CSSとブラウザ用Python実行環境を `packages/frontend/dist` に集めます。

各画面の表は入力欄ID・URL・APIクライアントの応答・その他の代入式から、ブラウザの共有辞書 `ctx` のキーと、その値を描く部品へ順に読めます。入れ子の更新は最上位のキーにまとめます。「代入」と部品名から根拠の行を開けます。APIのHTTPメソッドとパスは[画面とAPIの対応表](apis/screen-usage.md)を参照してください。

画面の登録、初期読込、イベントから静的にたどれる候補を掲載しています。権限や入力によって実行経路は変わります。「描画処理で参照」は表示条件などの読み取り、「未特定」は静的に結び付けられなかった箇所です。入力を直接APIに送るだけの操作には `ctx` の行はありません。

**起動・共通レイアウトの値**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `pending` [代入](../../packages/frontend/src/web_app/app.py#L40)<br>`応答 apis.messages.unread().actionable` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L163) | `actionable` | [components.portal_menu.shortcuts](../../packages/frontend/src/web_app/components/portal_menu.py#L101)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L200) |
| `bool(event.currentTarget.open)` [代入](../../packages/frontend/src/web_app/runtime/portal_shell.py#L95) | `all_menu` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L266) |
| `状態 api_list_origin、状態 loaded_hash` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L213) | `api_list_origin` | [components.list_return.list_return](../../packages/frontend/src/web_app/components/list_return.py#L53)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L137) |
| `count` [代入](../../packages/frontend/src/web_app/app.py#L40)<br>`応答 apis.messages.unread().unread` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L162) | `badge` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L200) |
| `(detail, args)` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L341) | `board` | 描画処理で参照　[components.list_return.list_return](../../packages/frontend/src/web_app/components/list_return.py#L16) |
| `状態 loaded_hash` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L202)<br>`catalog_origin` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L208) | `catalog_detail_origin` | 表示先未特定 |
| `応答 apis.session.config()` [代入](../../packages/frontend/src/web_app/app.py#L62)<br>`状態 config` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L44) | `config` | 描画処理で参照　[components.login.login_panel](../../packages/frontend/src/web_app/components/login.py#L16)<br>[components.login_views.portal_form](../../packages/frontend/src/web_app/components/login_views.py#L117)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L242) |
| `{'params': dict(handoff.params), 'from_specification': True}` [代入](../../packages/frontend/src/web_app/runtime/console_path.py#L80) | `console_draft` | 表示先未特定 |
| `console_path` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L129) | `console_path_pending` | 表示先未特定 |
| `状態 api_list_origin、状態 loaded_hash` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L238) | `directory_origin` | [components.list_return.list_return](../../packages/frontend/src/web_app/components/list_return.py#L53) |
| `''` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L101) | `env` | 表示先未特定 |
| `True` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`False` [代入](../../packages/frontend/src/web_app/runtime/portal_shell.py#L35) | `error` | 描画処理で参照　[runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L48) |
| `応答 apis.organization.profile().display_name、応答 apis.organization.profile().full_name、応答 apis.organization.profile().subject` [代入](../../packages/frontend/src/web_app/actions/profile.py#L18) | `header_name` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230) |
| `True` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L336)<br>`True` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L26) | `keep_form` | 表示先未特定 |
| `URL location.hash` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L239) | `loaded_hash` | 表示先未特定 |
| `状態 config` [代入](../../packages/frontend/src/web_app/components/login_views.py#L117) | `login_flow` | [components.login_views.auth_progress](../../packages/frontend/src/web_app/components/login_views.py#L63)<br>[components.login_views.portal_form](../../packages/frontend/src/web_app/components/login_views.py#L151)<br>[components.login_views.registration_codes](../../packages/frontend/src/web_app/components/login_views.py#L82) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.list_return.list_return](../../packages/frontend/src/web_app/components/list_return.py#L53)<br>[components.portal_menu.shortcuts](../../packages/frontend/src/web_app/components/portal_menu.py#L91)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`'パスワードを再設定しました。新しいパスワードでログインしてください。'` [代入](../../packages/frontend/src/web_app/components/login_views.py#L145)<br>`''` [代入](../../packages/frontend/src/web_app/runtime/portal_shell.py#L35) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `show_section` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L103)<br>`opened` [代入](../../packages/frontend/src/web_app/runtime/portal_shell.py#L61) | `nav_open` | 描画処理で参照　[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L164) |
| `'group'` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L117)<br>`'heading'` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L119) | `navigation_focus` | 表示先未特定 |
| `generation` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L126) | `navigation_read_generation` | 表示先未特定 |
| `1` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L101) | `page` | 表示先未特定 |
| `query or ''` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L101)<br>`入力 global-query` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L101) | `query` | 表示先未特定 |
| この経路で代入未特定 | `registration_origin` | [components.list_return.list_return](../../packages/frontend/src/web_app/components/list_return.py#L53) |
| `True` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L117)<br>`False` [代入](../../packages/frontend/src/web_app/runtime/portal_shell.py#L111) | `section_open` | 描画処理で参照　[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L271) |
| `12` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L101) | `size` | 表示先未特定 |
| `''` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L101) | `tag` | 表示先未特定 |
| この経路で代入未特定 | `ticket_origin` | 描画処理で参照　[components.list_return.list_return](../../packages/frontend/src/web_app/components/list_return.py#L20) |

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

**ログイン画面の値**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `応答 apis.session.config()` [代入](../../packages/frontend/src/web_app/app.py#L62) | `config` | 描画処理で参照　[components.login.login_panel](../../packages/frontend/src/web_app/components/login.py#L16)<br>[components.login_views.portal_form](../../packages/frontend/src/web_app/components/login_views.py#L117)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L242) |
| `応答 apis.organization.profile().display_name、応答 apis.organization.profile().full_name、応答 apis.organization.profile().subject` [代入](../../packages/frontend/src/web_app/actions/profile.py#L18) | `header_name` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230) |
| `状態 config` [代入](../../packages/frontend/src/web_app/components/login_views.py#L117) | `login_flow` | [components.login_views.auth_progress](../../packages/frontend/src/web_app/components/login_views.py#L63)<br>[components.login_views.portal_form](../../packages/frontend/src/web_app/components/login_views.py#L151)<br>[components.login_views.registration_codes](../../packages/frontend/src/web_app/components/login_views.py#L82) |
| `応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`'パスワードを再設定しました。新しいパスワードでログインしてください。'` [代入](../../packages/frontend/src/web_app/components/login_views.py#L145) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |

## APIを探す

<a name="screen-catalog"></a>

### APIカタログ　`#/catalog`

- 主操作　条件に合う商品の詳細を開く。
- メニュー　APIカタログ
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/discover/catalog.py) · [描画](../../packages/frontend/src/web_app/components/catalog.py#L99)
- 初期読込　[条件と閲覧権限に合う商品を取得する。](../../packages/frontend/src/web_app/actions/catalog.py#L74)
- 見出しの操作　[閲覧できる利用者を、実際の絞り込みを示すガイドに案内する。](../../packages/frontend/src/web_app/components/catalog.py#L93)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `[]` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L89)<br>`応答 apis.products.catalog().available_tags` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L94) | `available_tags` | [components.catalog.search_facets](../../packages/frontend/src/web_app/components/catalog.py#L38)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72) |
| `page` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L89) | `catalog_load_failed` | 描画処理で参照　[components.catalog.catalog_results](../../packages/frontend/src/web_app/components/catalog.py#L109) |
| `expanded` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L69) | `catalog_retry_filters` | 表示先未特定 |
| `{}` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L89)<br>`応答 apis.products.catalog().statuses` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L93) | `catalog_status` | [components.catalog.use_badges](../../packages/frontend/src/web_app/components/catalog.py#L88) |
| `''` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L47)<br>`入力 filter-env` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L22)<br>`URL location.hash.environment` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L81) | `env` | [components.catalog.search_facets](../../packages/frontend/src/web_app/components/catalog.py#L26)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72) |
| `InventorySelection('api/' + asset_id, listing)` [代入](../../packages/frontend/src/web_app/routing/inventory_selection.py#L93) | `inventory_target` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `'heading'` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L71) | `navigation_focus` | 表示先未特定 |
| `応答 apis.products.catalog().page` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L97)<br>`n` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L55)<br>`URL location.hash.page` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L83) | `page` | [components.catalog.catalog_results](../../packages/frontend/src/web_app/components/catalog.py#L232)<br>[components.pagination.pagination](../../packages/frontend/src/web_app/components/pagination.py#L54) |
| `''` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L47)<br>`入力 search` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L22)<br>`URL location.hash.q` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L79) | `query` | [components.catalog.search_fields](../../packages/frontend/src/web_app/components/catalog.py#L48)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72) |
| `[]` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L89)<br>`応答 apis.products.catalog().items` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L95) | `rows` | [components.catalog.asset_icon](../../packages/frontend/src/web_app/components/catalog.py#L79)<br>[components.catalog.catalog_results](../../packages/frontend/src/web_app/components/catalog.py#L198) |
| `入力 catalog-size` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L39)<br>`応答 apis.products.catalog().page_size` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L98)<br>`URL location.hash.size` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L80) | `size` | [components.catalog.catalog_results](../../packages/frontend/src/web_app/components/catalog.py#L137)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.pagination.pagination](../../packages/frontend/src/web_app/components/pagination.py#L54) |
| `''` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L47)<br>`入力 filter-tag` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L22)<br>`URL location.hash.tag` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L82) | `tag` | [components.catalog.search_facets](../../packages/frontend/src/web_app/components/catalog.py#L38)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72) |
| `0` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L89)<br>`応答 apis.products.catalog().total` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L96) | `total` | [components.catalog.catalog_results](../../packages/frontend/src/web_app/components/catalog.py#L117)<br>[components.pagination.pagination](../../packages/frontend/src/web_app/components/pagination.py#L54) |

**関連する操作例**

- ［APIカタログ］の［キーワードで検索］に用途や操作名を入力します。［提供環境］や［タグ］を選び、［検索］を押します。狭い画面では［詳細な検索条件］を開いて選びます。 APIを探して利用を申請する・手順1（`#/guide/apply`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/catalog.py) · [`test_publish_and_apply_from_product_page`](../../tests/e2e/browser/test_product_publication.py)
- 一覧のAPI名を開き、［API仕様］の操作一覧で目的の操作があることを確認します。 APIを探して利用を申請する・手順2（`#/guide/apply`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/catalog.py) · [`test_publish_and_apply_from_product_page`](../../tests/e2e/browser/test_product_publication.py)

<a name="screen-api/"></a>

### APIの詳細　`#/api/…`

- 主操作　利用対象ごとに、未申請は利用申請、承認待ちは審査状況、承認済みは試行、却下後は再申請へ進む。複数の対象で権限・状態が異なる場合は対象ごとに案内する。提供一覧から来た担当者は商品の編集または公開申請に進む。
- 親画面　`#/catalog`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py) · [描画](../../packages/frontend/src/web_app/components/listing_detail.py#L302)
- 初期読込　[詳細・権限・利用申請を読み込む。](../../packages/frontend/src/web_app/actions/listing_data.py#L86)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 api_list_origin、状態 loaded_hash` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L213) | `api_list_origin` | [runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L137) |
| `状態 detail` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L74)<br>`入力 'publication-node-' + asset['id']、入力 field_id、応答 apis.products.asset().spec、状態 detail` [代入](../../packages/frontend/src/web_app/actions/publication_receipt.py#L32) | `board` | 表示先未特定 |
| この経路で代入未特定 | `busy` | 描画処理で参照　[components.listing_detail.api_stop_dialog.cancel](../../packages/frontend/src/web_app/components/listing_detail.py#L368)<br>[components.listing_detail.api_stop_dialog.show](../../packages/frontend/src/web_app/components/listing_detail.py#L362)<br>[components.listing_detail.api_stop_dialog.submit](../../packages/frontend/src/web_app/components/listing_detail.py#L373)<br>[components.listing_detail.version_delete_dialog.cancel](../../packages/frontend/src/web_app/components/listing_detail.py#L210)<br>[components.listing_detail.version_delete_dialog.show](../../packages/frontend/src/web_app/components/listing_detail.py#L205)<br>[components.listing_detail.version_delete_dialog.submit](../../packages/frontend/src/web_app/components/listing_detail.py#L215) |
| `状態 loaded_hash` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L202)<br>`catalog_origin` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L208) | `catalog_detail_origin` | 描画処理で参照　[components.listing_detail.detail_page](../../packages/frontend/src/web_app/components/listing_detail.py#L325) |
| `応答 apis.products.catalog().items` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L142) | `catalog_detail_rows` | 表示先未特定 |
| `応答 apis.access.limits()、状態 detail、状態 me` [代入](../../packages/frontend/src/web_app/components/credential_views.py#L146) | `credential_limit` | [components.credential_views.limit_view](../../packages/frontend/src/web_app/components/credential_views.py#L167)<br>[components.credential_views.number](../../packages/frontend/src/web_app/components/credential_views.py#L58) |
| `None` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L88)<br>`応答 apis.products.asset()` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L108) | `detail` | [components.api_docs.option_list](../../packages/frontend/src/web_app/components/api_docs.py#L271)<br>[components.api_docs.view](../../packages/frontend/src/web_app/components/api_docs.py#L721)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L61)<br>[components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38)<br>[components.credential_views.number](../../packages/frontend/src/web_app/components/credential_views.py#L57)<br>[components.listing_detail.api_stop_dialog](../../packages/frontend/src/web_app/components/listing_detail.py#L384)<br>[components.listing_detail.detail_body](../../packages/frontend/src/web_app/components/listing_detail.py#L445)<br>[components.listing_detail.detail_page](../../packages/frontend/src/web_app/components/listing_detail.py#L329)<br>[components.listing_detail.docs_actions](../../packages/frontend/src/web_app/components/listing_detail.py#L261)<br>[components.listing_detail.draft_publication_preview](../../packages/frontend/src/web_app/components/listing_detail.py#L145)<br>[components.listing_detail.version_delete_dialog](../../packages/frontend/src/web_app/components/listing_detail.py#L226)<br>[components.listing_detail.version_status_lines](../../packages/frontend/src/web_app/components/listing_detail.py#L185)<br>[components.page_heading.page_heading](../../packages/frontend/src/web_app/components/page_heading.py#L12)<br>[components.product_views.publication_progress](../../packages/frontend/src/web_app/components/product_views.py#L107)<br>[components.product_views.release_history](../../packages/frontend/src/web_app/components/product_views.py#L661)<br>[components.product_views.review_node_field](../../packages/frontend/src/web_app/components/product_views.py#L76)<br>[components.product_views.saved_environment_settings](../../packages/frontend/src/web_app/components/product_views.py#L483)<br>[components.product_views.usage_conditions](../../packages/frontend/src/web_app/components/product_views.py#L551)<br>[components.published_version_compare.compare_table](../../packages/frontend/src/web_app/components/published_version_compare.py#L99)<br>[components.review_flow.flow_preview](../../packages/frontend/src/web_app/components/review_flow.py#L121)<br>[components.traffic_limits.limits_form](../../packages/frontend/src/web_app/components/traffic_limits.py#L51) |
| `入力 op-person、状態 detail` [代入](../../packages/frontend/src/web_app/components/operation_views.py#L61) | `edit_operations` | [components.operation_views.provider_view](../../packages/frontend/src/web_app/components/operation_views.py#L100) |
| `True` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L129)<br>`True` [代入](../../packages/frontend/src/web_app/app.py#L33) | `error` | 描画処理で参照　[runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L48) |
| `InventorySelection('api/' + asset_id, listing)` [代入](../../packages/frontend/src/web_app/routing/inventory_selection.py#L93) | `inventory_target` | 表示先未特定 |
| `True` [代入](../../packages/frontend/src/web_app/actions/decision_confirmation.py#L12)<br>`True` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L32)<br>`True` [代入](../../packages/frontend/src/web_app/actions/listing_detail.py#L43)<br>`True` [代入](../../packages/frontend/src/web_app/actions/listing_detail.py#L73)<br>`True` [代入](../../packages/frontend/src/web_app/components/traffic_limits.py#L32) | `keep_form` | 表示先未特定 |
| `応答 apis.access.keys()` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L92) | `keys` | 描画処理で参照　[components.api_docs.available_bindings](../../packages/frontend/src/web_app/components/api_docs.py#L95)<br>[components.listing_detail.detail_body](../../packages/frontend/src/web_app/components/listing_detail.py#L519) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `str(error)` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L129)<br>`'掲載状態を更新しました'` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L38)<br>`'公開申請の判断を記録しました'` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L81)<br>`'APIへのアクセスを' + verb + 'しました'` [代入](../../packages/frontend/src/web_app/actions/listing_detail.py#L22)<br>`'APIを削除しました。監査記録は保持されます。' if status else 'APIを削除しました'` [代入](../../packages/frontend/src/web_app/actions/listing_detail.py#L110)<br>`'公開範囲と承認ルールを保存しました'` [代入](../../packages/frontend/src/web_app/actions/listing_detail.py#L57)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`'有効期限の上限を保存しました'` [代入](../../packages/frontend/src/web_app/components/credential_views.py#L156)<br>`状態 op_policy、状態 scoped_operation_view` [代入](../../packages/frontend/src/web_app/components/operation_views.py#L97) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.products.operations()` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L94) | `op_policy` | [components.credential_scope.checkbox](../../packages/frontend/src/web_app/components/credential_scope.py#L23)<br>[components.operation_views.provider_view](../../packages/frontend/src/web_app/components/operation_views.py#L118) |
| `応答 apis.products.policy()` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L95) | `policy` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.listing_detail.policy_form](../../packages/frontend/src/web_app/components/listing_detail.py#L53)<br>[components.product_views.saved_environment_settings](../../packages/frontend/src/web_app/components/product_views.py#L490) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L95) | `policy_directory` | [components.listing_detail.policy_form](../../packages/frontend/src/web_app/components/listing_detail.py#L70)<br>[components.product_views.saved_environment_settings](../../packages/frontend/src/web_app/components/product_views.py#L490) |
| `応答 apis.products.asset()、状態 detail` [代入](../../packages/frontend/src/web_app/components/published_version_compare.py#L141) | `published_version_comparison` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.published_version_compare.compare_table](../../packages/frontend/src/web_app/components/published_version_compare.py#L99)<br>[components.published_version_compare.version_compare](../../packages/frontend/src/web_app/components/published_version_compare.py#L151) |
| `応答 apis.access.asset_requests()` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L107) | `rights` | [components.listing_detail.detail_body](../../packages/frontend/src/web_app/components/listing_detail.py#L508) |
| `応答 apis.products.operations()、状態 detail、状態 scoped_operation_view` [代入](../../packages/frontend/src/web_app/components/operation_views.py#L94)<br>`入力 op-scope、応答 apis.products.operations()、状態 detail、状態 op_policy` [代入](../../packages/frontend/src/web_app/components/operation_views.py#L47) | `scoped_operation_view` | [components.credential_scope.checkbox](../../packages/frontend/src/web_app/components/credential_scope.py#L23)<br>[components.operation_views.provider_view](../../packages/frontend/src/web_app/components/operation_views.py#L137) |
| `応答 apis.activity.stop_reason().stop_reason` [代入](../../packages/frontend/src/web_app/actions/stop_reason.py#L37) | `stop_reason_result` | [components.stop_reason.stop_reason_reference](../../packages/frontend/src/web_app/components/stop_reason.py#L23) |
| `応答 apis.products.traffic_limits()、状態 detail` [代入](../../packages/frontend/src/web_app/components/traffic_limits.py#L22) | `traffic_editor` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.traffic_limits.limits_form](../../packages/frontend/src/web_app/components/traffic_limits.py#L52) |

**関連する操作例**

- APIの詳細で［利用申請へ進む］を押します。 APIを探して利用を申請する・手順3（`#/guide/apply`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py) · [`test_publish_and_apply_from_product_page`](../../tests/e2e/browser/test_product_publication.py)
- ［API仕様］の［API操作一覧］で使いたいメソッドとパスを選び、必須パラメータとレスポンスを確認します。 API仕様からリクエストを送る・手順2（`#/guide/invoke`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py) · [`test_user_flow`](../../tests/e2e/browser/test_portal.py)、[`test_openapi_key_console`](../../tests/e2e/browser/test_api_docs.py)
- 右側の欄で利用環境を確認し、SKUなどの必須項目を入力します。 API仕様からリクエストを送る・手順3（`#/guide/invoke`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py) · [`test_openapi_key_console`](../../tests/e2e/browser/test_api_docs.py)
- 利用できる認証情報がある場合は［認証して実行］を押します。 API仕様からリクエストを送る・手順4（`#/guide/invoke`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py) · [`test_openapi_key_console`](../../tests/e2e/browser/test_api_docs.py)
- 認証情報がまだない場合は、同じ欄の［短期認証で呼び出す］を押します。個人APIキーが発行され、そのまま実行されます。 API仕様からリクエストを送る・手順5（`#/guide/invoke`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py) · [`test_user_flow`](../../tests/e2e/browser/test_portal.py)
- 公開範囲を限定するときは下書きで保存し、詳細画面の［公開範囲と承認ルール］を設定してから［公開申請する］を押します。 APIを下書き登録して公開する・手順6（`#/guide/publish`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py) · [`test_user_flow`](../../tests/e2e/browser/test_portal.py)、[`test_provider_policy_console`](../../tests/e2e/browser/test_delegation_console.py)
- ［公開範囲と承認ルール］を開きます。限定公開には［選択した所属だけ］を選び、公開先にチェックを入れます。 公開先を絞る・承認を自動化する・手順1（`#/guide/visibility`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py) · [`test_provider_policy_console`](../../tests/e2e/browser/test_delegation_console.py)
- 自動承認は申請者の部署または役職を指定します。人に判断を任せる場合は委任先の部署を選びます。部署の指定には子孫部署も含まれます。 公開先を絞る・承認を自動化する・手順2（`#/guide/visibility`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py) · [`test_provider_policy_console`](../../tests/e2e/browser/test_delegation_console.py)
- ［公開・承認条件を保存］を押します。 公開先を絞る・承認を自動化する・手順3（`#/guide/visibility`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py) · [`test_provider_policy_console`](../../tests/e2e/browser/test_delegation_console.py)
- ［利用者ごとの操作権限］を開き、人を選んで［権限を表示］を押します。 利用者ごとに参照だけを許可する・手順1（`#/guide/operations`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py) · [`test_person_operation_console`](../../tests/e2e/browser/test_operation_console.py)
- ［参照だけを選ぶ］を押し、許可したいメソッドとパスにチェックがあることを確認します。 利用者ごとに参照だけを許可する・手順2（`#/guide/operations`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py) · [`test_person_operation_console`](../../tests/e2e/browser/test_operation_console.py)
- ［選んだ操作を保存］を押します。すべて外して保存すると、その人の呼び出しが停止します。 利用者ごとに参照だけを許可する・手順3（`#/guide/operations`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py) · [`test_person_operation_console`](../../tests/e2e/browser/test_operation_console.py)
- ［提供するAPI］で対象のAPI名を開き、［内容を編集］を押します。 公開中のAPIの説明や仕様を変更する・手順1（`#/guide/edit`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py) · [`test_release_history`](../../tests/e2e/browser/test_requirement_flows.py)
- 詳細で掲載状態と仕様を確認します。下書きに戻った場合は、［公開申請する］を押します。公開が承認されたら、利用権が終了した利用者に再申請を案内します。 公開中のAPIの説明や仕様を変更する・手順3（`#/guide/edit`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/api_detail.py) · [`test_release_history`](../../tests/e2e/browser/test_requirement_flows.py)

<a name="screen-apply/"></a>

### 利用申請　`#/apply/…`

- 親画面　`#/catalog`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/discover/application.py) · [描画](../../packages/frontend/src/web_app/components/application.py#L23)
- 初期読込　[対象商品の申請条件を読み込む。](../../packages/frontend/src/web_app/pages/discover/application.py#L13)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `route_params().get('env', '')` [代入](../../packages/frontend/src/web_app/pages/discover/application.py#L15) | `application_env` | 描画処理で参照　[components.application.application_page](../../packages/frontend/src/web_app/components/application.py#L49) |
| `None` [代入](../../packages/frontend/src/web_app/pages/discover/application.py#L16)<br>`応答 apis.products.asset()` [代入](../../packages/frontend/src/web_app/pages/discover/application.py#L21) | `detail` | [components.application.application_page](../../packages/frontend/src/web_app/components/application.py#L38)<br>[components.application.application_panel](../../packages/frontend/src/web_app/components/application.py#L194)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L61)<br>[components.product_views.application_form](../../packages/frontend/src/web_app/components/product_views.py#L591)<br>[components.product_views.requirements](../../packages/frontend/src/web_app/components/product_views.py#L509)<br>[components.review_flow.flow_preview](../../packages/frontend/src/web_app/components/review_flow.py#L121) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.application.application_panel](../../packages/frontend/src/web_app/components/application.py#L160)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L63)<br>[components.work_tabs.choice_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L46)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `'利用申請を送信しました'` [代入](../../packages/frontend/src/web_app/actions/application.py#L33)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| この経路で代入未特定 | `policy_directory` | 描画処理で参照　[components.product_views.approval_options](../../packages/frontend/src/web_app/components/product_views.py#L143) |
| `応答 apis.access.asset_requests()` [代入](../../packages/frontend/src/web_app/pages/discover/application.py#L24) | `reapply_source` | [components.application.application_panel](../../packages/frontend/src/web_app/components/application.py#L98)<br>[components.application.application_panel.purpose](../../packages/frontend/src/web_app/components/application.py#L144)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L63)<br>[components.product_views.application_form](../../packages/frontend/src/web_app/components/product_views.py#L591)<br>[components.product_views.requirements](../../packages/frontend/src/web_app/components/product_views.py#L509)<br>[components.work_tabs.choice_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L46) |
| `応答 apis.access.asset_requests()` [代入](../../packages/frontend/src/web_app/pages/discover/application.py#L20) | `rights` | 描画処理で参照　[components.application.application_page](../../packages/frontend/src/web_app/components/application.py#L49) |

**関連する操作例**

- 申請画面でプロジェクト、申請対象、環境を選びます。個人で使う場合は［自分だけ］を選びます。 APIを探して利用を申請する・手順4（`#/guide/apply`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/application.py) · [`test_publish_and_apply_from_product_page`](../../tests/e2e/browser/test_product_publication.py)
- 利用説明を読み、規約がある場合は同意します。テスト実施IDなど指定された項目と利用目的を入力し、［申請する］を押します。 APIを探して利用を申請する・手順5（`#/guide/apply`） · [画面定義](../../packages/frontend/src/web_app/pages/discover/application.py) · [`test_publish_and_apply_from_product_page`](../../tests/e2e/browser/test_product_publication.py)

<a name="screen-chat"></a>

### チャット　`#/chat`

- メニュー　チャット
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/discover/chat.py) · [描画](../../packages/frontend/src/web_app/pages/discover/chat.py#L11)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `{'turns': [], 'busy': False, 'request_id': key}` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L93)<br>`True` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L114)<br>`asyncio.current_task()` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L115)<br>`''` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L116)<br>`入力 chat-question` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L119)<br>`応答 apis.messages.wait_for_result()` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L156)<br>`False` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L157)<br>`number` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L104)<br>`question` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L167)<br>`True` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L182)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L188)<br>`応答 apis.messages.post_inquiry()` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L193)<br>`応答 apis.messages.post_inquiry()、状態 chat` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L196)<br>`False` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L207)<br>`str(event.target.value)` [代入](../../packages/frontend/src/web_app/components/inquiry_form.py#L25)<br>`str(event.target.value)` [代入](../../packages/frontend/src/web_app/components/inquiry_form.py#L28) | `chat` | [components.chat_views.home](../../packages/frontend/src/web_app/components/chat_views.py#L243)<br>[components.chat_views.home.offer_inquiry](../../packages/frontend/src/web_app/components/chat_views.py#L213)<br>[components.chat_views.show_result](../../packages/frontend/src/web_app/components/chat_views.py#L61)<br>[components.inquiry_form.inquiry_form](../../packages/frontend/src/web_app/components/inquiry_form.py#L36) |

<a name="screen-guide"></a>

### 使い方ガイド　`#/guide`

- メニュー　使い方ガイド
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/discover/guide.py) · [描画](../../packages/frontend/src/web_app/pages/discover/guide.py#L11)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `入力 guide-query` [代入](../../packages/frontend/src/web_app/components/guide_views.py#L30) | `guide_query` | [components.guide_views.index](../../packages/frontend/src/web_app/components/guide_views.py#L65) |
| `入力 guide-role` [代入](../../packages/frontend/src/web_app/components/guide_views.py#L31) | `guide_role` | [components.guide_views.index](../../packages/frontend/src/web_app/components/guide_views.py#L65) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.guide_views.screen_index](../../packages/frontend/src/web_app/components/guide_views.py#L133)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |

<a name="screen-guide/"></a>

### ガイド記事と操作先を組み立てる　`#/guide/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/pages/discover/guide_article.py#L18)
- 親画面　`#/guide`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/discover/guide_article.py) · [描画](../../packages/frontend/src/web_app/pages/discover/guide_article.py#L24)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |

<a name="screen-home"></a>

### ホーム　`#/home`

- 主操作　本人に許可された作業の入口を選ぶ。兼務者は複数の業務を担当するため、役割別に入口を並べる。
- メニュー　ホーム
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/discover/home.py) · [描画](../../packages/frontend/src/web_app/pages/discover/home.py#L13)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `pending` [代入](../../packages/frontend/src/web_app/app.py#L40)<br>`応答 apis.messages.unread().actionable` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L163) | `actionable` | [components.home.dashboard](../../packages/frontend/src/web_app/components/home.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L200) |
| `count` [代入](../../packages/frontend/src/web_app/app.py#L40)<br>`応答 apis.messages.unread().unread` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L162) | `badge` | [components.home.dashboard](../../packages/frontend/src/web_app/components/home.py#L26)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L200) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |

## APIを使う

<a name="screen-console"></a>

### APIクライアント　`#/console`

- 主操作　選択した実行モードでリクエストを送る。
- メニュー　APIクライアント
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/consumer/api_client.py) · [描画](../../packages/frontend/src/web_app/components/console.py#L191)
- 初期読込　[利用できる申請と認証情報を読み込む。](../../packages/frontend/src/web_app/actions/console.py#L14)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `None` [代入](../../packages/frontend/src/web_app/actions/console.py#L17)<br>`None` [代入](../../packages/frontend/src/web_app/actions/console.py#L51)<br>`応答 apis.products.asset()` [代入](../../packages/frontend/src/web_app/actions/console.py#L53) | `console_asset` | [components.console.select](../../packages/frontend/src/web_app/components/console.py#L40) |
| `{}` [代入](../../packages/frontend/src/web_app/actions/console.py#L33)<br>`entry or {k: query[k] for k in ('operation', 'env', 'project') if k in query}` [代入](../../packages/frontend/src/web_app/actions/console.py#L36)<br>`{}` [代入](../../packages/frontend/src/web_app/actions/console.py#L45) | `console_context` | [components.api_docs.option_list](../../packages/frontend/src/web_app/components/api_docs.py#L271)<br>[components.console.approved_view](../../packages/frontend/src/web_app/components/console.py#L126)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.manual_request.view](../../packages/frontend/src/web_app/components/manual_request.py#L103) |
| `{}` [代入](../../packages/frontend/src/web_app/actions/console.py#L33)<br>`entry.get('draft', {})` [代入](../../packages/frontend/src/web_app/actions/console.py#L39)<br>`{}` [代入](../../packages/frontend/src/web_app/actions/console.py#L45)<br>`{}` [代入](../../packages/frontend/src/web_app/actions/console.py#L58)<br>`{'params': dict(handoff.params), 'from_specification': True}` [代入](../../packages/frontend/src/web_app/runtime/console_path.py#L80) | `console_draft` | [components.api_docs.input_param](../../packages/frontend/src/web_app/components/api_docs.py#L290)<br>[components.api_docs.option_list](../../packages/frontend/src/web_app/components/api_docs.py#L271)<br>[components.api_docs.try_operation](../../packages/frontend/src/web_app/components/api_docs.py#L453) |
| `[]` [代入](../../packages/frontend/src/web_app/actions/console.py#L17)<br>`応答 apis.access.keys()` [代入](../../packages/frontend/src/web_app/actions/console.py#L21) | `console_keys` | 描画処理で参照　[components.api_docs.available_bindings](../../packages/frontend/src/web_app/components/api_docs.py#L95)<br>[components.console.bindings](../../packages/frontend/src/web_app/components/console.py#L73) |
| `'direct' if not key and (entry.get('url') or query.get('mode') == 'direct') else 'approved'` [代入](../../packages/frontend/src/web_app/actions/console.py#L30)<br>`selected` [代入](../../packages/frontend/src/web_app/components/console.py#L198) | `console_mode` | [components.console.console_view](../../packages/frontend/src/web_app/components/console.py#L207) |
| `''` [代入](../../packages/frontend/src/web_app/actions/console.py#L17)<br>`状態 console_context` [代入](../../packages/frontend/src/web_app/actions/console.py#L40)<br>`''` [代入](../../packages/frontend/src/web_app/actions/console.py#L51)<br>`入力 console-operation` [代入](../../packages/frontend/src/web_app/actions/console.py#L59) | `console_operation` | [components.api_docs.input_param](../../packages/frontend/src/web_app/components/api_docs.py#L281)<br>[components.console.approved_view](../../packages/frontend/src/web_app/components/console.py#L140)<br>[components.console.select](../../packages/frontend/src/web_app/components/console.py#L40) |
| `[]` [代入](../../packages/frontend/src/web_app/actions/console.py#L17)<br>`応答 apis.access.requests()` [代入](../../packages/frontend/src/web_app/actions/console.py#L20) | `console_rights` | [components.console.select](../../packages/frontend/src/web_app/components/console.py#L40)<br>[components.request_history.asset_links](../../packages/frontend/src/web_app/components/request_history.py#L20) |
| `{}` [代入](../../packages/frontend/src/web_app/actions/console.py#L17)<br>`応答 apis.access.keys()` [代入](../../packages/frontend/src/web_app/actions/console.py#L22) | `manual_keys` | 描画処理で参照　[components.manual_request.send](../../packages/frontend/src/web_app/components/manual_request.py#L34)<br>[components.manual_request.view](../../packages/frontend/src/web_app/components/manual_request.py#L115) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |

<a name="screen-console-history"></a>

### 実行履歴　`#/console-history`

- 親画面　`#/console`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/consumer/console_history.py) · [描画](../../packages/frontend/src/web_app/components/request_history.py#L51)
- 初期読込　[利用できる申請と認証情報を読み込む。](../../packages/frontend/src/web_app/actions/console.py#L14)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `None` [代入](../../packages/frontend/src/web_app/actions/console.py#L17)<br>`None` [代入](../../packages/frontend/src/web_app/actions/console.py#L51)<br>`応答 apis.products.asset()` [代入](../../packages/frontend/src/web_app/actions/console.py#L53) | `console_asset` | 表示先未特定 |
| `{}` [代入](../../packages/frontend/src/web_app/actions/console.py#L33)<br>`entry or {k: query[k] for k in ('operation', 'env', 'project') if k in query}` [代入](../../packages/frontend/src/web_app/actions/console.py#L36) | `console_context` | 表示先未特定 |
| `{}` [代入](../../packages/frontend/src/web_app/actions/console.py#L33)<br>`entry.get('draft', {})` [代入](../../packages/frontend/src/web_app/actions/console.py#L39)<br>`{'params': dict(handoff.params), 'from_specification': True}` [代入](../../packages/frontend/src/web_app/runtime/console_path.py#L80) | `console_draft` | 表示先未特定 |
| `[]` [代入](../../packages/frontend/src/web_app/actions/console.py#L17)<br>`応答 apis.access.keys()` [代入](../../packages/frontend/src/web_app/actions/console.py#L21) | `console_keys` | 表示先未特定 |
| `'direct' if not key and (entry.get('url') or query.get('mode') == 'direct') else 'approved'` [代入](../../packages/frontend/src/web_app/actions/console.py#L30) | `console_mode` | 表示先未特定 |
| `''` [代入](../../packages/frontend/src/web_app/actions/console.py#L17)<br>`状態 console_context` [代入](../../packages/frontend/src/web_app/actions/console.py#L40)<br>`''` [代入](../../packages/frontend/src/web_app/actions/console.py#L51) | `console_operation` | 表示先未特定 |
| `[]` [代入](../../packages/frontend/src/web_app/actions/console.py#L17)<br>`応答 apis.access.requests()` [代入](../../packages/frontend/src/web_app/actions/console.py#L20) | `console_rights` | [components.catalog.asset_icon](../../packages/frontend/src/web_app/components/catalog.py#L79)<br>[components.request_history.history_view](../../packages/frontend/src/web_app/components/request_history.py#L84) |
| `{}` [代入](../../packages/frontend/src/web_app/actions/console.py#L17)<br>`応答 apis.access.keys()` [代入](../../packages/frontend/src/web_app/actions/console.py#L22) | `manual_keys` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |

<a name="screen-console/"></a>

### APIクライアント　`#/console/…`

- 親画面　`#/console`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/consumer/api_client_detail.py) · [描画](../../packages/frontend/src/web_app/components/console.py#L191)
- 初期読込　[利用できる申請と認証情報を読み込む。](../../packages/frontend/src/web_app/actions/console.py#L14)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `None` [代入](../../packages/frontend/src/web_app/actions/console.py#L17)<br>`None` [代入](../../packages/frontend/src/web_app/actions/console.py#L51)<br>`応答 apis.products.asset()` [代入](../../packages/frontend/src/web_app/actions/console.py#L53) | `console_asset` | [components.console.select](../../packages/frontend/src/web_app/components/console.py#L40) |
| `{}` [代入](../../packages/frontend/src/web_app/actions/console.py#L33)<br>`entry or {k: query[k] for k in ('operation', 'env', 'project') if k in query}` [代入](../../packages/frontend/src/web_app/actions/console.py#L36)<br>`{}` [代入](../../packages/frontend/src/web_app/actions/console.py#L45) | `console_context` | [components.api_docs.option_list](../../packages/frontend/src/web_app/components/api_docs.py#L271)<br>[components.console.approved_view](../../packages/frontend/src/web_app/components/console.py#L126)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.manual_request.view](../../packages/frontend/src/web_app/components/manual_request.py#L103) |
| `{}` [代入](../../packages/frontend/src/web_app/actions/console.py#L33)<br>`entry.get('draft', {})` [代入](../../packages/frontend/src/web_app/actions/console.py#L39)<br>`{}` [代入](../../packages/frontend/src/web_app/actions/console.py#L45)<br>`{}` [代入](../../packages/frontend/src/web_app/actions/console.py#L58)<br>`{'params': dict(handoff.params), 'from_specification': True}` [代入](../../packages/frontend/src/web_app/runtime/console_path.py#L80) | `console_draft` | [components.api_docs.input_param](../../packages/frontend/src/web_app/components/api_docs.py#L290)<br>[components.api_docs.option_list](../../packages/frontend/src/web_app/components/api_docs.py#L271)<br>[components.api_docs.try_operation](../../packages/frontend/src/web_app/components/api_docs.py#L453) |
| `[]` [代入](../../packages/frontend/src/web_app/actions/console.py#L17)<br>`応答 apis.access.keys()` [代入](../../packages/frontend/src/web_app/actions/console.py#L21) | `console_keys` | 描画処理で参照　[components.api_docs.available_bindings](../../packages/frontend/src/web_app/components/api_docs.py#L95)<br>[components.console.bindings](../../packages/frontend/src/web_app/components/console.py#L73) |
| `'direct' if not key and (entry.get('url') or query.get('mode') == 'direct') else 'approved'` [代入](../../packages/frontend/src/web_app/actions/console.py#L30)<br>`selected` [代入](../../packages/frontend/src/web_app/components/console.py#L198) | `console_mode` | [components.console.console_view](../../packages/frontend/src/web_app/components/console.py#L207) |
| `''` [代入](../../packages/frontend/src/web_app/actions/console.py#L17)<br>`状態 console_context` [代入](../../packages/frontend/src/web_app/actions/console.py#L40)<br>`''` [代入](../../packages/frontend/src/web_app/actions/console.py#L51)<br>`入力 console-operation` [代入](../../packages/frontend/src/web_app/actions/console.py#L59) | `console_operation` | [components.api_docs.input_param](../../packages/frontend/src/web_app/components/api_docs.py#L281)<br>[components.console.approved_view](../../packages/frontend/src/web_app/components/console.py#L140)<br>[components.console.select](../../packages/frontend/src/web_app/components/console.py#L40) |
| `[]` [代入](../../packages/frontend/src/web_app/actions/console.py#L17)<br>`応答 apis.access.requests()` [代入](../../packages/frontend/src/web_app/actions/console.py#L20) | `console_rights` | [components.console.select](../../packages/frontend/src/web_app/components/console.py#L40)<br>[components.request_history.asset_links](../../packages/frontend/src/web_app/components/request_history.py#L20) |
| `{}` [代入](../../packages/frontend/src/web_app/actions/console.py#L17)<br>`応答 apis.access.keys()` [代入](../../packages/frontend/src/web_app/actions/console.py#L22) | `manual_keys` | 描画処理で参照　[components.manual_request.send](../../packages/frontend/src/web_app/components/manual_request.py#L34)<br>[components.manual_request.view](../../packages/frontend/src/web_app/components/manual_request.py#L115) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |

<a name="screen-dashboard"></a>

### 利用状況　`#/dashboard`

- メニュー　利用状況
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/consumer/dashboard.py) · [描画](../../packages/frontend/src/web_app/components/dashboard.py#L182)
- 初期読込　[件数・時系列・直近ログを並行して取得する。](../../packages/frontend/src/web_app/pages/consumer/dashboard.py#L14)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `''` [代入](../../packages/frontend/src/web_app/components/activity_filters.py#L210) | `access_id` | 表示先未特定 |
| この経路で代入未特定 | `dashboard` | [components.dashboard.stat](../../packages/frontend/src/web_app/components/dashboard.py#L81) |
| `状態 dashboard_project_choice` [代入](../../packages/frontend/src/web_app/actions/dashboard_projects.py#L122)<br>`状態 dashboard_project_choice` [代入](../../packages/frontend/src/web_app/actions/dashboard_projects.py#L128)<br>`応答 apis.access.requests()、応答 apis.activity.active_access_right_count()、応答 apis.activity.logs()、応答 apis.activity.metrics()、状態 dashboard_project_choice` [代入](../../packages/frontend/src/web_app/actions/dashboard_projects.py#L147) | `dashboard_project` | 表示先未特定 |
| `状態 dashboard_project_choice` [代入](../../packages/frontend/src/web_app/actions/dashboard_projects.py#L131)<br>`入力 dashboard-project、状態 me` [代入](../../packages/frontend/src/web_app/actions/dashboard_projects.py#L87) | `dashboard_project_choice` | 表示先未特定 |
| `marker` [代入](../../packages/frontend/src/web_app/actions/dashboard_projects.py#L106) | `dashboard_project_load` | 表示先未特定 |
| この経路で代入未特定 | `home_metrics` | [components.activity_filters.graph](../../packages/frontend/src/web_app/components/activity_filters.py#L236) |
| `0` [代入](../../packages/frontend/src/web_app/components/activity_filters.py#L211) | `log_offset` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| この経路で代入未特定 | `recent_logs` | [components.dashboard.recent_calls](../../packages/frontend/src/web_app/components/dashboard.py#L31) |
| `応答 apis.activity.dashboard()、応答 apis.activity.hourly_metrics()、応答 apis.activity.recent_logs()` [代入](../../packages/frontend/src/web_app/pages/consumer/dashboard.py#L26) | `〈動的キー〉` | 表示先未特定 |

<a name="screen-keys"></a>

### APIキー　`#/keys`

- メニュー　APIキー
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py) · [描画](../../packages/frontend/src/web_app/components/keys.py#L24)
- 初期読込　[所属・キー・対象商品を読み込む。](../../packages/frontend/src/web_app/pages/consumer/keys.py#L18)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 me` [代入](../../packages/frontend/src/web_app/components/credential_views.py#L663) | `credential_project_filter` | [components.credential_views.credentials_view](../../packages/frontend/src/web_app/components/credential_views.py#L683) |
| `True` [代入](../../packages/frontend/src/web_app/components/credential_views.py#L591)<br>`応答 apis.access.rotate().access_token、応答 apis.access.rotate().api_ids、応答 apis.access.rotate().client_id、応答 apis.access.rotate().client_secret、応答 apis.access.rotate().environments、応答 apis.access.rotate().expires_at、応答 apis.access.rotate().expires_in、応答 apis.access.rotate().operations、応答 apis.access.rotate().refresh_after、応答 apis.access.rotate().refresh_at、応答 apis.access.rotate().refresh_minutes、応答 apis.access.rotate().ttl_minutes、状態 keys、状態 me` [代入](../../packages/frontend/src/web_app/components/credential_views.py#L460)<br>`応答 apis.access.token().access_token、応答 apis.access.token().api_ids、応答 apis.access.token().client_id、応答 apis.access.token().client_secret、応答 apis.access.token().environments、応答 apis.access.token().expires_at、応答 apis.access.token().expires_in、応答 apis.access.token().operations、応答 apis.access.token().refresh_after、応答 apis.access.token().refresh_at、応答 apis.access.token().refresh_minutes、応答 apis.access.token().ttl_minutes、状態 keys、状態 me` [代入](../../packages/frontend/src/web_app/components/credential_views.py#L460) | `issued_key` | [components.credential_views.credentials_view](../../packages/frontend/src/web_app/components/credential_views.py#L596) |
| `応答 apis.access.key_assets()` [代入](../../packages/frontend/src/web_app/pages/consumer/keys.py#L21) | `key_assets` | [components.credential_views.credentials_view](../../packages/frontend/src/web_app/components/credential_views.py#L629) |
| `応答 apis.access.keys()` [代入](../../packages/frontend/src/web_app/pages/consumer/keys.py#L21) | `keys` | [components.credential_views.credentials_view](../../packages/frontend/src/web_app/components/credential_views.py#L685) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`'✓ コピーしました'` [代入](../../packages/frontend/src/web_app/components/credential_views.py#L587)<br>`'APIキーを失効しました'` [代入](../../packages/frontend/src/web_app/components/credential_views.py#L711) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/pages/consumer/keys.py#L20) | `workspace` | [components.credential_views.credentials_view](../../packages/frontend/src/web_app/components/credential_views.py#L685) |

**関連する操作例**

- ［APIキー］で［APIキーを作成］を開き、発行先プロジェクトを選んで［発行条件を確認］を押します。 短期トークン・アプリ・無人ジョブのAPIキーを発行する・手順1（`#/guide/credential`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py) · [`test_credentials_console`](../../tests/e2e/browser/test_credentials_console.py)
- 名前と認証方式を選びます。すぐに試すときは［短期Bearer］、ログインした人の権限で使うときは［アプリ（ユーザー委任）］を選びます。無人ジョブでは、管理権限のあるプロジェクトで［システム（無人実行）］を選びます。 短期トークン・アプリ・無人ジョブのAPIキーを発行する・手順2（`#/guide/credential`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py) · [`test_credentials_console`](../../tests/e2e/browser/test_credentials_console.py)
- 対象APIと操作、有効期限を選びます。環境を限定する選択肢が使える場合は［API・承認済み環境・操作を選ぶ］で、商品ごとに使う環境を指定します。［更新を開始できる経過時間（分）］には発行から何分後に更新できるかを入力します。 短期トークン・アプリ・無人ジョブのAPIキーを発行する・手順3（`#/guide/credential`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py) · [`test_credentials_console`](../../tests/e2e/browser/test_credentials_console.py)
- ［APIキーを発行］を押して、結果で環境と期限を確認します。必要な場合だけ［秘密の値を表示］を選び、安全な保管先へ保存してから表示を閉じます。 短期トークン・アプリ・無人ジョブのAPIキーを発行する・手順4（`#/guide/credential`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py) · [`test_credentials_console`](../../tests/e2e/browser/test_credentials_console.py)
- ［APIキー］を開き、［APIキー一覧］で名前と所有者を確認します。 発行済みのAPIキーの方式と利用範囲を確認する・手順1（`#/guide/keys`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py) · [`test_credentials_console`](../../tests/e2e/browser/test_credentials_console.py)
- 新しく発行したキーでは、表示された期限に合わせてアクセストークンを取得します。 発行済みのAPIキーの方式と利用範囲を確認する・手順2（`#/guide/keys`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py) · [`test_credentials_console`](../../tests/e2e/browser/test_credentials_console.py)
- 固定キー（旧方式）は発行から最長60分使えます。継続して呼び出す場合は［APIキーを作成］で新しいキーを発行してください。 発行済みのAPIキーの方式と利用範囲を確認する・手順3（`#/guide/keys`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py) · [`test_credentials_console`](../../tests/e2e/browser/test_credentials_console.py)
- 短期Bearerでは［アクセストークンを取得・更新］を押します。更新開始前は現在の値、更新できる時点を過ぎると新しい値が表示されます。 認証情報を更新・失効する・手順1（`#/guide/rotate`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py) · [`test_credentials_console`](../../tests/e2e/browser/test_credentials_console.py)
- アプリ・システムのシークレットは［シークレットを更新］で変更します。確認後、新しい値を保管し、呼び出し元の設定を更新します。 認証情報を更新・失効する・手順2（`#/guide/rotate`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py) · [`test_credentials_console`](../../tests/e2e/browser/test_credentials_console.py)
- 利用を終了する場合は、対象を再確認して［APIキーを失効］を押し、確認画面で確定します。 認証情報を更新・失効する・手順3（`#/guide/rotate`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/keys.py) · [`test_credentials_console`](../../tests/e2e/browser/test_credentials_console.py)

<a name="screen-keys/create"></a>

### APIキーを作成　`#/keys/create`

- 親画面　`#/keys`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/consumer/key_create.py) · [描画](../../packages/frontend/src/web_app/pages/consumer/key_create.py#L39)
- 初期読込　[発行先の表示名を取得する。](../../packages/frontend/src/web_app/pages/consumer/key_create.py#L14)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `入力 identifier、応答 apis.access.options()、状態 me` [代入](../../packages/frontend/src/web_app/components/credential_views.py#L506)<br>`応答 apis.access.options()、状態 me` [代入](../../packages/frontend/src/web_app/pages/consumer/key_create.py#L31) | `credential_options` | [components.credential_scope.checkbox](../../packages/frontend/src/web_app/components/credential_scope.py#L23)<br>[components.credential_scope.choose](../../packages/frontend/src/web_app/components/credential_scope.py#L45)<br>[components.credential_scope.operation_fields](../../packages/frontend/src/web_app/components/credential_scope.py#L108)<br>[components.credential_views.draw_timeline](../../packages/frontend/src/web_app/components/credential_views.py#L91)<br>[components.credential_views.number](../../packages/frontend/src/web_app/components/credential_views.py#L58)<br>[components.credential_views.render_form](../../packages/frontend/src/web_app/components/credential_views.py#L374)<br>[components.work_tabs.choice_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L46) |
| `入力 identifier、応答 apis.access.issue().access_token、応答 apis.access.issue().api_ids、応答 apis.access.issue().client_id、応答 apis.access.issue().client_secret、応答 apis.access.issue().environments、応答 apis.access.issue().expires_at、応答 apis.access.issue().expires_in、応答 apis.access.issue().operations、応答 apis.access.issue().refresh_after、応答 apis.access.issue().refresh_at、応答 apis.access.issue().refresh_minutes、応答 apis.access.issue().ttl_minutes、状態 me` [代入](../../packages/frontend/src/web_app/components/credential_views.py#L460) | `issued_key` | 表示先未特定 |
| `True` [代入](../../packages/frontend/src/web_app/components/credential_views.py#L504) | `keep_form` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.credential_scope.choose](../../packages/frontend/src/web_app/components/credential_scope.py#L47)<br>[components.credential_scope.operation_fields](../../packages/frontend/src/web_app/components/credential_scope.py#L104)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`'APIキーを発行しました'` [代入](../../packages/frontend/src/web_app/components/credential_views.py#L356) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/pages/consumer/key_create.py#L21) | `workspace` | 描画処理で参照　[components.credential_views.creation_form.project_list](../../packages/frontend/src/web_app/components/credential_views.py#L524)<br>[components.keys.key_projects](../../packages/frontend/src/web_app/components/keys.py#L17)<br>[components.workspace_views.ancestors](../../packages/frontend/src/web_app/components/workspace_views.py#L38) |

<a name="screen-logs"></a>

### アクセスログ　`#/logs`

- メニュー　アクセスログ
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/consumer/access_logs.py) · [描画](../../packages/frontend/src/web_app/components/logs.py#L59)
- 初期読込　[閲覧範囲を確認して一覧を読み込む。](../../packages/frontend/src/web_app/actions/logs.py#L300)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `DownloadNotice(selection, filename, count)` [代入](../../packages/frontend/src/web_app/actions/logs.py#L253) | `access_download_notice` | 表示先未特定 |
| `entry.trace` [代入](../../packages/frontend/src/web_app/actions/logs.py#L80)<br>`''` [代入](../../packages/frontend/src/web_app/actions/logs.py#L304) | `access_id` | [components.activity_filters.filter_form](../../packages/frontend/src/web_app/components/activity_filters.py#L127)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72) |
| `full_audit_viewer()` [代入](../../packages/frontend/src/web_app/actions/logs.py#L114)<br>`subject` [代入](../../packages/frontend/src/web_app/actions/logs.py#L385) | `audit_list_viewer` | 表示先未特定 |
| `audit_log_labels(reader, pending.filters['unit'], fresh)` [代入](../../packages/frontend/src/web_app/actions/logs.py#L345) | `audit_log_labels` | 表示先未特定 |
| `状態 filters、状態 log_rows` [代入](../../packages/frontend/src/web_app/actions/logs.py#L276)<br>`状態 log_rows` [代入](../../packages/frontend/src/web_app/actions/logs.py#L276) | `audit_pair_target` | 表示先未特定 |
| `generation` [代入](../../packages/frontend/src/web_app/actions/logs.py#L80) | `audit_return_generation` | 表示先未特定 |
| `options` [代入](../../packages/frontend/src/web_app/actions/activity.py#L63)<br>`fresh.options` [代入](../../packages/frontend/src/web_app/actions/logs.py#L344) | `dims` | [components.activity_filters.filter_form.choice](../../packages/frontend/src/web_app/components/activity_filters.py#L122)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.list_layout.disclosure](../../packages/frontend/src/web_app/components/list_layout.py#L21)<br>[components.logs.logs_view](../../packages/frontend/src/web_app/components/logs.py#L118) |
| `unit` [代入](../../packages/frontend/src/web_app/actions/activity.py#L61)<br>`pending.filters.copy()` [代入](../../packages/frontend/src/web_app/actions/logs.py#L344) | `filters` | [components.activity_filters.filter_form](../../packages/frontend/src/web_app/components/activity_filters.py#L179)<br>[components.activity_filters.filter_form.choice](../../packages/frontend/src/web_app/components/activity_filters.py#L122)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.list_layout.disclosure](../../packages/frontend/src/web_app/components/list_layout.py#L21)<br>[components.logs.request_link](../../packages/frontend/src/web_app/components/logs.py#L48)<br>[components.period_picker.absolute_period](../../packages/frontend/src/web_app/components/period_picker.py#L121)<br>[components.period_picker.period_choice](../../packages/frontend/src/web_app/components/period_picker.py#L113) |
| `0` [代入](../../packages/frontend/src/web_app/actions/logs.py#L80)<br>`offset` [代入](../../packages/frontend/src/web_app/actions/logs.py#L383)<br>`状態 log_offset` [代入](../../packages/frontend/src/web_app/actions/logs.py#L383)<br>`0` [代入](../../packages/frontend/src/web_app/actions/logs.py#L304) | `log_offset` | [components.pagination.pagination](../../packages/frontend/src/web_app/components/pagination.py#L54) |
| `entry.period.copy()` [代入](../../packages/frontend/src/web_app/actions/logs.py#L114)<br>`状態 log_period` [代入](../../packages/frontend/src/web_app/actions/logs.py#L383) | `log_period` | 表示先未特定 |
| `応答 apis.activity.logs()` [代入](../../packages/frontend/src/web_app/actions/logs.py#L114)<br>`応答 apis.activity.logs()` [代入](../../packages/frontend/src/web_app/actions/logs.py#L383) | `log_rows` | [components.activity_filters.filter_form.choice](../../packages/frontend/src/web_app/components/activity_filters.py#L122)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.logs.logs_view](../../packages/frontend/src/web_app/components/logs.py#L120)<br>[components.logs.request_link](../../packages/frontend/src/web_app/components/logs.py#L48)<br>[components.pagination.pagination](../../packages/frontend/src/web_app/components/pagination.py#L54) |
| `scope` [代入](../../packages/frontend/src/web_app/actions/logs.py#L304) | `log_scope` | 表示先未特定 |
| `selected` [代入](../../packages/frontend/src/web_app/actions/logs.py#L313) | `personal_log_label_read` | 表示先未特定 |
| `personal_log_labels(subject, dimensions)` [代入](../../packages/frontend/src/web_app/actions/logs.py#L360) | `personal_log_labels` | 表示先未特定 |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/activity.py#L59)<br>`fresh.workspace` [代入](../../packages/frontend/src/web_app/actions/logs.py#L344) | `workspace` | [components.list_layout.disclosure](../../packages/frontend/src/web_app/components/list_layout.py#L21) |

**関連する操作例**

- ［アクセスログ］の［検索条件］を開き、期間やHTTPステータスを選びます。［日時指定（UTC）］を選ぶ場合はUTCで入力します。 エラーになった呼び出しをログから調べる・手順1（`#/guide/logs`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/access_logs.py) · [`test_access_log_calendar_period`](../../tests/e2e/browser/test_requirement_flows.py)
- 実行結果にリクエストIDがあれば［照合するリクエストID］に入力します。［条件を適用］を押すと一覧が更新されます。 エラーになった呼び出しをログから調べる・手順2（`#/guide/logs`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/access_logs.py) · [`test_auditor_cross_checks_exports`](../../tests/e2e/browser/test_requirement_flows.py)
- 一覧の記録時刻は端末時刻です。該当行を開くと、開始・応答時刻（端末時刻とUTC）、処理時間、結果、識別子を確認できます。 エラーになった呼び出しをログから調べる・手順3（`#/guide/logs`） · [画面定義](../../packages/frontend/src/web_app/pages/consumer/access_logs.py) · [`test_access_log_detail_and_support`](../../tests/e2e/browser/test_requirement_flows.py)

<a name="screen-logs/"></a>

### アクセスログ詳細　`#/logs/…`

- 親画面　`#/logs`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/consumer/access_log_detail.py) · [描画](../../packages/frontend/src/web_app/components/logs.py#L145)
- 初期読込　[一覧を経由しない詳細では、閲覧できた記録と同じ範囲で名称を補う。](../../packages/frontend/src/web_app/actions/logs.py#L421)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `''` [代入](../../packages/frontend/src/web_app/routing/audit_navigation.py#L14) | `audit_action` | 表示先未特定 |
| `状態 log_detail` [代入](../../packages/frontend/src/web_app/routing/audit_navigation.py#L14) | `audit_id` | 表示先未特定 |
| `audit_log_labels(reader, unit, names)` [代入](../../packages/frontend/src/web_app/actions/logs.py#L455) | `audit_log_labels` | 表示先未特定 |
| `0` [代入](../../packages/frontend/src/web_app/routing/audit_navigation.py#L14) | `audit_offset` | 表示先未特定 |
| `selected` [代入](../../packages/frontend/src/web_app/actions/logs.py#L418) | `audit_pair` | 表示先未特定 |
| `状態 log_rows` [代入](../../packages/frontend/src/web_app/actions/logs.py#L276) | `audit_pair_target` | 表示先未特定 |
| `状態 log_detail` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L93)<br>`True` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L114)<br>`asyncio.current_task()` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L115)<br>`''` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L116)<br>`入力 chat-question` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L119)<br>`応答 apis.messages.wait_for_result()` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L156)<br>`False` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L157)<br>`number` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L104)<br>`question` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L167)<br>`True` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L182)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L188)<br>`応答 apis.messages.post_inquiry()` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L193)<br>`応答 apis.messages.post_inquiry()、状態 chat、状態 log_chat` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L195)<br>`応答 apis.messages.post_inquiry()、状態 chat、状態 log_chat` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L196)<br>`False` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L207)<br>`str(event.target.value)` [代入](../../packages/frontend/src/web_app/components/inquiry_form.py#L25)<br>`str(event.target.value)` [代入](../../packages/frontend/src/web_app/components/inquiry_form.py#L28) | `chat` | [components.chat_views.home](../../packages/frontend/src/web_app/components/chat_views.py#L243)<br>[components.chat_views.home.offer_inquiry](../../packages/frontend/src/web_app/components/chat_views.py#L213)<br>[components.chat_views.show_result](../../packages/frontend/src/web_app/components/chat_views.py#L61)<br>[components.inquiry_form.inquiry_form](../../packages/frontend/src/web_app/components/inquiry_form.py#L36) |
| `状態 log_detail` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L93)<br>`True` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L114)<br>`asyncio.current_task()` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L115)<br>`''` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L116)<br>`入力 chat-question` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L119)<br>`応答 apis.messages.wait_for_result()` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L156)<br>`False` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L157)<br>`number` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L104)<br>`question` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L167)<br>`True` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L182)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L188)<br>`応答 apis.messages.post_inquiry()` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L193)<br>`応答 apis.messages.post_inquiry()、状態 chat、状態 log_chat` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L195)<br>`応答 apis.messages.post_inquiry()、状態 chat、状態 log_chat` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L196)<br>`False` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L207)<br>`str(event.target.value)` [代入](../../packages/frontend/src/web_app/components/inquiry_form.py#L25)<br>`str(event.target.value)` [代入](../../packages/frontend/src/web_app/components/inquiry_form.py#L28) | `log_chat` | [components.chat_views.home](../../packages/frontend/src/web_app/components/chat_views.py#L243)<br>[components.chat_views.home.offer_inquiry](../../packages/frontend/src/web_app/components/chat_views.py#L213)<br>[components.chat_views.show_result](../../packages/frontend/src/web_app/components/chat_views.py#L61)<br>[components.inquiry_form.inquiry_form](../../packages/frontend/src/web_app/components/inquiry_form.py#L36) |
| `応答 apis.activity.log_detail()` [代入](../../packages/frontend/src/web_app/actions/logs.py#L406) | `log_detail` | [components.chat_views.home](../../packages/frontend/src/web_app/components/chat_views.py#L239)<br>[components.inquiry_form.inquiry_form](../../packages/frontend/src/web_app/components/inquiry_form.py#L52)<br>[components.logs.detail_view](../../packages/frontend/src/web_app/components/logs.py#L159)<br>[components.logs.log_detail_body](../../packages/frontend/src/web_app/components/logs.py#L281)<br>[components.logs.log_detail_body.fact](../../packages/frontend/src/web_app/components/logs.py#L234)<br>[components.logs.personal_log_tabs](../../packages/frontend/src/web_app/components/logs.py#L191) |
| `load_token` [代入](../../packages/frontend/src/web_app/actions/logs.py#L394) | `log_detail_load` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `personal_log_labels(subject, names)` [代入](../../packages/frontend/src/web_app/actions/logs.py#L457) | `personal_log_labels` | 表示先未特定 |

## APIを提供する

<a name="screen-inbox"></a>

### 届いた申請　`#/inbox`

利用目的と環境を確認し、チームに届いた申請を判断します。

- メニュー　届いた申請
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/provider/incoming_requests.py) · [描画](../../packages/frontend/src/web_app/components/requests.py#L241)
- 初期読込　[提出済みまたは受信した申請を取得する。](../../packages/frontend/src/web_app/actions/requests.py#L139)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| この経路で代入未特定 | `busy` | 描画処理で参照　[components.requests.withdrawal_dialog.cancel](../../packages/frontend/src/web_app/components/requests.py#L92)<br>[components.requests.withdrawal_dialog.open_dialog](../../packages/frontend/src/web_app/components/requests.py#L83)<br>[components.requests.withdrawal_dialog.submit](../../packages/frontend/src/web_app/components/requests.py#L98) |
| この経路で代入未特定 | `detail` | 描画処理で参照　[components.review_flow.flow_trial.scenario](../../packages/frontend/src/web_app/components/review_flow.py#L348) |
| `True` [代入](../../packages/frontend/src/web_app/components/review_flow.py#L234) | `editor_dirty` | 表示先未特定 |
| `True` [代入](../../packages/frontend/src/web_app/actions/requests.py#L132)<br>`True` [代入](../../packages/frontend/src/web_app/app.py#L33) | `error` | 描画処理で参照　[runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L48) |
| `True` [代入](../../packages/frontend/src/web_app/actions/decision_confirmation.py#L25)<br>`True` [代入](../../packages/frontend/src/web_app/actions/decision_confirmation.py#L12)<br>`True` [代入](../../packages/frontend/src/web_app/components/review_flow.py#L394) | `keep_form` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `'別の操作が先に確定したため、申請状況を更新しました。'` [代入](../../packages/frontend/src/web_app/actions/requests.py#L132)<br>`'申請状態を更新しました'` [代入](../../packages/frontend/src/web_app/actions/requests.py#L135)<br>`'提供ガイドラインと公開承認の順番を保存しました'` [代入](../../packages/frontend/src/web_app/actions/requests.py#L164)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/requests.py#L145) | `policy_directory` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.review_flow.flow_trial](../../packages/frontend/src/web_app/components/review_flow.py#L401) |
| `応答 apis.products.publication_policy()` [代入](../../packages/frontend/src/web_app/actions/requests.py#L146) | `publication_policy` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.product_views.step_row](../../packages/frontend/src/web_app/components/product_views.py#L186)<br>[components.requests.inbox](../../packages/frontend/src/web_app/components/requests.py#L267)<br>[components.review_flow.flow_editor](../../packages/frontend/src/web_app/components/review_flow.py#L254)<br>[components.review_flow.flow_editor.menu](../../packages/frontend/src/web_app/components/review_flow.py#L252) |
| `応答 apis.products.publication_requests()` [代入](../../packages/frontend/src/web_app/actions/requests.py#L143) | `publication_requests` | [components.requests.inbox](../../packages/frontend/src/web_app/components/requests.py#L304) |
| `応答 apis.access.request_list()` [代入](../../packages/frontend/src/web_app/actions/requests.py#L141) | `rows` | [components.catalog.asset_icon](../../packages/frontend/src/web_app/components/catalog.py#L79)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L61)<br>[components.request_progress.approval_timeline.point](../../packages/frontend/src/web_app/components/request_progress.py#L69)<br>[components.request_progress.request_progress](../../packages/frontend/src/web_app/components/request_progress.py#L142)<br>[components.request_progress.request_status](../../packages/frontend/src/web_app/components/request_progress.py#L39)<br>[components.requests.rights_page](../../packages/frontend/src/web_app/components/requests.py#L127)<br>[components.requests.withdrawal_dialog](../../packages/frontend/src/web_app/components/requests.py#L102) |

**関連する操作例**

- ［届いた申請］を開き、［承認待ち］の行で申請者、プロジェクト、環境、利用目的・規約への同意・入力された許可IDを確認します。 届いた申請を承認・却下する・手順1（`#/guide/review`） · [画面定義](../../packages/frontend/src/web_app/pages/provider/incoming_requests.py) · [`test_user_flow`](../../tests/e2e/browser/test_portal.py)
- ［承認・却下理由］を入力します。［承認］を押し、対象のAPI・段階・理由を確認して確定します。最終承認で利用が始まります。［却下］を押した場合は、確認画面で対象のAPIを確かめて却下します。 届いた申請を承認・却下する・手順2（`#/guide/review`） · [画面定義](../../packages/frontend/src/web_app/pages/provider/incoming_requests.py) · [`test_user_flow`](../../tests/e2e/browser/test_portal.py)、[`test_ordered_review`](../../tests/e2e/browser/test_requirement_flows.py)
- ［利用中］の行で［取消理由］を入力し、［権限を取り消す］を押します。確認画面で対象のAPIを確かめて取り消します。 届いた申請を承認・却下する・手順3（`#/guide/review`） · [画面定義](../../packages/frontend/src/web_app/pages/provider/incoming_requests.py) · [`test_ordered_review`](../../tests/e2e/browser/test_requirement_flows.py)

<a name="screen-inventory"></a>

### 提供するAPI　`#/inventory`

- 主操作　担当商品の詳細を開く。新規提供に限り登録へ進む。
- メニュー　提供するAPI
- 閲覧権限　[provider](apis/authorization.md#provider)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/provider/inventory.py) · [描画](../../packages/frontend/src/web_app/components/catalog.py#L99)
- 初期読込　[条件と閲覧権限に合う商品を取得する。](../../packages/frontend/src/web_app/actions/catalog.py#L74)
- 見出しの操作　[提供APIの一覧から新規登録に進むボタンを表示する。](../../packages/frontend/src/web_app/pages/provider/inventory.py#L10)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `[]` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L89)<br>`応答 apis.products.catalog().available_tags` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L94) | `available_tags` | [components.catalog.search_facets](../../packages/frontend/src/web_app/components/catalog.py#L38)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72) |
| `page` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L89) | `catalog_load_failed` | 描画処理で参照　[components.catalog.catalog_results](../../packages/frontend/src/web_app/components/catalog.py#L109) |
| `expanded` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L69) | `catalog_retry_filters` | 表示先未特定 |
| `{}` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L89)<br>`応答 apis.products.catalog().statuses` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L93) | `catalog_status` | [components.catalog.use_badges](../../packages/frontend/src/web_app/components/catalog.py#L88) |
| `''` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L47)<br>`入力 filter-env` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L22)<br>`URL location.hash.environment` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L81) | `env` | [components.catalog.search_facets](../../packages/frontend/src/web_app/components/catalog.py#L26)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72) |
| `応答 apis.products.catalog().items` [代入](../../packages/frontend/src/web_app/routing/inventory_selection.py#L52) | `inventory_loaded` | 表示先未特定 |
| `token` [代入](../../packages/frontend/src/web_app/routing/inventory_selection.py#L35) | `inventory_read` | 表示先未特定 |
| `状態 inventory_loaded` [代入](../../packages/frontend/src/web_app/routing/inventory_selection.py#L93) | `inventory_target` | 表示先未特定 |
| `'heading'` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L71) | `navigation_focus` | 表示先未特定 |
| `応答 apis.products.catalog().page` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L97)<br>`n` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L55)<br>`URL location.hash.page` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L83) | `page` | [components.catalog.catalog_results](../../packages/frontend/src/web_app/components/catalog.py#L232)<br>[components.pagination.pagination](../../packages/frontend/src/web_app/components/pagination.py#L54) |
| `''` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L47)<br>`入力 search` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L22)<br>`URL location.hash.q` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L79) | `query` | [components.catalog.search_fields](../../packages/frontend/src/web_app/components/catalog.py#L48)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72) |
| `[]` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L89)<br>`応答 apis.products.catalog().items` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L95) | `rows` | [components.catalog.asset_icon](../../packages/frontend/src/web_app/components/catalog.py#L79)<br>[components.catalog.catalog_results](../../packages/frontend/src/web_app/components/catalog.py#L198) |
| `入力 catalog-size` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L39)<br>`応答 apis.products.catalog().page_size` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L98)<br>`URL location.hash.size` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L80) | `size` | [components.catalog.catalog_results](../../packages/frontend/src/web_app/components/catalog.py#L137)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.pagination.pagination](../../packages/frontend/src/web_app/components/pagination.py#L54) |
| `''` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L47)<br>`入力 filter-tag` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L22)<br>`URL location.hash.tag` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L82) | `tag` | [components.catalog.search_facets](../../packages/frontend/src/web_app/components/catalog.py#L38)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72) |
| `0` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L89)<br>`応答 apis.products.catalog().total` [代入](../../packages/frontend/src/web_app/actions/catalog.py#L96) | `total` | [components.catalog.catalog_results](../../packages/frontend/src/web_app/components/catalog.py#L117)<br>[components.pagination.pagination](../../packages/frontend/src/web_app/components/pagination.py#L54) |

**関連する操作例**

- ［提供するAPI］で［APIを登録］を押します。 APIを下書き登録して公開する・手順1（`#/guide/publish`） · [画面定義](../../packages/frontend/src/web_app/pages/provider/inventory.py) · [`test_publish_and_apply_from_product_page`](../../tests/e2e/browser/test_product_publication.py)

<a name="screen-edit/"></a>

### 掲載内容を編集　`#/edit/…`

- 親画面　`#/inventory`
- 閲覧権限　[provider](apis/authorization.md#provider)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/provider/api_edit.py) · [描画](../../packages/frontend/src/web_app/components/listing_editor.py#L467)
- 初期読込　[詳細・権限・利用申請を読み込む。](../../packages/frontend/src/web_app/actions/listing_data.py#L86)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `応答 apis.session.config()` [代入](../../packages/frontend/src/web_app/app.py#L62) | `config` | 描画処理で参照　[components.listing_editor.definition_fields](../../packages/frontend/src/web_app/components/listing_editor.py#L154)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L242) |
| `None` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L88)<br>`応答 apis.products.asset()` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L108) | `detail` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.listing_editor.conditions](../../packages/frontend/src/web_app/components/listing_editor.py#L247)<br>[components.listing_editor.definition_fields](../../packages/frontend/src/web_app/components/listing_editor.py#L153)<br>[components.listing_editor.description_fields](../../packages/frontend/src/web_app/components/listing_editor.py#L84)<br>[components.listing_editor.destinations](../../packages/frontend/src/web_app/components/listing_editor.py#L188)<br>[components.listing_editor.listing_identity](../../packages/frontend/src/web_app/components/listing_editor.py#L55)<br>[components.listing_editor.responsibility](../../packages/frontend/src/web_app/components/listing_editor.py#L124)<br>[components.listing_editor.submit_fields](../../packages/frontend/src/web_app/components/listing_editor.py#L263)<br>[components.product_views.environment_settings](../../packages/frontend/src/web_app/components/product_views.py#L305)<br>[components.product_views.field_row](../../packages/frontend/src/web_app/components/product_views.py#L37)<br>[components.product_views.offer_editor](../../packages/frontend/src/web_app/components/product_views.py#L356)<br>[components.product_views.step_row](../../packages/frontend/src/web_app/components/product_views.py#L186)<br>[components.review_flow.flow_editor](../../packages/frontend/src/web_app/components/review_flow.py#L254)<br>[components.review_flow.flow_editor.menu](../../packages/frontend/src/web_app/components/review_flow.py#L252)<br>[components.tag_picker.tag_picker](../../packages/frontend/src/web_app/components/tag_picker.py#L175) |
| `True` [代入](../../packages/frontend/src/web_app/components/listing_editor.py#L420)<br>`True` [代入](../../packages/frontend/src/web_app/components/review_flow.py#L234)<br>`True` [代入](../../packages/frontend/src/web_app/components/tag_picker.py#L75)<br>`True` [代入](../../packages/frontend/src/web_app/components/tag_picker.py#L104)<br>`True` [代入](../../packages/frontend/src/web_app/components/tag_picker.py#L129) | `editor_dirty` | 表示先未特定 |
| `True` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L32)<br>`True` [代入](../../packages/frontend/src/web_app/actions/listing_editor.py#L161)<br>`True` [代入](../../packages/frontend/src/web_app/actions/listing_editor.py#L143)<br>`True` [代入](../../packages/frontend/src/web_app/components/product_views.py#L259)<br>`True` [代入](../../packages/frontend/src/web_app/components/review_flow.py#L394)<br>`True` [代入](../../packages/frontend/src/web_app/components/tag_picker.py#L89)<br>`True` [代入](../../packages/frontend/src/web_app/components/tag_picker.py#L94) | `keep_form` | 表示先未特定 |
| `応答 apis.access.keys()` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L92) | `keys` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L63)<br>[components.listing_editor.basic_fields](../../packages/frontend/src/web_app/components/listing_editor.py#L344)<br>[components.listing_editor.destinations](../../packages/frontend/src/web_app/components/listing_editor.py#L200)<br>[components.product_views.environment_settings](../../packages/frontend/src/web_app/components/product_views.py#L321)<br>[components.product_views.project_lifetime_preview](../../packages/frontend/src/web_app/components/product_views.py#L280)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `'掲載状態を更新しました'` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L38)<br>`PUBLISHED_SAVED if asset['published'] else DRAFT_SAVED` [代入](../../packages/frontend/src/web_app/actions/listing_editor.py#L178)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.products.operations()` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L94) | `op_policy` | 表示先未特定 |
| `応答 apis.products.policy()` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L95) | `policy` | 表示先未特定 |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L95) | `policy_directory` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L63)<br>[components.listing_editor.basic_fields](../../packages/frontend/src/web_app/components/listing_editor.py#L344)<br>[components.listing_editor.responsibility](../../packages/frontend/src/web_app/components/listing_editor.py#L134)<br>[components.product_views.environment_settings](../../packages/frontend/src/web_app/components/product_views.py#L305)<br>[components.product_views.project_lifetime_preview](../../packages/frontend/src/web_app/components/product_views.py#L280)<br>[components.review_flow.flow_trial](../../packages/frontend/src/web_app/components/review_flow.py#L401) |
| `応答 apis.products.publication_policy()` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L99) | `publication_policy` | [components.listing_editor.conditions](../../packages/frontend/src/web_app/components/listing_editor.py#L236)<br>[components.review_flow.flow_preview](../../packages/frontend/src/web_app/components/review_flow.py#L121) |
| この経路で代入未特定 | `registration_origin` | [components.listing_editor.cancel_registration](../../packages/frontend/src/web_app/components/listing_editor.py#L294) |
| `応答 apis.access.asset_requests()` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L107) | `rights` | 表示先未特定 |

<a name="screen-register"></a>

### APIを登録　`#/register`

- 親画面　`#/inventory`
- 閲覧権限　[provider](apis/authorization.md#provider)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/provider/api_register.py) · [描画](../../packages/frontend/src/web_app/components/listing_editor.py#L467)
- 初期読込　[編集で選択できる部署とプロジェクトを取得する。](../../packages/frontend/src/web_app/actions/listing_editor.py#L181)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `応答 apis.session.config()` [代入](../../packages/frontend/src/web_app/app.py#L62) | `config` | 描画処理で参照　[components.listing_editor.definition_fields](../../packages/frontend/src/web_app/components/listing_editor.py#L154)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L242) |
| この経路で代入未特定 | `detail` | 描画処理で参照　[components.review_flow.flow_trial.scenario](../../packages/frontend/src/web_app/components/review_flow.py#L348) |
| `True` [代入](../../packages/frontend/src/web_app/components/listing_editor.py#L420)<br>`True` [代入](../../packages/frontend/src/web_app/components/review_flow.py#L234)<br>`True` [代入](../../packages/frontend/src/web_app/components/tag_picker.py#L75)<br>`True` [代入](../../packages/frontend/src/web_app/components/tag_picker.py#L104)<br>`True` [代入](../../packages/frontend/src/web_app/components/tag_picker.py#L129) | `editor_dirty` | 表示先未特定 |
| `True` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L32)<br>`True` [代入](../../packages/frontend/src/web_app/actions/listing_editor.py#L161)<br>`True` [代入](../../packages/frontend/src/web_app/components/product_views.py#L259)<br>`True` [代入](../../packages/frontend/src/web_app/components/review_flow.py#L394)<br>`True` [代入](../../packages/frontend/src/web_app/components/tag_picker.py#L89)<br>`True` [代入](../../packages/frontend/src/web_app/components/tag_picker.py#L94) | `keep_form` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L63)<br>[components.listing_editor.basic_fields](../../packages/frontend/src/web_app/components/listing_editor.py#L344)<br>[components.listing_editor.destinations](../../packages/frontend/src/web_app/components/listing_editor.py#L200)<br>[components.product_views.environment_settings](../../packages/frontend/src/web_app/components/product_views.py#L321)<br>[components.product_views.project_lifetime_preview](../../packages/frontend/src/web_app/components/product_views.py#L280)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `'掲載状態を更新しました'` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L38)<br>`PUBLISHED_SAVED if asset['published'] else DRAFT_SAVED` [代入](../../packages/frontend/src/web_app/actions/listing_editor.py#L178)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/listing_editor.py#L183) | `policy_directory` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L63)<br>[components.listing_editor.basic_fields](../../packages/frontend/src/web_app/components/listing_editor.py#L344)<br>[components.listing_editor.responsibility](../../packages/frontend/src/web_app/components/listing_editor.py#L134)<br>[components.product_views.environment_settings](../../packages/frontend/src/web_app/components/product_views.py#L305)<br>[components.product_views.project_lifetime_preview](../../packages/frontend/src/web_app/components/product_views.py#L280)<br>[components.review_flow.flow_trial](../../packages/frontend/src/web_app/components/review_flow.py#L401) |
| `応答 apis.products.publication_policy()` [代入](../../packages/frontend/src/web_app/actions/listing_editor.py#L184) | `publication_policy` | [components.listing_editor.conditions](../../packages/frontend/src/web_app/components/listing_editor.py#L236)<br>[components.review_flow.flow_preview](../../packages/frontend/src/web_app/components/review_flow.py#L121) |
| `応答 apis.session.me().subject、状態 loaded_hash` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L176) | `registration_origin` | [components.listing_editor.cancel_registration](../../packages/frontend/src/web_app/components/listing_editor.py#L294) |

**関連する操作例**

- ［基本情報］で提供プロジェクトとAPI名を確認します。［API識別名］には呼び出しURLに使う一意な名前（例：stock-lookup）を入力します。 APIを下書き登録して公開する・手順2（`#/guide/publish`） · [画面定義](../../packages/frontend/src/web_app/pages/provider/api_register.py) · [`test_publish_and_apply_from_product_page`](../../tests/e2e/browser/test_product_publication.py)
- ［商品説明へ］を押し、［用途・説明］に商品の用途を入力します。説明のプレビューを確認して［接続先と仕様へ］を押します。 APIを下書き登録して公開する・手順3（`#/guide/publish`） · [画面定義](../../packages/frontend/src/web_app/pages/provider/api_register.py) · [`test_publish_and_apply_from_product_page`](../../tests/e2e/browser/test_product_publication.py)
- 基本版（検証）・準本番・本番から提供する接続先を選び、環境別の説明、規約、申請項目、承認順を設定します。 APIを下書き登録して公開する・手順4（`#/guide/publish`） · [画面定義](../../packages/frontend/src/web_app/pages/provider/api_register.py) · [`test_publish_and_apply_from_product_page`](../../tests/e2e/browser/test_product_publication.py)
- OpenAPI 3.0・3.1・3.2のYAMLまたはJSON（500KB以内）を選びます。JSONはYAMLに変換されます。指摘された項目を修正し、検証結果を確認します。変更内容を記入し、［保存して公開申請］または［下書きを保存］を押します。 APIを下書き登録して公開する・手順5（`#/guide/publish`） · [画面定義](../../packages/frontend/src/web_app/pages/provider/api_register.py) · [`test_publish_and_apply_from_product_page`](../../tests/e2e/browser/test_product_publication.py)、[`test_user_flow`](../../tests/e2e/browser/test_portal.py)
- 名称、説明、接続先、仕様を編集します。［変更の影響を確認］で再申請が必要な範囲を確認してから［変更を保存］を押します。 公開中のAPIの説明や仕様を変更する・手順2（`#/guide/edit`） · [画面定義](../../packages/frontend/src/web_app/pages/provider/api_register.py) · [`test_release_history`](../../tests/e2e/browser/test_requirement_flows.py)

<a name="screen-version-retirement/"></a>

### 旧版の提供終了を予約　`#/version-retirement/…`

- 親画面　`#/inventory`
- 閲覧権限　[provider](apis/authorization.md#provider)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/provider/version_retirement.py) · [描画](../../packages/frontend/src/web_app/components/version_retirement.py#L40)
- 初期読込　[対象商品の現在の版と終了予定を取得する。](../../packages/frontend/src/web_app/components/version_retirement.py#L17)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `True` [代入](../../packages/frontend/src/web_app/components/version_retirement.py#L31) | `keep_form` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`'旧版の提供終了を予約しました'` [代入](../../packages/frontend/src/web_app/components/version_retirement.py#L37) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.products.asset()` [代入](../../packages/frontend/src/web_app/components/version_retirement.py#L19) | `retiring_version` | [components.catalog.asset_icon](../../packages/frontend/src/web_app/components/catalog.py#L79)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38)<br>[components.version_retirement.view](../../packages/frontend/src/web_app/components/version_retirement.py#L64) |

## タスク

<a name="screen-inquiries"></a>

### 問い合わせ　`#/inquiries`

- メニュー　問い合わせ
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/tasks/inquiries.py) · [描画](../../packages/frontend/src/web_app/components/inquiries.py#L30)
- 初期読込　[表示中の問い合わせ一覧を取得する。](../../packages/frontend/src/web_app/actions/inquiries.py#L159)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `True` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L154)<br>`True` [代入](../../packages/frontend/src/web_app/app.py#L33) | `error` | 描画処理で参照　[runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L48) |
| `応答 apis.messages.inquiries()` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L188) | `inquiries` | 表示先未特定 |
| `incoming` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L179) | `inquiry_incoming` | [components.inquiries.inquiries](../../packages/frontend/src/web_app/components/inquiries.py#L51) |
| `ticket` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L165) | `inquiry_load_ticket` | 表示先未特定 |
| `0` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L193)<br>`offset` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L118)<br>`状態 inquiry_offset` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L179) | `inquiry_offset` | 描画処理で参照　[components.inquiries.inquiries](../../packages/frontend/src/web_app/components/inquiries.py#L61) |
| この経路で代入未特定 | `inquiry_receipt` | [components.inquiries.inquiries](../../packages/frontend/src/web_app/components/inquiries.py#L34) |
| `view` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L188) | `inquiry_view` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `'すでに回答済みです。先に確定した回答を表示しました。'` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L154)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `'incoming-inquiry-row:' + key` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L108)<br>`'own-inquiry-row:' + key` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L78)<br>`'incoming-inquiry-detail'` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L99)<br>`'own-inquiry-detail'` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L68) | `navigation_focus` | 表示先未特定 |

<a name="screen-inquiries/create"></a>

### 新しい問い合わせ　`#/inquiries/create`

- 親画面　`#/inquiries`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/tasks/inquiry_create.py) · [描画](../../packages/frontend/src/web_app/pages/tasks/inquiry_create.py#L10)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `str(event.target.value)` [代入](../../packages/frontend/src/web_app/components/inquiry_form.py#L25)<br>`str(event.target.value)` [代入](../../packages/frontend/src/web_app/components/inquiry_form.py#L28)<br>`{}` [代入](../../packages/frontend/src/web_app/pages/tasks/inquiry_create.py#L19) | `inquiry_form` | [components.inquiry_form.inquiry_form](../../packages/frontend/src/web_app/components/inquiry_form.py#L36) |
| `False` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L131) | `inquiry_incoming` | 表示先未特定 |
| `0` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L131) | `inquiry_offset` | 表示先未特定 |
| `応答 apis.messages.post_inquiry()` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L131) | `inquiry_receipt` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |

<a name="screen-mine"></a>

### 自分の申請　`#/mine`

利用申請のステータスと承認経路を確認できます。

- メニュー　自分の申請
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/tasks/my_requests.py) · [描画](../../packages/frontend/src/web_app/components/requests.py#L36)
- 初期読込　[提出済みまたは受信した申請を取得する。](../../packages/frontend/src/web_app/actions/requests.py#L139)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| この経路で代入未特定 | `busy` | 描画処理で参照　[components.requests.withdrawal_dialog.cancel](../../packages/frontend/src/web_app/components/requests.py#L92)<br>[components.requests.withdrawal_dialog.open_dialog](../../packages/frontend/src/web_app/components/requests.py#L83)<br>[components.requests.withdrawal_dialog.submit](../../packages/frontend/src/web_app/components/requests.py#L98) |
| `True` [代入](../../packages/frontend/src/web_app/actions/requests.py#L132)<br>`True` [代入](../../packages/frontend/src/web_app/app.py#L33) | `error` | 描画処理で参照　[runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L48) |
| `True` [代入](../../packages/frontend/src/web_app/actions/decision_confirmation.py#L25)<br>`True` [代入](../../packages/frontend/src/web_app/actions/decision_confirmation.py#L12) | `keep_form` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `'別の操作が先に確定したため、申請状況を更新しました。'` [代入](../../packages/frontend/src/web_app/actions/requests.py#L132)<br>`'申請状態を更新しました'` [代入](../../packages/frontend/src/web_app/actions/requests.py#L135)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.access.request_list()` [代入](../../packages/frontend/src/web_app/actions/requests.py#L141) | `rows` | 描画処理で参照　[components.requests.personal_requests](../../packages/frontend/src/web_app/components/requests.py#L42) |

**関連する操作例**

- 対象のAPIと環境を探し、ステータス欄で現在の段階と担当を確認します。 申請の結果を確認する・取り下げる・手順1（`#/guide/status`） · [画面定義](../../packages/frontend/src/web_app/pages/tasks/my_requests.py) · [`test_applicant_tracks_review`](../../tests/e2e/browser/test_requirement_flows.py)
- ［承認経路］を開くと、申請時の順番に沿って、各段階の担当・状態・判断理由を確認できます。 申請の結果を確認する・取り下げる・手順2（`#/guide/status`） · [画面定義](../../packages/frontend/src/web_app/pages/tasks/my_requests.py) · [`test_applicant_tracks_review`](../../tests/e2e/browser/test_requirement_flows.py)
- ［利用中］なら［APIを開く］で詳細に移ります。［却下］なら判断理由を確認します。 申請の結果を確認する・取り下げる・手順3（`#/guide/status`） · [画面定義](../../packages/frontend/src/web_app/pages/tasks/my_requests.py) · [`test_user_flow`](../../tests/e2e/browser/test_portal.py)
- 承認待ちの行で［申請を取り下げる］を押します。確認画面で商品・利用先・環境・対象を確かめ、理由を入力して［取り下げる］を押します。行の［取下げ理由］に入力した内容も引き継がれます。 申請の結果を確認する・取り下げる・手順4（`#/guide/status`） · [画面定義](../../packages/frontend/src/web_app/pages/tasks/my_requests.py) · [`test_withdraw_pending`](../../tests/e2e/browser/test_requirement_flows.py)
- ［自分の申請］の［利用中］の行から［APIを開く］を押します。 API仕様からリクエストを送る・手順1（`#/guide/invoke`） · [画面定義](../../packages/frontend/src/web_app/pages/tasks/my_requests.py) · [`test_user_flow`](../../tests/e2e/browser/test_portal.py)

<a name="screen-notifications"></a>

### 通知　`#/notifications`

- メニュー　通知
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/tasks/notifications.py) · [描画](../../packages/frontend/src/web_app/components/notifications.py#L78)
- 初期読込　[通知先と受信一覧を読み込む。](../../packages/frontend/src/web_app/pages/tasks/notifications.py#L13)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `pending` [代入](../../packages/frontend/src/web_app/app.py#L40)<br>`応答 apis.messages.unread().actionable` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L163) | `actionable` | [components.notifications.notices_view](../../packages/frontend/src/web_app/components/notifications.py#L93)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L200) |
| `count` [代入](../../packages/frontend/src/web_app/app.py#L40)<br>`応答 apis.messages.unread().unread` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L162) | `badge` | [components.notifications.notices_view](../../packages/frontend/src/web_app/components/notifications.py#L92)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L200) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `offset` [代入](../../packages/frontend/src/web_app/actions/notifications.py#L54) | `notice_offset` | 描画処理で参照　[components.notifications.notices_view](../../packages/frontend/src/web_app/components/notifications.py#L115)<br>[pages.tasks.notifications.load_notices](../../packages/frontend/src/web_app/pages/tasks/notifications.py#L16) |
| この経路で代入未特定 | `notice_receipt` | [components.notifications.notices_view](../../packages/frontend/src/web_app/components/notifications.py#L86) |
| `応答 apis.messages.notices()` [代入](../../packages/frontend/src/web_app/pages/tasks/notifications.py#L16) | `notices` | [components.notifications.notices_view](../../packages/frontend/src/web_app/components/notifications.py#L104) |
| `応答 apis.activity.targets()` [代入](../../packages/frontend/src/web_app/actions/management_targets.py#L20) | `targets` | 描画処理で参照　[components.notifications.notices_view](../../packages/frontend/src/web_app/components/notifications.py#L95) |

**関連する操作例**

- ［通知］→［利用者に通知を送る］を開きます。 利用プロジェクトへお知らせを送る・手順1（`#/guide/notice`） · [画面定義](../../packages/frontend/src/web_app/pages/tasks/notifications.py) · [`test_governance_console`](../../tests/e2e/browser/test_portal.py)
- 送信先を確認し、件名と本文を入力して［通知を送信］を押します。 利用プロジェクトへお知らせを送る・手順2（`#/guide/notice`） · [画面定義](../../packages/frontend/src/web_app/pages/tasks/notifications.py) · [`test_governance_console`](../../tests/e2e/browser/test_portal.py)

<a name="screen-notifications/create"></a>

### 利用者に通知を送る　`#/notifications/create`

- 親画面　`#/notifications`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/tasks/notice_create.py) · [描画](../../packages/frontend/src/web_app/components/notifications.py#L126)
- 初期読込　[管理できる申請を取得する。](../../packages/frontend/src/web_app/actions/management_targets.py#L18)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.notifications.notice_form](../../packages/frontend/src/web_app/components/notifications.py#L52)<br>[components.work_tabs.destination_list](../../packages/frontend/src/web_app/components/work_tabs.py#L94)<br>[components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `'通知を送信しました'` [代入](../../packages/frontend/src/web_app/actions/notifications.py#L43)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `入力 notify-target、応答 apis.messages.notice().id、状態 me、状態 targets` [代入](../../packages/frontend/src/web_app/actions/notifications.py#L42) | `notice_receipt` | 表示先未特定 |
| `応答 apis.activity.targets()` [代入](../../packages/frontend/src/web_app/actions/management_targets.py#L20) | `targets` | 描画処理で参照　[components.notifications.notice_create](../../packages/frontend/src/web_app/components/notifications.py#L137) |

<a name="screen-provider-inquiries"></a>

### 提供元への問い合わせ　`#/provider-inquiries`

- メニュー　提供元への問い合わせ
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/tasks/provider_inquiries.py) · [描画](../../packages/frontend/src/web_app/components/provider_inquiries.py#L131)
- 初期読込　[現在の権限で作成した一覧に実在する受付だけを開く。](../../packages/frontend/src/web_app/actions/provider_inquiries.py#L40)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `ticket` [代入](../../packages/frontend/src/web_app/actions/provider_inquiries.py#L44) | `provider_inquiry_read` | 表示先未特定 |
| `None` [代入](../../packages/frontend/src/web_app/actions/provider_inquiries.py#L44)<br>`応答 apis.client.request_object()、応答 apis.client.request_rows()` [代入](../../packages/frontend/src/web_app/actions/provider_inquiries.py#L70) | `provider_inquiry_snapshot` | 表示先未特定 |

<a name="screen-provider-inquiries/create/"></a>

### 提供元への問い合わせを作成　`#/provider-inquiries/create/…`

- 親画面　`#/provider-inquiries`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/tasks/provider_inquiry_create.py) · [描画](../../packages/frontend/src/web_app/components/provider_inquiries.py#L13)
- 初期読込　[対象商品名と提供元は公開APIから再取得する。](../../packages/frontend/src/web_app/actions/provider_inquiries.py#L81)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `None` [代入](../../packages/frontend/src/web_app/actions/provider_inquiries.py#L85)<br>`応答 apis.products.asset()` [代入](../../packages/frontend/src/web_app/actions/provider_inquiries.py#L90)<br>`bool(event.target.checked)` [代入](../../packages/frontend/src/web_app/components/provider_inquiries.py#L31)<br>`str(event.target.value)` [代入](../../packages/frontend/src/web_app/components/provider_inquiries.py#L28)<br>`str(event.target.value)` [代入](../../packages/frontend/src/web_app/components/provider_inquiries.py#L25) | `provider_inquiry_form` | [components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38)<br>[components.provider_inquiries.provider_inquiry_create](../../packages/frontend/src/web_app/components/provider_inquiries.py#L21) |

<a name="screen-tasks"></a>

### タスクボード　`#/tasks`

- メニュー　自分の対応待ち
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/tasks/task_board.py) · [描画](../../packages/frontend/src/web_app/components/task_board.py#L173)
- 初期読込　[閲覧者に許可された申請と問い合わせを一緒に取得する。](../../packages/frontend/src/web_app/actions/task_board.py#L17)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L231) | `active_board_offsets` | 表示先未特定 |
| `状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L233) | `active_board_view` | 表示先未特定 |
| `(asset['id'], asset['revision'], str(exc))` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L74)<br>`入力 'publication-node-' + asset['id']、入力 field_id、応答 apis.products.asset().spec` [代入](../../packages/frontend/src/web_app/actions/publication_receipt.py#L32)<br>`入力 review-scope` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L323)<br>`応答 apis.messages.assignment_candidates()` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L299)<br>`応答 apis.access.request_list()、応答 apis.client.request_rows()、応答 apis.messages.inquiry_board()、応答 apis.messages.task_reviews()、応答 apis.products.publication_requests()、状態 active_board_offsets、状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L149)<br>`応答 apis.access.request_list()、応答 apis.client.request_rows()、応答 apis.messages.inquiry_board()、応答 apis.messages.task_reviews()、応答 apis.products.publication_requests()、状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L149)<br>`board_location()` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L417)<br>`review_viewer()` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L270)<br>`状態 error、状態 message` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L281)<br>`True` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L283)<br>`状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L380)<br>`(detail, args)` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L341)<br>`状態 board、状態 me` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L316)<br>`{'scope': 'actionable', 'lane': 'すべて'}` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L248)<br>`{'scope': 'all', 'lane': '完了'}` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L250)<br>`{'scope': 'all', 'lane': '判断履歴'}` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L252) | `board` | [components.catalog.asset_icon](../../packages/frontend/src/web_app/components/catalog.py#L79)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L61)<br>[components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38)<br>[components.pagination.pagination](../../packages/frontend/src/web_app/components/pagination.py#L54)<br>[components.product_views.publication_progress](../../packages/frontend/src/web_app/components/product_views.py#L107)<br>[components.product_views.review_node_field](../../packages/frontend/src/web_app/components/product_views.py#L76)<br>[components.request_progress.approval_timeline.point](../../packages/frontend/src/web_app/components/request_progress.py#L69)<br>[components.request_progress.request_progress](../../packages/frontend/src/web_app/components/request_progress.py#L142)<br>[components.request_progress.request_status](../../packages/frontend/src/web_app/components/request_progress.py#L39)<br>[components.review_flow.flow_preview](../../packages/frontend/src/web_app/components/review_flow.py#L121)<br>[components.task_board.board_list](../../packages/frontend/src/web_app/components/task_board.py#L381)<br>[components.task_board.board_toolbar](../../packages/frontend/src/web_app/components/task_board.py#L252)<br>[components.task_board.completion_counts](../../packages/frontend/src/web_app/components/task_board.py#L197)<br>[components.task_board.task_detail_body](../../packages/frontend/src/web_app/components/task_board.py#L169)<br>[components.task_board.ticket](../../packages/frontend/src/web_app/components/task_board.py#L45)<br>[components.task_detail._next_saved_access_stage](../../packages/frontend/src/web_app/components/task_detail.py#L211)<br>[components.task_detail.assignment_field](../../packages/frontend/src/web_app/components/task_detail.py#L133)<br>[components.task_detail.history_detail](../../packages/frontend/src/web_app/components/task_detail.py#L347)<br>[components.task_detail.inquiry_detail](../../packages/frontend/src/web_app/components/task_detail.py#L308)<br>[components.task_detail.publication_material](../../packages/frontend/src/web_app/components/task_detail.py#L163)<br>[components.task_detail.review_detail](../../packages/frontend/src/web_app/components/task_detail.py#L224) |
| `event.currentTarget.id` [代入](../../packages/frontend/src/web_app/components/task_detail.py#L41) | `dragged_task` | 描画処理で参照　[components.task_detail.drag_over](../../packages/frontend/src/web_app/components/task_detail.py#L53) |
| `True` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L154)<br>`False` [代入](../../packages/frontend/src/web_app/actions/publication_receipt.py#L43)<br>`True` [代入](../../packages/frontend/src/web_app/actions/requests.py#L132)<br>`True` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L251)<br>`True` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L255)<br>`状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L377)<br>`状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L386)<br>`True` [代入](../../packages/frontend/src/web_app/app.py#L33) | `error` | 描画処理で参照　[runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L48) |
| `True` [代入](../../packages/frontend/src/web_app/actions/decision_confirmation.py#L25)<br>`True` [代入](../../packages/frontend/src/web_app/actions/decision_confirmation.py#L12)<br>`True` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L336) | `keep_form` | 表示先未特定 |
| `path` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L420)<br>`状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L420)<br>`状態 board、状態 me` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L420)<br>`'#/tasks'` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L292)<br>`target` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L391)<br>`URL location.hash` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L239) | `loaded_hash` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.catalog.asset_icon](../../packages/frontend/src/web_app/components/catalog.py#L79)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.task_board.board_list](../../packages/frontend/src/web_app/components/task_board.py#L381)<br>[components.task_board.board_toolbar](../../packages/frontend/src/web_app/components/task_board.py#L252)<br>[components.task_board.completion_counts](../../packages/frontend/src/web_app/components/task_board.py#L197)<br>[components.task_board.ticket](../../packages/frontend/src/web_app/components/task_board.py#L45)<br>[components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `'すでに回答済みです。先に確定した回答を表示しました。'` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L154)<br>`'公開申請の判断を記録しました'` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L81)<br>`状態 board` [代入](../../packages/frontend/src/web_app/actions/publication_receipt.py#L43)<br>`'別の操作が先に確定したため、申請状況を更新しました。'` [代入](../../packages/frontend/src/web_app/actions/requests.py#L132)<br>`'申請状態を更新しました'` [代入](../../packages/frontend/src/web_app/actions/requests.py#L135)<br>`'✓ タスクキー・件名・リンクをコピーしました'` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L96)<br>`f'{exc}\u3000最新のタスクを取得できません。再読み込みしてください。'` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L251)<br>`f'{exc}\u3000最新のタスクを表示しました。'` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L255)<br>`状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L377)<br>`状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L386)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `'heading'` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L277) | `navigation_focus` | 表示先未特定 |
| この経路で代入未特定 | `policy_directory` | 描画処理で参照　[components.product_views.approval_options](../../packages/frontend/src/web_app/components/product_views.py#L143) |
| `状態 loaded_hash` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L230) | `task_from_notifications` | 描画処理で参照　[components.task_board.board_toolbar](../../packages/frontend/src/web_app/components/task_board.py#L265) |

<a name="screen-tasks/"></a>

### タスク詳細　`#/tasks/…`

- 主操作　現在の段階で担当する操作を選ぶ。承認と却下では結果が異なるため、却下時は理由と対象を確認する。
- 親画面　`#/tasks`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/tasks/task_detail.py) · [描画](../../packages/frontend/src/web_app/components/task_board.py#L128)
- 初期読込　[直接開いたタスクを現在の閲覧権限で取得する。](../../packages/frontend/src/web_app/actions/task_board.py#L60)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L231) | `active_board_offsets` | 表示先未特定 |
| `状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L233) | `active_board_view` | 表示先未特定 |
| `(asset['id'], asset['revision'], str(exc))` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L74)<br>`入力 'publication-node-' + asset['id']、入力 field_id、応答 apis.products.asset().spec` [代入](../../packages/frontend/src/web_app/actions/publication_receipt.py#L32)<br>`入力 review-scope` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L323)<br>`応答 apis.messages.assignment_candidates()` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L299)<br>`応答 apis.access.request_list()、応答 apis.client.request_rows()、応答 apis.messages.inquiry_board()、応答 apis.messages.task_reviews()、応答 apis.products.publication_requests()、状態 active_board_offsets、状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L149)<br>`応答 apis.access.request_list()、応答 apis.client.request_rows()、応答 apis.messages.inquiry_board()、応答 apis.messages.task_reviews()、応答 apis.products.publication_requests()、状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L149)<br>`状態 active_board_view` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L66)<br>`board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L72)<br>`board_location()` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L417)<br>`review_viewer()` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L270)<br>`状態 error、状態 message` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L281)<br>`True` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L283)<br>`状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L380)<br>`(detail, args)` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L341)<br>`状態 board、状態 me` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L316) | `board` | [components.catalog.asset_icon](../../packages/frontend/src/web_app/components/catalog.py#L79)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L61)<br>[components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38)<br>[components.pagination.pagination](../../packages/frontend/src/web_app/components/pagination.py#L54)<br>[components.product_views.publication_progress](../../packages/frontend/src/web_app/components/product_views.py#L107)<br>[components.product_views.review_node_field](../../packages/frontend/src/web_app/components/product_views.py#L76)<br>[components.request_progress.approval_timeline.point](../../packages/frontend/src/web_app/components/request_progress.py#L69)<br>[components.request_progress.request_progress](../../packages/frontend/src/web_app/components/request_progress.py#L142)<br>[components.request_progress.request_status](../../packages/frontend/src/web_app/components/request_progress.py#L39)<br>[components.review_flow.flow_preview](../../packages/frontend/src/web_app/components/review_flow.py#L121)<br>[components.task_board.board_list](../../packages/frontend/src/web_app/components/task_board.py#L381)<br>[components.task_board.board_toolbar](../../packages/frontend/src/web_app/components/task_board.py#L252)<br>[components.task_board.completion_counts](../../packages/frontend/src/web_app/components/task_board.py#L197)<br>[components.task_board.task_detail_body](../../packages/frontend/src/web_app/components/task_board.py#L169)<br>[components.task_board.ticket](../../packages/frontend/src/web_app/components/task_board.py#L45)<br>[components.task_detail._next_saved_access_stage](../../packages/frontend/src/web_app/components/task_detail.py#L211)<br>[components.task_detail.assignment_field](../../packages/frontend/src/web_app/components/task_detail.py#L133)<br>[components.task_detail.history_detail](../../packages/frontend/src/web_app/components/task_detail.py#L347)<br>[components.task_detail.inquiry_detail](../../packages/frontend/src/web_app/components/task_detail.py#L308)<br>[components.task_detail.publication_material](../../packages/frontend/src/web_app/components/task_detail.py#L163)<br>[components.task_detail.review_detail](../../packages/frontend/src/web_app/components/task_detail.py#L224) |
| `event.currentTarget.id` [代入](../../packages/frontend/src/web_app/components/task_detail.py#L41) | `dragged_task` | 描画処理で参照　[components.task_detail.drag_over](../../packages/frontend/src/web_app/components/task_detail.py#L53) |
| `True` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L154)<br>`False` [代入](../../packages/frontend/src/web_app/actions/publication_receipt.py#L43)<br>`True` [代入](../../packages/frontend/src/web_app/actions/requests.py#L132)<br>`True` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L251)<br>`True` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L255)<br>`状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L377)<br>`状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L386)<br>`True` [代入](../../packages/frontend/src/web_app/app.py#L33) | `error` | 描画処理で参照　[runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L48) |
| `True` [代入](../../packages/frontend/src/web_app/actions/decision_confirmation.py#L25)<br>`True` [代入](../../packages/frontend/src/web_app/actions/decision_confirmation.py#L12)<br>`True` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L336) | `keep_form` | 表示先未特定 |
| `path` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L420)<br>`状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L420)<br>`状態 board、状態 me` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L420)<br>`'#/tasks'` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L292)<br>`target` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L391)<br>`URL location.hash` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L239) | `loaded_hash` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.catalog.asset_icon](../../packages/frontend/src/web_app/components/catalog.py#L79)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.task_board.board_list](../../packages/frontend/src/web_app/components/task_board.py#L381)<br>[components.task_board.board_toolbar](../../packages/frontend/src/web_app/components/task_board.py#L252)<br>[components.task_board.completion_counts](../../packages/frontend/src/web_app/components/task_board.py#L197)<br>[components.task_board.ticket](../../packages/frontend/src/web_app/components/task_board.py#L45)<br>[components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `'すでに回答済みです。先に確定した回答を表示しました。'` [代入](../../packages/frontend/src/web_app/actions/inquiries.py#L154)<br>`'公開申請の判断を記録しました'` [代入](../../packages/frontend/src/web_app/actions/listing_data.py#L81)<br>`状態 board` [代入](../../packages/frontend/src/web_app/actions/publication_receipt.py#L43)<br>`'別の操作が先に確定したため、申請状況を更新しました。'` [代入](../../packages/frontend/src/web_app/actions/requests.py#L132)<br>`'申請状態を更新しました'` [代入](../../packages/frontend/src/web_app/actions/requests.py#L135)<br>`'✓ タスクキー・件名・リンクをコピーしました'` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L96)<br>`f'{exc}\u3000最新のタスクを取得できません。再読み込みしてください。'` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L251)<br>`f'{exc}\u3000最新のタスクを表示しました。'` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L255)<br>`状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L377)<br>`状態 board` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L386)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `'heading'` [代入](../../packages/frontend/src/web_app/actions/task_board.py#L277) | `navigation_focus` | 表示先未特定 |
| この経路で代入未特定 | `policy_directory` | 描画処理で参照　[components.product_views.approval_options](../../packages/frontend/src/web_app/components/product_views.py#L143) |
| この経路で代入未特定 | `task_from_notifications` | 描画処理で参照　[components.task_board.board_toolbar](../../packages/frontend/src/web_app/components/task_board.py#L265) |

## 組織・管理

<a name="screen-alerts"></a>

### アラート　`#/alerts`

- メニュー　アラート
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/alerts.py) · [描画](../../packages/frontend/src/web_app/components/alerts.py#L75)
- 初期読込　[設定可能な対象と現在のルールを読み込む。](../../packages/frontend/src/web_app/pages/organization/alerts.py#L13)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `応答 apis.activity.alerts()` [代入](../../packages/frontend/src/web_app/pages/organization/alerts.py#L16) | `rules` | [components.alerts.alerts_view](../../packages/frontend/src/web_app/components/alerts.py#L99)<br>[components.alerts.rule_cell](../../packages/frontend/src/web_app/components/alerts.py#L134)<br>[components.alerts.rule_observation](../../packages/frontend/src/web_app/components/alerts.py#L66)<br>[components.alerts.rule_window](../../packages/frontend/src/web_app/components/alerts.py#L46)<br>[components.catalog.asset_icon](../../packages/frontend/src/web_app/components/catalog.py#L79) |
| `応答 apis.activity.targets()` [代入](../../packages/frontend/src/web_app/actions/management_targets.py#L20) | `targets` | 表示先未特定 |

**関連する操作例**

- ［アラート］の［利用件数のアラートを設定］を開き、対象の利用申請と集計期間を選び、［しきい値（件）］を入力します。 呼び出し回数が上限に達したら通知する・手順1（`#/guide/alerts`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/alerts.py) · [`test_governance_console`](../../tests/e2e/browser/test_portal.py)
- 通知だけなら［通知する］を選びます。次の集計期間まで呼び出しを止めるには［通知し、次の期間まで停止］を選びます。 呼び出し回数が上限に達したら通知する・手順2（`#/guide/alerts`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/alerts.py) · [`test_governance_console`](../../tests/e2e/browser/test_portal.py)
- ［ルールを保存］を押します。保存時にカウンターがリセットされます。 呼び出し回数が上限に達したら通知する・手順3（`#/guide/alerts`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/alerts.py) · [`test_governance_console`](../../tests/e2e/browser/test_portal.py)

<a name="screen-alerts/create"></a>

### 利用件数のアラートを設定　`#/alerts/create`

- 親画面　`#/alerts`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/alert_create.py) · [描画](../../packages/frontend/src/web_app/components/alerts.py#L137)
- 初期読込　[管理できる申請を取得する。](../../packages/frontend/src/web_app/actions/management_targets.py#L18)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `'アラート設定を保存しました'` [代入](../../packages/frontend/src/web_app/actions/alerts.py#L34)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.activity.targets()` [代入](../../packages/frontend/src/web_app/actions/management_targets.py#L20) | `targets` | 表示先未特定 |

<a name="screen-attributes/"></a>

### 属性値の画面を定義する　`#/attributes/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L28)
- メニュー　[閲覧者に応じて項目を生成](../../packages/frontend/src/web_app/actions/workspace.py#L38)
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/attributes.py) · [描画](../../packages/frontend/src/web_app/components/workspace.py#L232)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L58)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| この経路で代入未特定 | `busy` | 描画処理で参照　[components.workspace.project_stop_dialog.cancel](../../packages/frontend/src/web_app/components/workspace.py#L54)<br>[components.workspace.project_stop_dialog.open_dialog](../../packages/frontend/src/web_app/components/workspace.py#L49)<br>[components.workspace.project_stop_dialog.submit](../../packages/frontend/src/web_app/components/workspace.py#L60) |
| `応答 apis.access.limits()、状態 me、状態 workspace` [代入](../../packages/frontend/src/web_app/components/credential_views.py#L146) | `credential_limit` | [components.credential_views.limit_view](../../packages/frontend/src/web_app/components/credential_views.py#L167)<br>[components.credential_views.number](../../packages/frontend/src/web_app/components/credential_views.py#L58) |
| `状態 me` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L161) | `dashboard_project_choice` | 表示先未特定 |
| `状態 directory_descending` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L122) | `directory_descending` | 描画処理で参照　[components.workspace_views.directory_rows](../../packages/frontend/src/web_app/components/workspace_views.py#L67)<br>[components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L119) |
| `状態 api_list_origin、状態 loaded_hash` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L238) | `directory_origin` | [components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38) |
| `True` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L177) | `keep_form` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `入力 org-leader、入力 org-subject、入力 org-title、応答 apis.organization.members().next、状態 workspace` [代入](../../packages/frontend/src/web_app/components/workspace_members.py#L158) | `member_form` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.workspace_members.affiliation_editor](../../packages/frontend/src/web_app/components/workspace_members.py#L193) |
| `'API利用を' + verb + 'しました'` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L165)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`'有効期限の上限を保存しました'` [代入](../../packages/frontend/src/web_app/components/credential_views.py#L156)<br>`'所属と役職を保存しました'` [代入](../../packages/frontend/src/web_app/components/workspace_members.py#L179)<br>`'所属を解除しました'` [代入](../../packages/frontend/src/web_app/components/workspace_members.py#L35)<br>`label + 'を削除しました'` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L327)<br>`label + 'を移管しました'` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L363)<br>`label + 'を移管しました'` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L354)<br>`label + 'を保存しました'` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L248) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.organization.transfer_unit().receipt` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L350) | `project_transfer_receipt` | [components.workspace_views.retirement_form](../../packages/frontend/src/web_app/components/workspace_views.py#L374) |
| `応答 apis.activity.stop_reason().stop_reason` [代入](../../packages/frontend/src/web_app/actions/stop_reason.py#L37) | `stop_reason_result` | [components.stop_reason.stop_reason_reference](../../packages/frontend/src/web_app/components/stop_reason.py#L23) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L79) | `workspace` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38)<br>[components.credential_views.number](../../packages/frontend/src/web_app/components/credential_views.py#L57)<br>[components.member_identity.full_name_cell](../../packages/frontend/src/web_app/components/member_identity.py#L12)<br>[components.workspace.project_stop_dialog](../../packages/frontend/src/web_app/components/workspace.py#L76)<br>[components.workspace.unit_detail](../../packages/frontend/src/web_app/components/workspace.py#L181)<br>[components.workspace.unit_heading](../../packages/frontend/src/web_app/components/workspace.py#L133)<br>[components.workspace_members.affiliation_editor](../../packages/frontend/src/web_app/components/workspace_members.py#L193)<br>[components.workspace_members.members_view](../../packages/frontend/src/web_app/components/workspace_members.py#L63)<br>[components.workspace_monitor.monitoring_view](../../packages/frontend/src/web_app/components/workspace_monitor.py#L72)<br>[components.workspace_views.retirement_form](../../packages/frontend/src/web_app/components/workspace_views.py#L374)<br>[components.workspace_views.unit_editor](../../packages/frontend/src/web_app/components/workspace_views.py#L254) |
| `応答 apis.organization.workspace().my_units、状態 me` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L90) | `workspace_product_counts` | [components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L190) |
| `request` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L61) | `workspace_request` | 表示先未特定 |
| `応答 apis.organization.unit_summaries().units` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L122) | `workspace_summaries` | [components.workspace_views.summary_cells](../../packages/frontend/src/web_app/components/workspace_views.py#L82) |
| `応答 apis.organization.unit_usage()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L131) | `workspace_usage` | [components.member_identity.full_name_cell](../../packages/frontend/src/web_app/components/member_identity.py#L12)<br>[components.workspace_monitor.breakdown](../../packages/frontend/src/web_app/components/workspace_monitor.py#L28)<br>[components.workspace_monitor.monitoring_view](../../packages/frontend/src/web_app/components/workspace_monitor.py#L51) |

<a name="screen-audit"></a>

### 業務操作履歴　`#/audit`

- メニュー　業務操作履歴
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/operation_history.py) · [描画](../../packages/frontend/src/web_app/components/audit.py#L40)
- 初期読込　[現在のページの操作履歴を取得する。](../../packages/frontend/src/web_app/pages/organization/operation_history.py#L11)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| この経路で代入未特定 | `access_download_notice` | [components.audit.audit_view](../../packages/frontend/src/web_app/components/audit.py#L71) |
| `入力 audit-action` [代入](../../packages/frontend/src/web_app/actions/audit.py#L18) | `audit_action` | [components.audit.audit_search](../../packages/frontend/src/web_app/components/audit.py#L26)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72) |
| `DownloadNotice(selection, filename, count)` [代入](../../packages/frontend/src/web_app/actions/audit.py#L55) | `audit_download_notice` | [components.audit.audit_view](../../packages/frontend/src/web_app/components/audit.py#L72) |
| `入力 audit-id` [代入](../../packages/frontend/src/web_app/actions/audit.py#L18) | `audit_id` | [components.audit.audit_search](../../packages/frontend/src/web_app/components/audit.py#L25)<br>[components.audit.audit_view](../../packages/frontend/src/web_app/components/audit.py#L57)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72) |
| `0` [代入](../../packages/frontend/src/web_app/actions/audit.py#L18)<br>`offset` [代入](../../packages/frontend/src/web_app/actions/audit.py#L24) | `audit_offset` | 描画処理で参照　[pages.organization.operation_history.load_audit](../../packages/frontend/src/web_app/pages/organization/operation_history.py#L17) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `entry` [代入](../../packages/frontend/src/web_app/routing/audit_navigation.py#L22) | `pending_audit_return` | 表示先未特定 |
| `応答 apis.activity.audit()` [代入](../../packages/frontend/src/web_app/pages/organization/operation_history.py#L13) | `rows` | [components.audit.audit_view](../../packages/frontend/src/web_app/components/audit.py#L85) |
| `応答 apis.activity.stop_reason().stop_reason` [代入](../../packages/frontend/src/web_app/actions/stop_reason.py#L37) | `stop_reason_result` | [components.stop_reason.stop_reason_reference](../../packages/frontend/src/web_app/components/stop_reason.py#L23) |

**関連する操作例**

- ［業務操作履歴］の［検索条件］を開き、［操作］で［承認］や［掲載内容変更］などを選んで［絞り込む］を押します。 誰が承認・変更したかを業務操作履歴で確認する・手順1（`#/guide/audit`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/operation_history.py) · [`test_auditor_cross_checks_exports`](../../tests/e2e/browser/test_requirement_flows.py)
- 特定の呼び出しを追う場合は、実行結果のリクエストIDも入力します。 誰が承認・変更したかを業務操作履歴で確認する・手順2（`#/guide/audit`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/operation_history.py) · [`test_auditor_cross_checks_exports`](../../tests/e2e/browser/test_requirement_flows.py)
- 一覧の記録時刻（端末時刻）、操作した人、対象のAPIと環境を確認します。検索条件に合う履歴を保存するには［ダウンロード］を押します。 誰が承認・変更したかを業務操作履歴で確認する・手順3（`#/guide/audit`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/operation_history.py) · [`test_auditor_cross_checks_exports`](../../tests/e2e/browser/test_requirement_flows.py)

<a name="screen-audit-logs"></a>

### 監査履歴　`#/audit-logs`

- メニュー　監査履歴
- 閲覧権限　[audit](apis/authorization.md#audit)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/audit_logs.py) · [描画](../../packages/frontend/src/web_app/pages/organization/audit_logs.py#L11)
- 初期読込　[閲覧範囲を確認して一覧を読み込む。](../../packages/frontend/src/web_app/actions/logs.py#L300)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `DownloadNotice(selection, filename, count)` [代入](../../packages/frontend/src/web_app/actions/logs.py#L253) | `access_download_notice` | [components.logs.logs_view](../../packages/frontend/src/web_app/components/logs.py#L80) |
| `entry.trace` [代入](../../packages/frontend/src/web_app/actions/logs.py#L80)<br>`''` [代入](../../packages/frontend/src/web_app/actions/logs.py#L304) | `access_id` | [components.activity_filters.filters_view](../../packages/frontend/src/web_app/components/activity_filters.py#L98)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72) |
| `''` [代入](../../packages/frontend/src/web_app/routing/audit_navigation.py#L14) | `audit_action` | 表示先未特定 |
| `状態 log_rows` [代入](../../packages/frontend/src/web_app/routing/audit_navigation.py#L14) | `audit_id` | 表示先未特定 |
| `True` [代入](../../packages/frontend/src/web_app/actions/logs.py#L365) | `audit_list_retry_pending` | 描画処理で参照　[components.logs.logs_view](../../packages/frontend/src/web_app/components/logs.py#L67) |
| `full_audit_viewer()` [代入](../../packages/frontend/src/web_app/actions/logs.py#L114)<br>`subject` [代入](../../packages/frontend/src/web_app/actions/logs.py#L385) | `audit_list_viewer` | 表示先未特定 |
| `audit_log_labels(reader, pending.filters['unit'], fresh)` [代入](../../packages/frontend/src/web_app/actions/logs.py#L345)<br>`audit_log_labels(reader, ctx['filters']['unit'], dimensions)` [代入](../../packages/frontend/src/web_app/actions/logs.py#L362) | `audit_log_labels` | 表示先未特定 |
| `0` [代入](../../packages/frontend/src/web_app/routing/audit_navigation.py#L14) | `audit_offset` | 表示先未特定 |
| `状態 filters、状態 log_rows` [代入](../../packages/frontend/src/web_app/actions/logs.py#L276)<br>`状態 log_rows` [代入](../../packages/frontend/src/web_app/actions/logs.py#L276) | `audit_pair_target` | 表示先未特定 |
| `状態 filters、状態 log_period、状態 log_rows` [代入](../../packages/frontend/src/web_app/actions/logs.py#L48) | `audit_return` | 表示先未特定 |
| `generation` [代入](../../packages/frontend/src/web_app/actions/logs.py#L80) | `audit_return_generation` | 表示先未特定 |
| `options` [代入](../../packages/frontend/src/web_app/actions/activity.py#L63)<br>`fresh.options` [代入](../../packages/frontend/src/web_app/actions/logs.py#L344) | `dims` | [components.activity_filters.filter_form.choice](../../packages/frontend/src/web_app/components/activity_filters.py#L122)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.list_layout.disclosure](../../packages/frontend/src/web_app/components/list_layout.py#L21)<br>[components.logs.logs_view](../../packages/frontend/src/web_app/components/logs.py#L118) |
| `状態 filters` [代入](../../packages/frontend/src/web_app/actions/activity.py#L61)<br>`pending.filters.copy()` [代入](../../packages/frontend/src/web_app/actions/logs.py#L344) | `filters` | [components.activity_filters.filter_form](../../packages/frontend/src/web_app/components/activity_filters.py#L179)<br>[components.activity_filters.filter_form.choice](../../packages/frontend/src/web_app/components/activity_filters.py#L122)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.list_layout.disclosure](../../packages/frontend/src/web_app/components/list_layout.py#L21)<br>[components.logs.request_link](../../packages/frontend/src/web_app/components/logs.py#L48)<br>[components.period_picker.absolute_period](../../packages/frontend/src/web_app/components/period_picker.py#L121)<br>[components.period_picker.period_choice](../../packages/frontend/src/web_app/components/period_picker.py#L113) |
| `0` [代入](../../packages/frontend/src/web_app/actions/logs.py#L80)<br>`offset` [代入](../../packages/frontend/src/web_app/actions/logs.py#L383)<br>`状態 log_offset` [代入](../../packages/frontend/src/web_app/actions/logs.py#L383)<br>`0` [代入](../../packages/frontend/src/web_app/actions/logs.py#L304) | `log_offset` | [components.pagination.pagination](../../packages/frontend/src/web_app/components/pagination.py#L54) |
| `entry.period.copy()` [代入](../../packages/frontend/src/web_app/actions/logs.py#L114)<br>`状態 log_period` [代入](../../packages/frontend/src/web_app/actions/logs.py#L383) | `log_period` | 表示先未特定 |
| `応答 apis.activity.logs()` [代入](../../packages/frontend/src/web_app/actions/logs.py#L114)<br>`応答 apis.activity.logs()` [代入](../../packages/frontend/src/web_app/actions/logs.py#L383) | `log_rows` | [components.activity_filters.filter_form.choice](../../packages/frontend/src/web_app/components/activity_filters.py#L122)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.logs.logs_view](../../packages/frontend/src/web_app/components/logs.py#L120)<br>[components.logs.request_link](../../packages/frontend/src/web_app/components/logs.py#L48)<br>[components.pagination.pagination](../../packages/frontend/src/web_app/components/pagination.py#L54) |
| `scope` [代入](../../packages/frontend/src/web_app/actions/logs.py#L304) | `log_scope` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `selected` [代入](../../packages/frontend/src/web_app/actions/logs.py#L313) | `personal_log_label_read` | 表示先未特定 |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/activity.py#L59)<br>`fresh.workspace` [代入](../../packages/frontend/src/web_app/actions/logs.py#L344) | `workspace` | [components.activity_filters.filter_form.choice](../../packages/frontend/src/web_app/components/activity_filters.py#L122)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.list_layout.disclosure](../../packages/frontend/src/web_app/components/list_layout.py#L21)<br>[components.logs.logs_view](../../packages/frontend/src/web_app/components/logs.py#L125) |

<a name="screen-audit-logs/"></a>

### 監査履歴詳細　`#/audit-logs/…`

- 親画面　`#/audit-logs`
- 閲覧権限　[audit](apis/authorization.md#audit)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/audit_log_detail.py) · [描画](../../packages/frontend/src/web_app/components/logs.py#L145)
- 初期読込　[一覧を経由しない詳細では、閲覧できた記録と同じ範囲で名称を補う。](../../packages/frontend/src/web_app/actions/logs.py#L421)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `''` [代入](../../packages/frontend/src/web_app/routing/audit_navigation.py#L14) | `audit_action` | 表示先未特定 |
| `状態 log_detail` [代入](../../packages/frontend/src/web_app/routing/audit_navigation.py#L14) | `audit_id` | 表示先未特定 |
| `audit_log_labels(reader, unit, names)` [代入](../../packages/frontend/src/web_app/actions/logs.py#L455) | `audit_log_labels` | 表示先未特定 |
| `0` [代入](../../packages/frontend/src/web_app/routing/audit_navigation.py#L14) | `audit_offset` | 表示先未特定 |
| `selected` [代入](../../packages/frontend/src/web_app/actions/logs.py#L418) | `audit_pair` | 表示先未特定 |
| `状態 log_rows` [代入](../../packages/frontend/src/web_app/actions/logs.py#L276) | `audit_pair_target` | 表示先未特定 |
| `状態 filters、状態 log_detail、状態 log_period` [代入](../../packages/frontend/src/web_app/actions/logs.py#L48) | `audit_return` | 表示先未特定 |
| `状態 log_detail` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L93)<br>`True` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L114)<br>`asyncio.current_task()` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L115)<br>`''` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L116)<br>`入力 chat-question` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L119)<br>`応答 apis.messages.wait_for_result()` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L156)<br>`False` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L157)<br>`number` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L104)<br>`question` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L167)<br>`True` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L182)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L188)<br>`応答 apis.messages.post_inquiry()` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L193)<br>`応答 apis.messages.post_inquiry()、状態 chat、状態 log_chat` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L195)<br>`応答 apis.messages.post_inquiry()、状態 chat、状態 log_chat` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L196)<br>`False` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L207)<br>`str(event.target.value)` [代入](../../packages/frontend/src/web_app/components/inquiry_form.py#L25)<br>`str(event.target.value)` [代入](../../packages/frontend/src/web_app/components/inquiry_form.py#L28) | `chat` | [components.chat_views.home](../../packages/frontend/src/web_app/components/chat_views.py#L243)<br>[components.chat_views.home.offer_inquiry](../../packages/frontend/src/web_app/components/chat_views.py#L213)<br>[components.chat_views.show_result](../../packages/frontend/src/web_app/components/chat_views.py#L61)<br>[components.inquiry_form.inquiry_form](../../packages/frontend/src/web_app/components/inquiry_form.py#L36) |
| `状態 log_detail` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L93)<br>`True` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L114)<br>`asyncio.current_task()` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L115)<br>`''` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L116)<br>`入力 chat-question` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L119)<br>`応答 apis.messages.wait_for_result()` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L156)<br>`False` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L157)<br>`number` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L104)<br>`question` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L167)<br>`True` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L182)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L188)<br>`応答 apis.messages.post_inquiry()` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L193)<br>`応答 apis.messages.post_inquiry()、状態 chat、状態 log_chat` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L195)<br>`応答 apis.messages.post_inquiry()、状態 chat、状態 log_chat` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L196)<br>`False` [代入](../../packages/frontend/src/web_app/components/chat_views.py#L207)<br>`str(event.target.value)` [代入](../../packages/frontend/src/web_app/components/inquiry_form.py#L25)<br>`str(event.target.value)` [代入](../../packages/frontend/src/web_app/components/inquiry_form.py#L28) | `log_chat` | [components.chat_views.home](../../packages/frontend/src/web_app/components/chat_views.py#L243)<br>[components.chat_views.home.offer_inquiry](../../packages/frontend/src/web_app/components/chat_views.py#L213)<br>[components.chat_views.show_result](../../packages/frontend/src/web_app/components/chat_views.py#L61)<br>[components.inquiry_form.inquiry_form](../../packages/frontend/src/web_app/components/inquiry_form.py#L36) |
| `応答 apis.activity.log_detail()` [代入](../../packages/frontend/src/web_app/actions/logs.py#L406) | `log_detail` | [components.chat_views.home](../../packages/frontend/src/web_app/components/chat_views.py#L239)<br>[components.inquiry_form.inquiry_form](../../packages/frontend/src/web_app/components/inquiry_form.py#L52)<br>[components.logs.detail_view](../../packages/frontend/src/web_app/components/logs.py#L159)<br>[components.logs.log_detail_body](../../packages/frontend/src/web_app/components/logs.py#L281)<br>[components.logs.log_detail_body.fact](../../packages/frontend/src/web_app/components/logs.py#L234)<br>[components.logs.personal_log_tabs](../../packages/frontend/src/web_app/components/logs.py#L191) |
| `load_token` [代入](../../packages/frontend/src/web_app/actions/logs.py#L394) | `log_detail_load` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `personal_log_labels(subject, names)` [代入](../../packages/frontend/src/web_app/actions/logs.py#L457) | `personal_log_labels` | 表示先未特定 |

<a name="screen-catalog-interest"></a>

### 商品利用状況　`#/catalog-interest`

- メニュー　商品利用状況
- 閲覧権限　[interest](apis/authorization.md#interest)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/catalog_interest.py) · [描画](../../packages/frontend/src/web_app/components/catalog_interest.py#L47)
- 初期読込　[商品利用状況を初期条件で表示する。](../../packages/frontend/src/web_app/components/catalog_interest.py#L37)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `入力 interest-days、応答 apis.activity.interest()` [代入](../../packages/frontend/src/web_app/components/catalog_interest.py#L34)<br>`応答 apis.activity.interest()` [代入](../../packages/frontend/src/web_app/components/catalog_interest.py#L34)<br>`応答 apis.activity.interest()、状態 interest_report` [代入](../../packages/frontend/src/web_app/components/catalog_interest.py#L34) | `interest_report` | [components.catalog_interest.interest_view](../../packages/frontend/src/web_app/components/catalog_interest.py#L54)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72) |

<a name="screen-departments"></a>

### 部署　`#/departments`

- メニュー　部署
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/departments.py) · [描画](../../packages/frontend/src/web_app/pages/organization/departments.py#L11)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L58)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 me` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L161) | `dashboard_project_choice` | 表示先未特定 |
| `状態 directory_descending` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L122) | `directory_descending` | 描画処理で参照　[components.workspace_views.directory_rows](../../packages/frontend/src/web_app/components/workspace_views.py#L67)<br>[components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L119) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L79) | `workspace` | 描画処理で参照　[components.workspace.view](../../packages/frontend/src/web_app/components/workspace.py#L236)<br>[components.workspace_views.ancestors](../../packages/frontend/src/web_app/components/workspace_views.py#L41)<br>[components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L127)<br>[components.workspace_views.list_view.view_usage](../../packages/frontend/src/web_app/components/workspace_views.py#L160) |
| `応答 apis.organization.workspace().my_units、状態 me` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L90) | `workspace_product_counts` | [components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L190) |
| `request` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L61) | `workspace_request` | 表示先未特定 |
| `応答 apis.organization.unit_summaries().units` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L122) | `workspace_summaries` | [components.workspace_views.summary_cells](../../packages/frontend/src/web_app/components/workspace_views.py#L82) |

<a name="screen-departments/"></a>

### 部署詳細画面の部品とルートを定義する　`#/departments/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L28)
- 親画面　`#/departments`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/department_detail.py) · [描画](../../packages/frontend/src/web_app/components/workspace.py#L232)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L58)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| この経路で代入未特定 | `busy` | 描画処理で参照　[components.workspace.project_stop_dialog.cancel](../../packages/frontend/src/web_app/components/workspace.py#L54)<br>[components.workspace.project_stop_dialog.open_dialog](../../packages/frontend/src/web_app/components/workspace.py#L49)<br>[components.workspace.project_stop_dialog.submit](../../packages/frontend/src/web_app/components/workspace.py#L60) |
| `応答 apis.access.limits()、状態 me、状態 workspace` [代入](../../packages/frontend/src/web_app/components/credential_views.py#L146) | `credential_limit` | [components.credential_views.limit_view](../../packages/frontend/src/web_app/components/credential_views.py#L167)<br>[components.credential_views.number](../../packages/frontend/src/web_app/components/credential_views.py#L58) |
| `状態 me` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L161) | `dashboard_project_choice` | 表示先未特定 |
| `状態 directory_descending` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L122) | `directory_descending` | 描画処理で参照　[components.workspace_views.directory_rows](../../packages/frontend/src/web_app/components/workspace_views.py#L67)<br>[components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L119) |
| `状態 api_list_origin、状態 loaded_hash` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L238) | `directory_origin` | [components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38) |
| `True` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L177) | `keep_form` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `入力 org-leader、入力 org-subject、入力 org-title、応答 apis.organization.members().next、状態 workspace` [代入](../../packages/frontend/src/web_app/components/workspace_members.py#L158) | `member_form` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.workspace_members.affiliation_editor](../../packages/frontend/src/web_app/components/workspace_members.py#L193) |
| `'API利用を' + verb + 'しました'` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L165)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`'有効期限の上限を保存しました'` [代入](../../packages/frontend/src/web_app/components/credential_views.py#L156)<br>`'所属と役職を保存しました'` [代入](../../packages/frontend/src/web_app/components/workspace_members.py#L179)<br>`'所属を解除しました'` [代入](../../packages/frontend/src/web_app/components/workspace_members.py#L35)<br>`label + 'を削除しました'` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L327)<br>`label + 'を移管しました'` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L363)<br>`label + 'を移管しました'` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L354)<br>`label + 'を保存しました'` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L248) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.organization.transfer_unit().receipt` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L350) | `project_transfer_receipt` | [components.workspace_views.retirement_form](../../packages/frontend/src/web_app/components/workspace_views.py#L374) |
| `応答 apis.activity.stop_reason().stop_reason` [代入](../../packages/frontend/src/web_app/actions/stop_reason.py#L37) | `stop_reason_result` | [components.stop_reason.stop_reason_reference](../../packages/frontend/src/web_app/components/stop_reason.py#L23) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L79) | `workspace` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38)<br>[components.credential_views.number](../../packages/frontend/src/web_app/components/credential_views.py#L57)<br>[components.member_identity.full_name_cell](../../packages/frontend/src/web_app/components/member_identity.py#L12)<br>[components.workspace.project_stop_dialog](../../packages/frontend/src/web_app/components/workspace.py#L76)<br>[components.workspace.unit_detail](../../packages/frontend/src/web_app/components/workspace.py#L181)<br>[components.workspace.unit_heading](../../packages/frontend/src/web_app/components/workspace.py#L133)<br>[components.workspace_members.affiliation_editor](../../packages/frontend/src/web_app/components/workspace_members.py#L193)<br>[components.workspace_members.members_view](../../packages/frontend/src/web_app/components/workspace_members.py#L63)<br>[components.workspace_monitor.monitoring_view](../../packages/frontend/src/web_app/components/workspace_monitor.py#L72)<br>[components.workspace_views.retirement_form](../../packages/frontend/src/web_app/components/workspace_views.py#L374)<br>[components.workspace_views.unit_editor](../../packages/frontend/src/web_app/components/workspace_views.py#L254) |
| `応答 apis.organization.workspace().my_units、状態 me` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L90) | `workspace_product_counts` | [components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L190) |
| `request` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L61) | `workspace_request` | 表示先未特定 |
| `応答 apis.organization.unit_summaries().units` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L122) | `workspace_summaries` | [components.workspace_views.summary_cells](../../packages/frontend/src/web_app/components/workspace_views.py#L82) |
| `応答 apis.organization.unit_usage()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L131) | `workspace_usage` | [components.member_identity.full_name_cell](../../packages/frontend/src/web_app/components/member_identity.py#L12)<br>[components.workspace_monitor.breakdown](../../packages/frontend/src/web_app/components/workspace_monitor.py#L28)<br>[components.workspace_monitor.monitoring_view](../../packages/frontend/src/web_app/components/workspace_monitor.py#L51) |

<a name="screen-departments/create"></a>

### 部署の作成画面を組み立てる　`#/departments/create`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L28)
- 親画面　`#/departments`
- 閲覧権限　[admin](apis/authorization.md#admin)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/department_create.py) · [描画](../../packages/frontend/src/web_app/components/workspace.py#L232)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L58)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 me` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L161) | `dashboard_project_choice` | 表示先未特定 |
| `状態 directory_descending` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L122) | `directory_descending` | 描画処理で参照　[components.workspace_views.directory_rows](../../packages/frontend/src/web_app/components/workspace_views.py#L67)<br>[components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L119) |
| `状態 api_list_origin、状態 loaded_hash` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L238) | `directory_origin` | [components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`label + 'を保存しました'` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L248) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L79) | `workspace` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.workspace_views.unit_editor](../../packages/frontend/src/web_app/components/workspace_views.py#L274) |
| この経路で代入未特定 | `workspace_product_counts` | [components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L190) |
| `request` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L61) | `workspace_request` | 表示先未特定 |
| この経路で代入未特定 | `workspace_summaries` | [components.workspace_views.summary_cells](../../packages/frontend/src/web_app/components/workspace_views.py#L82) |

<a name="screen-departments/edit/"></a>

### 部署の編集画面を組み立てる　`#/departments/edit/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L28)
- 親画面　`#/departments`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/department_edit.py) · [描画](../../packages/frontend/src/web_app/pages/organization/department_edit.py#L11)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L58)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 me` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L161) | `dashboard_project_choice` | 表示先未特定 |
| `状態 directory_descending` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L122) | `directory_descending` | 描画処理で参照　[components.workspace_views.directory_rows](../../packages/frontend/src/web_app/components/workspace_views.py#L67)<br>[components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L119) |
| `状態 api_list_origin、状態 loaded_hash` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L238) | `directory_origin` | [components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`label + 'を保存しました'` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L248) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L79) | `workspace` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38)<br>[components.workspace.unit_heading](../../packages/frontend/src/web_app/components/workspace.py#L133)<br>[components.workspace_views.unit_editor](../../packages/frontend/src/web_app/components/workspace_views.py#L254) |
| この経路で代入未特定 | `workspace_product_counts` | [components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L190) |
| `request` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L61) | `workspace_request` | 表示先未特定 |
| この経路で代入未特定 | `workspace_summaries` | [components.workspace_views.summary_cells](../../packages/frontend/src/web_app/components/workspace_views.py#L82) |

<a name="screen-departments/member/"></a>

### 部署の所属設定画面を組み立てる　`#/departments/member/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L28)
- 親画面　`#/departments`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/department_membership.py) · [描画](../../packages/frontend/src/web_app/pages/organization/department_membership.py#L11)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L58)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 me` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L161) | `dashboard_project_choice` | 表示先未特定 |
| `状態 directory_descending` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L122) | `directory_descending` | 描画処理で参照　[components.workspace_views.directory_rows](../../packages/frontend/src/web_app/components/workspace_views.py#L67)<br>[components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L119) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `入力 org-leader、入力 org-subject、入力 org-title、応答 apis.organization.members().next、状態 workspace` [代入](../../packages/frontend/src/web_app/components/workspace_members.py#L158) | `member_form` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.workspace_members.affiliation_editor](../../packages/frontend/src/web_app/components/workspace_members.py#L193) |
| `str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`'所属と役職を保存しました'` [代入](../../packages/frontend/src/web_app/components/workspace_members.py#L179) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L79) | `workspace` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38)<br>[components.workspace.unit_heading](../../packages/frontend/src/web_app/components/workspace.py#L133)<br>[components.workspace_members.affiliation_editor](../../packages/frontend/src/web_app/components/workspace_members.py#L193) |
| この経路で代入未特定 | `workspace_product_counts` | [components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L190) |
| `request` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L61) | `workspace_request` | 表示先未特定 |
| この経路で代入未特定 | `workspace_summaries` | [components.workspace_views.summary_cells](../../packages/frontend/src/web_app/components/workspace_views.py#L82) |

<a name="screen-departments/monitor/"></a>

### 部署のモニタリング画面を組み立てる　`#/departments/monitor/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L28)
- 親画面　`#/departments`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/department_monitor.py) · [描画](../../packages/frontend/src/web_app/pages/organization/department_monitor.py#L11)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L58)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 me` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L161) | `dashboard_project_choice` | 表示先未特定 |
| `状態 directory_descending` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L122) | `directory_descending` | 描画処理で参照　[components.workspace_views.directory_rows](../../packages/frontend/src/web_app/components/workspace_views.py#L67)<br>[components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L119) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L79) | `workspace` | [components.workspace.unit_heading](../../packages/frontend/src/web_app/components/workspace.py#L133)<br>[components.workspace_monitor.monitoring_view](../../packages/frontend/src/web_app/components/workspace_monitor.py#L72) |
| `応答 apis.organization.workspace().units` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L148) | `workspace_department_trend` | [components.department_trend.trend_chart](../../packages/frontend/src/web_app/components/department_trend.py#L76) |
| この経路で代入未特定 | `workspace_product_counts` | [components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L190) |
| `request` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L61) | `workspace_request` | 表示先未特定 |
| この経路で代入未特定 | `workspace_summaries` | [components.workspace_views.summary_cells](../../packages/frontend/src/web_app/components/workspace_views.py#L82) |
| `応答 apis.organization.unit_usage()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L131) | `workspace_usage` | [components.department_trend.scope_hierarchy.row](../../packages/frontend/src/web_app/components/department_trend.py#L41)<br>[components.member_identity.full_name_cell](../../packages/frontend/src/web_app/components/member_identity.py#L12)<br>[components.workspace_monitor.breakdown](../../packages/frontend/src/web_app/components/workspace_monitor.py#L28)<br>[components.workspace_monitor.monitoring_view](../../packages/frontend/src/web_app/components/workspace_monitor.py#L51) |

<a name="screen-workspace"></a>

### 部署一覧　`#/workspace`

- 親画面　`#/departments`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py) · [描画](../../packages/frontend/src/web_app/components/workspace.py#L232)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L58)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 me` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L161) | `dashboard_project_choice` | 表示先未特定 |
| `状態 directory_descending` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L122) | `directory_descending` | 描画処理で参照　[components.workspace_views.directory_rows](../../packages/frontend/src/web_app/components/workspace_views.py#L67)<br>[components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L119) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L79) | `workspace` | 描画処理で参照　[components.workspace.view](../../packages/frontend/src/web_app/components/workspace.py#L236)<br>[components.workspace_views.ancestors](../../packages/frontend/src/web_app/components/workspace_views.py#L41)<br>[components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L127)<br>[components.workspace_views.list_view.view_usage](../../packages/frontend/src/web_app/components/workspace_views.py#L160) |
| `応答 apis.organization.workspace().my_units、状態 me` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L90) | `workspace_product_counts` | [components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L190) |
| `request` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L61) | `workspace_request` | 表示先未特定 |
| `応答 apis.organization.unit_summaries().units` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L122) | `workspace_summaries` | [components.workspace_views.summary_cells](../../packages/frontend/src/web_app/components/workspace_views.py#L82) |

**関連する操作例**

- ［部署一覧］で［部署を作成］を押します。 部署を作り、メンバーとリーダーを割り当てる・手順1（`#/guide/organization`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py) · [`test_workspace_key_console`](../../tests/e2e/browser/test_workspace_console.py)
- 作成画面で名称と識別子を入力します。親部署がある場合は選んでから［保存］を押します。プロジェクトは［プロジェクト］から作成します。 部署を作り、メンバーとリーダーを割り当てる・手順2（`#/guide/organization`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py) · [`test_workspace_key_console`](../../tests/e2e/browser/test_workspace_console.py)
- 詳細で［メンバーを追加］を開きます。候補に人が見当たらないときは［登録ユーザーを読み込む］を押します。 部署を作り、メンバーとリーダーを割り当てる・手順3（`#/guide/organization`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py) · [`test_workspace_key_console`](../../tests/e2e/browser/test_workspace_console.py)
- ユーザー、役職、管理権限を選び、［所属を保存］を押します。兼務なら所属先ごとに保存します。 部署を作り、メンバーとリーダーを割り当てる・手順4（`#/guide/organization`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py) · [`test_workspace_key_console`](../../tests/e2e/browser/test_workspace_console.py)
- ［部署］または［プロジェクト］の一覧から名称を開き、［アクセストークンの上限を設定］を押します。 部署やプロジェクトのトークン有効期限を制限する・手順1（`#/guide/limits`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py) · [`test_credentials_console`](../../tests/e2e/browser/test_credentials_console.py)
- ［上位設定の上限］を確認し、［この範囲の上限（分）］に上限以下の分数を入力します。上位設定を継承する場合は空欄にします。 部署やプロジェクトのトークン有効期限を制限する・手順2（`#/guide/limits`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py) · [`test_credentials_console`](../../tests/e2e/browser/test_credentials_console.py)
- ［有効期限の上限を保存］を押します。 部署やプロジェクトのトークン有効期限を制限する・手順3（`#/guide/limits`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py) · [`test_credentials_console`](../../tests/e2e/browser/test_credentials_console.py)
- ［部署］または［プロジェクト］から名称を開きます。［モニタリング］で対象者と利用件数を確認し、［詳細に戻る］を押します。 部署・プロジェクト単位で利用を停止・再開する・手順1（`#/guide/suspend`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py) · [`test_workspace_key_console`](../../tests/e2e/browser/test_workspace_console.py)
- プロジェクトでは［利用を停止］を押し、確認画面で対象を照合し、停止理由を入力して［停止する］を押します。部署では停止理由を入力して［利用を停止］を押し、対象を照合して確定します。 部署・プロジェクト単位で利用を停止・再開する・手順2（`#/guide/suspend`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py) · [`test_workspace_key_console`](../../tests/e2e/browser/test_workspace_console.py)
- 再開する場合は同じ対象の［利用を再開］を押して確定します。 部署・プロジェクト単位で利用を停止・再開する・手順3（`#/guide/suspend`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/workspace.py) · [`test_workspace_key_console`](../../tests/e2e/browser/test_workspace_console.py)

<a name="screen-managed-grants"></a>

### 利用権限の管理　`#/managed-grants`

提供するAPIと担当組織で利用中の権限を確認し、理由を記録して取り消せます。

- メニュー　利用権限の管理
- 閲覧権限　[manage_grants](apis/authorization.md#manage_grants)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/managed_grants.py) · [描画](../../packages/frontend/src/web_app/components/managed_grants.py#L23)
- 初期読込　[現在の所属で取り消せる承認済み利用権を取得する。](../../packages/frontend/src/web_app/components/managed_grants.py#L18)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| この経路で代入未特定 | `busy` | 描画処理で参照　[components.managed_grants_pair._close_comparison](../../packages/frontend/src/web_app/components/managed_grants_pair.py#L236) |
| `True` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`True` [代入](../../packages/frontend/src/web_app/components/managed_grants_pair.py#L229) | `error` | 描画処理で参照　[runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L48) |
| `True` [代入](../../packages/frontend/src/web_app/actions/decision_confirmation.py#L12) | `keep_form` | 表示先未特定 |
| `URL location.hash` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L239) | `loaded_hash` | 描画処理で参照　[components.managed_grants_pair._scope](../../packages/frontend/src/web_app/components/managed_grants_pair.py#L65) |
| `応答 apis.access.managed_grants()` [代入](../../packages/frontend/src/web_app/components/managed_grants.py#L20) | `managed_grants` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L61)<br>[components.managed_grants.grants_view](../../packages/frontend/src/web_app/components/managed_grants.py#L37) |
| `page` [代入](../../packages/frontend/src/web_app/components/managed_grants_pair.py#L221) | `managed_grants_compare` | [components.managed_grants_pair._button](../../packages/frontend/src/web_app/components/managed_grants_pair.py#L51)<br>[components.managed_grants_pair._choices](../../packages/frontend/src/web_app/components/managed_grants_pair.py#L296)<br>[components.managed_grants_pair._confirm_dialog](../../packages/frontend/src/web_app/components/managed_grants_pair.py#L383)<br>[components.managed_grants_pair._members](../../packages/frontend/src/web_app/components/managed_grants_pair.py#L329)<br>[components.managed_grants_pair._show_selection](../../packages/frontend/src/web_app/components/managed_grants_pair.py#L340) |
| `True` [代入](../../packages/frontend/src/web_app/components/managed_grants_pair.py#L232) | `managed_grants_needs_read` | 描画処理で参照　[components.managed_grants_pair.comparison_view](../../packages/frontend/src/web_app/components/managed_grants_pair.py#L249) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `'申請状態を更新しました'` [代入](../../packages/frontend/src/web_app/actions/requests.py#L135)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`'共有利用権を比較できません。通常の一覧を表示しています。'` [代入](../../packages/frontend/src/web_app/components/managed_grants_pair.py#L229) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |

<a name="screen-members"></a>

### ユーザー管理　`#/members`

- 主操作　対象者を検索して詳細を開く。
- メニュー　ユーザー管理
- 閲覧権限　[admin](apis/authorization.md#admin)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/members.py) · [描画](../../packages/frontend/src/web_app/components/members.py#L80)
- 初期読込　[管理者向けの利用者一覧を取得する。](../../packages/frontend/src/web_app/pages/organization/members.py#L15)
- 見出しの操作　[一覧を閲覧できる管理者にユーザーの招待画面を案内する。](../../packages/frontend/src/web_app/components/members.py#L73)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `入力 member-scope` [代入](../../packages/frontend/src/web_app/actions/members.py#L56)<br>`URL location.hash.scope` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L227) | `member_admins` | 描画処理で参照　[components.members.members_view](../../packages/frontend/src/web_app/components/members.py#L86)<br>[pages.organization.members.load_members](../../packages/frontend/src/web_app/pages/organization/members.py#L30) |
| `''` [代入](../../packages/frontend/src/web_app/actions/members.py#L53)<br>`状態 member_cursors` [代入](../../packages/frontend/src/web_app/actions/members.py#L63)<br>`''` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L227) | `member_cursor` | 描画処理で参照　[components.members.members_view](../../packages/frontend/src/web_app/components/members.py#L110)<br>[pages.organization.members.load_members](../../packages/frontend/src/web_app/pages/organization/members.py#L22) |
| `['']` [代入](../../packages/frontend/src/web_app/actions/members.py#L54)<br>`状態 member_cursor、状態 member_cursors、状態 members` [代入](../../packages/frontend/src/web_app/pages/organization/members.py#L43)<br>`['']` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L227) | `member_cursors` | 描画処理で参照　[components.members.members_view](../../packages/frontend/src/web_app/components/members.py#L121)<br>[pages.organization.members.load_members](../../packages/frontend/src/web_app/pages/organization/members.py#L23) |
| `str(exc)` [代入](../../packages/frontend/src/web_app/pages/organization/members.py#L37) | `member_error` | [components.members.members_view](../../packages/frontend/src/web_app/components/members.py#L103) |
| `403` [代入](../../packages/frontend/src/web_app/pages/organization/members.py#L20)<br>`exc.status` [代入](../../packages/frontend/src/web_app/pages/organization/members.py#L37) | `member_failure` | 描画処理で参照　[components.members.invite_link](../../packages/frontend/src/web_app/components/members.py#L76)<br>[components.members.members_view](../../packages/frontend/src/web_app/components/members.py#L82) |
| `入力 member-prefix` [代入](../../packages/frontend/src/web_app/actions/members.py#L55)<br>`''` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L227) | `member_prefix` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.members.members_view](../../packages/frontend/src/web_app/components/members.py#L90) |
| `応答 apis.organization.members()` [代入](../../packages/frontend/src/web_app/pages/organization/members.py#L25) | `members` | [components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38)<br>[components.member_identity.full_name_cell](../../packages/frontend/src/web_app/components/member_identity.py#L12)<br>[components.members.member_rows](../../packages/frontend/src/web_app/components/members.py#L135)<br>[components.members.members_view](../../packages/frontend/src/web_app/components/members.py#L117) |
| `'list-results'` [代入](../../packages/frontend/src/web_app/actions/members.py#L66) | `navigation_focus` | 表示先未特定 |

**関連する操作例**

- ［ユーザー管理］で［ユーザーを追加］を開き、ユーザー名として使うメールアドレスと氏名を入力します。 ユーザーを招待してログインできるようにする・手順1（`#/guide/member`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/members.py) · [`test_governance_console`](../../tests/e2e/browser/test_portal.py)
- 所属プロジェクトを選び、［追加する］を押します。 ユーザーを招待してログインできるようにする・手順2（`#/guide/member`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/members.py) · [`test_governance_console`](../../tests/e2e/browser/test_portal.py)
- ［登録ユーザー］で追加したアドレスと所属を確認します。 ユーザーを招待してログインできるようにする・手順3（`#/guide/member`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/members.py) · [`test_governance_console`](../../tests/e2e/browser/test_portal.py)

<a name="screen-member-profile/"></a>

### 利用者のプロフィール　`#/member-profile/…`

- 親画面　`#/members`
- 閲覧権限　[admin](apis/authorization.md#admin)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/member_profile.py) · [描画](../../packages/frontend/src/web_app/components/profile.py#L31)
- 初期読込　[対象者のプロフィールを取得する。](../../packages/frontend/src/web_app/actions/profile.py#L37)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 member_profile` [代入](../../packages/frontend/src/web_app/actions/profile.py#L18) | `header_name` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `応答 apis.organization.profile()` [代入](../../packages/frontend/src/web_app/actions/profile.py#L44)<br>`応答 apis.organization.update_profile()` [代入](../../packages/frontend/src/web_app/actions/profile.py#L54) | `member_profile` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.profile.view](../../packages/frontend/src/web_app/components/profile.py#L54) |
| `'プロフィールを保存しました'` [代入](../../packages/frontend/src/web_app/actions/profile.py#L64)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/profile.py#L44) | `profile_directory` | [components.profile.person_metadata](../../packages/frontend/src/web_app/components/profile.py#L123)<br>[components.profile.view](../../packages/frontend/src/web_app/components/profile.py#L88) |

<a name="screen-members/create"></a>

### ユーザーを追加　`#/members/create`

- 親画面　`#/members`
- 閲覧権限　[admin](apis/authorization.md#admin)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/member_invite.py) · [描画](../../packages/frontend/src/web_app/pages/organization/member_invite.py#L26)
- 初期読込　[招待時に選択できる所属先を取得する。](../../packages/frontend/src/web_app/pages/organization/member_invite.py#L11)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `応答 apis.organization.members().projects、応答 apis.organization.workspace().units` [代入](../../packages/frontend/src/web_app/pages/organization/member_invite.py#L21) | `invite_project_names` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.members.invite_form](../../packages/frontend/src/web_app/components/members.py#L50)<br>[components.work_tabs.destination_list](../../packages/frontend/src/web_app/components/work_tabs.py#L94) |
| `応答 apis.organization.members().projects` [代入](../../packages/frontend/src/web_app/pages/organization/member_invite.py#L20) | `invite_projects` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.members.invite_form](../../packages/frontend/src/web_app/components/members.py#L50)<br>[components.work_tabs.destination_list](../../packages/frontend/src/web_app/components/work_tabs.py#L94) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `'ユーザーを追加しました'` [代入](../../packages/frontend/src/web_app/actions/members.py#L34)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |

<a name="screen-members/manage/"></a>

### ユーザーの管理　`#/members/manage/…`

- 主操作　対象者の権限を確認して変更する。権限と在籍状態の変更は別々に確認する。
- 親画面　`#/members`
- 閲覧権限　[admin](apis/authorization.md#admin)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/member_management.py) · [描画](../../packages/frontend/src/web_app/components/members.py#L242)
- 初期読込　[詳細を開くたびに対象と管理者権限を再確認する。](../../packages/frontend/src/web_app/pages/organization/member_management.py#L12)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| この経路で代入未特定 | `busy` | 描画処理で参照　[components.members.member_remove_dialog.cancel](../../packages/frontend/src/web_app/components/members.py#L173)<br>[components.members.member_remove_dialog.open_dialog](../../packages/frontend/src/web_app/components/members.py#L167)<br>[components.members.member_remove_dialog.submit](../../packages/frontend/src/web_app/components/members.py#L181) |
| `応答 apis.organization.members().items` [代入](../../packages/frontend/src/web_app/pages/organization/member_management.py#L17) | `managed_member` | [components.members.manage_member](../../packages/frontend/src/web_app/components/members.py#L220)<br>[components.members.member_remove_dialog](../../packages/frontend/src/web_app/components/members.py#L198) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `''` [代入](../../packages/frontend/src/web_app/actions/members.py#L43) | `member_cursor` | 表示先未特定 |
| `['']` [代入](../../packages/frontend/src/web_app/actions/members.py#L43) | `member_cursors` | 表示先未特定 |
| `f'管理者権限を{action}しました'` [代入](../../packages/frontend/src/web_app/actions/members.py#L82)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |

**関連する操作例**

- 対象の［権限・アカウントの詳細］を開き、［管理者権限を付与］を押します。担当を外すときは［管理者権限を剥奪］を押します。 ユーザーを招待してログインできるようにする・手順4（`#/guide/member`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/member_management.py) · [`test_manage_admin_role`](../../tests/e2e/browser/test_admin_roles.py)

<a name="screen-metadata"></a>

### 属性一覧　`#/metadata`

- メニュー　属性一覧
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/metadata.py) · [描画](../../packages/frontend/src/web_app/components/metadata.py#L22)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L58)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| この経路で代入未特定 | `directory_descending` | 描画処理で参照　[components.workspace_views.directory_rows](../../packages/frontend/src/web_app/components/workspace_views.py#L67) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`'商品タグの分類辞書を保存しました'` [代入](../../packages/frontend/src/web_app/components/metadata.py#L148) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L79)<br>`応答 apis.organization.save_asset_tags()` [代入](../../packages/frontend/src/web_app/components/metadata.py#L147) | `workspace` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38)<br>[components.metadata.asset_tag_editor](../../packages/frontend/src/web_app/components/metadata.py#L152)<br>[components.metadata.field_list](../../packages/frontend/src/web_app/components/metadata.py#L45) |
| `応答 apis.organization.workspace().my_units、状態 me` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L90) | `workspace_product_counts` | 表示先未特定 |
| `request` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L61) | `workspace_request` | 表示先未特定 |
| `応答 apis.organization.unit_summaries().units` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L122) | `workspace_summaries` | 表示先未特定 |

<a name="screen-metadata/"></a>

### メタデータ項目の設定　`#/metadata/…`

- 親画面　`#/metadata`
- 閲覧権限　[admin](apis/authorization.md#admin)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/metadata_editor.py) · [描画](../../packages/frontend/src/web_app/components/metadata.py#L172)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L58)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| この経路で代入未特定 | `directory_descending` | 描画処理で参照　[components.workspace_views.directory_rows](../../packages/frontend/src/web_app/components/workspace_views.py#L67) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L63)<br>[components.metadata.value_scope_editor](../../packages/frontend/src/web_app/components/metadata.py#L100)<br>[components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`'メタデータ項目を保存しました'` [代入](../../packages/frontend/src/web_app/components/metadata.py#L229)<br>`'選択した属性値の公開条件を保存しました'` [代入](../../packages/frontend/src/web_app/components/metadata.py#L88) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L79) | `workspace` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.metadata.field_editor](../../packages/frontend/src/web_app/components/metadata.py#L191)<br>[components.metadata.field_settings](../../packages/frontend/src/web_app/components/metadata.py#L232)<br>[components.metadata.value_scope_editor](../../packages/frontend/src/web_app/components/metadata.py#L93) |
| `応答 apis.organization.workspace().my_units、状態 me` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L90) | `workspace_product_counts` | 表示先未特定 |
| `request` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L61) | `workspace_request` | 表示先未特定 |
| `応答 apis.organization.unit_summaries().units` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L122) | `workspace_summaries` | 表示先未特定 |
| `応答 apis.organization.unit_usage()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L131) | `workspace_usage` | 表示先未特定 |

<a name="screen-metrics"></a>

### メトリクス　`#/metrics`

- メニュー　メトリクス
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/metrics.py) · [描画](../../packages/frontend/src/web_app/components/metrics.py#L27)
- 初期読込　[指定期間の時系列を取得する。](../../packages/frontend/src/web_app/pages/organization/metrics.py#L14)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `''` [代入](../../packages/frontend/src/web_app/components/activity_filters.py#L210) | `access_id` | [components.activity_filters.filter_form](../../packages/frontend/src/web_app/components/activity_filters.py#L127)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72) |
| `options` [代入](../../packages/frontend/src/web_app/actions/activity.py#L63) | `dims` | [components.activity_filters.filter_form.choice](../../packages/frontend/src/web_app/components/activity_filters.py#L122)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.list_layout.disclosure](../../packages/frontend/src/web_app/components/list_layout.py#L21) |
| `状態 filters` [代入](../../packages/frontend/src/web_app/actions/activity.py#L61) | `filters` | [components.activity_filters.filter_form](../../packages/frontend/src/web_app/components/activity_filters.py#L179)<br>[components.activity_filters.filter_form.choice](../../packages/frontend/src/web_app/components/activity_filters.py#L122)<br>[components.activity_filters.graph](../../packages/frontend/src/web_app/components/activity_filters.py#L236)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.list_layout.disclosure](../../packages/frontend/src/web_app/components/list_layout.py#L21)<br>[components.metrics.metrics_result](../../packages/frontend/src/web_app/components/metrics.py#L71)<br>[components.period_picker.absolute_period](../../packages/frontend/src/web_app/components/period_picker.py#L121)<br>[components.period_picker.period_choice](../../packages/frontend/src/web_app/components/period_picker.py#L113) |
| `0` [代入](../../packages/frontend/src/web_app/components/activity_filters.py#L211) | `log_offset` | 表示先未特定 |
| この経路で代入未特定 | `log_rows` | [components.activity_filters.filter_form.choice](../../packages/frontend/src/web_app/components/activity_filters.py#L122)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `応答 apis.activity.metrics()` [代入](../../packages/frontend/src/web_app/pages/organization/metrics.py#L18) | `metrics` | [components.activity_filters.graph](../../packages/frontend/src/web_app/components/activity_filters.py#L236)<br>[components.metrics.metrics_result](../../packages/frontend/src/web_app/components/metrics.py#L48) |
| `応答 apis.activity.monthly_latency()` [代入](../../packages/frontend/src/web_app/components/metrics.py#L133) | `monthly_latency` | [components.metrics.monthly_form](../../packages/frontend/src/web_app/components/metrics.py#L167) |
| `{}` [代入](../../packages/frontend/src/web_app/components/metrics.py#L141) | `monthly_selection` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.metrics.monthly_form](../../packages/frontend/src/web_app/components/metrics.py#L150) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/activity.py#L59) | `workspace` | [components.activity_filters.filter_form.choice](../../packages/frontend/src/web_app/components/activity_filters.py#L122)<br>[components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.list_layout.disclosure](../../packages/frontend/src/web_app/components/list_layout.py#L21) |

**関連する操作例**

- ［メトリクス］の［検索条件］を開き、期間、対象API、表示指標、集計間隔を選び、［条件を適用］を押します。 呼び出し結果から調べる時間帯を選び、ログを確認する・手順1（`#/guide/metrics`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/metrics.py) · [`test_governance_console`](../../tests/e2e/browser/test_portal.py)
- エラーが最も多い時間帯（エラーがないときは最大応答時間の時間帯）の［この時間帯のログを開く］を押します。同値の場合は記録のある直近の時間帯を示します。別の時間帯はグラフの棒を選ぶか、［データを表で確認］を開き、該当行の［ログを見る］を押します。 呼び出し結果から調べる時間帯を選び、ログを確認する・手順2（`#/guide/metrics`） · [画面定義](../../packages/frontend/src/web_app/pages/organization/metrics.py) · [`test_governance_console`](../../tests/e2e/browser/test_portal.py)

<a name="screen-profile"></a>

### 自分のプロフィール　`#/profile`

- メニュー　自分のプロフィール
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/profile.py) · [描画](../../packages/frontend/src/web_app/components/profile.py#L31)
- 初期読込　[対象者のプロフィールを取得する。](../../packages/frontend/src/web_app/actions/profile.py#L37)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `応答 apis.organization.profile().display_name、応答 apis.organization.profile().full_name、応答 apis.organization.profile().subject` [代入](../../packages/frontend/src/web_app/actions/profile.py#L18)<br>`状態 member_profile` [代入](../../packages/frontend/src/web_app/actions/profile.py#L18) | `header_name` | [runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.profile.person_metadata](../../packages/frontend/src/web_app/components/profile.py#L124)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `応答 apis.organization.profile()` [代入](../../packages/frontend/src/web_app/actions/profile.py#L44)<br>`応答 apis.organization.update_profile()` [代入](../../packages/frontend/src/web_app/actions/profile.py#L54) | `member_profile` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.profile.view](../../packages/frontend/src/web_app/components/profile.py#L54) |
| `'プロフィールを保存しました'` [代入](../../packages/frontend/src/web_app/actions/profile.py#L64)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/profile.py#L44) | `profile_directory` | [components.profile.person_metadata](../../packages/frontend/src/web_app/components/profile.py#L123)<br>[components.profile.view](../../packages/frontend/src/web_app/components/profile.py#L88) |

<a name="screen-projects"></a>

### プロジェクト　`#/projects`

- メニュー　プロジェクト
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/projects.py) · [描画](../../packages/frontend/src/web_app/pages/organization/projects.py#L11)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L58)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 me` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L161) | `dashboard_project_choice` | 表示先未特定 |
| `状態 directory_descending` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L122) | `directory_descending` | 描画処理で参照　[components.workspace_views.directory_rows](../../packages/frontend/src/web_app/components/workspace_views.py#L67)<br>[components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L119) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L79) | `workspace` | 描画処理で参照　[components.workspace.view](../../packages/frontend/src/web_app/components/workspace.py#L236)<br>[components.workspace_views.ancestors](../../packages/frontend/src/web_app/components/workspace_views.py#L41)<br>[components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L127)<br>[components.workspace_views.list_view.view_usage](../../packages/frontend/src/web_app/components/workspace_views.py#L160) |
| `応答 apis.organization.workspace().my_units、状態 me` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L90) | `workspace_product_counts` | [components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L190) |
| `request` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L61) | `workspace_request` | 表示先未特定 |
| `応答 apis.organization.unit_summaries().units` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L122) | `workspace_summaries` | [components.workspace_views.summary_cells](../../packages/frontend/src/web_app/components/workspace_views.py#L82) |

<a name="screen-projects/"></a>

### プロジェクト詳細画面の部品とルートを定義する　`#/projects/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L28)
- 親画面　`#/projects`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/project_detail.py) · [描画](../../packages/frontend/src/web_app/components/workspace.py#L232)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L58)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| この経路で代入未特定 | `busy` | 描画処理で参照　[components.workspace.project_stop_dialog.cancel](../../packages/frontend/src/web_app/components/workspace.py#L54)<br>[components.workspace.project_stop_dialog.open_dialog](../../packages/frontend/src/web_app/components/workspace.py#L49)<br>[components.workspace.project_stop_dialog.submit](../../packages/frontend/src/web_app/components/workspace.py#L60) |
| `応答 apis.access.limits()、状態 me、状態 workspace` [代入](../../packages/frontend/src/web_app/components/credential_views.py#L146) | `credential_limit` | [components.credential_views.limit_view](../../packages/frontend/src/web_app/components/credential_views.py#L167)<br>[components.credential_views.number](../../packages/frontend/src/web_app/components/credential_views.py#L58) |
| `状態 me` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L161) | `dashboard_project_choice` | 表示先未特定 |
| `状態 directory_descending` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L122) | `directory_descending` | 描画処理で参照　[components.workspace_views.directory_rows](../../packages/frontend/src/web_app/components/workspace_views.py#L67)<br>[components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L119) |
| `状態 api_list_origin、状態 loaded_hash` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L238) | `directory_origin` | [components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38) |
| `True` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L177) | `keep_form` | 表示先未特定 |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `入力 org-leader、入力 org-subject、入力 org-title、応答 apis.organization.members().next、状態 workspace` [代入](../../packages/frontend/src/web_app/components/workspace_members.py#L158) | `member_form` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.workspace_members.affiliation_editor](../../packages/frontend/src/web_app/components/workspace_members.py#L193) |
| `'API利用を' + verb + 'しました'` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L165)<br>`str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`'有効期限の上限を保存しました'` [代入](../../packages/frontend/src/web_app/components/credential_views.py#L156)<br>`'所属と役職を保存しました'` [代入](../../packages/frontend/src/web_app/components/workspace_members.py#L179)<br>`'所属を解除しました'` [代入](../../packages/frontend/src/web_app/components/workspace_members.py#L35)<br>`label + 'を削除しました'` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L327)<br>`label + 'を移管しました'` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L363)<br>`label + 'を移管しました'` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L354)<br>`label + 'を保存しました'` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L248) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.organization.transfer_unit().receipt` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L350) | `project_transfer_receipt` | [components.workspace_views.retirement_form](../../packages/frontend/src/web_app/components/workspace_views.py#L374) |
| `応答 apis.activity.stop_reason().stop_reason` [代入](../../packages/frontend/src/web_app/actions/stop_reason.py#L37) | `stop_reason_result` | [components.stop_reason.stop_reason_reference](../../packages/frontend/src/web_app/components/stop_reason.py#L23) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L79) | `workspace` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38)<br>[components.credential_views.number](../../packages/frontend/src/web_app/components/credential_views.py#L57)<br>[components.member_identity.full_name_cell](../../packages/frontend/src/web_app/components/member_identity.py#L12)<br>[components.workspace.project_stop_dialog](../../packages/frontend/src/web_app/components/workspace.py#L76)<br>[components.workspace.unit_detail](../../packages/frontend/src/web_app/components/workspace.py#L181)<br>[components.workspace.unit_heading](../../packages/frontend/src/web_app/components/workspace.py#L133)<br>[components.workspace_members.affiliation_editor](../../packages/frontend/src/web_app/components/workspace_members.py#L193)<br>[components.workspace_members.members_view](../../packages/frontend/src/web_app/components/workspace_members.py#L63)<br>[components.workspace_monitor.monitoring_view](../../packages/frontend/src/web_app/components/workspace_monitor.py#L72)<br>[components.workspace_views.retirement_form](../../packages/frontend/src/web_app/components/workspace_views.py#L374)<br>[components.workspace_views.unit_editor](../../packages/frontend/src/web_app/components/workspace_views.py#L254) |
| `応答 apis.organization.workspace().my_units、状態 me` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L90) | `workspace_product_counts` | [components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L190) |
| `request` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L61) | `workspace_request` | 表示先未特定 |
| `応答 apis.organization.unit_summaries().units` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L122) | `workspace_summaries` | [components.workspace_views.summary_cells](../../packages/frontend/src/web_app/components/workspace_views.py#L82) |
| `応答 apis.organization.unit_usage()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L131) | `workspace_usage` | [components.member_identity.full_name_cell](../../packages/frontend/src/web_app/components/member_identity.py#L12)<br>[components.workspace_monitor.breakdown](../../packages/frontend/src/web_app/components/workspace_monitor.py#L28)<br>[components.workspace_monitor.monitoring_view](../../packages/frontend/src/web_app/components/workspace_monitor.py#L51) |

<a name="screen-projects/create"></a>

### プロジェクトの作成画面を組み立てる　`#/projects/create`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L28)
- 親画面　`#/projects`
- 閲覧権限　[admin](apis/authorization.md#admin)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/project_create.py) · [描画](../../packages/frontend/src/web_app/components/workspace.py#L232)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L58)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 me` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L161) | `dashboard_project_choice` | 表示先未特定 |
| `状態 directory_descending` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L122) | `directory_descending` | 描画処理で参照　[components.workspace_views.directory_rows](../../packages/frontend/src/web_app/components/workspace_views.py#L67)<br>[components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L119) |
| `状態 api_list_origin、状態 loaded_hash` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L238) | `directory_origin` | [components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`label + 'を保存しました'` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L248) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L79) | `workspace` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.workspace_views.unit_editor](../../packages/frontend/src/web_app/components/workspace_views.py#L274) |
| この経路で代入未特定 | `workspace_product_counts` | [components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L190) |
| `request` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L61) | `workspace_request` | 表示先未特定 |
| この経路で代入未特定 | `workspace_summaries` | [components.workspace_views.summary_cells](../../packages/frontend/src/web_app/components/workspace_views.py#L82) |

<a name="screen-projects/edit/"></a>

### プロジェクトの編集画面を組み立てる　`#/projects/edit/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L28)
- 親画面　`#/projects`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/project_edit.py) · [描画](../../packages/frontend/src/web_app/pages/organization/project_edit.py#L11)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L58)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 me` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L161) | `dashboard_project_choice` | 表示先未特定 |
| `状態 directory_descending` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L122) | `directory_descending` | 描画処理で参照　[components.workspace_views.directory_rows](../../packages/frontend/src/web_app/components/workspace_views.py#L67)<br>[components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L119) |
| `状態 api_list_origin、状態 loaded_hash` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L238) | `directory_origin` | [components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`label + 'を保存しました'` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L248) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L79) | `workspace` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38)<br>[components.workspace.unit_heading](../../packages/frontend/src/web_app/components/workspace.py#L133)<br>[components.workspace_views.unit_editor](../../packages/frontend/src/web_app/components/workspace_views.py#L254) |
| この経路で代入未特定 | `workspace_product_counts` | [components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L190) |
| `request` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L61) | `workspace_request` | 表示先未特定 |
| この経路で代入未特定 | `workspace_summaries` | [components.workspace_views.summary_cells](../../packages/frontend/src/web_app/components/workspace_views.py#L82) |

<a name="screen-projects/member/"></a>

### プロジェクトの所属設定画面を組み立てる　`#/projects/member/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L28)
- 親画面　`#/projects`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/project_membership.py) · [描画](../../packages/frontend/src/web_app/pages/organization/project_membership.py#L11)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L58)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 me` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L161) | `dashboard_project_choice` | 表示先未特定 |
| `状態 directory_descending` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L122) | `directory_descending` | 描画処理で参照　[components.workspace_views.directory_rows](../../packages/frontend/src/web_app/components/workspace_views.py#L67)<br>[components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L119) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `入力 org-leader、入力 org-subject、入力 org-title、応答 apis.organization.members().next、状態 workspace` [代入](../../packages/frontend/src/web_app/components/workspace_members.py#L158) | `member_form` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.workspace_members.affiliation_editor](../../packages/frontend/src/web_app/components/workspace_members.py#L193) |
| `str(exc)` [代入](../../packages/frontend/src/web_app/app.py#L33)<br>`'所属と役職を保存しました'` [代入](../../packages/frontend/src/web_app/components/workspace_members.py#L179) | `message` | [runtime.portal_shell.result_banner](../../packages/frontend/src/web_app/runtime/portal_shell.py#L49) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L79) | `workspace` | [components.controls.field](../../packages/frontend/src/web_app/components/controls.py#L72)<br>[components.controls.link](../../packages/frontend/src/web_app/components/controls.py#L38)<br>[components.workspace.unit_heading](../../packages/frontend/src/web_app/components/workspace.py#L133)<br>[components.workspace_members.affiliation_editor](../../packages/frontend/src/web_app/components/workspace_members.py#L193) |
| この経路で代入未特定 | `workspace_product_counts` | [components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L190) |
| `request` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L61) | `workspace_request` | 表示先未特定 |
| この経路で代入未特定 | `workspace_summaries` | [components.workspace_views.summary_cells](../../packages/frontend/src/web_app/components/workspace_views.py#L82) |

<a name="screen-projects/monitor/"></a>

### プロジェクトのモニタリング画面を組み立てる　`#/projects/monitor/…`

- 表示時の見出し　[見出しの決定処理](../../packages/frontend/src/web_app/components/workspace.py#L28)
- 親画面　`#/projects`
- 閲覧権限　[member](apis/authorization.md#member)
- 実装　[画面定義](../../packages/frontend/src/web_app/pages/organization/project_monitor.py) · [描画](../../packages/frontend/src/web_app/pages/organization/project_monitor.py#L11)
- 初期読込　[閲覧できる組織情報と集計を読み込む。](../../packages/frontend/src/web_app/actions/workspace.py#L58)

**入力・API応答から表示まで**

| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |
| --- | --- | --- |
| `状態 me` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L161) | `dashboard_project_choice` | 表示先未特定 |
| `状態 directory_descending` [代入](../../packages/frontend/src/web_app/components/workspace_views.py#L122) | `directory_descending` | 描画処理で参照　[components.workspace_views.directory_rows](../../packages/frontend/src/web_app/components/workspace_views.py#L67)<br>[components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L119) |
| `状態 me` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L153)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/routing/portal_navigation.py#L161)<br>`応答 apis.session.me()` [代入](../../packages/frontend/src/web_app/runtime/portal_session.py#L21) | `me` | [components.work_tabs.route_tabs](../../packages/frontend/src/web_app/components/work_tabs.py#L21)<br>[runtime.portal_shell.Portal.populate](../../packages/frontend/src/web_app/runtime/portal_shell.py#L230)<br>[runtime.portal_shell.current_location](../../packages/frontend/src/web_app/runtime/portal_shell.py#L134) |
| `応答 apis.organization.workspace()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L79) | `workspace` | [components.workspace.unit_heading](../../packages/frontend/src/web_app/components/workspace.py#L133)<br>[components.workspace_monitor.monitoring_view](../../packages/frontend/src/web_app/components/workspace_monitor.py#L72) |
| この経路で代入未特定 | `workspace_product_counts` | [components.workspace_views.list_view](../../packages/frontend/src/web_app/components/workspace_views.py#L190) |
| `request` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L61) | `workspace_request` | 表示先未特定 |
| この経路で代入未特定 | `workspace_summaries` | [components.workspace_views.summary_cells](../../packages/frontend/src/web_app/components/workspace_views.py#L82) |
| `応答 apis.organization.unit_usage()` [代入](../../packages/frontend/src/web_app/actions/workspace.py#L131) | `workspace_usage` | [components.member_identity.full_name_cell](../../packages/frontend/src/web_app/components/member_identity.py#L12)<br>[components.workspace_monitor.breakdown](../../packages/frontend/src/web_app/components/workspace_monitor.py#L28)<br>[components.workspace_monitor.monitoring_view](../../packages/frontend/src/web_app/components/workspace_monitor.py#L51) |

## 受入条件別の操作ガイドと画面試験

業務条件は記事から開ける操作説明に掲載します。試験の根拠が条件に直接ある場合と、要件単位の場合を区別しています。

| 受入条件 | ガイド | 対応する業務画面試験 |
| --- | --- | --- |
| REQ-001/AC-01 | `/guide-reference/credential.html#REQ-001-AC-01`（条件別の試験） | [`test_project_leader_rotates_and_retires_system_credential`](../../tests/e2e/browser/test_system_credential_lifecycle.py) |
| REQ-001/AC-02 | `/guide-reference/rotate.html#REQ-001-AC-02`（条件別の試験） | [`test_project_leader_rotates_and_retires_system_credential`](../../tests/e2e/browser/test_system_credential_lifecycle.py) |
| REQ-001/AC-03 | `/guide-reference/rotate.html#REQ-001-AC-03`（条件別の試験） | [`test_project_leader_rotates_and_retires_system_credential`](../../tests/e2e/browser/test_system_credential_lifecycle.py) |
| REQ-002/AC-01 | `/guide-reference/review.html#REQ-002-AC-01`（条件別の試験） | [`test_provider_policy_console`](../../tests/e2e/browser/test_delegation_console.py)、[`test_leader_reviews_first_delegated_stage`](../../tests/e2e/browser/test_leader_review_scene.py) |
| REQ-002/AC-02 | `/guide-reference/review.html#REQ-002-AC-02`（条件別の試験） | [`test_leader_reviews_first_delegated_stage`](../../tests/e2e/browser/test_leader_review_scene.py) |
| REQ-003/AC-01 | `/guide-reference/audit.html#REQ-003-AC-01`（条件別の試験） | [`test_lead_access_audit`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-003/AC-02 | `/guide-reference/audit.html#REQ-003-AC-02`（条件別の試験） | [`test_lead_access_audit`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-004/AC-01 | `/guide-reference/suspend.html#REQ-004-AC-01`（条件別の試験） | [`test_stop_scope_before_confirmation`](../../tests/e2e/browser/test_stop_scope_preview.py)、[`test_workspace_key_console`](../../tests/e2e/browser/test_workspace_console.py) |
| REQ-004/AC-02 | `/guide-reference/suspend.html#REQ-004-AC-02`（条件別の試験） | [`test_limited_stop_reason`](../../tests/e2e/browser/test_stop_reasons.py) |
| REQ-005/AC-01 | `/guide-reference/organization.html#REQ-005-AC-01`（条件別の試験） | [`test_workspace_key_console`](../../tests/e2e/browser/test_workspace_console.py)、[`test_department_leader_switches_monitoring_scope`](../../tests/e2e/browser/test_workspace_monitor_scope.py) |
| REQ-005/AC-02 | `/guide-reference/organization.html#REQ-005-AC-02`（条件別の試験） | [`test_department_leader_scope_and_utc_trend`](../../tests/e2e/browser/test_department_trend.py) |
| REQ-006/AC-01 | `/guide-reference/credential.html#REQ-006-AC-01`（条件別の試験） | [`test_credentials_console`](../../tests/e2e/browser/test_credentials_console.py) |
| REQ-007/AC-01 | `/guide-reference/invoke.html#REQ-007-AC-01`（条件別の試験） | [`test_openapi_key_console`](../../tests/e2e/browser/test_api_docs.py) |
| REQ-007/AC-03 | `/guide-reference/invoke.html#REQ-007-AC-03`（条件別の試験） | [`test_openapi_key_console`](../../tests/e2e/browser/test_api_docs.py) |
| REQ-007/AC-02 | `/guide-reference/invoke.html#REQ-007-AC-02`（条件別の試験） | [`test_manual_url_displays_http_response`](../../tests/e2e/browser/test_manual_http_response.py) |
| REQ-007/AC-04 | `/guide-reference/invoke.html#REQ-007-AC-04`（条件別の試験） | [`test_console_hands_off_path_without_sending`](../../tests/e2e/browser/test_chapter07_console_path_handoff.py) |
| REQ-008/AC-01 | `/guide-reference/apply.html#REQ-008-AC-01`（条件別の試験） | [`test_catalog_demo_search_tags_comparison`](../../tests/e2e/browser/test_catalog_demo_scenes.py)、[`test_publish_and_apply_from_product_page`](../../tests/e2e/browser/test_product_publication.py) |
| REQ-008/AC-02 | `/guide-reference/apply.html#REQ-008-AC-02`（条件別の試験） | [`test_catalog_reclassifies_only_on_publication`](../../tests/e2e/browser/test_catalog_reclassification.py) |
| REQ-008/AC-03 | `/guide-reference/apply.html#REQ-008-AC-03`（条件別の試験） | [`test_publish_and_apply_from_product_page`](../../tests/e2e/browser/test_product_publication.py) |
| REQ-008/AC-04 | `/guide-reference/apply.html#REQ-008-AC-04`（条件別の試験） | [`test_publish_and_apply_from_product_page`](../../tests/e2e/browser/test_product_publication.py) |
| REQ-009/AC-01 | `/guide-reference/invoke.html#REQ-009-AC-01`（条件別の試験） | [`test_first_approved_call_reads_response_and_trace`](../../tests/e2e/browser/test_approved_first_call.py) |
| REQ-009/AC-02 | `/guide-reference/invoke.html#REQ-009-AC-02`（条件別の試験） | [`test_openapi_key_console`](../../tests/e2e/browser/test_api_docs.py)、[`test_wrapped_history_label_keeps_action_rows`](../../tests/e2e/browser/test_api_docs.py)、[`test_busy_icon_follows_button_color`](../../tests/e2e/browser/test_busy_icon.py) |
| REQ-009/AC-03 | `/guide-reference/invoke.html#REQ-009-AC-03`（条件別の試験） | [`test_schema_colors_and_native_copy`](../../tests/e2e/browser/test_api_docs.py) |
| REQ-009/AC-04 | `/guide-reference/invoke.html#REQ-009-AC-04`（条件別の試験） | [`test_api_docs_shows_exchange_error_description`](../../tests/e2e/browser/test_exchange_error_guidance.py) |
| REQ-009/AC-05 | `/guide-reference/invoke.html#REQ-009-AC-05`（条件別の試験） | [`test_openapi_key_console`](../../tests/e2e/browser/test_api_docs.py) |
| REQ-009/AC-06 | `/guide-reference/invoke.html#REQ-009-AC-06`（条件別の試験） | [`test_openapi_key_console`](../../tests/e2e/browser/test_api_docs.py) |
| REQ-009/AC-07 | `/guide-reference/invoke.html#REQ-009-AC-07`（条件別の試験） | [`test_approved_console_denial_replaces_previous_success`](../../tests/e2e/browser/test_approved_console_denial.py)、[`test_approved_api_measures_response_body`](../../tests/e2e/browser/test_approved_response_time.py) |
| REQ-010/AC-01 | `/guide-reference/keys.html#REQ-010-AC-01`（条件別の試験） | [`test_chapter07_manual_production_stock_result`](../../tests/e2e/browser/test_api_docs.py)、[`test_openapi_key_console`](../../tests/e2e/browser/test_api_docs.py) |
| REQ-010/AC-02 | `/guide-reference/keys.html#REQ-010-AC-02`（条件別の試験） | [`test_manual_key_warns_before_sending`](../../tests/e2e/browser/test_manual_key_choice.py) |
| REQ-011/AC-01 | `/guide-reference/credential.html#REQ-011-AC-01`（条件別の試験） | [`test_bearer_demo_refresh_before_issue`](../../tests/e2e/browser/test_credential_timeline.py)、[`test_bearer_validity_timeline`](../../tests/e2e/browser/test_credential_timeline.py)、[`test_credentials_console`](../../tests/e2e/browser/test_credentials_console.py) |
| REQ-012/AC-01 | `/guide-reference/logs.html#REQ-012-AC-01`（条件別の試験） | [`test_chapter08_opens_empty_production_log_inquiry`](../../tests/e2e/browser/test_chapter08_production_inquiry.py)、[`test_dashboard_follows_selected_failure_to_personal_log`](../../tests/e2e/browser/test_dashboard_logs_demo_scenes.py)、[`test_admin_pages_only_personal_logs`](../../tests/e2e/browser/test_personal_log_pagination.py)、[`test_access_log_detail_and_support`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-013/AC-01 | `/guide-reference/credential.html#REQ-013-AC-01`（条件別の試験） | [`test_person_operation_console`](../../tests/e2e/browser/test_operation_console.py) |
| REQ-014/AC-01 | `/guide-reference/apply.html#REQ-014-AC-01`（条件別の試験） | [`test_catalog_shows_distinct_sample_business_specs`](../../tests/e2e/browser/test_sample_business_specs.py) |
| REQ-015/AC-01 | `/guide-reference/apply.html#REQ-015-AC-01`（条件別の試験） | [`test_home_chat_and_inquiry`](../../tests/e2e/browser/test_portal.py) |
| REQ-016/AC-01 | `/guide-reference/apply.html#REQ-016-AC-01`（条件別の試験） | [`test_home_chat_and_inquiry`](../../tests/e2e/browser/test_portal.py) |
| REQ-016/AC-02 | `/guide-reference/apply.html#REQ-016-AC-02`（条件別の試験） | [`test_home_chat_and_inquiry`](../../tests/e2e/browser/test_portal.py) |
| REQ-017/AC-01 | `/guide-reference/apply.html#REQ-017-AC-01`（条件別の試験） | [`test_retry_inquiry_submission`](../../tests/e2e/browser/test_inquiry_retry.py)、[`test_home_chat_and_inquiry`](../../tests/e2e/browser/test_portal.py) |
| REQ-018/AC-01 | `/guide-reference/credential.html#REQ-018-AC-01`（条件別の試験） | [`test_workspace_key_console`](../../tests/e2e/browser/test_workspace_console.py) |
| REQ-018/AC-02 | `/guide-reference/credential.html#REQ-018-AC-02`（条件別の試験） | [`test_credentials_console`](../../tests/e2e/browser/test_credentials_console.py) |
| REQ-018/AC-03 | `/guide-reference/credential.html#REQ-018-AC-03`（条件別の試験） | [`test_filter_credentials_by_project`](../../tests/e2e/browser/test_credentials_console.py)、[`test_filter_credentials_by_project_desktop_dark`](../../tests/e2e/browser/test_credentials_console.py)、[`test_filter_credentials_by_project_desktop_light`](../../tests/e2e/browser/test_credentials_console.py)、[`test_filter_credentials_by_project_mobile_light`](../../tests/e2e/browser/test_credentials_console.py) |
| REQ-018/AC-04 | `/guide-reference/credential.html#REQ-018-AC-04`（条件別の試験） | [`test_personal_app_demo_scope_before_issue`](../../tests/e2e/browser/test_credential_timeline.py)、[`test_selected_environment_updates_credential_limit`](../../tests/e2e/browser/test_credential_timeline.py)、[`test_leader_prepares_approved_system_credential_without_issuing`](../../tests/e2e/browser/test_system_credential_lifecycle.py) |
| REQ-019/AC-01 | `/guide-reference/organization.html#REQ-019-AC-01`（条件別の試験） | [`test_consumer_project_directory`](../../tests/e2e/browser/test_workspace_console.py) |
| REQ-020/AC-01 | `/guide-reference/member.html#REQ-020-AC-01`（条件別の試験） | [`test_invite_email_and_profile_edits`](../../tests/e2e/browser/test_member_profile_console.py)、[`test_member_profile_management`](../../tests/e2e/browser/test_member_profile_console.py) |
| REQ-020/AC-02 | `/guide-reference/member.html#REQ-020-AC-02`（条件別の試験） | [`test_member_profile_management`](../../tests/e2e/browser/test_member_profile_console.py) |
| REQ-020/AC-03 | `/guide-reference/member.html#REQ-020-AC-03`（条件別の試験） | [`test_profile_preview_keeps_edits`](../../tests/e2e/browser/test_member_profile_console.py) |
| REQ-021/AC-01 | `/guide-reference/audit.html#REQ-021-AC-01`（条件別の試験） | [`test_role_screen_layout`](../../tests/e2e/browser/test_layout.py)、[`test_access_log_detail_and_support`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-021/AC-02 | `/guide-reference/audit.html#REQ-021-AC-02`（条件別の試験） | [`test_access_log_detail_and_support`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-021/AC-03 | `/guide-reference/audit.html#REQ-021-AC-03`（条件別の試験） | [`test_personal_log_rejects_more_than_31_days`](../../tests/e2e/browser/test_personal_log_pagination.py)、[`test_access_log_calendar_period`](../../tests/e2e/browser/test_requirement_flows.py)、[`test_access_log_detail_and_support`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-022/AC-01 | `/guide-reference/apply.html#REQ-022-AC-01`（条件別の試験） | [`test_catalog_guide_entry_shows_tag`](../../tests/e2e/browser/test_catalog_guide_entry.py)、[`test_guide_entry_roundtrip`](../../tests/e2e/browser/test_guide_entry_roundtrip.py)、[`test_monthly_latency_view`](../../tests/e2e/browser/test_monthly_latency.py)、[`test_publish_and_apply_from_product_page`](../../tests/e2e/browser/test_product_publication.py)、[`test_guide_whole_view_modes`](../../tests/e2e/browser/test_usage_guide.py)、[`test_usage_guide`](../../tests/e2e/browser/test_usage_guide.py) |
| REQ-022/AC-02 | `/guide-reference/apply.html#REQ-022-AC-02`（条件別の試験） | [`test_catalog_guide_entry_shows_tag`](../../tests/e2e/browser/test_catalog_guide_entry.py)、[`test_guide_entry_roundtrip`](../../tests/e2e/browser/test_guide_entry_roundtrip.py)、[`test_usage_guide`](../../tests/e2e/browser/test_usage_guide.py) |
| REQ-022/AC-03 | `/guide-reference/apply.html#REQ-022-AC-03`（条件別の試験） | [`test_catalog_guide_entry_shows_tag`](../../tests/e2e/browser/test_catalog_guide_entry.py)、[`test_guide_catalog_search_spacing`](../../tests/e2e/browser/test_catalog_guide_layout.py)、[`test_guide_walkthrough`](../../tests/e2e/browser/test_usage_guide.py)、[`test_guide_whole_view_modes`](../../tests/e2e/browser/test_usage_guide.py)、[`test_usage_guide`](../../tests/e2e/browser/test_usage_guide.py) |
| REQ-022/AC-04 | `/guide-reference/apply.html#REQ-022-AC-04`（条件別の試験） | [`test_catalog_guide_entry_shows_tag`](../../tests/e2e/browser/test_catalog_guide_entry.py)、[`test_guide_entry_roundtrip`](../../tests/e2e/browser/test_guide_entry_roundtrip.py)、[`test_usage_guide`](../../tests/e2e/browser/test_usage_guide.py) |
| REQ-023/AC-01 | `/guide-reference/apply.html#REQ-023-AC-01`（条件別の試験） | [`test_console_visual_modes`](../../tests/e2e/browser/test_portal.py) |
| REQ-023/AC-02 | `/guide-reference/apply.html#REQ-023-AC-02`（条件別の試験） | [`test_busy_icon_follows_button_color`](../../tests/e2e/browser/test_busy_icon.py)、[`test_close_result_banner_keeps_draft`](../../tests/e2e/browser/test_portal.py)、[`test_console_visual_modes`](../../tests/e2e/browser/test_portal.py)、[`test_portal_palette_separates_operation_states_dark`](../../tests/e2e/browser/test_theme_contract.py)、[`test_portal_palette_separates_operation_states_light`](../../tests/e2e/browser/test_theme_contract.py)、[`test_provider_changes_traffic_limits`](../../tests/e2e/browser/test_traffic_limits.py) |
| REQ-023/AC-03 | `/guide-reference/apply.html#REQ-023-AC-03`（条件別の試験） | [`test_console_visual_modes`](../../tests/e2e/browser/test_portal.py) |
| REQ-024/AC-01 | `/guide-reference/apply.html#REQ-024-AC-01`（条件別の試験） | [`test_mobile_catalog_comparison`](../../tests/e2e/browser/test_catalog_comparison.py)、[`test_catalog_search_width_after_filter`](../../tests/e2e/browser/test_catalog_search_width.py)、[`test_large_catalog`](../../tests/e2e/browser/test_portal.py) |
| REQ-024/AC-02 | `/guide-reference/apply.html#REQ-024-AC-02`（条件別の試験） | [`test_large_catalog`](../../tests/e2e/browser/test_portal.py) |
| REQ-024/AC-03 | `/guide-reference/apply.html#REQ-024-AC-03`（条件別の試験） | [`test_role_screen_layout`](../../tests/e2e/browser/test_layout.py)、[`test_long_product_labels_with_enlarged_text`](../../tests/e2e/browser/test_long_product_labels.py) |
| REQ-024/AC-04 | `/guide-reference/apply.html#REQ-024-AC-04`（条件別の試験） | [`test_project_header_scroll`](../../tests/e2e/browser/test_layout.py)、[`test_role_screen_layout`](../../tests/e2e/browser/test_layout.py) |
| REQ-024/AC-05 | `/guide-reference/apply.html#REQ-024-AC-05`（条件別の試験） | [`test_long_product_labels_with_enlarged_text`](../../tests/e2e/browser/test_long_product_labels.py)、[`test_save_public_destination`](../../tests/e2e/browser/test_product_publication.py)、[`test_required_label_colors`](../../tests/e2e/browser/test_rendered_input_labels.py) |
| REQ-024/AC-06 | `/guide-reference/apply.html#REQ-024-AC-06`（条件別の試験） | [`test_role_screen_layout`](../../tests/e2e/browser/test_layout.py)、[`test_table_action_clearance`](../../tests/e2e/browser/test_layout.py)、[`test_editor_keeps_input_on_error_and_session_expiry`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-024/AC-07 | `/guide-reference/apply.html#REQ-024-AC-07`（条件別の試験） | [`test_role_screen_layout`](../../tests/e2e/browser/test_layout.py) |
| REQ-024/AC-08 | `/guide-reference/apply.html#REQ-024-AC-08`（条件別の試験） | [`test_large_catalog`](../../tests/e2e/browser/test_portal.py) |
| REQ-024/AC-09 | `/guide-reference/apply.html#REQ-024-AC-09`（条件別の試験） | [`test_project_header_scroll`](../../tests/e2e/browser/test_layout.py)、[`test_role_screen_layout`](../../tests/e2e/browser/test_layout.py)、[`test_large_catalog`](../../tests/e2e/browser/test_portal.py) |
| REQ-024/AC-10 | `/guide-reference/apply.html#REQ-024-AC-10`（条件別の試験） | [`test_role_screen_layout`](../../tests/e2e/browser/test_layout.py)、[`test_publish_and_apply_from_product_page`](../../tests/e2e/browser/test_product_publication.py)、[`test_logged_in_route_baseline`](../../tests/e2e/browser/test_ui_baseline.py)、[`test_login_route_baseline`](../../tests/e2e/browser/test_ui_baseline.py) |
| REQ-024/AC-11 | `/guide-reference/apply.html#REQ-024-AC-11`（条件別の試験） | [`test_application_resume`](../../tests/e2e/browser/test_list_resume.py)、[`test_attribute_directory_resume`](../../tests/e2e/browser/test_list_resume.py)、[`test_cursor_resume`](../../tests/e2e/browser/test_list_resume.py)、[`test_directory_resume`](../../tests/e2e/browser/test_list_resume.py)、[`test_project_directory_resume`](../../tests/e2e/browser/test_list_resume.py)、[`test_member_cursor_retries_return_without_losing_row`](../../tests/e2e/browser/test_member_cursor_return.py)、[`test_missing_attribute_returns_to_heading`](../../tests/e2e/browser/test_missing_attribute_return.py)、[`test_missing_catalog_row_returns_to_heading`](../../tests/e2e/browser/test_missing_catalog_return.py)、[`test_audit_list_retries_return`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-025/AC-01 | `/guide-reference/member.html#REQ-025-AC-01`（条件別の試験） | [`test_portal_login_on_mobile`](../../tests/e2e/browser/test_portal.py) |
| REQ-025/AC-02 | `/guide-reference/member.html#REQ-025-AC-02`（条件別の試験） | [`test_portal_login_on_mobile`](../../tests/e2e/browser/test_portal.py) |
| REQ-025/AC-03 | `/guide-reference/member.html#REQ-025-AC-03`（条件別の試験） | [`test_reload_uses_current_provider_navigation`](../../tests/e2e/browser/test_workspace_console.py) |
| REQ-025/AC-04 | `/guide-reference/member.html#REQ-025-AC-04`（条件別の試験） | [`test_chapter01_signin_and_initial_password`](../../tests/e2e/browser/test_ui_baseline.py)、[`test_login_progress_marks_current_step`](../../tests/e2e/browser/test_ui_baseline.py)、[`test_login_route_baseline`](../../tests/e2e/browser/test_ui_baseline.py) |
| REQ-026/AC-01 | `/guide-reference/member.html#REQ-026-AC-01`（条件別の試験） | [`test_mfa_registration_codes`](../../tests/e2e/browser/test_portal.py)、[`test_login_route_baseline`](../../tests/e2e/browser/test_ui_baseline.py) |
| REQ-027/AC-01 | `/guide-reference/invoke.html#REQ-027-AC-01`（条件別の試験） | [`test_approved_scope_choices_follow_person_and_operation`](../../tests/e2e/browser/test_approved_scope_choices.py) |
| REQ-027/AC-11 | `/guide-reference/invoke.html#REQ-027-AC-11`（条件別の試験） | [`test_approved_scope_choices_follow_person_and_operation`](../../tests/e2e/browser/test_approved_scope_choices.py) |
| REQ-027/AC-12 | `/guide-reference/invoke.html#REQ-027-AC-12`（条件別の試験） | [`test_approved_scope_choices_follow_person_and_operation`](../../tests/e2e/browser/test_approved_scope_choices.py) |
| REQ-027/AC-13 | `/guide-reference/invoke.html#REQ-027-AC-13`（条件別の試験） | [`test_approved_scope_choices_follow_person_and_operation`](../../tests/e2e/browser/test_approved_scope_choices.py) |
| REQ-027/AC-14 | `/guide-reference/invoke.html#REQ-027-AC-14`（条件別の試験） | [`test_user_flow`](../../tests/e2e/browser/test_portal.py) |
| REQ-028/AC-01 | `/guide-reference/metrics.html#REQ-028-AC-01`（条件別の試験） | [`test_governance_console`](../../tests/e2e/browser/test_portal.py) |
| REQ-028/AC-02 | `/guide-reference/metrics.html#REQ-028-AC-02`（条件別の試験） | [`test_dashboard_project_scope`](../../tests/e2e/browser/test_dashboard_project_scope.py)、[`test_dashboard_recent_opens_same_request`](../../tests/e2e/browser/test_dashboard_recent_request.py)、[`test_dashboard_recovers_after_metrics_only_failure`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-028/AC-03 | `/guide-reference/metrics.html#REQ-028-AC-03`（条件別の試験） | [`test_catalog_interest_screen`](../../tests/e2e/browser/test_portal.py) |
| REQ-028/AC-04 | `/guide-reference/metrics.html#REQ-028-AC-04`（条件別の試験） | [`test_metrics_bucket_keyboard_keeps_hit_area`](../../tests/e2e/browser/test_metric_bucket_keyboard.py)、[`test_metrics_open_latest_matching_log_window`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-028/AC-05 | `/guide-reference/metrics.html#REQ-028-AC-05`（条件別の試験） | [`test_chapter08_opens_empty_production_log_inquiry`](../../tests/e2e/browser/test_chapter08_production_inquiry.py)、[`test_dashboard_follows_selected_failure_to_personal_log`](../../tests/e2e/browser/test_dashboard_logs_demo_scenes.py)、[`test_dashboard_project_investigation`](../../tests/e2e/browser/test_dashboard_project_scope.py) |
| REQ-028/AC-06 | `/guide-reference/metrics.html#REQ-028-AC-06`（条件別の試験） | [`test_dashboard_active_entitlements`](../../tests/e2e/browser/test_dashboard_active_entitlements.py) |
| REQ-028/AC-07 | `/guide-reference/metrics.html#REQ-028-AC-07`（条件別の試験） | [`test_chapter08_my_projects_and_product_totals`](../../tests/e2e/browser/test_dashboard_active_entitlements.py) |
| REQ-029/AC-01 | `/guide-reference/status.html#REQ-029-AC-01`（条件別の試験） | [`test_request_demo_scenes`](../../tests/e2e/browser/test_request_demo_scenes.py)、[`test_withdraw_pending`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-029/AC-02 | `/guide-reference/status.html#REQ-029-AC-02`（条件別の試験） | [`test_project_reapplication_requires_fresh_consent`](../../tests/e2e/browser/test_reapply_shortcut.py)、[`test_reapply_shortcut`](../../tests/e2e/browser/test_reapply_shortcut.py)、[`test_stale_reapplication_after_another_session`](../../tests/e2e/browser/test_reapply_shortcut.py)、[`test_request_demo_scenes`](../../tests/e2e/browser/test_request_demo_scenes.py) |
| REQ-029/AC-03 | `/guide-reference/status.html#REQ-029-AC-03`（条件別の試験） | [`test_withdraw_confirmation_distinguishes_target`](../../tests/e2e/browser/test_withdraw_request_target.py) |
| REQ-030/AC-01 | `/guide-reference/status.html#REQ-030-AC-01`（条件別の試験） | [`test_catalog_application_preserves_selection`](../../tests/e2e/browser/test_catalog_application.py)、[`test_applicant_identifies_parallel_review_stages`](../../tests/e2e/browser/test_parallel_request_progress.py)、[`test_personal_request_keeps_title_and_status_readable`](../../tests/e2e/browser/test_personal_request_layout.py)、[`test_applicant_distinguishes_route_history`](../../tests/e2e/browser/test_request_route_history.py)、[`test_only_applicant_sees_withdrawal`](../../tests/e2e/browser/test_request_withdraw_owner.py)、[`test_applicant_tracks_review`](../../tests/e2e/browser/test_requirement_flows.py)、[`test_withdraw_conflict_displays_rejection`](../../tests/e2e/browser/test_withdraw_conflict.py)、[`test_withdraw_conflict_reloads_latest_request`](../../tests/e2e/browser/test_withdraw_conflict.py) |
| REQ-031/AC-01 | `/guide-reference/invoke.html#REQ-031-AC-01`（条件別の試験） | [`test_catalog_sku_spec_matches_direct_current_version`](../../tests/e2e/browser/test_catalog_sku_version.py)、[`test_publish_and_apply_from_product_page`](../../tests/e2e/browser/test_product_publication.py)、[`test_public_docs_parameter_examples_before_approval`](../../tests/e2e/browser/test_public_docs_parameter_examples.py) |
| REQ-032/AC-01 | `/guide-reference/edit.html#REQ-032-AC-01`（条件別の試験） | [`test_catalog_release_history_keeps_current_conditions`](../../tests/e2e/browser/test_catalog_release_history_layout.py)、[`test_release_history`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-032/AC-02 | `/guide-reference/edit.html#REQ-032-AC-02`（条件別の試験） | [`test_chapter13_compares_published_successor_before_retirement`](../../tests/e2e/browser/test_chapter13_published_version_comparison.py)、[`test_migrate_to_new_version`](../../tests/e2e/browser/test_version_migration.py)、[`test_migrate_to_new_version_desktop_dark`](../../tests/e2e/browser/test_version_migration.py)、[`test_migrate_to_new_version_desktop_light`](../../tests/e2e/browser/test_version_migration.py)、[`test_migrate_to_new_version_mobile_dark`](../../tests/e2e/browser/test_version_migration.py) |
| REQ-032/AC-03 | `/guide-reference/edit.html#REQ-032-AC-03`（条件別の試験） | [`test_provider_edits_description_and_schedules_successor`](../../tests/e2e/browser/test_version_migration.py) |
| REQ-033/AC-01 | `/guide-reference/apply.html#REQ-033-AC-01`（条件別の試験） | [`test_chat_shows_guidance_for_current_role`](../../tests/e2e/browser/test_chat_role_guidance.py) |
| REQ-033/AC-02 | `/guide-reference/apply.html#REQ-033-AC-02`（条件別の試験） | [`test_home_chat_and_inquiry`](../../tests/e2e/browser/test_portal.py) |
| REQ-033/AC-03 | `/guide-reference/apply.html#REQ-033-AC-03`（条件別の試験） | [`test_home_chat_and_inquiry`](../../tests/e2e/browser/test_portal.py) |
| REQ-033/AC-04 | `/guide-reference/apply.html#REQ-033-AC-04`（条件別の試験） | [`test_home_chat_and_inquiry`](../../tests/e2e/browser/test_portal.py) |
| REQ-033/AC-05 | `/guide-reference/apply.html#REQ-033-AC-05`（条件別の試験） | [`test_chat_conversation_index`](../../tests/e2e/browser/test_chat_conversation_index.py) |
| REQ-034/AC-01 | `/guide-reference/apply.html#REQ-034-AC-01`（条件別の試験） | [`test_submit_selected_application_target`](../../tests/e2e/browser/test_reapply_shortcut.py) |
| REQ-034/AC-03 | `/guide-reference/apply.html#REQ-034-AC-03`（条件別の試験） | [`test_approved_scope_choices_follow_person_and_operation`](../../tests/e2e/browser/test_approved_scope_choices.py) |
| REQ-034/AC-02 | `/guide-reference/apply.html#REQ-034-AC-02`（条件別の試験） | [`test_application_blocks_only_matching_approved_personal_target`](../../tests/e2e/browser/test_application_summary.py)、[`test_application_consent_is_isolated_by_environment`](../../tests/e2e/browser/test_application_summary.py)、[`test_catalog_application_preserves_selection`](../../tests/e2e/browser/test_catalog_application.py)、[`test_user_flow`](../../tests/e2e/browser/test_portal.py)、[`test_application_status_by_target`](../../tests/e2e/browser/test_reapply_shortcut.py)、[`test_manual_request_links_submission_review_and_invocation`](../../tests/e2e/browser/test_request_workflow_link.py) |
| REQ-034/AC-04 | `/guide-reference/apply.html#REQ-034-AC-04`（条件別の試験） | [`test_application_summary_distinguishes_projects`](../../tests/e2e/browser/test_application_summary.py)、[`test_application_summary_tracks_choices`](../../tests/e2e/browser/test_application_summary.py) |
| REQ-035/AC-01 | `/guide-reference/apply.html#REQ-035-AC-01`（条件別の試験） | [`test_inquiry_demo_receipt_and_answer`](../../tests/e2e/browser/test_inquiry_demo_receipt.py)、[`test_retry_inquiry_submission`](../../tests/e2e/browser/test_inquiry_retry.py)、[`test_submit_from_inquiries`](../../tests/e2e/browser/test_portal.py) |
| REQ-035/AC-02 | `/guide-reference/notice.html#REQ-035-AC-02`（条件別の試験） | [`test_inquiry_demo_receipt_and_answer`](../../tests/e2e/browser/test_inquiry_demo_receipt.py) |
| REQ-036/AC-01 | `/guide-reference/apply.html#REQ-036-AC-01`（条件別の試験） | [`test_close_result_banner_keeps_draft`](../../tests/e2e/browser/test_portal.py) |
| REQ-037/AC-01 | `/guide-reference/credential.html#REQ-037-AC-01`（条件別の試験） | [`test_credentials_console`](../../tests/e2e/browser/test_credentials_console.py) |
| REQ-038/AC-01 | `/guide-reference/apply.html#REQ-038-AC-01`（条件別の試験） | [`test_large_catalog`](../../tests/e2e/browser/test_portal.py) |
| REQ-038/AC-02 | `/guide-reference/apply.html#REQ-038-AC-02`（条件別の試験） | [`test_mobile_catalog_comparison`](../../tests/e2e/browser/test_catalog_comparison.py)、[`test_catalog_detail_does_not_wait_for_results`](../../tests/e2e/browser/test_catalog_detail_delay.py)、[`test_catalog_detail_keeps_current_results`](../../tests/e2e/browser/test_catalog_detail_side.py)、[`test_resize_keeps_keyboard_position`](../../tests/e2e/browser/test_catalog_detail_width_focus.py)、[`test_catalog_exact_tag_with_keyword_and_environment`](../../tests/e2e/browser/test_catalog_filter_combination.py)、[`test_catalog_keyboard_repeat_keeps_focus`](../../tests/e2e/browser/test_catalog_keyboard_return.py)、[`test_catalog_selects_48_and_resets_page`](../../tests/e2e/browser/test_catalog_page_sizes.py)、[`test_catalog_retries_read_with_the_same_filters`](../../tests/e2e/browser/test_catalog_read_states.py)、[`test_catalog_detail_restores_list_position`](../../tests/e2e/browser/test_catalog_return.py)、[`test_queued_search_does_not_retarget_detail`](../../tests/e2e/browser/test_catalog_search_navigation.py)、[`test_catalog_search_width_after_filter`](../../tests/e2e/browser/test_catalog_search_width.py)、[`test_inventory_search_width_after_filter`](../../tests/e2e/browser/test_catalog_search_width.py)、[`test_inventory_table_visible_in_short_desktop`](../../tests/e2e/browser/test_inventory_short_desktop.py)、[`test_large_catalog`](../../tests/e2e/browser/test_portal.py)、[`test_provider_inventory_states`](../../tests/e2e/browser/test_provider_inventory_states.py) |
| REQ-038/AC-03 | `/guide-reference/apply.html#REQ-038-AC-03`（条件別の試験） | [`test_catalog_distinguishes_current_use`](../../tests/e2e/browser/test_catalog_use_status.py) |
| REQ-038/AC-04 | `/guide-reference/apply.html#REQ-038-AC-04`（条件別の試験） | [`test_catalog_offer_preview_keeps_comparison`](../../tests/e2e/browser/test_catalog_offer_preview.py) |
| REQ-039/AC-01 | `/guide-reference/logs.html#REQ-039-AC-01`（条件別の試験） | [`test_admin_pages_only_personal_logs`](../../tests/e2e/browser/test_personal_log_pagination.py)、[`test_access_log_detail_and_support`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-040/AC-01 | `/guide-reference/publish.html#REQ-040-AC-01`（条件別の試験） | [`test_chapter10_validated_definition`](../../tests/e2e/browser/test_chapter10_definition.py)、[`test_user_flow`](../../tests/e2e/browser/test_portal.py) |
| REQ-040/AC-02 | `/guide-reference/publish.html#REQ-040-AC-02`（条件別の試験） | [`test_draft_keeps_settings_by_environment`](../../tests/e2e/browser/test_product_publication.py)、[`test_save_public_destination`](../../tests/e2e/browser/test_product_publication.py) |
| REQ-040/AC-03 | `/guide-reference/publish.html#REQ-040-AC-03`（条件別の試験） | [`test_save_public_destination`](../../tests/e2e/browser/test_product_publication.py) |
| REQ-040/AC-04 | `/guide-reference/publish.html#REQ-040-AC-04`（条件別の試験） | [`test_save_public_destination`](../../tests/e2e/browser/test_product_publication.py) |
| REQ-040/AC-05 | `/guide-reference/publish.html#REQ-040-AC-05`（条件別の試験） | [`test_product_identifier_retry`](../../tests/e2e/browser/test_product_identifier_retry.py)、[`test_product_registration_cancel_restores_inventory`](../../tests/e2e/browser/test_product_registration_cancel.py) |
| REQ-040/AC-06 | `/guide-reference/publish.html#REQ-040-AC-06`（条件別の試験） | [`test_provider_edit_returns_to_selected_inventory_row`](../../tests/e2e/browser/test_provider_edit_return.py)、[`test_inventory_detail_keeps_selected_results`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-041/AC-01 | `/guide-reference/limits.html#REQ-041-AC-01`（条件別の試験） | [`test_provider_shortens_token_lifetime`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-041/AC-02 | `/guide-reference/limits.html#REQ-041-AC-02`（条件別の試験） | [`test_provider_saves_independent_environment_policy`](../../tests/e2e/browser/test_chapter11_environment_policy.py) |
| REQ-042/AC-01 | `/guide-reference/publish.html#REQ-042-AC-01`（条件別の試験） | [`test_user_flow`](../../tests/e2e/browser/test_portal.py) |
| REQ-042/AC-02 | `/guide-reference/publish.html#REQ-042-AC-02`（条件別の試験） | [`test_chapter10_validated_definition`](../../tests/e2e/browser/test_chapter10_definition.py)、[`test_check_definition_before_publication`](../../tests/e2e/browser/test_product_publication.py)、[`test_definition_invalid_upload_and_paste`](../../tests/e2e/browser/test_product_publication.py) |
| REQ-042/AC-03 | `/guide-reference/publish.html#REQ-042-AC-03`（条件別の試験） | [`test_definition_examples_keep_saved_yaml`](../../tests/e2e/browser/test_product_publication.py) |
| REQ-043/AC-01 | `/guide-reference/alerts.html#REQ-043-AC-01`（条件別の試験） | [`test_governance_console`](../../tests/e2e/browser/test_portal.py)、[`test_alert_threshold_recovery`](../../tests/e2e/browser/test_traffic_limits.py) |
| REQ-043/AC-02 | `/guide-reference/publish.html#REQ-043-AC-02`（条件別の試験） | [`test_provider_changes_traffic_limits`](../../tests/e2e/browser/test_traffic_limits.py) |
| REQ-043/AC-03 | `/guide-reference/alerts.html#REQ-043-AC-03`（条件別の試験） | [`test_alert_period_and_history_reason`](../../tests/e2e/browser/test_traffic_limits.py) |
| REQ-043/AC-04 | `/guide-reference/alerts.html#REQ-043-AC-04`（条件別の試験） | [`test_provider_sees_real_quota_terminal_observations`](../../tests/e2e/browser/test_project_quota_observation.py)、[`test_alert_period_and_history_reason`](../../tests/e2e/browser/test_traffic_limits.py) |
| REQ-044/AC-01 | `/guide-reference/visibility.html#REQ-044-AC-01`（条件別の試験） | [`test_provider_policy_console`](../../tests/e2e/browser/test_delegation_console.py) |
| REQ-045/AC-01 | `/guide-reference/rotate.html#REQ-045-AC-01`（条件別の試験） | [`test_chapter14_paired_shared_grant_revocation`](../../tests/e2e/browser/test_chapter14_shared_grants.py)、[`test_managed_grant_revocation_confirmation`](../../tests/e2e/browser/test_managed_grant_revocation.py)、[`test_user_flow`](../../tests/e2e/browser/test_portal.py) |
| REQ-046/AC-01 | `/guide-reference/review.html#REQ-046-AC-01`（条件別の試験） | [`test_ordered_usage_journey`](../../tests/e2e/browser/test_ordered_usage_journey.py)、[`test_ordered_review`](../../tests/e2e/browser/test_requirement_flows.py)、[`test_provider_previews_unsaved_review`](../../tests/e2e/browser/test_review_flow.py) |
| REQ-047/AC-01 | `/guide-reference/status.html#REQ-047-AC-01`（条件別の試験） | [`test_user_flow`](../../tests/e2e/browser/test_portal.py)、[`test_applicant_reads_both_decision_reasons`](../../tests/e2e/browser/test_reapply_shortcut.py) |
| REQ-047/AC-02 | `/guide-reference/review.html#REQ-047-AC-02`（条件別の試験） | [`test_user_flow`](../../tests/e2e/browser/test_portal.py) |
| REQ-047/AC-03 | `/guide-reference/review.html#REQ-047-AC-03`（条件別の試験） | [`test_managed_grant_revocation_confirmation`](../../tests/e2e/browser/test_managed_grant_revocation.py)、[`test_user_flow`](../../tests/e2e/browser/test_portal.py) |
| REQ-048/AC-01 | `/guide-reference/operations.html#REQ-048-AC-01`（条件別の試験） | [`test_person_operation_console`](../../tests/e2e/browser/test_operation_console.py) |
| REQ-048/AC-02 | `/guide-reference/operations.html#REQ-048-AC-02`（条件別の試験） | [`test_provider_restricts_one_shared_project_operation`](../../tests/e2e/browser/test_scoped_operation_policy.py) |
| REQ-049/AC-01 | `/guide-reference/publish.html#REQ-049-AC-01`（条件別の試験） | [`test_chapter12_submits_selected_draft`](../../tests/e2e/browser/test_chapter12_draft_publication.py)、[`test_provider_sees_next_review_after_termination`](../../tests/e2e/browser/test_product_publication.py)、[`test_owner_reads_future_graph_after_closed_review`](../../tests/e2e/browser/test_review_flow.py) |
| REQ-049/AC-02 | `/guide-reference/status.html#REQ-049-AC-02`（条件別の試験） | [`test_owner_reads_future_graph_after_closed_review`](../../tests/e2e/browser/test_review_flow.py) |
| REQ-050/AC-01 | `/guide-reference/edit.html#REQ-050-AC-01`（条件別の試験） | [`test_name_edit_preserves_listing_and_requests`](../../tests/e2e/browser/test_listing_metadata_edit.py)、[`test_provider_reviews_impact_before_saving`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-050/AC-02 | `/guide-reference/edit.html#REQ-050-AC-02`（条件別の試験） | [`test_governance_console`](../../tests/e2e/browser/test_portal.py) |
| REQ-050/AC-03 | `/guide-reference/edit.html#REQ-050-AC-03`（条件別の試験） | [`test_chapter13_prepares_successor_without_overwrite`](../../tests/e2e/browser/test_chapter13_no_overwrite.py)、[`test_provider_reviews_impact_before_saving`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-050/AC-04 | `/guide-reference/edit.html#REQ-050-AC-04`（条件別の試験） | [`test_release_history`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-051/AC-01 | `/guide-reference/visibility.html#REQ-051-AC-01`（条件別の試験） | [`test_restricted_catalog_accepts_each_audience`](../../tests/e2e/browser/test_restricted_catalog_audience.py) |
| REQ-051/AC-02 | `/guide-reference/visibility.html#REQ-051-AC-02`（条件別の試験） | [`test_metadata_value_becomes_catalog_audience`](../../tests/e2e/browser/test_metadata_product_audience.py)、[`test_restricted_catalog_accepts_each_audience`](../../tests/e2e/browser/test_restricted_catalog_audience.py) |
| REQ-052/AC-01 | `/guide-reference/edit.html#REQ-052-AC-01`（条件別の試験） | [`test_governance_console`](../../tests/e2e/browser/test_portal.py) |
| REQ-052/AC-02 | `/guide-reference/edit.html#REQ-052-AC-02`（条件別の試験） | [`test_cancel_deletion_of_old_version`](../../tests/e2e/browser/test_version_migration.py)、[`test_provider_edits_description_and_schedules_successor`](../../tests/e2e/browser/test_version_migration.py) |
| REQ-053/AC-01 | `/guide-reference/edit.html#REQ-053-AC-01`（条件別の試験） | [`test_user_flow`](../../tests/e2e/browser/test_portal.py) |
| REQ-053/AC-02 | `/guide-reference/edit.html#REQ-053-AC-02`（条件別の試験） | [`test_user_flow`](../../tests/e2e/browser/test_portal.py) |
| REQ-054/AC-01 | `/guide-reference/publish.html#REQ-054-AC-01`（条件別の試験） | [`test_user_flow`](../../tests/e2e/browser/test_portal.py)、[`test_product_identifier_retry`](../../tests/e2e/browser/test_product_identifier_retry.py) |
| REQ-055/AC-01 | `/guide-reference/visibility.html#REQ-055-AC-01`（条件別の試験） | [`test_application_consent_is_isolated_by_environment`](../../tests/e2e/browser/test_application_summary.py)、[`test_provider_edits_sandbox_requirements`](../../tests/e2e/browser/test_chapter11_environment_conditions.py)、[`test_environment_approval_modes`](../../tests/e2e/browser/test_environment_approval_modes.py)、[`test_apply_environment_requirements_before_auto_approval`](../../tests/e2e/browser/test_product_publication.py)、[`test_draft_keeps_settings_by_environment`](../../tests/e2e/browser/test_product_publication.py)、[`test_publish_and_apply_from_product_page`](../../tests/e2e/browser/test_product_publication.py) |
| REQ-055/AC-02 | `/guide-reference/visibility.html#REQ-055-AC-02`（条件別の試験） | [`test_provider_edits_sandbox_requirements`](../../tests/e2e/browser/test_chapter11_environment_conditions.py)、[`test_environment_approval_modes`](../../tests/e2e/browser/test_environment_approval_modes.py)、[`test_publish_and_apply_from_product_page`](../../tests/e2e/browser/test_product_publication.py) |
| REQ-055/AC-03 | `/guide-reference/visibility.html#REQ-055-AC-03`（条件別の試験） | [`test_provider_saves_independent_environment_policy`](../../tests/e2e/browser/test_chapter11_environment_policy.py) |
| REQ-056/AC-01 | `/guide-reference/audit.html#REQ-056-AC-01`（条件別の試験） | [`test_audit_export_notice`](../../tests/e2e/browser/test_audit_export_notice.py)、[`test_audit_attribution_and_reason`](../../tests/e2e/browser/test_audit_shortcut.py) |
| REQ-056/AC-02 | `/guide-reference/audit.html#REQ-056-AC-02`（条件別の試験） | [`test_auditor_cross_checks_exports`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-056/AC-03 | `/guide-reference/audit.html#REQ-056-AC-03`（条件別の試験） | [`test_five_action_trace`](../../tests/e2e/browser/test_audit_shortcut.py) |
| REQ-056/AC-04 | `/guide-reference/audit.html#REQ-056-AC-04`（条件別の試験） | [`test_audit_list_area`](../../tests/e2e/browser/test_audit_list_area.py) |
| REQ-056/AC-05 | `/guide-reference/audit.html#REQ-056-AC-05`（条件別の試験） | [`test_audit_detail_keeps_paired_history`](../../tests/e2e/browser/test_requirement_flows.py)、[`test_audit_list_retries_return`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-056/AC-06 | `/guide-reference/audit.html#REQ-056-AC-06`（条件別の試験） | [`test_audit_export_notice`](../../tests/e2e/browser/test_audit_export_notice.py) |
| REQ-056/AC-07 | `/guide-reference/audit.html#REQ-056-AC-07`（条件別の試験） | [`test_audit_export_notice`](../../tests/e2e/browser/test_audit_export_notice.py) |
| REQ-057/AC-01 | `/guide-reference/audit.html#REQ-057-AC-01`（条件別の試験） | [`test_audit_export_notice`](../../tests/e2e/browser/test_audit_export_notice.py)、[`test_auditor_cross_checks_exports`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-057/AC-02 | `/guide-reference/audit.html#REQ-057-AC-02`（条件別の試験） | [`test_auditor_cross_checks_exports`](../../tests/e2e/browser/test_requirement_flows.py)、[`test_lead_access_audit`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-058/AC-01 | 操作ガイド対象外（運用ログ分類の規約） | 直接の参照なし |
| REQ-058/AC-02 | 操作ガイド対象外（CloudWatchと開発者コンソールの診断） | 直接の参照なし |
| REQ-058/AC-03 | 操作ガイド対象外（運用ログの項目契約） | 直接の参照なし |
| REQ-058/AC-04 | 操作ガイド対象外（運用ログとJSONLの分類契約） | 直接の参照なし |
| REQ-058/AC-05 | `/guide-reference/member.html#REQ-058-AC-05`（条件別の試験） | [`test_member_directory_retry_keeps_search_and_invitation`](../../tests/e2e/browser/test_member_profile_console.py) |
| REQ-058/AC-06 | 操作ガイド対象外（運用ログ定義の型と項目表） | 直接の参照なし |
| REQ-058/AC-07 | 操作ガイド対象外（運用ログ一覧の自動生成） | 直接の参照なし |
| REQ-059/AC-01 | `/guide-reference/suspend.html#REQ-059-AC-01`（条件別の試験） | [`test_admin_confirms_exact_api_version_stop`](../../tests/e2e/browser/test_admin_api_stop_scene.py)、[`test_admin_stops_target_after_denial`](../../tests/e2e/browser/test_requirement_flows.py)、[`test_stop_scope_before_confirmation`](../../tests/e2e/browser/test_stop_scope_preview.py) |
| REQ-059/AC-02 | `/guide-reference/suspend.html#REQ-059-AC-02`（条件別の試験） | [`test_limited_stop_reason`](../../tests/e2e/browser/test_stop_reasons.py) |
| REQ-060/AC-01 | 操作ガイド対象外（運用コマンドによる外部名簿の補完） | 直接の参照なし |
| REQ-061/AC-01 | `/guide-reference/organization.html#REQ-061-AC-01`（条件別の試験） | [`test_metadata_supervisor_console`](../../tests/e2e/browser/test_metadata_console.py) |
| REQ-061/AC-02 | `/guide-reference/organization.html#REQ-061-AC-02`（条件別の試験） | [`test_admin_sets_one_attribute_value_visibility`](../../tests/e2e/browser/test_chapter17_attribute_assignment.py) |
| REQ-062/AC-01 | `/guide-reference/notice.html#REQ-062-AC-01`（条件別の試験） | [`test_admin_confirms_exact_api_version_stop`](../../tests/e2e/browser/test_admin_api_stop_scene.py)、[`test_governance_console`](../../tests/e2e/browser/test_portal.py)、[`test_notification_read_state_is_personal`](../../tests/e2e/browser/test_requirement_flows.py)、[`test_notification_result_distinguishes_global_and_product`](../../tests/e2e/browser/test_requirement_flows.py)、[`test_notification_retry_keeps_audience_and_message`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-062/AC-02 | `/guide-reference/notice.html#REQ-062-AC-02`（条件別の試験） | [`test_governance_console`](../../tests/e2e/browser/test_portal.py)、[`test_notification_result_distinguishes_global_and_product`](../../tests/e2e/browser/test_requirement_flows.py)、[`test_unregistered_notice_recipient_shows_project_id`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-063/AC-01 | `/guide-reference/member.html#REQ-063-AC-01`（条件別の試験） | [`test_admin_sees_only_confirmed_member_retirement`](../../tests/e2e/browser/test_chapter17_member_retirement.py)、[`test_duplicate_invitation_keeps_input_until_corrected`](../../tests/e2e/browser/test_duplicate_member_invitation.py)、[`test_invalid_invitation_email_can_be_corrected`](../../tests/e2e/browser/test_invitation_format_correction.py)、[`test_member_removal_warns_about_issued_tokens`](../../tests/e2e/browser/test_member_removal_confirmation.py)、[`test_governance_console`](../../tests/e2e/browser/test_portal.py) |
| REQ-063/AC-02 | `/guide-reference/member.html#REQ-063-AC-02`（条件別の試験） | [`test_member_cursor_restores_row`](../../tests/e2e/browser/test_member_cursor_return.py)、[`test_member_cursor_retries_return_without_losing_row`](../../tests/e2e/browser/test_member_cursor_return.py) |
| REQ-064/AC-01 | `/guide-reference/organization.html#REQ-064-AC-01`（条件別の試験） | [`test_admin_assigns_exact_attribute_member`](../../tests/e2e/browser/test_chapter17_attribute_assignment.py)、[`test_metadata_value_becomes_catalog_audience`](../../tests/e2e/browser/test_metadata_product_audience.py)、[`test_attribute_value_recovers_from_invalid_identifier`](../../tests/e2e/browser/test_unit_input_recovery.py) |
| REQ-064/AC-02 | `/guide-reference/organization.html#REQ-064-AC-02`（条件別の試験） | [`test_metadata_assignment_console`](../../tests/e2e/browser/test_metadata_console.py) |
| REQ-065/AC-01 | `/guide-reference/review.html#REQ-065-AC-01`（条件別の試験） | [`test_publication_keeps_submitted_order`](../../tests/e2e/browser/test_publication_policy_snapshot.py)、[`test_publication_task_shows_only_matching_review_material`](../../tests/e2e/browser/test_publication_review_material.py) |
| REQ-065/AC-04 | `/guide-reference/review.html#REQ-065-AC-04`（条件別の試験） | [`test_retry_publication_check_from_task`](../../tests/e2e/browser/test_publication_retry.py)、[`test_stale_publication_tab_keeps_one_release`](../../tests/e2e/browser/test_publication_stale_approval.py) |
| REQ-065/AC-02 | `/guide-reference/publish.html#REQ-065-AC-02`（条件別の試験） | [`test_provider_sees_next_review_after_termination`](../../tests/e2e/browser/test_product_publication.py) |
| REQ-065/AC-03 | `/guide-reference/review.html#REQ-065-AC-03`（条件別の試験） | [`test_provider_edits_sandbox_requirements`](../../tests/e2e/browser/test_chapter11_environment_conditions.py)、[`test_provider_keeps_distinct_review_routes`](../../tests/e2e/browser/test_usage_review_policy.py)、[`test_provider_previews_department_then_provider`](../../tests/e2e/browser/test_usage_review_policy.py) |
| REQ-065/AC-05 | `/guide-reference/review.html#REQ-065-AC-05`（条件別の試験） | [`test_first_publication_shows_verified_receipt`](../../tests/e2e/browser/test_publication_first_receipt.py) |
| REQ-066/AC-01 | `/guide-reference/member.html#REQ-066-AC-01`（条件別の試験） | [`test_manage_admin_role`](../../tests/e2e/browser/test_admin_roles.py)、[`test_handover_keeps_selected_account_project`](../../tests/e2e/browser/test_chapter17_admin_handover.py) |
| REQ-066/AC-02 | `/guide-reference/member.html#REQ-066-AC-02`（条件別の試験） | [`test_first_admin_grant_preserves_existing_account`](../../tests/e2e/browser/test_admin_handover_identity.py)、[`test_handover_keeps_selected_account_project`](../../tests/e2e/browser/test_chapter17_admin_handover.py) |
| REQ-067/AC-01 | `/guide-reference/notice.html#REQ-067-AC-01`（条件別の試験） | [`test_inquiry_demo_receipt_and_answer`](../../tests/e2e/browser/test_inquiry_demo_receipt.py)、[`test_operations_inquiry_list_resolves_conflict`](../../tests/e2e/browser/test_inquiry_retry.py)、[`test_submit_from_inquiries`](../../tests/e2e/browser/test_portal.py) |
| REQ-067/AC-02 | `/guide-reference/notice.html#REQ-067-AC-02`（条件別の試験） | [`test_own_inquiry_receipt_status`](../../tests/e2e/browser/test_inquiry_receipt_status.py)、[`test_own_inquiry_paired_view`](../../tests/e2e/browser/test_own_inquiry_view.py) |
| REQ-067/AC-03 | `/guide-reference/notice.html#REQ-067-AC-03`（条件別の試験） | [`test_inquiry_demo_receipt_and_answer`](../../tests/e2e/browser/test_inquiry_demo_receipt.py) |
| REQ-067/AC-04 | `/guide-reference/notice.html#REQ-067-AC-04`（条件別の試験） | [`test_provider_reads_only_assigned_opt_in_inquiry`](../../tests/e2e/browser/test_provider_inquiry_scene.py) |
| REQ-068/AC-01 | `/guide-reference/organization.html#REQ-068-AC-01`（条件別の試験） | [`test_unused_unit_retirement_and_blockers`](../../tests/e2e/browser/test_workspace_console.py) |
| REQ-068/AC-02 | `/guide-reference/organization.html#REQ-068-AC-02`（条件別の試験） | [`test_admin_confirms_project_retirement`](../../tests/e2e/browser/test_project_retirement_confirmation.py)、[`test_workspace_lifecycle_previews`](../../tests/e2e/browser/test_workspace_preflight.py)、[`test_workspace_preview_actions_stay_separated`](../../tests/e2e/browser/test_workspace_preflight.py) |
| REQ-069/AC-01 | `/guide-reference/organization.html#REQ-069-AC-01`（条件別の試験） | [`test_unit_input_recovery`](../../tests/e2e/browser/test_unit_input_recovery.py)、[`test_workspace_key_console`](../../tests/e2e/browser/test_workspace_console.py)、[`test_workspace_directory_context`](../../tests/e2e/browser/test_workspace_directory_context.py) |
| REQ-069/AC-02 | `/guide-reference/organization.html#REQ-069-AC-02`（条件別の試験） | [`test_membership_uses_current_directory`](../../tests/e2e/browser/test_workspace_console.py) |
| REQ-069/AC-03 | `/guide-reference/organization.html#REQ-069-AC-03`（条件別の試験） | [`test_department_transfer_preserves_roles_after_conflict`](../../tests/e2e/browser/test_workspace_console.py) |
| REQ-069/AC-04 | `/guide-reference/organization.html#REQ-069-AC-04`（条件別の試験） | [`test_project_roster_and_monitoring`](../../tests/e2e/browser/test_workspace_console.py)、[`test_workspace_directory_context`](../../tests/e2e/browser/test_workspace_directory_context.py)、[`test_workspace_monitor_uses_selected_unit`](../../tests/e2e/browser/test_workspace_monitor_scope.py) |
| REQ-069/AC-05 | `/guide-reference/organization.html#REQ-069-AC-05`（条件別の試験） | [`test_workspace_summary_pages`](../../tests/e2e/browser/test_workspace_summary.py) |
| REQ-070/AC-01 | `/guide-reference/organization.html#REQ-070-AC-01`（条件別の試験） | [`test_project_transfer_keeps_usage_from_the_legacy_url`](../../tests/e2e/browser/test_workspace_console.py) |
| REQ-070/AC-02 | `/guide-reference/organization.html#REQ-070-AC-02`（条件別の試験） | [`test_workspace_lifecycle_previews`](../../tests/e2e/browser/test_workspace_preflight.py)、[`test_workspace_preview_actions_stay_separated`](../../tests/e2e/browser/test_workspace_preflight.py) |
| REQ-070/AC-03 | `/guide-reference/organization.html#REQ-070-AC-03`（条件別の試験） | [`test_workspace_lifecycle_previews`](../../tests/e2e/browser/test_workspace_preflight.py) |
| REQ-071/AC-01 | `/guide-reference/organization.html#REQ-071-AC-01`（条件別の試験） | [`test_workspace_key_console`](../../tests/e2e/browser/test_workspace_console.py)、[`test_workspace_summary_pages`](../../tests/e2e/browser/test_workspace_summary.py) |
| REQ-072/AC-01 | 操作ガイド対象外（配備資産のタグ付け） | 直接の参照なし |
| REQ-073/AC-01 | 開発工程・配備 | 直接の参照なし |
| REQ-073/AC-02 | 開発工程・配備 | 直接の参照なし |
| REQ-073/AC-03 | 開発工程・配備 | 直接の参照なし |
| REQ-073/AC-04 | 開発工程・配備 | 直接の参照なし |
| REQ-073/AC-05 | 開発工程・配備 | 直接の参照なし |
| REQ-074/AC-01 | 開発工程・配備 | 直接の参照なし |
| REQ-074/AC-02 | 開発工程・配備 | 直接の参照なし |
| REQ-074/AC-03 | 開発工程・配備 | 直接の参照なし |
| REQ-074/AC-04 | 開発工程・配備 | 直接の参照なし |
| REQ-074/AC-05 | 開発工程・配備 | 直接の参照なし |
| REQ-075/AC-01 | 開発工程・配備 | 直接の参照なし |
| REQ-076/AC-01 | 開発工程・配備 | 直接の参照なし |
| REQ-077/AC-01 | 開発工程・配備 | 直接の参照なし |
| REQ-078/AC-01 | 開発工程・配備 | 直接の参照なし |
| REQ-078/AC-02 | 開発工程・配備 | 直接の参照なし |
| REQ-078/AC-03 | 開発工程・配備 | 直接の参照なし |
| REQ-078/AC-04 | 開発工程・配備 | 直接の参照なし |
| REQ-078/AC-05 | 開発工程・配備 | 直接の参照なし |
| REQ-078/AC-06 | 開発工程・配備 | 直接の参照なし |
| REQ-079/AC-01 | 開発工程・配備 | 直接の参照なし |
| REQ-079/AC-02 | 開発工程・配備 | 直接の参照なし |
| REQ-079/AC-03 | 開発工程・配備 | 直接の参照なし |
| REQ-079/AC-04 | 開発工程・配備 | 直接の参照なし |
| REQ-079/AC-05 | 開発工程・配備 | 直接の参照なし |
| REQ-079/AC-06 | 開発工程・配備 | 直接の参照なし |
| REQ-080/AC-01 | 開発工程・配備 | 直接の参照なし |
| REQ-080/AC-02 | 開発工程・配備 | 直接の参照なし |
| REQ-081/AC-01 | 開発工程・配備 | 直接の参照なし |
| REQ-081/AC-02 | 開発工程・配備 | 直接の参照なし |
| REQ-081/AC-03 | 開発工程・配備 | 直接の参照なし |
| REQ-081/AC-04 | 開発工程・配備 | 直接の参照なし |
| REQ-082/AC-01 | 開発工程・配備 | 直接の参照なし |
| REQ-082/AC-02 | 開発工程・配備 | 直接の参照なし |
| REQ-082/AC-03 | 開発工程・配備 | 直接の参照なし |
| REQ-082/AC-04 | 開発工程・配備 | 直接の参照なし |
| REQ-082/AC-05 | 開発工程・配備 | 直接の参照なし |
| REQ-082/AC-06 | 開発工程・配備 | 直接の参照なし |
| REQ-082/AC-07 | 開発工程・配備 | 直接の参照なし |
| REQ-082/AC-08 | 開発工程・配備 | 直接の参照なし |
| REQ-082/AC-09 | 開発工程・配備 | 直接の参照なし |
| REQ-083/AC-01 | 開発工程・配備 | 直接の参照なし |
| REQ-084/AC-01 | 開発工程・配備 | 直接の参照なし |
| REQ-084/AC-02 | 開発工程・配備 | 直接の参照なし |
| REQ-084/AC-03 | 開発工程・配備 | 直接の参照なし |
| REQ-084/AC-04 | 開発工程・配備 | 直接の参照なし |
| REQ-085/AC-01 | 開発工程・配備 | 直接の参照なし |
| REQ-085/AC-02 | 開発工程・配備 | 直接の参照なし |
| REQ-085/AC-03 | 開発工程・配備 | 直接の参照なし |
| REQ-085/AC-05 | 開発工程・配備 | 直接の参照なし |
| REQ-085/AC-06 | 開発工程・配備 | 直接の参照なし |
| REQ-085/AC-07 | 開発工程・配備 | 直接の参照なし |
| REQ-085/AC-09 | 開発工程・配備 | 直接の参照なし |
| REQ-085/AC-10 | 開発工程・配備 | 直接の参照なし |
| REQ-086/AC-01 | 開発工程・配備 | 直接の参照なし |
| REQ-086/AC-02 | 開発工程・配備 | 直接の参照なし |
| REQ-087/AC-01 | 開発工程・配備 | 直接の参照なし |
| REQ-088/AC-01 | 開発工程・配備 | 直接の参照なし |
| REQ-088/AC-02 | 開発工程・配備 | 直接の参照なし |
| REQ-089/AC-01 | 開発工程・配備 | 直接の参照なし |
| REQ-089/AC-02 | 開発工程・配備 | 直接の参照なし |
| REQ-089/AC-03 | 開発工程・配備 | 直接の参照なし |
| REQ-089/AC-04 | 開発工程・配備 | 直接の参照なし |
| REQ-089/AC-05 | 開発工程・配備 | 直接の参照なし |
| REQ-089/AC-06 | 開発工程・配備 | 直接の参照なし |
| REQ-089/AC-07 | 開発工程・配備 | 直接の参照なし |
| REQ-089/AC-08 | 開発工程・配備 | 直接の参照なし |
| REQ-090/AC-01 | 開発工程・配備 | 直接の参照なし |
| REQ-090/AC-02 | 開発工程・配備 | 直接の参照なし |
| REQ-090/AC-03 | 開発工程・配備 | 直接の参照なし |
| REQ-091/AC-01 | 操作ガイド対象外（クラウド配備の資源制約） | 直接の参照なし |
| REQ-091/AC-02 | 操作ガイド対象外（配備設定としてのログ保持期間） | 直接の参照なし |
| REQ-091/AC-03 | 操作ガイド対象外（ポータル入口と配備先の信頼境界） | 直接の参照なし |
| REQ-091/AC-04 | 操作ガイド対象外（配備時のデータベース保護設定） | 直接の参照なし |
| REQ-091/AC-05 | 操作ガイド対象外（運用障害のメール配信） | 直接の参照なし |
| REQ-091/AC-06 | 操作ガイド対象外（機微情報を除いた診断ログ） | 直接の参照なし |
| REQ-091/AC-07 | `/guide-reference/credential.html#REQ-091-AC-07`（条件別の試験） | [`test_old_browser_session_requires_sign_in`](../../tests/e2e/browser/test_portal.py) |
| REQ-091/AC-08 | `/guide-reference/metrics.html#REQ-091-AC-08`（条件別の試験） | [`test_monthly_latency_view`](../../tests/e2e/browser/test_monthly_latency.py) |
| REQ-091/AC-09 | 操作ガイド対象外（配備費用の算定） | 直接の参照なし |
| REQ-091/AC-10 | 操作ガイド対象外（月次の運用実測と確定請求） | 直接の参照なし |
| REQ-091/AC-11 | 操作ガイド対象外（隔離環境で実施する運用演習） | 直接の参照なし |
| REQ-092/AC-01 | `/guide-reference/edit.html#REQ-092-AC-01`（条件別の試験） | [`test_editor_keeps_input_on_error_and_session_expiry`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-092/AC-02 | `/guide-reference/edit.html#REQ-092-AC-02`（条件別の試験） | [`test_withdraw_pending`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-092/AC-03 | `/guide-reference/edit.html#REQ-092-AC-03`（条件別の試験） | [`test_provider_reviews_impact_before_saving`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-093/AC-01 | `/guide-reference/apply.html#REQ-093-AC-01`（条件別の試験） | [`test_catalog_demo_search_tags_comparison`](../../tests/e2e/browser/test_catalog_demo_scenes.py)、[`test_catalog_keyboard_repeat_keeps_focus`](../../tests/e2e/browser/test_catalog_keyboard_return.py)、[`test_header_guide_does_not_wait_for_catalog`](../../tests/e2e/browser/test_header_guide_independent.py)、[`test_header_keeps_latest_suggestions`](../../tests/e2e/browser/test_header_search_race.py)、[`test_header_search_suggestions`](../../tests/e2e/browser/test_portal.py) |
| REQ-093/AC-02 | `/guide-reference/apply.html#REQ-093-AC-02`（条件別の試験） | [`test_header_keeps_latest_suggestions`](../../tests/e2e/browser/test_header_search_race.py)、[`test_header_search_suggestions`](../../tests/e2e/browser/test_portal.py) |
| REQ-094/AC-01 | `/guide-reference/status.html#REQ-094-AC-01`（条件別の試験） | [`test_notification_task_board`](../../tests/e2e/browser/test_requirement_flows.py)、[`test_provider_review_reason_and_confirmation`](../../tests/e2e/browser/test_task_review_demo_scenes.py)、[`test_task_review_shows_requested_scope`](../../tests/e2e/browser/test_task_review_scope.py) |
| REQ-094/AC-02 | `/guide-reference/status.html#REQ-094-AC-02`（条件別の試験） | [`test_personal_review_board`](../../tests/e2e/browser/test_personal_review_board.py)、[`test_stale_review_refreshes_the_task_board`](../../tests/e2e/browser/test_personal_review_board.py)、[`test_provider_review_reason_and_confirmation`](../../tests/e2e/browser/test_task_review_demo_scenes.py)、[`test_three_reviews_by_keyboard`](../../tests/e2e/browser/test_three_keyboard_reviews.py) |
| REQ-094/AC-03 | `/guide-reference/status.html#REQ-094-AC-03`（条件別の試験） | [`test_notification_task_board`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-094/AC-04 | `/guide-reference/status.html#REQ-094-AC-04`（条件別の試験） | [`test_inquiry_conflict_refreshes_task`](../../tests/e2e/browser/test_inquiry_retry.py)、[`test_retry_inquiry_answer`](../../tests/e2e/browser/test_inquiry_retry.py) |
| REQ-094/AC-05 | `/guide-reference/review.html#REQ-094-AC-05`（条件別の試験） | [`test_review_handoff_refreshes_stale_detail`](../../tests/e2e/browser/test_personal_review_board.py)、[`test_review_role_change_reloads_old_detail`](../../tests/e2e/browser/test_personal_review_board.py)、[`test_assign_review_from_board`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-094/AC-06 | `/guide-reference/status.html#REQ-094-AC-06`（条件別の試験） | [`test_notification_task_board`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-094/AC-07 | `/guide-reference/status.html#REQ-094-AC-07`（条件別の試験） | [`test_assign_review_from_board`](../../tests/e2e/browser/test_requirement_flows.py)、[`test_compact_task_board`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-094/AC-08 | `/guide-reference/status.html#REQ-094-AC-08`（条件別の試験） | [`test_confirmation_page_boundary`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-094/AC-09 | `/guide-reference/status.html#REQ-094-AC-09`（条件別の試験） | [`test_inbox_and_board_show_same_publication_review`](../../tests/e2e/browser/test_inbox_board_identity.py)、[`test_notification_task_board`](../../tests/e2e/browser/test_requirement_flows.py)、[`test_task_review_link_roundtrip`](../../tests/e2e/browser/test_task_review_link.py) |
| REQ-094/AC-10 | `/guide-reference/status.html#REQ-094-AC-10`（条件別の試験） | [`test_confirmation_page_boundary`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-094/AC-11 | `/guide-reference/status.html#REQ-094-AC-11`（条件別の試験） | [`test_task_detail_keeps_paired_board`](../../tests/e2e/browser/test_requirement_flows.py) |
| REQ-098/AC-01 | `/guide-reference/status.html#REQ-098-AC-01`（条件別の試験） | [`test_cancel_creation`](../../tests/e2e/browser/test_cancel_creation.py) |
| REQ-106/AC-01 | `/guide-reference/review.html#REQ-106-AC-01`（条件別の試験） | [`test_publication_waits_for_required_reviewers`](../../tests/e2e/browser/test_publication_join.py) |
| REQ-106/AC-02 | `/guide-reference/review.html#REQ-106-AC-02`（条件別の試験） | [`test_design_review_flow`](../../tests/e2e/browser/test_review_flow.py)、[`test_unsaved_parallel_publication_convergence`](../../tests/e2e/browser/test_review_flow.py) |
| REQ-106/AC-03 | `/guide-reference/review.html#REQ-106-AC-03`（条件別の試験） | [`test_design_review_flow`](../../tests/e2e/browser/test_review_flow.py)、[`test_provider_previews_unsaved_review`](../../tests/e2e/browser/test_review_flow.py) |
| REQ-107/AC-01 | `/guide-reference/invoke.html#REQ-107-AC-01`（条件別の試験） | [`test_openapi_key_console`](../../tests/e2e/browser/test_api_docs.py) |
| REQ-107/AC-02 | `/guide-reference/invoke.html#REQ-107-AC-02`（条件別の試験） | [`test_openapi_key_console`](../../tests/e2e/browser/test_api_docs.py)、[`test_console_history_stays_in_browser_context`](../../tests/e2e/browser/test_console_history_context.py)、[`test_manual_history_preserves_only_opted_in_inputs`](../../tests/e2e/browser/test_manual_history_opt_in.py) |
| REQ-115/AC-01 | `/guide-reference/publish.html#REQ-115-AC-01`（条件別の試験） | [`test_chapter10_previews_unsaved_markdown`](../../tests/e2e/browser/test_description.py)、[`test_product_description_round_trip`](../../tests/e2e/browser/test_description.py)、[`test_product_description_literal_tag_round_trip`](../../tests/e2e/browser/test_product_description_literal_tag.py) |
