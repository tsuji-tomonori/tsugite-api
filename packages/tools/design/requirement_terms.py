"""要件で使う共通語彙のPython正本。"""

VOCABULARY: dict[str, dict[str, str | list[str]]] = {
    "API": {"meaning": "社内で呼び出せる業務機能のインターフェース", "english": "api"},
    "API Docs": {
        "meaning": "商品に登録されたOpenAPIの操作を閲覧・実行する画面",
        "english": "api_docs",
    },
    "APIキー": {
        "meaning": "プロジェクトの利用権に基づき、対象APIや利用者を限定して発行するキー",
        "english": "portal_key",
        "aliases": ["api_key", "api_keys"],
    },
    "API操作": {
        "meaning": "OpenAPIのHTTPメソッドとパスの組み合わせ",
        "english": "operation",
    },
    "API識別名": {
        "meaning": "呼び出しURLで商品を特定する、設定後も変わらない名前",
        "english": "slug",
    },
    "OpenAPI": {
        "meaning": "HTTP APIの操作・入力・応答を記述する仕様",
        "english": "openapi",
    },
    "URL": {"meaning": "呼び出すリソースの場所を示す文字列", "english": "url"},
    "アクセストークン": {
        "meaning": "API呼び出し時に提示する期限付きの資格",
        "english": "access_token",
    },
    "アクセスログ": {
        "meaning": "呼び出しの開始・終了・拒否を含む実行記録",
        "english": "access_log",
        "aliases": ["invocation_log", "invocation_logs"],
    },
    "アプリ認証": {
        "meaning": "アプリの資格とログインした利用者の資格を組み合わせる認証方式",
        "english": "app_auth",
    },
    "カタログ": {
        "meaning": "公開範囲内の商品を探す画面",
        "english": "catalog",
        "aliases": ["catalogue", "catalogues"],
    },
    "コミットメッセージ": {
        "meaning": "変更の種類と要点を記録するGit履歴の説明",
        "english": "commit_message",
    },
    "コンポーネント": {
        "meaning": "CDKでリソースの所属を表す論理構成単位",
        "english": "component",
    },
    "システム認証": {
        "meaning": "人のログインを必要とせずシステムの識別子で実行する認証方式",
        "english": "system_auth",
    },
    "チャット": {
        "meaning": "日本語で商品・手順の検索や問い合わせを始める画面",
        "english": "chat",
    },
    "テストケース": {"meaning": "条件と期待結果を持つ検証単位", "english": "test_case"},
    "テーブル": {
        "meaning": "同じ列定義を持つ行を保存するデータベースの単位",
        "english": "table",
    },
    "ドメイン": {"meaning": "モデルが扱う業務上の範囲", "english": "domain"},
    "ハイブリッド検索": {
        "meaning": "語句の一致と意味の近さで別々に順位を付け、両方の順位を統合する検索方式",
        "english": "hybrid_search",
    },
    "パッケージ": {
        "meaning": "リポジトリ内で依存関係を宣言しコードを管理する単位",
        "english": "package",
    },
    "プロジェクト": {"meaning": "APIを共同利用する単位", "english": "project"},
    "プロフィール": {"meaning": "所属一覧で表示する利用者情報", "english": "profile"},
    "ポータル": {
        "meaning": "APIの出品・検索・利用・管理を行う共通画面",
        "english": "portal",
    },
    "メタデータ": {
        "meaning": "項目のキーと、その項目について利用者に割り当てた値",
        "english": "metadata",
        "aliases": ["meta_data"],
    },
    "リクエストID": {
        "meaning": "同じ呼び出しに関する記録を照合する識別子",
        "english": "request_id",
    },
    "リーダー": {
        "meaning": "部署またはプロジェクトの所属に管理権限を付与された人",
        "english": "leader",
    },
    "レイヤー": {
        "meaning": "Lambda関数と別に配布するライブラリやデータのまとまり",
        "english": "layer",
    },
    "上位部署": {
        "meaning": "所属部署から親子関係を上にたどった部署",
        "english": "ancestor_department",
    },
    "下書き": {
        "meaning": "提供プロジェクトと現在の公開審査者が確認できる公開前の掲載内容",
        "english": "draft",
    },
    "不変条件": {
        "meaning": "モデルの初期状態から到達できるすべての状態で成立すべき条件",
        "english": "invariant",
    },
    "使い方ガイド": {
        "meaning": "実画面と共通の部品を使った画面例・手順・操作後の確認方法をまとめた役割別の案内",
        "english": "guide",
    },
    "入力欄": {
        "meaning": "ポータル上で利用者が値を入力・編集する要素",
        "english": "field",
    },
    "公開版の変更履歴": {
        "meaning": "公開時点の仕様と変更点の記録",
        "english": "release_history",
    },
    "公開範囲": {
        "meaning": "商品を閲覧・申請・呼び出しできる部署とプロジェクトの範囲",
        "english": "audience",
    },
    "共有キー": {
        "meaning": "同じプロジェクトのメンバーが共用するキー",
        "english": "shared_key",
    },
    "処理中": {
        "meaning": "質問を送信し、回答またはエラーが届くまでの状態",
        "english": "pending",
    },
    "初回ログイン": {
        "meaning": "利用者が初めてポータルにサインインする手続き",
        "english": "first_login",
    },
    "利用上限": {"meaning": "一定期間に許可する呼び出し件数", "english": "quota"},
    "利用条件": {
        "meaning": "申請時に確認する利用説明・規約・入力項目",
        "english": "offer",
    },
    "利用権": {
        "meaning": "承認した対象者が、指定の商品を指定環境で呼び出す権限",
        "english": "access_right",
        "aliases": ["entitlement", "entitlements"],
    },
    "利用状況": {
        "meaning": "ポータルのアクセス記録を集計した呼び出し件数や応答の内訳",
        "english": "usage",
    },
    "利用申請": {
        "meaning": "商品を使う目的・対象者・環境を提示して承認を求める手続き",
        "english": "application",
    },
    "利用者": {
        "meaning": "業務でAPIを探し、利用を申請して呼び出す人",
        "english": "consumer",
    },
    "単体テスト": {
        "meaning": "関数・コンポーネント・インフラ定義などを個別に確かめる検証",
        "english": "unit_test",
    },
    "却下": {
        "meaning": "申請理由や利用条件を踏まえて利用を認めない判断",
        "english": "rejection",
    },
    "商品": {
        "meaning": "接続先・利用条件・操作仕様をまとめたAPIの掲載単位",
        "english": "asset",
        "aliases": ["product", "products", "merchandise"],
    },
    "商品タグ": {
        "meaning": "提供者が掲載APIに付ける分類名",
        "english": "asset_tag",
        "aliases": ["catalog_tag", "catalog_tags"],
    },
    "問い合わせ": {
        "meaning": "利用者が運営に送る相談とその回答の記録",
        "english": "inquiry",
        "aliases": ["enquiry", "enquiries"],
    },
    "変更提案": {
        "meaning": "ブランチの差分をレビューするプルリクエスト",
        "english": "pull_request",
    },
    "完了条件": {
        "meaning": "変更の取り込み前に満たす検査基準",
        "english": "definition_of_done",
    },
    "実装設計書": {
        "meaning": "APIごとの入力・応答、データ定義、CRUDをまとめた文書",
        "english": "design_document",
    },
    "形式仕様": {
        "meaning": "要件の状態、操作、期待結果をQuintで実行できる形にしたモデル",
        "english": "formal_specification",
    },
    "所属": {
        "meaning": "人と部署・プロジェクトとの関係",
        "english": "affiliation",
        "aliases": ["membership", "memberships"],
    },
    "所属部署": {"meaning": "申請者が所属する部署", "english": "member_department"},
    "承認": {
        "meaning": "利用申請に対して指定された範囲の利用を認める判断",
        "english": "approval",
    },
    "承認の進捗": {
        "meaning": "申請時の承認順のうち、どこまで判断が済み、今は誰が担当しているか",
        "english": "approval_progress",
    },
    "承認順": {
        "meaning": "利用権を付与するまでに判断を求める担当者とその順序",
        "english": "approval_order",
    },
    "掲載": {
        "meaning": "商品をカタログで新規申請の対象にすること",
        "english": "publication",
    },
    "掲載内容": {
        "meaning": "商品の名称・説明・仕様と接続情報。入力欄で編集する商品情報もこの用語で表す。",
        "english": "listing",
    },
    "提供者": {
        "meaning": "自チームのAPIを出品して利用条件を決める人",
        "english": "provider",
    },
    "操作結果バナー": {
        "meaning": "画面上部に成功やエラーを知らせる表示",
        "english": "result_banner",
    },
    "有効期間": {"meaning": "発行後にトークンを利用できる時間", "english": "lifetime"},
    "本人限定キー": {
        "meaning": "発行対象者の資格と組み合わせて使うキー",
        "english": "personal_key",
    },
    "業務固有の操作": {
        "meaning": "一つの商品の用途に対応し、他のサンプル商品とHTTPメソッドとパスの組み合わせが重複しない操作",
        "english": "business_operation",
    },
    "業務監査": {
        "meaning": "公開・利用申請・判断などの業務操作の記録",
        "english": "audit_event",
    },
    "氏名": {"meaning": "本人または管理者が登録する名前", "english": "full_name"},
    "環境": {
        "meaning": "検証・準本番・本番など接続先と承認を分ける単位",
        "english": "environment",
    },
    "監査担当": {"meaning": "全プロジェクトの記録を照合する役割", "english": "auditor"},
    "短期Bearer": {
        "meaning": "ログイン中の利用者がすぐ使えるアクセストークンを得る認証方式",
        "english": "short_bearer",
    },
    "管理タグ": {
        "meaning": "アプリケーション、管理方法、所属コンポーネントを識別するAWSリソースの情報",
        "english": "management_tag",
    },
    "管理者": {
        "meaning": "ポータル全体のユーザーと組織を管理する人",
        "english": "admin",
        "aliases": ["administrator", "administrators"],
    },
    "組織": {
        "meaning": "所属や利用設定をまとめる部署またはプロジェクト",
        "english": "organization",
        "aliases": ["organisation", "organisations"],
    },
    "自動承認": {
        "meaning": "提供者の指定条件に一致した利用申請を人の判断を待たずに承認すること",
        "english": "auto_approval",
    },
    "表示モード": {
        "meaning": "ポータルの配色を端末設定・ライト・ダークから選ぶ設定",
        "english": "theme",
    },
    "表示名": {"meaning": "一覧に併記できる呼び名", "english": "display_name"},
    "要件": {
        "meaning": "利用者または開発者が必要とする動作とその条件",
        "english": "requirement",
    },
    "要件ファイル": {
        "meaning": "主体・条件・可能な操作と判断の背景を一件ずつ記した文書",
        "english": "requirement_file",
    },
    "証跡": {"meaning": "受入テストの実行記録や画面画像", "english": "evidence"},
    "認証アプリ": {
        "meaning": "設定コードから時間ベースの確認コードを生成するアプリ",
        "english": "authenticator",
    },
    "通知": {
        "meaning": "対象者がポータルのベルで受け取るお知らせ",
        "english": "notice",
        "aliases": ["notification", "notifications"],
    },
    "運用ログ": {
        "meaning": "処理の発生箇所、結果、対象、復旧作業を1件ずつJSONで記録したもの",
        "english": "operational_log",
    },
    "部署": {
        "meaning": "親子関係を持てる組織単位",
        "english": "department",
        "aliases": ["dept", "depts"],
    },
    "配備": {
        "meaning": "承認された変更をAWS環境に反映する処理",
        "english": "deployment",
    },
    "開発者": {
        "meaning": "継手APIの実装・文書・検証を保守する人",
        "english": "developer",
    },
}
