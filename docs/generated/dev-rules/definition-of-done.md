# 開発完了の定義

## マージ前

`main` 向けの必須チェック `test` は、最新のPR本文による要件検査と同じ先端コミットのVerify成功を確認します。
差分で選んだ変異の検出結果は `mutation-組番号` の `層名.log` に保存します。対象検査の失敗・中断・未実行は未完了です。

## マージ後

同じ統合コミットの [デプロイと本番E2E](../../../.github/workflows/deploy.yml) が実際に成功し、[証跡の保存](../../../.github/workflows/evidence.yml) で対応する Source-merge を確認した時点で完了です。
本番E2Eが失敗した場合は起票されたIssueから実行記録を確認します。復旧は対象マージのrevert PRを同じ検証・配備経路で反映します。

## 開発要件ごとの完了条件

- [DEV-001](../../../dev-rule/DEV-001.md)　ポータルのルートが業務状態を直接書き換えず、状態遷移をドメイン層に委譲する。
- [DEV-002](../../../dev-rule/DEV-002.md)　画面からDBドライバー・ORM・永続化層をインポートしない。
- [DEV-003](../../../dev-rule/DEV-003.md)　配布コードから他のモジュールの非公開名を直接インポートしない。
- [DEV-004](../../../dev-rule/DEV-004.md)　画面とポータルAPIの機能間依存を検査し、循環があれば経路を報告する。
- [DEV-005](../../../dev-rule/DEV-005.md)　全実装のインポートを調べ、配布単位を越える未許可の依存を検出する。
- [DEV-006](../../../dev-rule/DEV-006.md)　ポータルのルートからAWS SDKクライアントを直接生成せず、共通設定を使う。
- [DEV-007](../../../dev-rule/DEV-007.md)　配布関数の分岐数を65以下に収める。
- [DEV-008](../../../dev-rule/DEV-008.md)　CDKで永続ステートマシンを追加する場合、物理名にバージョンを指定する。
- [DEV-009](../../../dev-rule/DEV-009.md)　ポータルの一覧取得中に行ごとのDB照会を行わない。
- [DEV-010](../../../dev-rule/DEV-010.md)　本番に配布するSQLのSELECT句で全列をワイルドカード指定しない。
- [DEV-011](../../../dev-rule/DEV-011.md)　カタログと外部利用者名簿をページ単位で取得できる。
- [DEV-012](../../../dev-rule/DEV-012.md)　公開処理の途中で失敗した場合は変更を取り消し、同じ要求を再試行できる。
- [DEV-013](../../../dev-rule/DEV-013.md)　公開スクリプトのPromise一括実行を最大16件に制限する。
- [DEV-014](../../../dev-rule/DEV-014.md)　Pythonの外部HTTPクライアント生成と単発リクエストに明示的なタイムアウトを指定する。
- [DEV-015](../../../dev-rule/DEV-015.md)　HTTPハンドラー内で同期的なファイル読み書きを行わない。
- [DEV-016](../../../dev-rule/DEV-016.md)　保護する操作を認可方針に結び付け、専用の認証経路でも権限を検査する。
- [DEV-017](../../../dev-rule/DEV-017.md)　ポータルのJSONリクエストボディに型を明記したOpenAPIスキーマがある。
- [DEV-018](../../../dev-rule/DEV-018.md)　認証情報や機微なパラメーターをアプリケーションログに出力しない。
- [DEV-019](../../../dev-rule/DEV-019.md)　SQLの値はバインドし、動的に構成したSQL文字列を実行しない。
- [DEV-020](../../../dev-rule/DEV-020.md)　配布対象のソースにGitの秘密検査で禁止した認証情報を含めない。
- [DEV-021](../../../dev-rule/DEV-021.md)　HTTPルートの設定取得は設定モジュールを経由する。
- [DEV-022](../../../dev-rule/DEV-022.md)　画面にはHTML文字列を直接挿入せず、安全なDOM操作を使う。
- [DEV-023](../../../dev-rule/DEV-023.md)　Pythonとブラウザーで文字列をコードとして評価しない。
- [DEV-024](../../../dev-rule/DEV-024.md)　配布するPythonコードに空の例外処理を残さない。
- [DEV-025](../../../dev-rule/DEV-025.md)　公開スクリプトで生成したPromiseを未処理の式として破棄しない。
- [DEV-026](../../../dev-rule/DEV-026.md)　決済SDKで支払いを作成する場合は同じ操作の再送に使う冪等キーを渡す。
- [DEV-027](../../../dev-rule/DEV-027.md)　提供元APIとモデルワーカー用LambdaのAWS接続には明示的な再試行回数を設定する。
- [DEV-028](../../../dev-rule/DEV-028.md)　原因を記録せず広い例外を空の戻り値に変換しない。
- [DEV-029](../../../dev-rule/DEV-029.md)　再実行される関数で登録する文書・ウィンドウのリスナーには解除条件を設ける。
- [DEV-030](../../../dev-rule/DEV-030.md)　ワーカーの起動に失敗したときは失敗結果を保存し、受付側へ起動例外を返す。
- [DEV-031](../../../dev-rule/DEV-031.md)　ブラウザー・API・モデルが同じ重要度、操作指示、安全な画面名と識別子を使う。
- [DEV-032](../../../dev-rule/DEV-032.md)　モデル呼び出しの失敗を元のAPI・画面・利用者に結び付け、質問本文を記録しない。
- [DEV-033](../../../dev-rule/DEV-033.md)　画面コードのCSSクラスにTailwindの任意値ユーティリティを埋め込まない。
- [DEV-034](../../../dev-rule/DEV-034.md)　画面固有のCSSで配色・余白・文字サイズを指定するときは共通トークンを使う。
- [DEV-035](../../../dev-rule/DEV-035.md)　画面では操作の意図を指定した共有ボタンを使う。
- [DEV-036](../../../dev-rule/DEV-036.md)　ポータルの重なり順は共通トークンで指定する。
- [DEV-037](../../../dev-rule/DEV-037.md)　共通の操作ボタンに空の表示名を指定しない。
- [DEV-038](../../../dev-rule/DEV-038.md)　画面のHTMLとPythonテンプレート内に同じSVGパスを重複して埋め込まない。
- [DEV-039](../../../dev-rule/DEV-039.md)　ダッシュボードでは読込失敗と空の一覧を区別して表示する。
- [DEV-040](../../../dev-rule/DEV-040.md)　厳格型検査対象のDBモデルで明示的なAnyと強制キャストを使用しない。
- [DEV-041](../../../dev-rule/DEV-041.md)　ブラウザースクリプトでts-ignoreによる型エラーの抑止を使用しない。
- [DEV-042](../../../dev-rule/DEV-042.md)　個別のlint抑止には対象コードと理由を記載する。
- [DEV-043](../../../dev-rule/DEV-043.md)　pytestでテストをスキップする場合は理由に追跡Issue番号を記載する。
- [DEV-044](../../../dev-rule/DEV-044.md)　配布する具象関数には未実装を示す例外を残さない。
- [DEV-045](../../../dev-rule/DEV-045.md)　本番の配布モジュールからテスト用モックライブラリを参照しない。
- [DEV-046](../../../dev-rule/DEV-046.md)　配布コードでは廃止対象の標準ライブラリAPIを使用しない。
- [DEV-047](../../../dev-rule/DEV-047.md)　公開スクリプトが機能をエクスポートするときは名前を付ける。
- [DEV-048](../../../dev-rule/DEV-048.md)　チャット受付・応答・照会・保存キーで同じ専用のジョブ識別子型を使用する。
- [DEV-049](../../../dev-rule/DEV-049.md)　Gitに登録する通常ファイルの配置と拡張子を照合し、配布先へのテストや作業用資材の混入を検出する。
- [DEV-050](../../../dev-rule/DEV-050.md)　モデルの配布単位内に、埋め込み・文章生成・取得処理の各モジュールを実行する単体テストを置く。
- [DEV-051](../../../dev-rule/DEV-051.md)　配布コードの名前付き処理はlambdaの代入を避けて関数宣言で定義する。
- [DEV-052](../../../dev-rule/DEV-052.md)　モデルパッケージ以外の配布コードから推論SDKを直接インポートしない。
- [DEV-053](../../../dev-rule/DEV-053.md)　検索計画と回答生成にJSON Schemaを指定する。
- [DEV-054](../../../dev-rule/DEV-054.md)　検索計画と回答生成で質問ごとの出力トークン予算を共有し、使い切ったら生成を停止する。
- [DEV-055](../../../dev-rule/DEV-055.md)　検索エージェントの関数呼び出しグラフに再帰を許さない。
- [DEV-056](../../../dev-rule/DEV-056.md)　検索エージェントに渡した操作候補に破壊的な操作が含まれても実行しない。
- [DEV-057](../../../dev-rule/DEV-057.md)　生成に使ったシステム指示を役割と内容に対応する版で識別する。
- [DEV-058](../../../dev-rule/DEV-058.md)　配布コードではmanifestのモデルリポジトリ名を直接指定しない。
- [DEV-059](../../../dev-rule/DEV-059.md)　モデル呼び出しの処理時間を成否にかかわらずミリ秒で記録する。
- [DEV-060](../../../dev-rule/DEV-060.md)　プロジェクトで設定されたリンターが成功する。
- [DEV-061](../../../dev-rule/DEV-061.md)　プロジェクトで設定されたフォーマッターの検査が成功する。
- [DEV-062](../../../dev-rule/DEV-062.md)　各方針から実在する受入テストや再生ケースを参照し、モデルの全ケースを使用する。
- [DEV-063](../../../dev-rule/DEV-063.md)　無関係なモデル、生成JSONの編集、表示段落の例外では業務ルールの変更を通さない。
- [DEV-064](../../../dev-rule/DEV-064.md)　表示段落には理由と実装テストを求め、開発工程の指定は開発者の方針に限る。
- [DEV-065](../../../dev-rule/DEV-065.md)　要件を変えずに参照モデルを変えると失敗し、別の要件への履歴追記では解除されない。
- [DEV-066](../../../dev-rule/DEV-066.md)　同じモデルの別方針を更新しても、削除した方針のケースに差分が必要になる。
- [DEV-067](../../../dev-rule/DEV-067.md)　操作列の途中打切りと無関係な項目だけの読取りを拒否し、全状態差分の観測を受理する。
- [DEV-068](../../../dev-rule/DEV-068.md)　形式ケースに対応するテストを一件削除しても合格にしない。
- [DEV-069](../../../dev-rule/DEV-069.md)　実行アサーションを削除した再生証跡を合格にしない。
- [DEV-070](../../../dev-rule/DEV-070.md)　操作直後の観測を一件削除した再生証跡を合格にしない。
- [DEV-071](../../../dev-rule/DEV-071.md)　完走数を短くした操作列を合格にしない。
- [DEV-072](../../../dev-rule/DEV-072.md)　以前の実装コミットで作った証跡を再利用できない。
- [DEV-073](../../../dev-rule/DEV-073.md)　有限モデルの証明ログを一件省略しても合格にしない。
- [DEV-074](../../../dev-rule/DEV-074.md)　全ケースのID・操作列・期待値・seed・モデルSHAをPythonから同じ順序で生成する。
- [DEV-075](../../../dev-rule/DEV-075.md)　全物理表・SQL更新経路・非OpenAPIを含む実登録操作を漏れなく分類して証跡を作る。
- [DEV-076](../../../dev-rule/DEV-076.md)　制約・遷移・移行・拒否・部分確定の欠陥を、対象テストを実行する変異として保持する。
- [DEV-077](../../../dev-rule/DEV-077.md)　公開するOpenAPIをJSONで読み直し、再生成した全ポリシーと配備原本をバイト単位で照合する。
- [DEV-078](../../../dev-rule/DEV-078.md)　全保証を層間義務へ接続し、有限検査と実装適合性の範囲を生成する。
- [DEV-079](../../../dev-rule/DEV-079.md)　業務テーブルと移行版管理テーブルに同名のQuint仕様が一つずつある。
- [DEV-080](../../../dev-rule/DEV-080.md)　登録済みの全表で主キーと繰り返し列を調べ、所属・既読・集計・公開版の業務キーを照合する。
- [DEV-081](../../../dev-rule/DEV-081.md)　全表のモデル検査、移行の往復とCRUD観測の失敗が変更提案の合否に伝わる。
- [DEV-082](../../../dev-rule/DEV-082.md)　本文編集、定期検証、デプロイで対応するコミットの検査と証跡を必要とする。
- [DEV-083](../../../dev-rule/DEV-083.md)　Pythonの実装と型定義の冒頭に、役割を示す日本語のモジュール説明が一つだけある。
- [DEV-084](../../../dev-rule/DEV-084.md)　どの単体テストでも定数だけのassertや同一式同士の等価比較を検出する。
- [DEV-085](../../../dev-rule/DEV-085.md)　全パッケージの行カバレッジの下限を90%以上に設定する。
- [DEV-086](../../../dev-rule/DEV-086.md)　Git追跡下の全非Python資材を入口と参照からたどり、孤立物とモデル中間物を拒否する。
- [DEV-087](../../../dev-rule/DEV-087.md)　登録された再利用ワークフロー・アクションとサンプルが、実行入口から参照されることを確かめる。
- [DEV-088](../../../dev-rule/DEV-088.md)　全層の単体テスト・アーキテクチャテスト・E2Eに簡潔な日本語の説明がある。
- [DEV-089](../../../dev-rule/DEV-089.md)　起動タスクや配備環境の入力を変更すると、掲載版の再生成が必要になる。
- [DEV-090](../../../dev-rule/DEV-090.md)　要件原本と執筆用の指示を除き、公開文書には生成元と索引が必要である。
- [DEV-091](../../../dev-rule/DEV-091.md)　設計解析とその補助モジュールで外部辞書の読み込みと正規表現を検出する。
- [DEV-092](../../../dev-rule/DEV-092.md)　コードやスタイルシートを読む開発ツールで正規表現による解析を検出する。
- [DEV-093](../../../dev-rule/DEV-093.md)　廃止した用語集の復活と設計書生成パッケージへの外部辞書の追加を検出する。
- [DEV-094](../../../dev-rule/DEV-094.md)　全API項目とDBカラムに業務用の和名がある。
- [DEV-095](../../../dev-rule/DEV-095.md)　実装の関数・クラスは共通英語名を使い、テストと型定義を含む全宣言が命名規則に従う。
- [DEV-096](../../../dev-rule/DEV-096.md)　Verifyが一覧と操作列を再生成し、モデル検査・実装再生と証跡の保存を毎回実行する。
- [DEV-097](../../../dev-rule/DEV-097.md)　記事や手順の追加、実操作テストの削除、手順番号の過不足を検出する。
- [DEV-098](../../../dev-rule/DEV-098.md)　画面を横断して全入力と形式モデルを双方向に照合し、登録や必須判定の伝播漏れを検出する。
- [DEV-099](../../../dev-rule/DEV-099.md)　全パッケージがuvワークスペースに属し、単体テストと固有のアーキテクチャテストを持つ。
- [DEV-100](../../../dev-rule/DEV-100.md)　共通ログのwheelがバックエンドを含む他の配布単位に依存せずに使える。
- [DEV-101](../../../dev-rule/DEV-101.md)　エージェントが使う推論モデルの役割、取得元、ハッシュを検査する。
- [DEV-102](../../../dev-rule/DEV-102.md)　DB層はHTTPのルーターに依存しない。
- [DEV-103](../../../dev-rule/DEV-103.md)　全画面で機能ごとの定義を検査し、共通コードへの画面登録と個別画面間の直接依存を検出する。
- [DEV-104](../../../dev-rule/DEV-104.md)　起動画面が読む静的資材を照合し、参照のないファイルと参照先の欠落を検出する。
- [DEV-105](../../../dev-rule/DEV-105.md)　登録した全検査の成功を必要とし、失敗・スキップ・未収集を証跡に区別して残す。
- [DEV-106](../../../dev-rule/DEV-106.md)　開発要件の重複した検査、欠番、壊れた参照を拒否し、実行結果の保存まで確認する。
- [DEV-107](../../../dev-rule/DEV-107.md)　検索の判断処理を単独で配布し、ジョブの永続化をバックエンドに限定する。
- [DEV-108](../../../dev-rule/DEV-108.md)　CDKのAccess関数に指定したモジュールと関数が認証パッケージの配布対象にある。
- [DEV-109](../../../dev-rule/DEV-109.md)　試行から到達するSQL・AWS操作を読み取りに制限し、実操作と同じ判定を必須にする。
- [DEV-110](../../../dev-rule/DEV-110.md)　公開操作のOpenAPI IDと実装が対応する
- [DEV-111](../../../dev-rule/DEV-111.md)　FastAPIに登録した業務ルートはapis配下で定義し、下位層からルーターを参照しない。
- [DEV-112](../../../dev-rule/DEV-112.md)　各パッケージの依存宣言から逆依存をたどり、変更元と利用側の単体テストを選ぶ。
- [DEV-113](../../../dev-rule/DEV-113.md)　実装が他の配布単位から読み込むモジュールを解析し、変更時に利用側のテストが選ばれる。
- [DEV-114](../../../dev-rule/DEV-114.md)　PR説明・CSS・各層のテスト変更で、キャッシュがなくても無関係な層やCDKを起動しない。
- [DEV-115](../../../dev-rule/DEV-115.md)　AWSエミュレーターは合成済みテンプレートを使い、モデル定義の変更はCDKの単体テストでも検証する。
- [DEV-116](../../../dev-rule/DEV-116.md)　Verifyが差分判定の出力を使い、対象外のCDK合成・AWS・ブラウザー・単体テストを起動しない。
- [DEV-117](../../../dev-rule/DEV-117.md)　HTTP契約検査の失敗・中断・未実行では集約を失敗にし、すべて合格したときだけ成功する。
- [DEV-118](../../../dev-rule/DEV-118.md)　CIは単体テストの計測後にパッケージ別の行・分岐カバレッジを必須判定する。
- [DEV-119](../../../dev-rule/DEV-119.md)　ブラウザー分割を同じ先端で実行し、全組の合算後に必須項目と要件別証跡を判定する。
- [DEV-120](../../../dev-rule/DEV-120.md)　コンパイルキャッシュの有無によらず合成・AWS検証を実行し、バックエンド単体を独立ジョブで一度だけ実行する。
- [DEV-121](../../../dev-rule/DEV-121.md)　エージェント・推論・画面・入力スキーマから責務外の通信や永続化に依存すると検出する。
- [DEV-122](../../../dev-rule/DEV-122.md)　執筆用のリンク・実行コマンドの参照先が存在し、要件のひな形を読み込める。
- [DEV-123](../../../dev-rule/DEV-123.md)　要件・設計書・生成文書・各層の説明書は、日本語を含む表題で目的を示す。
- [DEV-124](../../../dev-rule/DEV-124.md)　全要件の固定ID・要件文・必須の節・共通語彙を索引生成と同じ規則で検査する。
- [DEV-125](../../../dev-rule/DEV-125.md)　入口のない相互再帰を検出し、コールバック・公開関数・登録済みの入口を保つ。
- [DEV-126](../../../dev-rule/DEV-126.md)　名前空間への動的アクセスとテスト専用の参照は要レビューにとどめる。
- [DEV-127](../../../dev-rule/DEV-127.md)　別モジュール間の孤立した循環を検出し、同名関数の別名利用を正しい所有元に結ぶ。
- [DEV-128](../../../dev-rule/DEV-128.md)　Git差分から追加と最後の参照削除を検出し、既存警告の行移動を無視する。
- [DEV-129](../../../dev-rule/DEV-129.md)　各障害の操作列に実装テストがあり、全件の成功と不変条件の反例を必須CIで照合する。
- [DEV-130](../../../dev-rule/DEV-130.md)　失敗・エラー・スキップ・未実行・重複したケースはいずれも成功として扱わない。
- [DEV-131](../../../dev-rule/DEV-131.md)　ブランチ、PR件名・本文、コミットのいずれかで示された機能追加には新規要件を求める。
- [DEV-132](../../../dev-rule/DEV-132.md)　既存の履歴の使い回しを拒否し、同じPRで追記した日付と理由だけを受け付ける。
- [DEV-133](../../../dev-rule/DEV-133.md)　実装だけの差分ではテンプレート内のコメントを除き、要件が変わらない理由を求める。
- [DEV-134](../../../dev-rule/DEV-134.md)　PRの本文変更でも要件差分を検査し、同一コミットで受入テストの証跡を生成する。
- [DEV-135](../../../dev-rule/DEV-135.md)　DB移行や配備設定だけの差分でも要件が変わらない理由を求める。
- [DEV-136](../../../dev-rule/DEV-136.md)　各テーブルと同名のファイルにモデルを1件置き、全モデルを共通のメタデータに登録する。
- [DEV-137](../../../dev-rule/DEV-137.md)　監査履歴の索引を外すと全件走査と索引の利用漏れを検出し、別の検索の許可では通過しない。
- [DEV-138](../../../dev-rule/DEV-138.md)　DDLと測定コードの変更を判定し、大量データ検証を必須ジョブで実行して測定結果を保存する。
- [DEV-139](../../../dev-rule/DEV-139.md)　対象表の全件走査、検索と無関係な索引、P95の上限超過をそれぞれ検出する。
- [DEV-140](../../../dev-rule/DEV-140.md)　共通レイアウトへのURL別の条件分岐を検出し、通知やガイドへのリンクを許可する。
- [DEV-141](../../../dev-rule/DEV-141.md)　遷移時の状態破棄を許可し、共通ナビゲーションに戻した画面別API取得を検出する。
- [DEV-142](../../../dev-rule/DEV-142.md)　部品からの画面参照とページ内の独自描画を別名・相対インポートでも検出する。
- [DEV-143](../../../dev-rule/DEV-143.md)　フロントのソース先頭行と公開関数の説明が日本語で記述されていることを確認する。
- [DEV-144](../../../dev-rule/DEV-144.md)　スタイルとマークアップは、各形式のコメントで先頭に日本語の説明を書く。
- [DEV-145](../../../dev-rule/DEV-145.md)　全画面の巡回が、折りたたみの展開前後に操作と表の余白を実測することを保証する。
- [DEV-146](../../../dev-rule/DEV-146.md)　一覧にある全タスクカードが、表示位置を記憶する共通の詳細操作を経由する。
- [DEV-147](../../../dev-rule/DEV-147.md)　共通の一覧表とスクロール表の上下に、通常のスタイルで最低8pxを確保する。
- [DEV-148](../../../dev-rule/DEV-148.md)　全記事の本文・結果・クイックスタートにある引用名を実装または実画面で照合する同じ手順の赤枠に限定する。
- [DEV-149](../../../dev-rule/DEV-149.md)　同じ画面に存在する理由欄や保存メッセージを取り違えたり、一覧の時刻をUTCと説明したりすると失敗する。
- [DEV-150](../../../dev-rule/DEV-150.md)　保存APIの必須項目が増えたときは自動補完・固定値・画面入力の対応を見直す。
- [DEV-151](../../../dev-rule/DEV-151.md)　編集・所属・プロフィールの登録ルートと包括ルートに実画面の照合ケースを必須とする。
- [DEV-152](../../../dev-rule/DEV-152.md)　CDKスタックが各コンポーネントを組み立て、コンポーネントからスタックを参照しない。
- [DEV-153](../../../dev-rule/DEV-153.md)　CDKの回帰テストに全リソースの用途を検査するアサーションが存在する。
- [DEV-154](../../../dev-rule/DEV-154.md)　合成した全アプリ関数の実際の入口に、共通のログコンテキストが設定されている。
- [DEV-155](../../../dev-rule/DEV-155.md)　全配布アプリで標準出力・ロガー・コンソールへの直接書き込みを検出する。
- [DEV-156](../../../dev-rule/DEV-156.md)　項目・和名・説明・全列挙値を型から生成し、保存した定義書との差分を検出する。
- [DEV-157](../../../dev-rule/DEV-157.md)　推論関数の配布物から業務パッケージを読み込まずにハンドラーを起動準備できる。
- [DEV-158](../../../dev-rule/DEV-158.md)　商品ごとにルート、入出力モデル、公開用OpenAPIが一対一で対応する。
- [DEV-159](../../../dev-rule/DEV-159.md)　同名項目の和名を各モデルから取得し、文字列中の偽コメントや通常の注釈を無視する。
- [DEV-160](../../../dev-rule/DEV-160.md)　空の出力先から再生成したファイル名と内容を比較し、掲載版の混入・欠落・手編集を検出する。
- [DEV-161](../../../dev-rule/DEV-161.md)　通信やログだけのケースを未完了とし、実行したアサーションだけをケースごとに掲載する。
- [DEV-162](../../../dev-rule/DEV-162.md)　差分対象外でも実装を再生したケースで到達した検査式を要件別ページで確認できる。
- [DEV-163](../../../dev-rule/DEV-163.md)　アーキテクチャテストを追加したら、その検査に対応する完了条件を登録する。
- [DEV-164](../../../dev-rule/DEV-164.md)　配布モジュールのコードを850行以内に収める。
- [DEV-165](../../../dev-rule/DEV-165.md)　チャットの読込待ちが制限時間を超えたら再試行を案内する。
- [DEV-166](../../../dev-rule/DEV-166.md)　全パッケージで分岐を計測し、分岐カバレッジの下限を85%以上に設定する。
- [DEV-167](../../../dev-rule/DEV-167.md)　ワークスペースが使う既定のパッケージ取得先をPyPIに固定する。
- [DEV-168](../../../dev-rule/DEV-168.md)　モデル呼び出しの計算使用量を成否にかかわらずGB秒で記録する。
- [DEV-169](../../../dev-rule/DEV-169.md)　運用ログ一覧や生成元を変えたPRでは、CDK合成から一覧を再生成し、コミット済みの一覧と照合する。

## 全体の行カバレッジ

単体・結合テストとブラウザーE2Eの計測を合算します。分野別の数値は内訳です。合否には対象ブランチの有効なGitHubルールを使います。

| 判定項目 | 基準・対象 |
| --- | --- |
| 単体テストのパッケージ別下限 | C0 90%、C1 85% |
| 全体の最低行カバレッジ・許容低下幅 | 各PRの `definition-of-done` 成果物に適用値を掲載 |
| 計測対象 | `packages/api-auth/src`、`packages/backend/src/app`、`packages/logging/src/tsugite_logging`、`packages/database`、`packages/frontend/src/web_app`、`packages/infra`、`packages/sample_api/src/sample_api`、`packages/agent/src`、`packages/model/src`、`packages/tools` |
| 計測から除くパターン | `*/tests/*`、`*/cdk.out/*`、`*/__pycache__/*` |

## 分野別の変更と必要な検査

実在するファイルを1つ変更した場合の例です。複数のファイルを変更すると対象が広がります。過去の計測で変更行を通ったスイートも再実行の対象になります。

| 分野 | 変更ファイルの例 | 合格が必要なテスト | 追加の検査・生成 |
| --- | --- | --- | --- |
| 共通ログ | `packages/logging/src/tsugite_logging/record.py` | 共通ログ、API呼び出し認証、サンプルAPI、エージェント、推論モデル、アーキテクチャ、バックエンド、フロントエンド、インフラ、ブラウザーE2E、開発ツール | Ruff（書式・静的解析）、型検査、API設計書・契約の生成、CDK合成・インフラ文書生成、AWSエミュレーターE2E |
| API呼び出し認証 | `packages/api-auth/src/api_auth/authorizer.py` | API呼び出し認証、アーキテクチャ、バックエンド、インフラ、開発ツール | Ruff（書式・静的解析）、型検査、依存関係・CDK監査、CDK合成・インフラ文書生成、AWSエミュレーターE2E |
| サンプルAPI | `packages/sample_api/src/sample_api/apis/bundle_recipes.py` | サンプルAPI、アーキテクチャ、バックエンド、インフラ、ブラウザーE2E、開発ツール | Ruff（書式・静的解析）、型検査、API設計書・契約の生成、依存関係・CDK監査、CDK合成・インフラ文書生成、AWSエミュレーターE2E |
| エージェント | `packages/agent/src/chat_retrieval.py` | エージェント、アーキテクチャ、バックエンド、インフラ、ブラウザーE2E | Ruff（書式・静的解析）、型検査、依存関係・CDK監査、CDK合成・インフラ文書生成、AWSエミュレーターE2E |
| 推論モデル | `packages/model/src/completion.py` | 推論モデル、アーキテクチャ、インフラ | Ruff（書式・静的解析）、型検査、依存関係・CDK監査、CDK合成・インフラ文書生成、AWSエミュレーターE2E |
| バックエンド | `packages/backend/src/app/apis/consumer/access_logs.py` | API呼び出し認証、エージェント、アーキテクチャ、バックエンド、ブラウザーE2E、開発ツール | Ruff（書式・静的解析）、型検査、API設計書・契約の生成、CDK合成・インフラ文書生成、AWSエミュレーターE2E |
| フロントエンド | `packages/frontend/src/web_app/actions/activity.py` | アーキテクチャ、フロントエンド、ブラウザーE2E | Ruff（書式・静的解析）、型検査、CDK合成・インフラ文書生成、AWSエミュレーターE2E |
| インフラ | `packages/infra/app.py` | アーキテクチャ、インフラ | Ruff（書式・静的解析）、型検査、依存関係・CDK監査、CDK合成・インフラ文書生成、AWSエミュレーターE2E |
| データベース | `packages/database/migrations/env.py` | API呼び出し認証、エージェント、アーキテクチャ、バックエンド、データベース、ブラウザーE2E、開発ツール | Ruff（書式・静的解析）、型検査、API設計書・契約の生成、CDK合成・インフラ文書生成、AWSエミュレーターE2E |
| 開発ツール | `packages/tools/ci/audit_infra.py` | アーキテクチャ | Ruff（書式・静的解析）、型検査、依存関係・CDK監査、CDK合成・インフラ文書生成 |

## CIの検査項目と実行条件

条件欄の `steps.scope.outputs` は、PRの差分からCIが決めた実行計画です。各行のリンクは判定を実行するステップを指します。

| 検査 | 確認内容 | 実行条件 |
| --- | --- | --- |
| [ファイルの配置を検査](../../../.github/workflows/check.yml#L38) | Git管理下の全ファイルについて、ディレクトリの用途、拡張子、配布禁止資材を検査する。 | すべてのPR |
| [Pythonコードの必要性を検査](../../../.github/workflows/check.yml#L41) | PRで孤立したローカル関数を検出し、間接利用があり得る定義をレビューに示す。 | すべてのPR |
| [文書と生成元の対応を検査](../../../.github/workflows/check.yml#L47) | 文書の生成元・リンク・起動手順・配備環境の設定一覧が掲載版と一致する。 | すべてのPR |
| [完了の定義の掲載版を検査](../../../.github/workflows/check.yml#L50) | 完了の定義の掲載版がワークフロー、検査設定、テスト定義と一致する。 | すべてのPR |
| [完了の定義を生成](../../../.github/workflows/check.yml#L56) | 分野別のテスト定義と有効なカバレッジ基準から完了の定義を生成できる。 | すべてのPR |
| [受入テストから要件原本の更新漏れを検査](../../../.github/workflows/check.yml#L68) | 全E2Eから要件を逆引きし、変更された受入テストの参照元に変更理由がある。 | すべてのPR |
| [要件別の受入テスト定義を検査](../../../.github/workflows/check.yml#L73) | 各要件に実在する受入テストと証跡の取得方法が定義されている。 | すべてのPR |
| [要件の方針とQuintモデルのPR差分を照合](../../../.github/workflows/check.yml#L135) | 変更した方針について、対応するQuint宣言の差分または実装検証の理由を確認する。 | すべてのPR |
| [要件とQuintの操作列を照合](../../../.github/workflows/check.yml#L140) | 全形式モデルの不変条件を検査し、日本語の一覧と操作列を再生成して差分を調べ、操作列を単体・結合テストで再生する。 | すべてのPR |
| [テーブル差分と形式仕様の差分を照合](../../../.github/workflows/check.yml#L193) | 変更したテーブルとその形式仕様が同じ変更提案で更新されている。 | すべてのPR |
| [テーブルごとの不変条件をTLCで検証](../../../.github/workflows/check.yml#L198) | 各テーブルの有限モデルの全到達状態で不変条件が成立する。 | すべてのPR |
| [SQLiteとPostgreSQLで移行と戻しを再生](../../../.github/workflows/check.yml#L201) | 全移行版について実データを入れ、進める・戻す・再び進める操作とカラム契約を検証する。 | すべてのPR |
| [受入操作の索引利用を検査](../../../.github/workflows/check.yml#L206) | API操作の実行計画から未審査の走査・使われない索引・キーの重複を検出する。 | すべてのPR |
| [大量の監査履歴と呼び出し履歴で検索性能を検証](../../../.github/workflows/check.yml#L220) | 実際の検索を2,000万件のPostgreSQLで実行し、索引利用・件数・P95応答時間を検証する。 | `steps.scale.outputs.required == 'true'` |
| [アプリのCRUDとテーブル要件を照合](../../../.github/workflows/check.yml#L226) | 要件の受入操作で読み書きされたテーブルを、コミット後の観測結果と形式仕様で照合する。 | すべてのPR |
| [DB・移行・APIの詳細化義務を照合](../../../.github/workflows/check.yml#L229) | 全物理表・更新経路・API操作を抽象定理と実装適合性に分け、検査した主張だけを証跡にする。 | すべてのPR |
| [障害時の不変条件と実装の回復結果を照合](../../../.github/workflows/check.yml#L236) | 競合・期限・部分保存・応答消失・旧版との互換性を実際の故障順序で検証する。 | すべてのPR |
| [uv run --locked --all-packages pytest --collect-only -q tests/e2e/deployed](../../../.github/workflows/check.yml#L266) | 本番用E2Eを認証情報なしで収集できる。 | すべてのPR |
| [設計書のファイル名と内容を照合](../../../.github/workflows/check.yml#L268) | API・DB設計書、商品仕様、暗号技術台帳を空のディレクトリに再生成し、掲載版と照合する。 | すべてのPR |
| [公開操作と受入テストの対応を検査](../../../.github/workflows/check.yml#L271) | 変更した公開操作ごとに、同じ要件に登録した受入テストを照合する。 | すべてのPR |
| [バックエンドと商品APIのHTTP契約を検証](../../../.github/workflows/check.yml#L276) | 操作ごとに公開仕様の全ステータスを観測し、実応答の本文を検査する。 | すべてのPR |
| [IBM ValidatorとRedoclyで全公開仕様を検査](../../../.github/workflows/check.yml#L279) | IBMのREST設計規則と共通エラーのOpenAPI規約を満たす。 | すべてのPR |
| [パッケージの単体テストを実行](../../../.github/workflows/check.yml#L309) | 対象パッケージのテストを独立したジョブで実行し、JUnitとカバレッジを記録する。 | `needs.plan.outputs.packages != '[]'` |
| [テスト成果物の認証情報をマスク](../../../.github/workflows/check.yml#L320) | 生のテスト証跡にも認証値を残さない。 | `needs.plan.outputs.packages != '[]'` かつ `${{ !cancelled() }}` |
| [task types](../../../.github/workflows/check.yml#L350) | 各配布単位と開発ツールのPyright・mypy型検査が成功する。 | `needs.plan.outputs.types == 'true'` |
| [uv run --locked --all-packages python -m packages.tools.ci.ci_browser_shards --count 2 --index "$SHARD"](../../../.github/workflows/check.yml#L372) | ブラウザーの操作結果と画面証跡を記録する。 | `contains(fromJSON(needs.plan.outputs.suites), 'tests/e2e/browser')` |
| [テスト成果物の認証情報をマスク](../../../.github/workflows/check.yml#L376) | 生のテスト証跡にも認証値を残さない。 | `contains(fromJSON(needs.plan.outputs.suites), 'tests/e2e/browser')` かつ `${{ !cancelled() }}` |
| [task test:aws](../../../.github/workflows/check.yml#L422) | AWS上の連携をエミュレーターで検証する。 | `needs.plan.outputs.aws == 'true'` かつ `needs.plan.outputs.aws_portal_only != 'true'` |
| [task test:aws -- -k test_cognito_browser](../../../.github/workflows/check.yml#L425) | 画面だけの変更ではCognitoとの連携を確認する。 | `needs.plan.outputs.aws == 'true'` かつ `needs.plan.outputs.aws_portal_only == 'true'` |
| [テスト成果物の認証情報をマスク](../../../.github/workflows/check.yml#L428) | 生のテスト証跡にも認証値を残さない。 | `needs.plan.outputs.aws == 'true'` かつ `${{ !cancelled() }}` |
| [uv run --locked --all-packages python -m packages.tools.ci.ci_browser_shards --count 2 --merge "$RUNNER_TEMP/verify-browser"](../../../.github/workflows/check.yml#L493) | 同じコミットの全ブラウザー分割を照合し、JUnit・分岐計測と画面証跡を欠落なく合算する。 | `${{ !cancelled() }}` かつ `needs.browser.result == 'success'` |
| [python3 tests/formal/input_labels.py --browser-report artifacts/tests-e2e-browser.xml](../../../.github/workflows/check.yml#L496) | 編集画面の必須記号と保存時のブラウザー検査が省略されていないことを確認する。 | `${{ !cancelled() }}` かつ `needs.browser.result == 'success'` |
| [python3 -m tests.architecture.frontend.test_guide_coverage artifacts/tests-e2e-browser.xml](../../../.github/workflows/check.yml#L499) | 全記事の各手順に対応する実操作と記事閲覧の成功を照合する。 | `${{ !cancelled() }}` かつ `needs.browser.result == 'success'` |
| [Markdown文書の表題を検証](../../../.github/workflows/check.yml#L517) | 文書の最初のレベル1見出しに日本語がある。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.documents == 'true'` |
| [変更ファイルの文字コードと改行を検査](../../../.github/workflows/check.yml#L521) | 変更したテキストはUTF-8（BOMなし）・LFで、末尾の改行が1つある。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.full != 'true'` |
| [task lint](../../../.github/workflows/check.yml#L537) | 全体のRuff書式検査・静的解析と、Git管理対象のテキスト検査が通る。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.full == 'true'` |
| [変更したPythonファイルの書式と静的検査](../../../.github/workflows/check.yml#L540) | 追加・変更したPythonファイルにRuffの書式違反やルール違反がない。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.lint == 'true' && steps.scope.outputs.full != 'true'` |
| [task test:hooks](../../../.github/workflows/check.yml#L549) | Gitフックが機密情報を含むコミットや保護対象ブランチへの不正なプッシュを拒否する。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.hooks == 'true'` |
| [task synth](../../../.github/workflows/check.yml#L560) | 配布物をビルドし、CDKからCloudFormationテンプレートを合成できる。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.synth == 'true'` |
| [同じロックから再ビルドしたLambda LayerのSHA-256を照合](../../../.github/workflows/check.yml#L566) | 依存ロックまたはビルダーの変更時は、再生成したLambda依存パッケージのSHA-256が一致する。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.synth == 'true'` |
| [uv run --locked --all-packages python packages/tools/packaging/build_frontend.py](../../../.github/workflows/check.yml#L577) | フロントエンドの配布物を生成できる。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.frontend_build == 'true'` |
| [フロント配布物をオフラインで再生成](../../../.github/workflows/check.yml#L580) | 分離した二つの作業先で通信を禁止し、フロント配布物の全ファイルを照合する。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.frontend_build == 'true' \|\| steps.scope.outputs.synth == 'true'` |
| [インフラ設計書を生成](../../../.github/workflows/check.yml#L599) | 合成済みテンプレートのNameタグとAWS仕様から、各リソースの用途、設定項目・定義・設定値の表、タグ表を生成できる。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.synth == 'true'` |
| [運用ログ一覧の掲載版を検査](../../../.github/workflows/check.yml#L606) | 再生成した運用ログ一覧がPRのコミットに含まれ、内容も一致する。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.synth == 'true'` |
| [インフラ設計書の混入と手編集を検査](../../../.github/workflows/check.yml#L612) | インフラ設計書を変更したときは、全ファイルが今回の生成結果か公開済みの同一スナップショットに一致する。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.synth == 'true'` |
| [生成した設計書を証跡に含める](../../../.github/workflows/check.yml#L625) | マージ後に公開するインフラ設計書を証跡と一緒に保存できる。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.synth == 'true'` |
| [task contracts docs:api docs:crypto test -z "$(git status --porcelain -- docs/generated/logging.md)" ](../../../.github/workflows/check.yml#L631) | OpenAPI・テーブル定義・API設計書・運用ログ定義書・暗号技術台帳を生成できる。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.design == 'true'` |
| [画面仕様書の生成と差分検査](../../../.github/workflows/check.yml#L636) | 画面定義・閲覧権限・操作例から再生成した画面仕様書が掲載版と一致する。 | `${{ !cancelled() }}` |
| [商品別OpenAPIの生成と差分検査](../../../.github/workflows/check.yml#L642) | 商品別のOpenAPI YAMLをFastAPIから再生成し、コミット済みの仕様と一致する。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.design == 'true'` |
| [task audit](../../../.github/workflows/check.yml#L648) | CDKの監査結果を出力し、Lambda実行時依存に対するpip-auditが通る。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.audit == 'true'` |
| [対象テストを実行し、全体カバレッジを集計](../../../.github/workflows/check.yml#L651) | 差分に応じて選ばれたテストが成功し、比較元の計測結果と合わせて全体を集計できる。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.suites != '[]'` |
| [パッケージごとの単体テストカバレッジを検査](../../../.github/workflows/check.yml#L658) | パッケージ別に単体テストのみで行・分岐の両方が設定した下限を満たす。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.suites != '[]'` |
| [行カバレッジをブランチルールと照合](../../../.github/workflows/check.yml#L662) | 全体の行カバレッジが、対象ブランチの下限と許容低下幅を満たす。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.coverage == 'true'` |
| [カバレッジと成果物へのリンクをCIの概要に表示](../../../.github/workflows/check.yml#L680) | 行カバレッジとXML成果物へのリンクをCIの概要で確認できる。 | `${{ !cancelled() }}` かつ `steps.coverage_artifact.outcome == 'success'` |
| [開発要件ごとの完了条件を検査](../../../.github/workflows/check.yml#L689) | 開発要件に登録した判定ツールを実行し、未収集・スキップ・違反を検出する。 | `${{ !cancelled() }}` |
| [今回のJUnit・画面証跡から要件別の合否を判定](../../../.github/workflows/check.yml#L696) | 今回の実行対象となった要件について、JUnit結果と指定された証跡から合否を判定できる。 | `${{ !cancelled() }}` かつ `${{ !cancelled() }}` |
| [NumPy更新前後の日本語検索を比較](../../../.github/workflows/check.yml#L710) | 同じ日本語入力と固定した実モデルでNumPy更新前後の埋め込み、検索順位、キャッシュを照合する。 | `${{ !cancelled() }}` |
| [アップロード前に証跡の認証情報をマスク](../../../.github/workflows/check.yml#L736) | 要件別証跡に認証値を残さず、処理できた成果物だけをアップロードする。 | `${{ !cancelled() }}` かつ `${{ !cancelled() && hashFiles('evidence/report.md') != '' }}` |
| [集約したテスト成果物の認証情報をマスク](../../../.github/workflows/check.yml#L757) | 集約JUnit・観測ログをマスクしてから、HTML/PDFを生成する。 | `${{ !cancelled() }}` かつ `${{ !cancelled() }}` |
| [Build screenshot report](../../../.github/workflows/check.yml#L765) | JUnit結果とスクリーンショットからレポートを生成できる。 | `${{ !cancelled() }}` かつ `${{ !cancelled() && steps.mask_test_artifacts.outcome == 'success' && steps.scope.outputs.report == 'true' && hashFiles('artifacts/junit.xml') != '' }}` |
| [検証計画と並列ジョブの結果を確認](../../../.github/workflows/check.yml#L780) | 差分判定、選択したパッケージの単体テスト、テーブルとHTTPの契約検査がすべて成功する。 | `${{ !cancelled() }}` かつ `${{ !cancelled() }}` |
| [JavaScriptの命名規則を検査](../../../.github/workflows/check.yml#L812) | JavaScriptの関数名とクラス名を構文木で検査し、ドメイン用語を照合する。 | `${{ !cancelled() }}` |

## テストが確認する条件と期待結果

分野ごとにテスト関数を1行ずつ掲載します。条件別の確認内容はテストに付けた日本語の説明から取得します。

### 共通ログ（6項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| 許可した識別子・数値・日付だけを記録し、秘密値と自由入力をマスクする。 | — | [test_identity_and_parameter_privacy](../../../packages/logging/tests/test_logging.py#L13) |
| 実行中だけセッションと別名を付与し、例外時にも出力先と利用者情報を戻す。 | — | [test_invocation_restores_handlers_and_context](../../../packages/logging/tests/test_logging.py#L47) |
| ブラウザー・API・モデルが同じ重要度、操作指示、安全な画面名と識別子を使う。 | — | [test_shared_record_levels_and_identifiers](../../../packages/logging/tests/test_logging.py#L102) |
| 必須項目の欠落、未知の項目、型や列挙値の違反を出力前に拒否する。 | — | [test_writer_rejects_invalid_records](../../../packages/logging/tests/test_logging.py#L117) |
| コンソールへ書く前にブラウザー用の必須項目・値域・追加項目を検証する。 | — | [test_browser_writer_validates_output](../../../packages/logging/tests/test_logging.py#L138) |
| ライブラリの重大度を共通の四段階に収め、自由記述や引数を出力しない。 | — | [test_dependency_levels](../../../packages/logging/tests/test_logging.py#L154) |

### API呼び出し認証（8項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| 呼び出し元と操作を検査した後に利用者とプロジェクトをAPI Gatewayへ返す。 | — | [test_allow_operation](../../../packages/api-auth/tests/test_authorizer.py#L10) |
| 入口の秘密値、認証方式、パスのいずれかが不正ならDBに接続せず拒否する。 | — | [test_reject_invalid_event_before_database](../../../packages/api-auth/tests/test_authorizer.py#L20) |
| 認証情報の拒否と認証サービスの障害を区別してログに記録する。 | — | [test_identity_errors](../../../packages/api-auth/tests/test_authorizer.py#L34) |
| 操作が拒否されたときは監査イベントとアクセスログを同じ要求IDで保存する。 | — | [test_denied_operation_is_audited](../../../packages/api-auth/tests/test_authorizer.py#L42) |
| 商品を特定できない障害は原因をログに残し、商品にひも付く監査行は作らない。 | — | [test_asset_lookup_errors](../../../packages/api-auth/tests/test_authorizer.py#L54) |
| 操作パスのない許可済み要求は商品単位の判定結果を返す。 | — | [test_invocation_without_operation](../../../packages/api-auth/tests/test_authorizer.py#L67) |
| 予期しない障害は種類を記録し、Lambdaの失敗として呼び出し元に返す。 | — | [test_unexpected_error_is_reported](../../../packages/api-auth/tests/test_authorizer.py#L74) |
| 拒否記録の保存が失敗した場合はDB例外と要求IDを保ったまま通知する。 | — | [test_denial_audit_failure_reports_storage_error](../../../packages/api-auth/tests/test_diagnostics.py#L8) |

### サンプルAPI（11項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| 正常と該当なしでは障害通知を出さず、DB障害では実際の500の本文を記録する。 | — | [test_sample_error_log](../../../packages/sample_api/tests/test_error_logs.py#L13) |
| ポータルの実行ロールから呼び出す場合だけセッションを引き継ぎ、商品と操作を識別できる。 | — | [test_sample_trusts_only_portal_role](../../../packages/sample_api/tests/test_error_logs.py#L41) |
| 掲載中の商品の各操作で、正常・入力不正・該当なし・DB障害の実応答を公開仕様と照合する。 | — | [test_product_http_contract](../../../packages/sample_api/tests/test_http_contract.py#L25) |
| 既定値のない必須クエリでは入力例を捏造せず、未指定時の422を公開仕様に残す。 | — | [test_required_query_has_no_fabricated_example](../../../packages/sample_api/tests/test_http_contract.py#L66) |
| 全商品の出品仕様がFastAPIと一致し、再生成した各YAMLを同じ内容で公開できる。 | — | [test_generated_product_contracts](../../../packages/sample_api/tests/test_products.py#L14) |
| 全商品で5つの業務操作とヘルスチェックを実行し、商品境界とLambda応答を照合する。 | — | [test_each_product_operation_through_lambda](../../../packages/sample_api/tests/test_products.py#L32) |
| 共通ヘルスチェックを除く操作と詳細レスポンスの項目で、全サンプル商品を区別できる。 | — | [test_catalog_business_operations_are_distinct](../../../packages/sample_api/tests/test_products.py#L75) |
| 不良数の上限をゼロにすると、無欠点の検品ロットだけを取得できる。 | — | [test_inspection_defect_threshold_includes_zero](../../../packages/sample_api/tests/test_products.py#L93) |
| 環境名だけの接続確認には転送先を示さず、本文なしの成功を返す。 | 検証環境の登録URLを確認する<br>準本番環境の登録URLを確認する<br>本番環境の登録URLを確認する<br>登録した末尾スラッシュなしのURLを使う<br>末尾スラッシュ付きでも直接応答する | [test_sample_publication_probe](../../../packages/sample_api/tests/test_publication_probe.py#L26) |
| 在庫サンプルが操作に応じたステータスとJSON応答を返す。 | 登録されている商品の在庫一覧を返す<br>指定した商品の在庫を返す<br>未登録の商品は該当なしと返す | [test_stock_response](../../../packages/sample_api/tests/test_stock_lambda.py#L36) |
| Gatewayから届いた環境付きの商品パスで在庫の詳細を取得する。 | 検証環境の接頭辞を外して転送する<br>準本番環境の接頭辞を外して転送する<br>本番環境の接頭辞を外して転送する | [test_sample_gateway_environment_path](../../../packages/sample_api/tests/test_stock_lambda.py#L61) |

### エージェント（7項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| 生成クエリだけに一致する商品は意味検索の候補から外す。 | — | [test_rewritten_similarity_needs_support_from_original_question](../../../packages/agent/tests/test_agent_retrieval.py#L6) |
| 手順という語を含む商品探しでも、モデルが選んだ検索先と検索語で根拠を取得する。 | — | [test_model_can_choose_catalog_for_question_with_manual_keyword](../../../packages/agent/tests/test_agent_retrieval.py#L18) |
| 推論が使えないときも、明示的な依頼だけを対象にして確認できた出典を選ぶ。 | — | [test_agent_routes_explicit_requests_without_models](../../../packages/agent/tests/test_agent_retrieval.py#L42) |
| 最初の検索先に根拠がないときだけ別の検索先を試し、モデルが選んだ資料と手順を返す。 | — | [test_agent_tries_other_permitted_source_when_first_has_no_evidence](../../../packages/agent/tests/test_agent_retrieval.py#L66) |
| 検索先に質問を裏付ける候補がない場合は候補なしを返す。 | — | [test_agent_returns_empty_after_evidence_is_exhausted](../../../packages/agent/tests/test_agent_retrieval.py#L91) |
| 対象外の埋め込みが優勢なときは商品を示す語があっても検索しない。 | — | [test_outside_model_score_stops_before_any_search](../../../packages/agent/tests/test_agent_retrieval.py#L97) |
| 埋め込みの件数が合わない場合は不完全なクエリや文書を候補に入れない。 | — | [test_semantic_disregards_incomplete_model_batches](../../../packages/agent/tests/test_agent_retrieval.py#L113) |

### 推論モデル（19項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| 重複する入力の埋め込みを再利用し、空のバッチは推論前に拒否する。 | — | [test_embedding_reuses_vectors_and_validates_batch](../../../packages/model/tests/test_model_workers.py#L32) |
| 検索モデルへの選択肢を許可された操作に限定し、候補が空ならモデルを呼び出さない。 | — | [test_completion_limits_tool_choices](../../../packages/model/tests/test_model_workers.py#L53) |
| モデルのハッシュが異なる場合は一時ファイルを破棄し、正しいモデルを取得した後は再利用する。 | — | [test_model_download_verifies_digest_before_reuse](../../../packages/model/tests/test_model_workers.py#L67) |
| 起動済みの生成モデルを再利用し、提示した資料の範囲と決定的な生成条件を渡す。 | — | [test_generation_returns_grounded_result_from_warm_process](../../../packages/model/tests/test_model_workers.py#L86) |
| 応答しない生成プロセスを停止し、同じモデルをCPUで再起動して準備完了を待つ。 | — | [test_model_process_recovers_from_failed_health_check](../../../packages/model/tests/test_model_workers.py#L109) |
| 埋め込みモデルと長さ制限付きトークナイザーを初回だけ読み込む。 | — | [test_embedding_load_reuses_cpu_model_and_tokenizer](../../../packages/model/tests/test_model_workers.py#L129) |
| 成功時は戻り値を保ち、重みの検証エラーは診断ログを出して呼び出し元へ伝える。 | — | [test_model_runtime_logs_failures_and_preserves_exceptions](../../../packages/model/tests/test_model_workers.py#L152) |
| 起動中に終了したプロセスと応答期限を超えたプロセスを区別して後片付けする。 | — | [test_completion_startup_handles_crash_and_timeout](../../../packages/model/tests/test_model_workers.py#L173) |
| 同じ観測結果は合格し、許容値を超えた数値や検索・キャッシュの差があると失敗する。 | 許容値を超える成分差<br>候補との類似度の変化<br>検索結果の入れ替わり<br>推論バッチの呼び出し差<br>追い出し後の再計算の差 | [test_numpy_comparison_detects_regression](../../../packages/model/tests/test_numpy_compatibility.py#L18) |
| 重複する文章は一度だけ推論し、ウォーム実行でも入力順に対応する埋め込みを返す。 | — | [test_embedding_worker_reuses_each_text_and_preserves_batch_order](../../../packages/model/tests/test_required_model.py#L43) |
| 各モデルは質問をデータとして送り、温度・シードと出力形式を固定して同じ構造の応答を返す。 | 検索語モデルの選択肢をカタログと手順の検索に限定する<br>回答モデルの見出しと出典番号を渡された候補だけに限定する | [test_generation_workers_request_reproducible_schema_constrained_output](../../../packages/model/tests/test_required_model.py#L85) |
| 業務更新だけが指定されて検索先が残らなければ、モデルを起動せず空の選択を返す。 | — | [test_no_permitted_search_target_skips_inference](../../../packages/model/tests/test_required_model.py#L116) |
| 生成予算が正の整数でなければ、検索モデルへの推論を開始する前に拒否する。 | — | [test_invalid_generation_budget_prevents_inference](../../../packages/model/tests/test_required_model.py#L126) |
| 推論サービスの出力が壊れたJSONなら検索先や検索語を作らず、選択なしとして返す。 | — | [test_broken_json_does_not_return_invented_search_action](../../../packages/model/tests/test_required_model.py#L138) |
| 生成サーバーに接続できなければ呼び出し失敗を通知し、エラーログに質問本文を含めない。 | — | [test_unavailable_inference_server_reports_failure_without_disclosing_question](../../../packages/model/tests/test_required_model.py#L157) |
| 多数の異なる質問が続いた後でも直近の埋め込みを再利用し、古い質問は正しく再計算する。 | — | [test_warm_embedding_cache_keeps_recent_queries_and_recomputes_old_texts](../../../packages/model/tests/test_required_model.py#L174) |
| ONNXが埋め込みの代わりに異なる型を返した場合は、検索に使えるベクトルとして返さない。 | — | [test_non_dense_onnx_output_fails_the_embedding_request](../../../packages/model/tests/test_required_model.py#L192) |
| 判定は専用レイヤーの重みとトークナイザーを使い、二度目には同じ推論セッションを再利用する。 | — | [test_decision_worker_loads_weights_and_tokenizer_from_layer](../../../packages/model/tests/test_required_model.py#L216) |
| 生成用の固定版の重みを一度取得し、メモリキャッシュを作り直した後も一時ファイルを再利用する。 | 検索語生成用の固定版の重みを再利用する<br>回答生成用の固定版の重みを再利用する | [test_generation_worker_reuses_downloaded_versioned_weights](../../../packages/model/tests/test_required_model.py#L254) |

### アーキテクチャ（179項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| 検索の判断処理を単独で配布し、ジョブの永続化をバックエンドに限定する。 | — | [test_agent_publishes_flat_worker_modules](../../../tests/architecture/agent/test_distribution.py#L8) |
| CDKのAccess関数に指定したモジュールと関数が認証パッケージの配布対象にある。 | — | [test_authorizer_handler_belongs_to_api_auth](../../../tests/architecture/api-auth/test_entrypoint.py#L9) |
| 試行から到達するSQL・AWS操作を読み取りに制限し、実操作と同じ判定を必須にする。 | — | [test_previews_use_read_only_decisions](../../../tests/architecture/backend/test_preflight.py#L6) |
| 公開操作のOpenAPI IDと実装が対応する | — | [test_published_operations_have_stable_ids](../../../tests/architecture/backend/test_routes.py#L6) |
| FastAPIに登録した業務ルートはapis配下で定義し、下位層からルーターを参照しない。 | — | [test_route_handlers_belong_to_api_layer](../../../tests/architecture/backend/test_routes.py#L18) |
| デモを含む全操作で、公開するパス・クエリの各項目に記録またはマスクの方針がある。 | — | [test_parameters_have_logging_policy](../../../tests/architecture/backend/test_session_logs.py#L8) |
| 登録された再利用ワークフロー・アクションとサンプルが、実行入口から参照されることを確かめる。 | — | [test_local_actions_and_samples_have_consumers](../../../tests/architecture/core/test_asset_reachability.py#L77) |
| 孤立した循環参照と呼出先の削除を検出し、イベントを持つ入口から到達する連鎖を認める。 | — | [test_reusable_workflows_require_reachable_callers](../../../tests/architecture/core/test_asset_reachability.py#L117) |
| 単なる文字列・出力専用・別の一時ファイルをサンプルの利用実績に含めない。 | — | [test_sample_references_require_real_input_operations](../../../tests/architecture/core/test_asset_reachability.py#L133) |
| Git追跡下の全非Python資材を入口と参照からたどり、孤立物とモデル中間物を拒否する。 | — | [test_all_non_python_files_have_consumers](../../../tests/architecture/core/test_asset_reachability.py#L279) |
| 参照のない資材と相互参照だけの孤立群を拒否し、Pythonから読む資材だけを認める。 | — | [test_unreferenced_and_cyclic_resources_are_rejected](../../../tests/architecture/core/test_asset_reachability.py#L295) |
| 形式ケースJSONを拒否し、ワークフロー・静的入口・ロックファイルを必要資材として認める。 | — | [test_model_intermediates_are_rejected_and_tool_inputs_remain](../../../tests/architecture/core/test_asset_reachability.py#L316) |
| 全層の単体テスト・アーキテクチャテスト・E2Eに簡潔な日本語の説明がある。 | — | [test_test_cases_have_japanese_descriptions](../../../tests/architecture/core/test_case_descriptions.py#L20) |
| 各パッケージの依存宣言から逆依存をたどり、変更元と利用側の単体テストを選ぶ。 | — | [test_workspace_dependency_changes_verify_consumers](../../../tests/architecture/core/test_ci_scope.py#L17) |
| 実装が他の配布単位から読み込むモジュールを解析し、変更時に利用側のテストが選ばれる。 | — | [test_imported_modules_verify_their_actual_consumers](../../../tests/architecture/core/test_ci_scope.py#L45) |
| PR説明・CSS・各層のテスト変更で、キャッシュがなくても無関係な層やCDKを起動しない。 | — | [test_verify_skips_unrelated_packages_even_without_coverage](../../../tests/architecture/core/test_ci_scope.py#L68) |
| AWSエミュレーターは合成済みテンプレートを使い、モデル定義の変更はCDKの単体テストでも検証する。 | — | [test_emulator_and_model_manifest_verify_deployment_inputs](../../../tests/architecture/core/test_ci_scope.py#L84) |
| Verifyが差分判定の出力を使い、対象外のCDK合成・AWS・ブラウザー・単体テストを起動しない。 | — | [test_workflow_runs_expensive_steps_only_for_selected_outputs](../../../tests/architecture/core/test_ci_scope.py#L97) |
| ログ一覧とその生成元の変更時に、再生成の直後にコミット済みの一覧と比較する。 | — | [test_log_inventory_freshness_runs_when_its_inputs_change](../../../tests/architecture/core/test_ci_scope.py#L128) |
| HTTP契約検査の失敗・中断・未実行では集約を失敗にし、すべて合格したときだけ成功する。 | — | [test_http_contract_failure_blocks_the_aggregate_job](../../../tests/architecture/core/test_ci_scope.py#L149) |
| CIは単体テストの計測後にパッケージ別の行・分岐カバレッジを必須判定する。 | — | [test_verify_enforces_package_unit_coverage](../../../tests/architecture/core/test_ci_scope.py#L179) |
| 本文編集、定期検証、デプロイで対応するコミットの検査と証跡を必要とする。 | — | [test_release_policy_workflows](../../../tests/architecture/core/test_ci_scope.py#L194) |
| ブラウザー分割を同じ先端で実行し、全組の合算後に必須項目と要件別証跡を判定する。 | — | [test_browser_shards_are_required_before_acceptance](../../../tests/architecture/core/test_ci_scope.py#L228) |
| コンパイルキャッシュの有無によらず合成・AWS検証を実行し、バックエンド単体を独立ジョブで一度だけ実行する。 | — | [test_native_cache_and_backend_parallelism_keep_required_checks](../../../tests/architecture/core/test_ci_scope.py#L254) |
| 全実装のインポートを調べ、配布単位を越える未許可の依存を検出する。 | — | [test_runtime_dependencies_respect_layer_boundaries](../../../tests/architecture/core/test_dependencies.py#L7) |
| エージェント・推論・画面・入力スキーマから責務外の通信や永続化に依存すると検出する。 | — | [test_io_adapters_stay_in_their_layer](../../../tests/architecture/core/test_dependencies.py#L20) |
| ポータルのルートが業務状態を直接書き換えず、状態遷移をドメイン層に委譲する。 | — | [test_route_policy_declarations](../../../tests/architecture/core/test_development_policy.py#L15) |
| 配布コードから他のモジュールの非公開名を直接インポートしない。 | — | [test_private_imports](../../../tests/architecture/core/test_development_policy.py#L33) |
| 画面とポータルAPIの機能間依存を検査し、循環があれば経路を報告する。 | — | [test_domain_import_graph](../../../tests/architecture/core/test_development_policy.py#L51) |
| ポータルのルートからAWS SDKクライアントを直接生成せず、共通設定を使う。 | — | [test_routes_use_sdk_factory](../../../tests/architecture/core/test_development_policy.py#L66) |
| 配布モジュールのコードを850行以内に収める。 | — | [test_runtime_file_size](../../../tests/architecture/core/test_development_policy.py#L79) |
| 配布関数の分岐数を65以下に収める。 | — | [test_runtime_complexity](../../../tests/architecture/core/test_development_policy.py#L91) |
| CDKで永続ステートマシンを追加する場合、物理名にバージョンを指定する。 | — | [test_workflow_version](../../../tests/architecture/core/test_development_policy.py#L119) |
| 一覧取得の反復中にSQLを発行せず、行ごとの検索を一括取得にまとめる。 | — | [test_loop_queries](../../../tests/architecture/core/test_development_policy.py#L140) |
| 本番に配布するSQLのSELECT句で全列をワイルドカード指定しない。 | — | [test_sql_projection](../../../tests/architecture/core/test_development_policy.py#L162) |
| Pythonの外部HTTPクライアント生成と単発リクエストに明示的なタイムアウトを指定する。 | — | [test_transport_timeout](../../../tests/architecture/core/test_development_policy.py#L177) |
| HTTPハンドラー内で同期的なファイル読み書きを行わない。 | — | [test_handler_file_io](../../../tests/architecture/core/test_development_policy.py#L192) |
| HTTPルートの設定取得は設定モジュールを経由する。 | — | [test_route_environment](../../../tests/architecture/core/test_development_policy.py#L207) |
| 配布するPythonコードに空の例外処理を残さない。 | — | [test_empty_exception_handlers](../../../tests/architecture/core/test_development_policy.py#L225) |
| 原因を記録せず広い例外を空の戻り値に変換しない。 | — | [test_broad_error_fallback](../../../tests/architecture/core/test_development_policy.py#L242) |
| 決済SDKで支払いを作成する場合は同じ操作の再送に使う冪等キーを渡す。 | — | [test_payment_idempotency](../../../tests/architecture/core/test_development_policy.py#L259) |
| 提供元APIとモデルワーカー用LambdaのAWS接続には明示的な再試行回数を設定する。 | — | [test_external_retry_policy](../../../tests/architecture/core/test_development_policy.py#L284) |
| 配布コードはPython式や文を文字列から実行しない。 | — | [test_no_python_eval](../../../tests/architecture/core/test_development_policy.py#L303) |
| 個別のlint抑止には対象コードと理由を記載する。 | — | [test_lint_suppression_reason](../../../tests/architecture/core/test_development_policy.py#L316) |
| pytestでテストをスキップする場合は理由に追跡Issue番号を記載する。 | — | [test_skip_issue](../../../tests/architecture/core/test_development_policy.py#L333) |
| 配布する具象関数には未実装を示す例外を残さない。 | — | [test_placeholder](../../../tests/architecture/core/test_development_policy.py#L351) |
| 本番の配布モジュールからテスト用モックライブラリを参照しない。 | — | [test_test_doubles](../../../tests/architecture/core/test_development_policy.py#L366) |
| 配布コードでは廃止対象の標準ライブラリAPIを使用しない。 | — | [test_deprecated_calls](../../../tests/architecture/core/test_development_policy.py#L383) |
| 配布対象のソースにGitの秘密検査で禁止した認証情報を含めない。 | — | [test_secrets_in_runtime](../../../tests/architecture/core/test_development_policy.py#L402) |
| 厳格型検査対象のDBモデルで明示的なAnyと強制キャストを使用しない。 | — | [test_strict_boundary_types](../../../tests/architecture/core/test_development_policy.py#L428) |
| モデルの配布単位内に、埋め込み・文章生成・取得処理の各モジュールを実行する単体テストを置く。 | — | [test_logic_has_package_tests](../../../tests/architecture/core/test_development_policy.py#L448) |
| 配布コードの名前付き処理はlambdaの代入を避けて関数宣言で定義する。 | — | [test_named_python_functions](../../../tests/architecture/core/test_development_policy.py#L464) |
| ポータルのJSONリクエストボディに型を明記したOpenAPIスキーマがある。 | — | [test_body_schema](../../../tests/architecture/core/test_development_policy.py#L477) |
| プロジェクトで設定されたリンターが成功する。 | — | [test_lint](../../../tests/architecture/core/test_development_policy.py#L492) |
| プロジェクトで設定されたフォーマッターの検査が成功する。 | — | [test_format](../../../tests/architecture/core/test_development_policy.py#L497) |
| 起動タスクや配備環境の入力を変更すると、掲載版の再生成が必要になる。 | — | [test_published_entrypoints_match_sources](../../../tests/architecture/core/test_document_sources.py#L29) |
| 要件原本と執筆用の指示を除き、公開文書には生成元と索引が必要である。 | — | [test_documents_have_sources](../../../tests/architecture/core/test_document_sources.py#L35) |
| 執筆用のリンク・実行コマンドの参照先が存在し、要件のひな形を読み込める。 | — | [test_authoring_links_and_template](../../../tests/architecture/core/test_document_sources.py#L54) |
| 要件・設計書・生成文書・各層の説明書は、日本語を含む表題で目的を示す。 | — | [test_markdown_documents_have_japanese_titles](../../../tests/architecture/core/test_documents.py#L27) |
| 全要件の固定ID・要件文・必須の節・共通語彙を索引生成と同じ規則で検査する。 | — | [test_requirements_follow_the_project_vocabulary](../../../tests/architecture/core/test_documents.py#L40) |
| 各方針から実在する受入テストや再生ケースを参照し、モデルの全ケースを使用する。 | — | [test_formal_requirement_coverage](../../../tests/architecture/core/test_formal_contracts.py#L21) |
| Verifyが一覧と操作列を再生成し、モデル検査・実装再生と証跡の保存を毎回実行する。 | — | [test_verify_runs_models_and_replays](../../../tests/architecture/core/test_formal_contracts.py#L100) |
| 実装の関数・クラスは共通英語名を使い、テストと型定義を含む全宣言が命名規則に従う。 | — | [test_python_identifiers_follow_vocabulary](../../../tests/architecture/core/test_identifiers.py#L50) |
| 非同期関数・入れ子クラス・複数形・複合語を検査し、無関係な部分一致を除く。 | — | [test_identifier_rules_detect_nested_and_async_declarations](../../../tests/architecture/core/test_identifiers.py#L66) |
| JavaScriptの宣言名もPython正本の旧表記を検出し、無関係な部分一致を除く。 | — | [test_javascript_identifier_rules_use_python_vocabulary](../../../tests/architecture/core/test_identifiers.py#L82) |
| Gitに登録する通常ファイルの配置と拡張子を照合し、配布先へのテストや作業用資材の混入を検出する。 | — | [test_repository_file_layout](../../../tests/architecture/core/test_layout.py#L79) |
| 正規の配布物や検証資材を許可し、同じファイルを別の用途の場所に置いた場合は拒否する。 | — | [test_layout_rejects_misplaced_files](../../../tests/architecture/core/test_layout.py#L91) |
| 全パッケージがuvワークスペースに属し、単体テストと固有のアーキテクチャテストを持つ。 | — | [test_packages_have_collected_tests_and_metadata](../../../tests/architecture/core/test_packages.py#L10) |
| 全パッケージの行カバレッジの下限を90%以上に設定する。 | — | [test_workspace_coverage_floor](../../../tests/architecture/core/test_packages.py#L38) |
| 全パッケージで分岐を計測し、分岐カバレッジの下限を85%以上に設定する。 | — | [test_workspace_branch_floor](../../../tests/architecture/core/test_packages.py#L45) |
| ワークスペースが使う既定のパッケージ取得先をPyPIに固定する。 | — | [test_workspace_package_index](../../../tests/architecture/core/test_packages.py#L52) |
| Pythonの実装と型定義の冒頭に、役割を示す日本語のモジュール説明が一つだけある。 | — | [test_python_files_start_with_japanese_purpose](../../../tests/architecture/core/test_packages.py#L60) |
| どの単体テストでも定数だけのassertや同一式同士の等価比較を検出する。 | — | [test_unit_assertions_check_observations](../../../tests/architecture/core/test_packages.py#L71) |
| 入口のない相互再帰を検出し、コールバック・公開関数・登録済みの入口を保つ。 | — | [test_local_cycles_and_registered_functions](../../../tests/architecture/core/test_python_usage.py#L9) |
| 名前空間への動的アクセスとテスト専用の参照は要レビューにとどめる。 | — | [test_dynamic_and_test_only_findings](../../../tests/architecture/core/test_python_usage.py#L30) |
| 別モジュール間の孤立した循環を検出し、同名関数の別名利用を正しい所有元に結ぶ。 | — | [test_private_imports_respect_owner_and_reachability](../../../tests/architecture/core/test_python_usage.py#L48) |
| Git差分から追加と最後の参照削除を検出し、既存警告の行移動を無視する。 | — | [test_git_diff_reports_only_newly_isolated_functions](../../../tests/architecture/core/test_python_usage.py#L63) |
| 各障害の操作列に実装テストがあり、全件の成功と不変条件の反例を必須CIで照合する。 | — | [test_recovery_contracts](../../../tests/architecture/core/test_recovery_contracts.py#L16) |
| 失敗・エラー・スキップ・未実行・重複したケースはいずれも成功として扱わない。 | — | [test_recovery_report_rejects_incomplete_results](../../../tests/architecture/core/test_recovery_contracts.py#L52) |
| ブランチ、PR件名・本文、コミットのいずれかで示された機能追加には新規要件を求める。 | — | [test_feature_signals_require_new_item](../../../tests/architecture/core/test_requirement_maintenance.py#L37) |
| 既存の履歴の使い回しを拒否し、同じPRで追記した日付と理由だけを受け付ける。 | — | [test_changed_item_requires_new_reason](../../../tests/architecture/core/test_requirement_maintenance.py#L56) |
| 実装だけの差分ではテンプレート内のコメントを除き、要件が変わらない理由を求める。 | — | [test_runtime_change_declares_impact](../../../tests/architecture/core/test_requirement_maintenance.py#L75) |
| PRの本文変更でも要件差分を検査し、同一コミットで受入テストの証跡を生成する。 | — | [test_pull_request_checks_requirements_and_evidence](../../../tests/architecture/core/test_requirement_maintenance.py#L89) |
| DB移行や配備設定だけの差分でも要件が変わらない理由を求める。 | スキーマ移行の変更にも影響申告が必要である<br>公開経路を決める配備設定の変更にも影響申告が必要である<br>移行元を決める設定の変更にも影響申告が必要である | [test_data_and_deployment_change_declares_impact](../../../tests/architecture/core/test_requirement_maintenance.py#L140) |
| 各層の違反をインポートの別名・相対参照・完全修飾名でも行番号付きで報告する。 | — | [test_boundary_checker_rejects_cross_layer_imports](../../../tests/architecture/core/test_rule_checks.py#L17) |
| APIのジョブ受付、エージェントのガイド共有、モデル内の参照を許可する。 | — | [test_boundary_checker_accepts_supported_collaboration](../../../tests/architecture/core/test_rule_checks.py#L53) |
| 所属する層を定義していない新規パッケージを検査対象から漏らさない。 | — | [test_new_package_requires_layer_rules](../../../tests/architecture/core/test_rule_checks.py#L66) |
| コード例の日本語を表題に数えず、例の後に続く日本語の表題を採用する。 | — | [test_document_checker_uses_title_outside_code_examples](../../../tests/architecture/core/test_rule_checks.py#L72) |
| 新しい配下の文書と生成設計書を自動で検査し、ビルドの一時コピーを除外する。 | — | [test_project_discovery_includes_new_components](../../../tests/architecture/core/test_rule_checks.py#L79) |
| 取得元が可変または重みのハッシュが不正なモデルについて両方の原因を報告する。 | — | [test_model_checker_rejects_unpinned_weight](../../../tests/architecture/core/test_rule_checks.py#L93) |
| クラス内の非同期テストも説明の検査対象に含め、補助関数を除く。 | — | [test_case_discovery_includes_async_class_methods](../../../tests/architecture/core/test_rule_checks.py#L101) |
| 正常な説明を受け付け、英語だけの説明・複数行・短すぎる説明を検出する。 | — | [test_case_explanation_requires_one_japanese_sentence](../../../tests/architecture/core/test_rule_checks.py#L110) |
| 三つの役割がそろった配布物は通過し、一つでも定義が欠けると失敗する。 | — | [test_model_distribution_requires_all_three_roles](../../../tests/architecture/core/test_rule_checks.py#L117) |
| 同階層と親階層からの相対インポートを、別名に左右されず元の行番号と絶対名で報告する。 | — | [test_relative_imports_resolve_with_original_line_numbers](../../../tests/architecture/core/test_rule_checks.py#L130) |
| 日本語のモジュール説明を受理し、旧コメント形式と重複した英訳を検出する。 | — | [test_module_purpose_requires_one_japanese_docstring](../../../tests/architecture/core/test_rule_checks.py#L144) |
| DB層はHTTPのルーターに依存しない | — | [test_persistence_has_no_http_dependencies](../../../tests/architecture/database/test_persistence.py#L6) |
| 各テーブルと同名のファイルにモデルを1件置き、全モデルを共通のメタデータに登録する。 | — | [test_model_files_match_registered_tables](../../../tests/architecture/database/test_persistence.py#L16) |
| 全物理表・SQL更新経路・非OpenAPIを含む実登録操作を漏れなく分類して証跡を作る。 | — | [test_all_tables_writes_and_routes_have_refinement_obligations](../../../tests/architecture/database/test_refinement_evidence.py#L19) |
| 制約・遷移・移行・拒否・部分確定の欠陥を、対象テストを実行する変異として保持する。 | — | [test_required_refinement_mutations_are_executed_by_the_required_gate](../../../tests/architecture/database/test_refinement_evidence.py#L43) |
| 登録済みの全表で主キーと繰り返し列を調べ、所属・既読・集計・公開版の業務キーを照合する。 | — | [test_tables_preserve_relational_keys](../../../tests/architecture/database/test_relational_design.py#L53) |
| 代理キーだけでは関係の重複を許すこと、連番列と利用者属性の転記を検出できることを確認する。 | — | [test_relational_rules_detect_redundancy](../../../tests/architecture/database/test_relational_design.py#L59) |
| 各パッケージの配布コードとDB移行にSQL文字列を組み立てる変更があれば失敗する。 | — | [test_sql_strings_are_parameterized](../../../tests/architecture/database/test_sql_injection.py#L13) |
| 生SQLの入口とサンプル商品の問い合わせには固定のSQL文を渡す。 | — | [test_raw_sql_uses_fixed_templates](../../../tests/architecture/database/test_sql_injection.py#L71) |
| 業務テーブルと移行版管理テーブルに同名のQuint仕様が一つずつある。 | — | [test_each_physical_table_has_one_model](../../../tests/architecture/database/test_table_contracts.py#L11) |
| 全表のモデル検査、移行の往復とCRUD観測の失敗が変更提案の合否に伝わる。 | — | [test_table_verification_blocks_merge](../../../tests/architecture/database/test_table_contracts.py#L18) |
| 監査履歴の索引を外すと全件走査と索引の利用漏れを検出し、別の検索の許可では通過しない。 | — | [test_query_plan_regressions](../../../tests/architecture/database/test_table_contracts.py#L54) |
| DDLと測定コードの変更を判定し、大量データ検証を必須ジョブで実行して測定結果を保存する。 | — | [test_database_scale_gate](../../../tests/architecture/database/test_table_contracts.py#L82) |
| 対象表の全件走査、検索と無関係な索引、P95の上限超過をそれぞれ検出する。 | — | [test_database_scale_regressions](../../../tests/architecture/database/test_table_contracts.py#L110) |
| 公開スクリプトのPromise一括実行を最大16件に制限する。 | — | [test_bounded_promises](../../../tests/architecture/frontend/test_development_rules.py#L26) |
| 画面にはHTML文字列を直接挿入せず、安全なDOM操作を使う。 | — | [test_html_insertion](../../../tests/architecture/frontend/test_development_rules.py#L31) |
| ブラウザーで文字列をスクリプトとして動的に実行しない。 | — | [test_javascript_evaluation](../../../tests/architecture/frontend/test_development_rules.py#L50) |
| 公開スクリプトで生成したPromiseを未処理の式として破棄しない。 | — | [test_handled_promises](../../../tests/architecture/frontend/test_development_rules.py#L55) |
| 再実行される関数で登録する文書・ウィンドウのリスナーには解除条件を設ける。 | — | [test_listener_lifetime](../../../tests/architecture/frontend/test_development_rules.py#L60) |
| 公開スクリプトが機能をエクスポートするときは名前を付ける。 | — | [test_named_exports](../../../tests/architecture/frontend/test_development_rules.py#L65) |
| ブラウザースクリプトでts-ignoreによる型エラーの抑止を使用しない。 | — | [test_type_suppression](../../../tests/architecture/frontend/test_development_rules.py#L70) |
| 画面コードのCSSクラスにTailwindの任意値ユーティリティを埋め込まない。 | — | [test_no_arbitrary_utilities](../../../tests/architecture/frontend/test_development_rules.py#L75) |
| 画面固有のCSSで配色・余白・文字サイズを指定するときは共通トークンを使う。 | — | [test_feature_design_tokens](../../../tests/architecture/frontend/test_development_rules.py#L99) |
| 個別画面は素のボタンを生成せず、共通の操作部品を使用する。 | — | [test_feature_buttons](../../../tests/architecture/frontend/test_development_rules.py#L117) |
| ポータルの重なり順は共通トークンで指定する。 | — | [test_stacking_tokens](../../../tests/architecture/frontend/test_development_rules.py#L130) |
| 画面のHTMLとPythonテンプレート内に同じSVGパスを重複して埋め込まない。 | — | [test_unique_inline_icons](../../../tests/architecture/frontend/test_development_rules.py#L151) |
| 共通の操作ボタンに空の表示名を指定しない。 | — | [test_button_labels](../../../tests/architecture/frontend/test_development_rules.py#L165) |
| 全画面で機能ごとの定義を検査し、共通コードへの画面登録と個別画面間の直接依存を検出する。 | — | [test_portal_screens_keep_their_feature_boundaries](../../../tests/architecture/frontend/test_frontend_screens.py#L15) |
| 分類配下の画面が共通の表示部品を組み合わせられる。 | — | [test_feature_can_compose_components](../../../tests/architecture/frontend/test_frontend_screens.py#L32) |
| 画面定義の欠落、空の宣言、別モジュールからの丸ごと転送を検出する。 | — | [test_feature_requires_local_screen_declaration](../../../tests/architecture/frontend/test_frontend_screens.py#L43) |
| 共通コードに移した画面一覧と、別名で取り込んだ個別画面の両方を検出する。 | — | [test_shared_code_cannot_own_or_import_an_individual_screen](../../../tests/architecture/frontend/test_frontend_screens.py#L55) |
| 画面間の相対インポートと共通レイアウトへの逆向き依存を行番号付きで検出する。 | — | [test_feature_cannot_depend_on_another_screen_or_the_shell](../../../tests/architecture/frontend/test_frontend_screens.py#L64) |
| 共通レイアウトへのURL別の条件分岐を検出し、通知やガイドへのリンクを許可する。 | — | [test_shared_layout_delegates_route_dispatch](../../../tests/architecture/frontend/test_frontend_screens.py#L74) |
| 遷移時の状態破棄を許可し、共通ナビゲーションに戻した画面別API取得を検出する。 | — | [test_page_loading_stays_in_the_feature](../../../tests/architecture/frontend/test_frontend_screens.py#L89) |
| 部品からの画面参照とページ内の独自描画を別名・相対インポートでも検出する。 | — | [test_components_cannot_import_pages_and_pages_cannot_define_widgets](../../../tests/architecture/frontend/test_frontend_screens.py#L99) |
| フロントのソース先頭行と公開関数の説明が日本語で記述されていることを確認する。 | — | [test_frontend_source_describes_files_and_public_functions](../../../tests/architecture/frontend/test_frontend_screens.py#L110) |
| スタイルとマークアップは、各形式のコメントで先頭に日本語の説明を書く。 | — | [test_markup_and_styles_require_a_japanese_comment](../../../tests/architecture/frontend/test_frontend_screens.py#L121) |
| 全画面の巡回が、折りたたみの展開前後に操作と表の余白を実測することを保証する。 | — | [test_all_screen_layouts_measure_spacing_before_and_after_expansion](../../../tests/architecture/frontend/test_frontend_screens.py#L149) |
| 一覧にある全タスクカードが、表示位置を記憶する共通の詳細操作を経由する。 | — | [test_task_cards_use_shared_history_action](../../../tests/architecture/frontend/test_frontend_screens.py#L166) |
| 共通の一覧表とスクロール表の上下に、通常のスタイルで最低8pxを確保する。 | — | [test_table_containers_provide_shared_block_spacing](../../../tests/architecture/frontend/test_frontend_screens.py#L186) |
| 共通ボタンの配色を直書きした画面や、画面移動に実行用の配色を割り当てた箇所を検出する。 | — | [test_portal_buttons_declare_their_intent](../../../tests/architecture/frontend/test_frontend_screens.py#L206) |
| 記事や手順の追加、実操作テストの削除、手順番号の過不足を検出する。 | — | [test_every_guide_step_has_an_operation_test](../../../tests/architecture/frontend/test_guide_coverage.py#L24) |
| 各機能を実在する受入条件・業務E2E・記事・権限・手順・確認結果に結び付ける。 | — | [test_feature_guides_cover_their_acceptance_cases](../../../tests/architecture/frontend/test_guide_coverage.py#L41) |
| 記事の成功だけでは実操作の代わりにならず、スキップ・失敗・エラー・未実行も成功に数えない。 | — | [test_incomplete_guide_evidence_is_rejected](../../../tests/architecture/frontend/test_guide_coverage.py#L91) |
| 全記事の本文・結果・クイックスタートにある引用名を実装または実画面で照合する同じ手順の赤枠に限定する。 | — | [test_all_guide_references_match_their_screens](../../../tests/architecture/frontend/test_guide_wording.py#L74) |
| 同じ画面に存在する理由欄や保存メッセージを取り違えたり、一覧の時刻をUTCと説明したりすると失敗する。 | — | [test_guide_explains_review_outcomes_and_time_basis](../../../tests/architecture/frontend/test_guide_wording.py#L89) |
| 画面を横断して全入力と形式モデルを双方向に照合し、登録や必須判定の伝播漏れを検出する。 | — | [test_inputs_have_model_cases](../../../tests/architecture/frontend/test_input_labels.py#L133) |
| 全項目の再生成とテスト実行結果の照合が必須の形式検査に含まれることを確認する。 | — | [test_input_case_execution_is_required](../../../tests/architecture/frontend/test_input_labels.py#L145) |
| 対象の編集画面または配色検査がスキップされた実行記録ではCIを通さない。 | — | [test_skipped_editor_evidence_fails](../../../tests/architecture/frontend/test_input_labels.py#L175) |
| 新規項目の未登録、他項目の流用、固定値による上書き、見出し欠落を拒否する。 | — | [test_input_model_rejects_bypasses](../../../tests/architecture/frontend/test_input_labels.py#L187) |
| 保存APIの必須項目が増えたときは自動補完・固定値・画面入力の対応を見直す。 | — | [test_listing_required_fields_match_save_contract](../../../tests/architecture/frontend/test_input_labels.py#L200) |
| 編集・所属・プロフィールの登録ルートと包括ルートに実画面の照合ケースを必須とする。 | — | [test_edit_routes_have_rendered_cases](../../../tests/architecture/frontend/test_input_labels.py#L215) |
| 起動画面が読む静的資材を照合し、参照のないファイルと参照先の欠落を検出する。 | — | [test_public_files_match_portal_references](../../../tests/architecture/frontend/test_public_assets.py#L23) |
| CDKスタックが各コンポーネントを組み立て、コンポーネントからスタックを参照しない。 | — | [test_components_do_not_import_the_stack](../../../tests/architecture/infra/test_stack.py#L11) |
| CDKの回帰テストに全リソースの用途を検査するアサーションが存在する。 | — | [test_cdk_description_assertion_is_present](../../../tests/architecture/infra/test_stack.py#L26) |
| 合成した全アプリ関数の実際の入口に、共通のログコンテキストが設定されている。 | — | [test_lambda_handlers_use_trace_context](../../../tests/architecture/infra/test_stack.py#L40) |
| 全配布アプリで標準出力・ロガー・コンソールへの直接書き込みを検出する。 | — | [test_application_logs_use_contract](../../../tests/architecture/logging/test_contract.py#L83) |
| 取り込み時や代入時に別名を付けても、独自のログ出力を検出する。 | — | [test_output_aliases_are_checked](../../../tests/architecture/logging/test_contract.py#L95) |
| 項目・和名・説明・全列挙値を型から生成し、保存した定義書との差分を検出する。 | — | [test_log_document_matches_contract](../../../tests/architecture/logging/test_contract.py#L110) |
| 共通ログのwheelがバックエンドを含む他の配布単位に依存せずに使える。 | — | [test_logging_library_is_standalone](../../../tests/architecture/logging/test_distribution.py#L10) |
| モデルパッケージ以外の配布コードから推論SDKを直接インポートしない。 | — | [test_model_gateway](../../../tests/architecture/model/test_development_rules.py#L18) |
| 検索エージェントの関数呼び出しグラフに再帰を許さない。 | — | [test_agent_call_graph](../../../tests/architecture/model/test_development_rules.py#L37) |
| 配布コードではmanifestのモデルリポジトリ名を直接指定しない。 | — | [test_model_registry](../../../tests/architecture/model/test_development_rules.py#L48) |
| モデル呼び出しの処理時間を成否にかかわらずミリ秒で記録する。 | — | [test_model_latency](../../../tests/architecture/model/test_development_rules.py#L75) |
| モデル呼び出しの計算使用量を成否にかかわらずGB秒で記録する。 | — | [test_model_compute](../../../tests/architecture/model/test_development_rules.py#L80) |
| 各生成ワーカーで実際に使ったシステム指示の版を識別する。 | — | [test_prompt_version](../../../tests/architecture/model/test_development_rules.py#L85) |
| チャット受付・応答・照会・保存キーで同じ専用のジョブ識別子型を使用する。 | — | [test_chat_identifier_boundary](../../../tests/architecture/model/test_development_rules.py#L102) |
| 検索計画と回答生成の合計が質問ごとの予算以内に収まり、予算ゼロなら生成を呼ばない。 | — | [test_agent_generation_budget](../../../tests/architecture/model/test_development_rules.py#L115) |
| エージェントが使う推論モデルの役割、取得元、ハッシュを検査する。 | — | [test_model_distributes_pinned_weights](../../../tests/architecture/model/test_distribution.py#L7) |
| 推論関数の配布物から業務パッケージを読み込まずにハンドラーを起動準備できる。 | 判定関数は業務パッケージなしで読み込める<br>生成関数は業務パッケージと判定用依存なしで読み込める | [test_packaged_worker_imports_independently](../../../tests/architecture/model/test_workers.py#L27) |
| 商品ごとにルート、入出力モデル、公開用OpenAPIが一対一で対応する。 | — | [test_each_product_has_a_published_contract](../../../tests/architecture/sample_api/test_products.py#L6) |
| 設計解析とその補助モジュールで外部辞書の読み込みと正規表現を検出する。 | — | [test_design_analysis_uses_only_python_sources_and_syntax_trees](../../../tests/architecture/tools/test_design_sources.py#L97) |
| コードやスタイルシートを読む開発ツールで正規表現による解析を検出する。 | — | [test_project_tools_do_not_parse_source_files_with_regex](../../../tests/architecture/tools/test_design_sources.py#L102) |
| 廃止した用語集の復活と設計書生成パッケージへの外部辞書の追加を検出する。 | — | [test_design_source_directories_contain_no_sidecar_data](../../../tests/architecture/tools/test_design_sources.py#L121) |
| 別名や相対インポートを経由した正規表現と外部辞書も呼び出し元から検出する。 | — | [test_analysis_policy_follows_renamed_helpers_and_relative_imports](../../../tests/architecture/tools/test_design_sources.py#L133) |
| 同名項目の和名を各モデルから取得し、文字列中の偽コメントや通常の注釈を無視する。 | — | [test_schema_field_uses_only_the_comment_on_its_declaration](../../../tests/architecture/tools/test_design_sources.py#L148) |
| 拡張子を変更した外部辞書をコメントの入力として読み込めない。 | — | [test_non_python_source_cannot_supply_business_names](../../../tests/architecture/tools/test_design_sources.py#L160) |
| 全API項目とDBカラムに業務用の和名がある | — | [test_business_names_cover_every_operation_field_and_database_column](../../../tests/architecture/tools/test_design_sources.py#L171) |
| 定義元のコメントだけを変更するとOpenAPI、API詳細、DB定義書、AWS操作表に反映される。 | — | [test_editing_declaration_comments_changes_openapi_and_design_pages](../../../tests/architecture/tools/test_design_sources.py#L208) |
| 空の出力先から再生成したファイル名と内容を比較し、掲載版の混入・欠落・手編集を検出する。 | — | [test_published_design_matches_clean_generation](../../../tests/architecture/tools/test_generated_files.py#L29) |
| 同じ拡張子で混入した手書き文書、欠けた出力、本文だけを編集した出力を個別に報告する。 | — | [test_generation_rejects_extra_missing_and_edited_files](../../../tests/architecture/tools/test_generated_files.py#L40) |
| 公開するOpenAPIをJSONで読み直し、再生成した全ポリシーと配備原本をバイト単位で照合する。 | — | [test_generated_cedar_matches_openapi](../../../tests/architecture/tools/test_generated_files.py#L50) |
| OpenAPIの条件変更が出力に反映され、未定義の属性を使った変更では両ファイルを維持する。 | — | [test_cedar_generation_reads_conditions_and_rejects_unknown_attributes](../../../tests/architecture/tools/test_generated_files.py#L63) |
| 通信やログだけのケースを未完了とし、実行したアサーションだけをケースごとに掲載する。 | — | [test_item_requires_observed_evidence](../../../tests/architecture/tools/test_item_evidence.py#L67) |
| 差分対象外でも実装を再生したケースで到達した検査式を要件別ページで確認できる。 | — | [test_replay_result_on_requirement_page](../../../tests/architecture/tools/test_item_evidence.py#L100) |

### バックエンド（282項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| 条件を満たさないアクセストークンを401で拒否する | 発行元が設定値と異なる<br>IDトークンを送った場合<br>未登録クライアントから送信<br>有効期限を過ぎている<br>システム用トークンに呼び出しスコープがない | [test_invalid_token](../../../packages/backend/tests/test_auth.py#L72) |
| 人とシステムを識別し、システムのポータル利用を拒否する | — | [test_people_and_machines](../../../packages/backend/tests/test_auth.py#L79) |
| 署名が有効な同じ利用者トークンで、正規入口の本人照会は成功し、直接の本人照会は403になる。 | 入口ヘッダーがない場合は403<br>入口ヘッダーが一致しない場合は403 | [test_portal_origin_with_valid_access_token](../../../packages/backend/tests/test_auth.py#L101) |
| 更新前後の署名済みJWTで同じセッションを記録し、別ログイン・無効なJWT・外部ヘッダーと区別する。 | — | [test_verified_session_logs_survive_refresh](../../../packages/backend/tests/test_auth.py#L116) |
| 更新資格で画面セッションを開き、本人照会・更新・発行・交換で同じブラウザーの証明を要求する。 | — | [test_browser_session_lifecycle](../../../packages/backend/tests/test_auth.py#L149) |
| 更新資格の失効または認証サービスの障害時にはCookieもアクセストークンも発行しない。 | 失効した更新資格を拒否する。<br>認証サービスの利用制限を一時障害として返す。 | [test_refresh_denial_never_opens_session](../../../packages/backend/tests/test_auth.py#L231) |
| 同じ承認済みの従来キーについて、画面のID指定と外部クライアントの秘密値を検証する。 | — | [test_browser_selected_legacy_key](../../../packages/backend/tests/test_auth.py#L248) |
| API識別名が必須かつ一意で、登録後に変更や再利用ができない。 | — | [test_api_slug_is_unique_and_fixed](../../../packages/backend/tests/test_catalog.py#L12) |
| 登録・編集の公開契約が実際の識別名判定と一致し、拒否した登録が商品を残さない。 | — | [test_api_slug_openapi_matches_http](../../../packages/backend/tests/test_catalog.py#L38) |
| 既存商品に識別名を加えても利用権が残り、識別名と従来のUUIDで同じAPIを呼べる。 | — | [test_existing_api_keeps_grants_when_named](../../../packages/backend/tests/test_catalog.py#L80) |
| 承認した環境だけで呼び出せ、取消後の拒否を監査できる | — | [test_lifecycle](../../../packages/backend/tests/test_catalog.py#L117) |
| 却下後に再申請でき、古い判断の再適用を拒否する | — | [test_reapply](../../../packages/backend/tests/test_catalog.py#L197) |
| 外部参照、環境違いの接続先、不正な仕様の登録を拒否する | — | [test_registration_validation](../../../packages/backend/tests/test_catalog.py#L232) |
| OpenAPIの固定パスを優先し、許可された操作だけを通す | — | [test_route_contract](../../../packages/backend/tests/test_catalog.py#L249) |
| Lambdaではデモ用ログインを無効にする | — | [test_demo_disabled_on_lambda](../../../packages/backend/tests/test_catalog.py#L257) |
| 未申請・取下げ後の権限を拒否し、他プロジェクトに監査記録を開示しない | — | [test_withdrawal_and_audit_visibility](../../../packages/backend/tests/test_catalog.py#L270) |
| 登録・編集したタグで検索でき、候補と件数には閲覧できる商品だけが反映される。 | — | [test_catalog_tag_selection](../../../packages/backend/tests/test_catalog_tags.py#L8) |
| 空白だけのタグ、区切り文字、文字数や件数の上限超過を登録時に拒否する。 | — | [test_invalid_catalog_tags](../../../packages/backend/tests/test_catalog_tags.py#L59) |
| 提供者には利用者が取得した利用権の件数が表示され、一般利用者には集計を返さない。 | — | [test_owner_sees_counts_for_edit](../../../packages/backend/tests/test_catalog_tags.py#L66) |
| 管理者が定義を更新でき、古い版、重複名、不正な定義を拒否する。 | — | [test_classification_metadata](../../../packages/backend/tests/test_catalog_tags.py#L85) |
| 商品名、説明、OpenAPIのタイトルと内部参照先の操作から独立した分類を学習する。 | — | [test_classifier_input_fields](../../../packages/backend/tests/test_catalog_tags.py#L108) |
| 既存商品の業務分類を確認し、共通のヘルスチェックによる営業日の誤分類を検出する。 | — | [test_default_dictionary_on_sample_products](../../../packages/backend/tests/test_catalog_tags.py#L128) |
| 辞書限定後も既存のタグは保持でき、辞書内のタグと空欄を新規商品に指定できる。 | — | [test_tag_policy_keeps_existing_labels](../../../packages/backend/tests/test_catalog_tags.py#L166) |
| 未登録のAPIでも一項目から分類でき、分類は提供者に限り、カタログを書き換えない。 | — | [test_tag_preview](../../../packages/backend/tests/test_catalog_tags.py#L204) |
| 末尾の取得でもSQL回数は一定で、応答と更新日の集計は指定ページの商品に限られる。 | — | [test_catalog_page_transfer](../../../packages/backend/tests/test_catalog_tags.py#L221) |
| 画面とAPIが管理権限に従い、他の提供元の商品を変更できない。 | — | [test_portal_policy_boundary](../../../packages/backend/tests/test_cedar_authorization.py#L10) |
| 所属解除前に発行したトークンでも、現在のDB所属からCedar主体を構築する。 | — | [test_stale_provider_token_uses_current_membership](../../../packages/backend/tests/test_cedar_authorization.py#L30) |
| 新しいAPIに対応する認可定義がなければ起動時に検出する。 | — | [test_unbound_operation_fails_at_startup](../../../packages/backend/tests/test_cedar_authorization.py#L54) |
| 公開・デモ・専用認証の全経路を実際の登録と照合し、匿名呼び出しの境界を確認する。 | — | [test_routes_outside_cedar_have_dedicated_boundaries](../../../packages/backend/tests/test_cedar_authorization.py#L62) |
| チャットが公開中の商品だけを勧め、別の利用者や取り下げ後の閲覧を拒む。 | — | [test_chat_only_returns_currently_visible_products](../../../packages/backend/tests/test_chat_api.py#L18) |
| 操作の質問に実際の手順を返し、使い方ガイドを参照できる。 | — | [test_chat_cites_authored_guide_steps](../../../packages/backend/tests/test_chat_api.py#L36) |
| ワーカーの手順番号が文字列でも、閲覧できるガイドの最初の手順を案内する。 | — | [test_invalid_worker_step_returns_first_visible_guide_step](../../../packages/backend/tests/test_chat_api.py#L54) |
| 問い合わせの案内だけでは未送信で、送信後の回答は本人と管理者にだけ表示する。 | — | [test_inquiry_requires_explicit_submission_and_private_reply](../../../packages/backend/tests/test_chat_api.py#L69) |
| APIが受け付けた質問をワーカーがDBで検索し、本人の受付番号で公開商品を取得できる。 | — | [test_async_chat_resolves_public_product_through_worker](../../../packages/backend/tests/test_chat_api.py#L92) |
| 同じ受付番号の再送はワーカーを増やさず、本人が有効期間内に結果を取得できる。 | — | [test_worker_dispatch_and_result_lifecycle](../../../packages/backend/tests/test_chat_jobs.py#L11) |
| モデルの辞書応答を返し、設定漏れ・関数エラー・壊れた応答では空の候補で処理を続ける。 | — | [test_worker_model_result_and_unavailable_model](../../../packages/backend/tests/test_chat_jobs.py#L51) |
| 期限ちょうどのジョブは失敗として返し、遅れて届いたワーカーが上書きしない。 | — | [test_expired_job_returns_error_without_invoking_models](../../../packages/backend/tests/test_chat_jobs.py#L72) |
| 重複した受付を抑止し、結果保存が競合した場合だけ先に書き込まれた結果を維持する。 | — | [test_concurrent_submission_and_result_updates](../../../packages/backend/tests/test_chat_jobs.py#L88) |
| ワーカーの起動に失敗したときは失敗結果を保存し、受付側へ起動例外を返す。 | — | [test_worker_dispatch_failure_persists_retry_result](../../../packages/backend/tests/test_chat_jobs.py#L112) |
| 消えたジョブは処理せず、保存先の障害は要求識別子を記録して再送可能にする。 | — | [test_unknown_job_and_worker_storage_failure](../../../packages/backend/tests/test_chat_jobs.py#L130) |
| 語句が一致しない質問も日本語埋め込みで公開商品に結び付ける。 | — | [test_model_resolves_paraphrase_with_hybrid_retrieval](../../../packages/backend/tests/test_chat_search.py#L12) |
| 生成モデルに架空の案内文や無効な出典を渡されても、実在するガイドに戻す。 | — | [test_manual_answer_rejects_generated_text_outside_evidence](../../../packages/backend/tests/test_chat_search.py#L41) |
| 対象外と判定した質問はおすすめという語を含んでも検索・生成を呼ばない。 | — | [test_strong_outside_decision_prevents_tools_and_generation](../../../packages/backend/tests/test_chat_search.py#L56) |
| 指示の上書きを拒否し、質問の語が含まれない生成クエリは元の質問に戻す。 | — | [test_agent_blocks_prompt_instructions_and_keeps_query_grounded](../../../packages/backend/tests/test_chat_search.py#L72) |
| モデルが全資料を同順位にしても、該当なしを返し、一致する質問では該当商品だけを示す。 | — | [test_chat_does_not_promote_unrelated_sources](../../../packages/backend/tests/test_chat_search.py#L83) |
| 提供者・部署・プロジェクトの上限、更新と失効の秒境界、発行後の上限短縮を確認する | — | [test_nested_token_lifetime](../../../packages/backend/tests/test_credential_lifecycle.py#L18) |
| 60日後もシステム資格で再発行でき、古いアクセストークン・従来キーは失効する | — | [test_persistent_system_and_legacy_expiry](../../../packages/backend/tests/test_credential_lifecycle.py#L93) |
| 本人の認証情報との交換だけを許可し、失効・他人の認証情報・ログイン単独の実行を拒否する。 | — | [test_interactive_exchange_requires_registered_credential](../../../packages/backend/tests/test_credential_lifecycle.py#L133) |
| 対応する各版のJSONをYAMLに変換し、構文・必須属性・型・参照のエラー箇所を返す。 | — | [test_definition_preview](../../../packages/backend/tests/test_definition_preview.py#L11) |
| 名前付きの参照例を全件検証し、参照スキーマの必須値・型・制約を満たす本文だけを受理する。 | — | [test_request_body_examples](../../../packages/backend/tests/test_definition_preview.py#L52) |
| 既存のJSON保存行はYAMLで取得でき、再保存時には定義や履歴を変えずにYAMLに移る。 | — | [test_legacy_json_definition](../../../packages/backend/tests/test_definition_preview.py#L94) |
| 旧形式・新形式の保存行を同じ商品として読み出し、編集・保存用のYAMLを返す。 | — | [test_detail_reads_both_storage_formats](../../../packages/backend/tests/test_definition_preview.py#L113) |
| 権限を毎回照合し、取消後は同じトークンでも拒否する | — | [test_gateway_authorizer_rechecks_each_invocation](../../../packages/backend/tests/test_gateway_event.py#L8) |
| スタック削除イベントでDBを削除しない | — | [test_stack_deletion_preserves_database](../../../packages/backend/tests/test_gateway_event.py#L67) |
| API Gateway用の認可関数で、本人キー・別ユーザー・失効の判定を確認する | — | [test_gateway_scoped_key_authorizer](../../../packages/backend/tests/test_gateway_event.py#L74) |
| 管理者が追加・削除し、同一メールで再登録しても旧利用権を復活させない | — | [test_member_lifecycle](../../../packages/backend/tests/test_governance.py#L12) |
| 掲載内容の修正と仕様の変更を区別し、競合を検知し、削除後も監査を保持する | — | [test_listing_revisions](../../../packages/backend/tests/test_governance.py#L61) |
| 管理者・提供者の通知先を制御し、同じプロジェクトでも既読状態を利用者ごとに保持する | — | [test_notification_scope](../../../packages/backend/tests/test_governance.py#L103) |
| 同時実行の上限、通知のみ・停止・解除、次期間の回復、メトリクス集計とログの閲覧範囲を確認する | — | [test_alert_window_and_access_logs](../../../packages/backend/tests/test_governance.py#L143) |
| 同じ時刻の251件を複数ページに分けて全件取得し、重複・欠落と時差を確認する | — | [test_log_download_pages](../../../packages/backend/tests/test_governance.py#L215) |
| 管理者が同時刻の501件をカーソル非対応のDBで集計しても、失敗や二重計上が起きない。 | — | [test_admin_metrics_across_pages](../../../packages/backend/tests/test_governance.py#L294) |
| 回答、本人確認、通知の既読を別々に操作し、本人の対応件数だけが変わる。 | — | [test_inquiry_badge_independent_of_read_state](../../../packages/backend/tests/test_governance.py#L359) |
| 公開操作ごとに認証・入力検査・内部障害を再現し、契約のステータスと本文を返す。 | — | [test_backend_contract_responses](../../../packages/backend/tests/test_http_contract.py#L13) |
| カタログ検索中に内部障害が起きるとリクエストIDと共通エラーコードを受け取れる。 | — | [test_catalog_search_failure](../../../packages/backend/tests/test_http_contract.py#L63) |
| 稼働状態とログイン設定を取得し、登録済みの商品を管理者が停止できる。 | — | [test_health_config_and_suspension](../../../packages/backend/tests/test_http_contract.py#L74) |
| 公開仕様から生成した検索条件でカタログを取得し、検索結果の本文を検査できる。 | — | [test_generated_catalog_search](../../../packages/backend/tests/test_http_contract.py#L92) |
| 存在しない商品・申請を指定したときは、利用申請・承認・キー発行で404を返す。 | — | [test_missing_grants_and_catalog_entries](../../../packages/backend/tests/test_http_contract.py#L108) |
| 更新前の版番号または登録時の接続設定が無効になった場合は409を返す。 | — | [test_catalog_publication_conflicts](../../../packages/backend/tests/test_http_contract.py#L135) |
| チャット受付の送信制限で429を、ワーカーに接続できないときは503を返す。 | — | [test_chat_worker_failure_responses](../../../packages/backend/tests/test_http_contract.py#L149) |
| 接続確認の後、呼び出し情報をLambdaへ渡して応答を返す | — | [test_lambda_adapter](../../../packages/backend/tests/test_integrations.py#L12) |
| クエリと認証情報を保持してHTTPSの接続先に転送する | — | [test_https_adapter](../../../packages/backend/tests/test_integrations.py#L39) |
| 公開済み商品のスキーマ更新後、307で同じ申請と旧版を保ち、復旧後だけ新版を掲載する。 | — | [test_failed_probe_keeps_draft](../../../packages/backend/tests/test_integrations.py#L72) |
| 公開確認と業務操作の両方で署名し、環境パス・重複クエリ・本文を保持する。 | — | [test_sample_gateway_signed_forwarding](../../../packages/backend/tests/test_integrations.py#L152) |
| 署名を有効にして別ホストを登録すると、認証情報を使う前に設定を拒否する。 | — | [test_signing_rejects_untrusted_gateway](../../../packages/backend/tests/test_integrations.py#L192) |
| 公開ホストと公開IPのHTTPS URLを許可し、秘密値・内部IP・不正なポートを登録時に拒否する。 | — | [test_public_url_validation](../../../packages/backend/tests/test_integrations.py#L208) |
| 本人と全体管理者の変更を兼務先に反映し、IDと監査の閲覧範囲を保持する。 | — | [test_profile_edits_filter_directory_and_audit](../../../packages/backend/tests/test_member_profiles.py#L13) |
| 既存のメール招待・アカウント行のない利用者は、必須の氏名を初回保存できる。 | — | [test_legacy_profile_first_edit](../../../packages/backend/tests/test_member_profiles.py#L134) |
| Cognitoだけにある利用者は確認時のsubが一致し、かつ有効なときだけ管理者が編集できる。 | — | [test_managed_cognito_only_account_requires_matching_subject](../../../packages/backend/tests/test_member_profiles.py#L170) |
| ユーザー名と氏名のどちらかが欠落または空なら招待を拒否し、両方を指定したときだけ登録する。 | — | [test_invitation_requires_login_and_full_name](../../../packages/backend/tests/test_member_profiles.py#L196) |
| 移行時は public のスキーマ権限を変更せず、実行ロールに対象テーブルの権限を付与する | 既存の実行ロールだけを設定する<br>チャット用の読取ロールも設定する | [test_grants_public_tables_without_altering_the_schema](../../../packages/backend/tests/test_migrate.py#L21) |
| 標準構成の商品を実仕様・検証環境で公開し、再配備では掲載取り下げと既存商品の状態を保つ。 | — | [test_catalog_sample_is_installed_once](../../../packages/backend/tests/test_migrate.py#L57) |
| 月境界・環境・権限で分離し、偏った2万件を日別平均にせず母数とp95を返す。 | — | [test_monthly_latency](../../../packages/backend/tests/test_monthly_latency.py#L13) |
| 内部参照の連鎖とJSON Pointerのエスケープを解決し、パス順を保つ。 | — | [test_resolves_path_item_references_in_order](../../../packages/backend/tests/test_openapi.py#L7) |
| 解決できないパスと拡張項目を飛ばし、有効なパスを返す。 | 自分自身を参照している<br>参照先が存在しない<br>外部ドキュメントを参照している<br>パス項目が配列になっている | [test_skips_invalid_path_item_without_losing_valid_paths](../../../packages/backend/tests/test_openapi.py#L35) |
| 公開スキーマの操作、入力項目、成功応答を日本語で取得し、再取得しても内容が変わらない。 | — | [test_published_schema_uses_business_names](../../../packages/backend/tests/test_openapi.py#L41) |
| 提供者は購読者に仕様内の操作を設定でき、解除すると個別設定が一覧から消える。 | — | [test_subscriber_operation_policy_is_scoped_and_resettable](../../../packages/backend/tests/test_operation_policy.py#L6) |
| 公開範囲、委任判断、個人・プロジェクト別申請、部署・役職の自動承認を確認する | — | [test_delegation_search_and_personal_isolation](../../../packages/backend/tests/test_org_access.py#L41) |
| Cognitoグループの除外が有効で、ポータルで新設したプロジェクトへの招待も反映される | — | [test_invitation_respects_identity_source](../../../packages/backend/tests/test_org_access.py#L157) |
| 利用者には有効な所属先だけを返し、兼務の追加と所属解除を同じセッションに反映する | — | [test_workspace_project_visibility](../../../packages/backend/tests/test_org_access.py#L190) |
| 招待時の所属が名簿に残っても、現在のグループから外れたプロジェクトは返さない | — | [test_workspace_honors_current_groups](../../../packages/backend/tests/test_org_access.py#L218) |
| 部署に所属する利用者のうち、担当リーダーだけが管理対象のプロジェクトも参照できる | — | [test_workspace_department_lead_projects](../../../packages/backend/tests/test_org_access.py#L240) |
| 同じ所属でも本人の履歴を分離し、配下の監査・絞り込み・出力と権限解除を検証する。 | — | [test_access_log_scopes](../../../packages/backend/tests/test_org_access.py#L252) |
| 利用権と審査中申請を別環境に置き、プレビューの件数が保存時の終了範囲と一致する。 | — | [test_preview_listing_change](../../../packages/backend/tests/test_preflight.py#L15) |
| 共有スキーマの必須化と操作の削除が該当操作に表示され、再帰参照は終了する。 | — | [test_required_body_reference](../../../packages/backend/tests/test_preflight.py#L57) |
| 分岐と自己承認除外を実申請に照合し、試行が商品・利用申請・業務監査を書き換えないことを確認する。 | — | [test_trial_review_flow](../../../packages/backend/tests/test_preflight.py#L78) |
| 同じ参照のenum縮小は入力だけに警告し、応答の必須保証消失と成功応答削除も示す。 | — | [test_schema_contract_direction](../../../packages/backend/tests/test_preflight.py#L132) |
| 本体や項目の必須化、配列の型縮小、形式の廃止と解決不能な参照を別々に示す。 | — | [test_contract_review_for_changed_body_and_unresolved_inputs](../../../packages/backend/tests/test_preflight.py#L164) |
| 環境別の承認条件を守り、複数の承認を指定の順序で行う | — | [test_three_environments_and_ordered_reviews](../../../packages/backend/tests/test_product_offers.py#L11) |
| 公開仕様の履歴を保持し、保管に失敗した公開を確定しない | — | [test_publication_history_and_archive_failures](../../../packages/backend/tests/test_product_offers.py#L88) |
| 同じ内部参照を使う複数のOpenAPIパスで操作を解決できる | — | [test_internal_path_item_reference_is_invokable](../../../packages/backend/tests/test_product_offers.py#L144) |
| 審査・公開版・掲載の各書込後に例外があっても全表が元に戻り、同じ申請を一度だけ確定できる。 | 審査の監査行を書いた直後に失敗する。<br>新しい公開版を書いた直後に失敗する。<br>掲載状態と監査行を書いた直後に失敗する。 | [test_publication_transaction_can_retry_after_failure](../../../packages/backend/tests/test_product_offers.py#L171) |
| 公開仕様から同一コードを生成し、承認済み環境だけ在庫照会が成功する。 | — | [test_generated_product_client](../../../packages/backend/tests/test_product_sdk.py#L10) |
| 管理者が交代しても同じログインで権限が切り替わり、最後の一人は残る。 | — | [test_admin_role_handover](../../../packages/backend/tests/test_quint_administrators.py#L10) |
| 依存する全段階が揃うまでは合流できず、済んだ段階と条件対象外の段階は選択できない。 | — | [test_review_nodes_unit](../../../packages/backend/tests/test_quint_approval_flow.py#L33) |
| 本人・重複・早すぎる判断を拒否し、指定の担当が承認した段階だけを両APIに記録する。 | — | [test_parallel_review_integration](../../../packages/backend/tests/test_quint_approval_flow.py#L62) |
| 不正な依存や担当先を拒否し、該当段階がない公開申請を未掲載に保つ。 | — | [test_invalid_review_graph](../../../packages/backend/tests/test_quint_approval_flow.py#L173) |
| 条件対象外の中間段階を介しても先行承認を待ち、同一担当の二段階を別々の判断として扱う。 | — | [test_skipped_stage_keeps_its_predecessor](../../../packages/backend/tests/test_quint_approval_flow.py#L195) |
| 経路や画面の認可アクションを追加したときは要件由来の再生ケースを必須とする。 | — | [test_all_portal_actions_have_formal_cases](../../../packages/backend/tests/test_quint_cedar.py#L51) |
| 担当範囲、兼務と審査種別の全組合せでCedarの単体判定が形式仕様に一致する。 | — | [test_portal_permissions_unit](../../../packages/backend/tests/test_quint_cedar.py#L60) |
| 全経路の登録先、本人照会の画面集合、代表APIの応答を同じ権限行列に照合する。 | — | [test_portal_permissions_integration](../../../packages/backend/tests/test_quint_cedar.py#L162) |
| 呼び出し条件の全組合せでCedarが診断エラーなく形式仕様と同じ可否を返す。 | — | [test_invocation_permissions_unit](../../../packages/backend/tests/test_quint_cedar.py#L215) |
| 全32条件でDBから組み立てた判定をAuthorizer・HTTP応答・上流転送回数に照合する。 | — | [test_invocation_permissions_integration](../../../packages/backend/tests/test_quint_cedar.py#L236) |
| 入力例が不正な登録・更新を拒否し、正常な入力は読込形式によらずYAMLとして保存する。 | — | [test_definition_save](../../../packages/backend/tests/test_quint_definition.py#L17) |
| 削除や無効な移管の後は子部署を保持し、有効な移管を再送しても所属先は一つになる。 | — | [test_retirement_history](../../../packages/backend/tests/test_quint_governance.py#L13) |
| 同じ受付番号で再送しても一件に保ち、他人の回答を拒み管理者の回答を本人に表示する。 | — | [test_private_inquiry_history](../../../packages/backend/tests/test_quint_governance.py#L42) |
| 上限到達で一度通知し、次の呼び出しを拒否して新しい区間で再開する。 | — | [test_threshold_history](../../../packages/backend/tests/test_quint_governance.py#L108) |
| 監査の役割と呼出時の帰属に従い、本人画面と監査画面の詳細を照合する。 | — | [test_log_history](../../../packages/backend/tests/test_quint_governance.py#L142) |
| 受信者ごとの未読数と、同じ通知を再度開いたときの件数を照合する。 | — | [test_read_history](../../../packages/backend/tests/test_quint_governance.py#L192) |
| 一般利用者の所属付与、管理権限の変更、解除を本人の一覧から照合する。 | — | [test_membership_history](../../../packages/backend/tests/test_quint_governance.py#L220) |
| 本人と管理者が名前を更新し、第三者と旧版の書き込みが既存の値を変えない。 | — | [test_profile_history](../../../packages/backend/tests/test_quint_governance.py#L242) |
| 重複・改名の拒否と、削除後も元の識別名が予約されていることを確かめる。 | — | [test_reserved_name_history](../../../packages/backend/tests/test_quint_governance.py#L276) |
| 同期候補と本人確認結果を変え、既存氏名と保存した連絡先を各段階で読む。 | — | [test_directory_email_history](../../../packages/backend/tests/test_quint_governance.py#L304) |
| 退職前に発行した個人トークンで、削除後の再試行が転送されないことを確認する。 | — | [test_retired_token_history](../../../packages/backend/tests/test_quint_governance.py#L348) |
| 提供者・部署長・プロジェクト長だけが担当する利用権を一覧から取り消せる。 | — | [test_managed_grants](../../../packages/backend/tests/test_quint_grant_management.py#L19) |
| 一覧の表示後に個人の所属が解除された場合、以前の行を使った取消を拒否する。 | — | [test_membership_removed_after_listing](../../../packages/backend/tests/test_quint_grant_management.py#L95) |
| 所属照会の障害時は個人権限の開示と取消を保留し、提供者は同じ版で取り消せる。 | — | [test_directory_failure_during_personal_revocation](../../../packages/backend/tests/test_quint_grant_management.py#L136) |
| 利用権の操作列を再生し、取消や別環境では接続先への転送が起きない。 | — | [test_grant_history](../../../packages/backend/tests/test_quint_grants.py#L23) |
| 利用条件と部署・提供者の承認順を再生し、最終判断まで呼び出しを拒否する。 | — | [test_ordered_history](../../../packages/backend/tests/test_quint_grants.py#L90) |
| 名称変更では利用権を保持し、構造変更・削除では公開と既存の権利を終了する。 | — | [test_product_history](../../../packages/backend/tests/test_quint_grants.py#L138) |
| 所属属性が一致した場合の自動承認と、環境別の自動承認でも必要な規約同意を照合する。 | — | [test_automatic_decisions](../../../packages/backend/tests/test_quint_grants.py#L200) |
| アプリ・システムの交換条件を照合し、失効したシークレットや本人資格の過不足を拒否する。 | — | [test_exchange_contract](../../../packages/backend/tests/test_quint_grants.py#L239) |
| 部署の閲覧設定とリーダーの変更直後から、同じ利用者の照会結果が形式仕様と一致する。 | — | [test_department_interest_history](../../../packages/backend/tests/test_quint_interest.py#L12) |
| 未申請の閲覧者・複数閲覧・検索再取得を区別し、提供プロジェクトのリーダーだけに明細を返す。 | — | [test_product_interest](../../../packages/backend/tests/test_quint_interest.py#L42) |
| 全ページの有効利用者を数え、削除済み・無効・識別子のない利用者を除き、取得障害は503を返す。 | — | [test_interest_population_pages](../../../packages/backend/tests/test_quint_interest.py#L99) |
| 配布規則が識別子を観測しないことを検査し、全32条件で要求とCedarの両方向を照合する。 | — | [test_distributed_invocation_matches_requirement](../../../packages/backend/tests/test_quint_invocation_equivalence.py#L140) |
| 過剰許可・不足許可を反例付きで返し、識別子を参照する式を有限照合の範囲外として拒否する。 | — | [test_equivalence_rejects_overgrant_undergrant_and_unclassified_expression](../../../packages/backend/tests/test_quint_invocation_equivalence.py#L162) |
| 独立Python規則の全状態と実配布ポリシーを照合し、再現用の入力とハッシュを残す。 | — | [test_distributed_portal_matches_requirement](../../../packages/backend/tests/test_quint_invocation_equivalence.py#L217) |
| 許可の追加・拒否の優先・モデルで観測できない属性参照を識別する。 | — | [test_portal_equivalence_detects_changed_rule_and_unmodelled_inputs](../../../packages/backend/tests/test_quint_invocation_equivalence.py#L244) |
| 部署の配下で兼務する人のプロジェクトだけを表示し、設定・所属・リーダー権限の解除を反映する。 | — | [test_metadata_supervisor_visibility](../../../packages/backend/tests/test_quint_metadataview.py#L10) |
| 限定公開における提供元・所属・直接属性の各条件を照合する。 | — | [test_audience_policy](../../../packages/backend/tests/test_quint_policy.py#L19) |
| 認証情報と利用者の操作制限、世代、発行後の秒境界を照合する。 | — | [test_operation_policy](../../../packages/backend/tests/test_quint_policy.py#L44) |
| 本人、別人、共有キーとマシンの権利を区別し、停止・失効を即時反映する。 | — | [test_entitlement_policy](../../../packages/backend/tests/test_quint_policy.py#L74) |
| 最終承認で複数分類し、辞書変更後の再分類と手動指定を検索結果まで検証する。 | — | [test_publication_tag_search](../../../packages/backend/tests/test_quint_product_tags.py#L12) |
| 指定URLで公開と呼び出しを行い、内部IPへの名前解決に変わった場合は転送を止める。 | — | [test_public_destination](../../../packages/backend/tests/test_quint_public_targets.py#L14) |
| 最終承認の接続失敗で申請と版を保持し、再試行で一度だけ掲載する。 | — | [test_publication_review](../../../packages/backend/tests/test_quint_publication.py#L31) |
| 公開申請の却下・修正・取り下げは以前の申請を終了し、古い判断では公開できない。 | — | [test_publication_rejection_and_edits](../../../packages/backend/tests/test_quint_publication.py#L103) |
| 指名された利用者と提供プロジェクトのリーダーが順番に承認した場合だけ利用権を発行する。 | — | [test_named_and_project_usage_approvals](../../../packages/backend/tests/test_quint_publication.py#L136) |
| 外部登録の有効な利用者をメールから識別子に解決し、照会障害時は申請も条件変更も確定しない。 | — | [test_external_contact_is_resolved_to_stable_identity](../../../packages/backend/tests/test_quint_publication.py#L185) |
| 旧形式の申請の現在地を申請時の順番から復元し、却下・取り下げ・再申請を区別する。 | — | [test_existing_publication_progress](../../../packages/backend/tests/test_quint_publication.py#L229) |
| プロジェクトの二人が担当を引き継ぎ、本人だけが最新の段階を完了できる。 | — | [test_project_task_assignment](../../../packages/backend/tests/test_quint_task_assignment.py#L10) |
| 自分が手動で判断した段階だけを役割の異なる二人の完了履歴に返す。 | — | [test_personal_review_history](../../../packages/backend/tests/test_quint_task_reviews.py#L14) |
| 2プロジェクトの転送件数と再試行時期を照合し、拒否時に上流へ送らない。 | — | [test_shared_traffic_history](../../../packages/backend/tests/test_quint_upstream_quota.py#L22) |
| 独立したDB接続が同時予約しても同じ環境は2件だけ通り、別環境の枠は消費しない。 | — | [test_atomic_traffic_reservations](../../../packages/backend/tests/test_quint_upstream_quota.py#L79) |
| 共有枠で拒否した件は分単位枠を使わず、分単位枠で拒否した件も共有枠を使わない。 | — | [test_project_and_shared_limits_reserve_together](../../../packages/backend/tests/test_quint_upstream_quota.py#L106) |
| DB予約の競合や切断で分単位枠と通知を重複させず、コミット後に一度だけ転送する。 | 最初の競合だけを再試行する<br>再試行を使い切った場合は転送しない<br>接続エラーを再試行可能な競合として扱わない | [test_reservation_retry_preserves_limits](../../../packages/backend/tests/test_quint_upstream_quota.py#L171) |
| 旧版・新版の利用権と通知宛先を分離し、期限の瞬間から旧版だけの転送を止める。 | — | [test_version_migration_preserves_isolation](../../../packages/backend/tests/test_quint_versions.py#L70) |
| 版移行モデルの操作をHTTPで再生し、通知、版別利用権、転送、成功記録を各状態に照合する。 | — | [test_version_trace](../../../packages/backend/tests/test_quint_versions.py#L165) |
| 上流の307と転送前後の環境パスを識別し、個別パス・クエリ・資格情報を出力しない。 | — | [test_upstream_redirect_diagnostics](../../../packages/backend/tests/test_request_logs.py#L44) |
| HTTPの結果と原因から重要度を決め、対象APIと画面を安全に記録する。 | 正常に応答した呼び出しを記録する<br>権限不足の呼び出しを利用者起因に分類する<br>未処理例外をサーバー障害に分類する<br>保存仕様が壊れたときにデータ修正の手順を残す<br>入力値の型が違うときに利用者起因に分類する | [test_http_log](../../../packages/backend/tests/test_request_logs.py#L88) |
| 入口で拒否しても追跡IDを返し、未検証の利用者や画面を記録しない。 | — | [test_origin_denial](../../../packages/backend/tests/test_request_logs.py#L117) |
| 履歴の出力時にも記録時点の復旧手順を保ち、旧形式の行も読み出せる。 | — | [test_export_preserves_repair](../../../packages/backend/tests/test_request_logs.py#L130) |
| ポータル停止後のCognito障害では、操作した管理者と対象利用者を分けて復旧方法を記録する。 | — | [test_member_partial_deletion](../../../packages/backend/tests/test_request_logs.py#L148) |
| モデル呼び出しの失敗を元のAPI・画面・利用者に結び付け、質問本文を記録しない。 | — | [test_model_worker_error_has_request_context](../../../packages/backend/tests/test_request_logs.py#L202) |
| モデルが共通のJSON形式を使い、重み不一致時は復元作業を記録する。 | — | [test_packaged_model_reports_weight_repair](../../../packages/backend/tests/test_request_logs.py#L226) |
| リソースIDと件数を記録し、自由入力・資格情報・未定義パラメータと前回の実行情報を残さない。 | — | [test_trace_fields_and_parameter_privacy](../../../packages/backend/tests/test_request_logs.py#L267) |
| 管轄部署の変更前後に呼び出すと、各部署のリーダーは実行時点で配下にあった記録を取得できる。 | — | [test_department_audit_uses_hierarchy_at_call_time](../../../packages/backend/tests/test_required_audit_scope.py#L8) |
| 認証方式に応じた手順で期限付きトークンを発行し、利用後は対象の認証情報だけを失効させる。 | 本人の短期Bearerで承認済みAPI全体を呼べる<br>共有の短期Bearerを指定のAPIで利用できる<br>アプリと本人の資格で指定のAPIを利用できる<br>共有アプリで指定したメンバーが承認済み操作を利用できる<br>プロジェクトのリーダーがシステム認証を発行し、利用者のログインなしで交換できる | [test_issue_use_and_retire_credentials](../../../packages/backend/tests/test_required_credentials.py#L50) |
| 提供APIと利用プロジェクトの両方で有効期間を制限したとき、短い方の上限が発行条件に反映される。 | — | [test_choose_shortest_scope_limit](../../../packages/backend/tests/test_required_credentials.py#L111) |
| 発行条件に一致しない設定で認証情報を発行できず、既存の認証情報一覧を維持する。 | 有効期間後の時刻を更新開始に選べない<br>既に提供終了したAPIを対象として発行しない<br>APIに存在しない操作は選んで発行できない<br>プロジェクトに所属しない利用者を対象にしたアプリ設定を保存しない | [test_invalid_issuance_keeps_project_credentials](../../../packages/backend/tests/test_required_credentials.py#L165) |
| 短期Bearerをポータルで更新しても認証情報は増えず、指定のAPIと有効期間を維持する。 | — | [test_portal_bearer_refresh_and_scope_after_renewal](../../../packages/backend/tests/test_required_credentials.py#L198) |
| 新設プロジェクトのメンバーには本人が選べる認証情報と、承認待ちで空の対象API一覧を示す。 | — | [test_project_with_no_approvals_can_see_empty_options](../../../packages/backend/tests/test_required_credentials.py#L226) |
| 従来キーを複数発行し、一つを失効させても同じプロジェクトの別のキーで利用を続けられる。 | 共有キーでプロジェクトの承認済みAPI全体を選べる<br>本人限定キーで指定したAPIを選べる | [test_legacy_credential_inventory_and_independent_revocation](../../../packages/backend/tests/test_required_credentials.py#L268) |
| 提供者が対象APIの有効期間を縮めると、長すぎる発行条件を拒み、新しい上限以内の発行を許可する。 | — | [test_shortened_api_limit_requires_shorter_credential](../../../packages/backend/tests/test_required_credentials.py#L293) |
| 承認されたAPIを呼び出せた本人も、権利の取消後はトークンを更新してもそのAPIを実行できない。 | — | [test_revoked_grant_applies_to_refreshed_bearer](../../../packages/backend/tests/test_required_credentials.py#L317) |
| API Docsで本人のログインを短期Bearerに交換し、元の期限までは直前のトークンでも呼び出せる。 | 希望するトークン種別を省略して短期Bearerを取得する<br>アクセストークンを指定してOAuth交換したあとも直前のトークンを利用できる | [test_oauth_exchange_keeps_original_token_valid](../../../packages/backend/tests/test_required_credentials.py#L368) |
| 個人と共有の両方で認証情報を発行すると、共有のメンバーと本人がそれぞれの範囲を確認できる。 | — | [test_whole_project_and_individual_inventories](../../../packages/backend/tests/test_required_credentials.py#L418) |
| 組織で定めた上限を守って発行し、更新開始時刻は指定した有効期間の中に限定する。 | — | [test_shorter_project_cap_rejects_invalid_refresh](../../../packages/backend/tests/test_required_credentials.py#L448) |
| 後任のプロジェクトリーダーは共有システム認証のシークレットを更新し、同じ資格名で継続運用できる。 | — | [test_project_leader_takes_over_shared_system_credential](../../../packages/backend/tests/test_required_credentials.py#L475) |
| 削除済みまたは存在しない認証情報の操作を再試行しても、同じプロジェクトの有効なキーを維持する。 | — | [test_retired_key_and_missing_key_do_not_change_other_issuances](../../../packages/backend/tests/test_required_credentials.py#L530) |
| API Docsの交換フォームで未対応の方式や種別を指定したとき、短期トークンを発行しない。 | トークン交換以外の方式は入力エラーとして返す<br>交換元の種類にIDトークンを選んだフォームを拒否する<br>アクセストークン以外の応答種別を指定したフォームを拒否する | [test_oauth_exchange_form_accepts_only_documented_token_types](../../../packages/backend/tests/test_required_credentials.py#L572) |
| 短期Bearer方式には更新するクライアントシークレットがなく、本人はポータルからトークンを更新できる。 | — | [test_personal_bearer_has_no_client_secret_to_rotate](../../../packages/backend/tests/test_required_credentials.py#L598) |
| リーダーがシステム認証を失効させた後はシークレットを再発行できず、一覧でも失効状態を保つ。 | — | [test_project_system_credential_cannot_be_rotated_after_retirement](../../../packages/backend/tests/test_required_credentials.py#L615) |
| 同名のパス引数を操作ごとに和名化し、依存から受ける検索件数の範囲と既定値を保持する。 | — | [test_portal_schema_localizes_operation_and_parameter_by_context](../../../packages/backend/tests/test_required_design_contract.py#L43) |
| 和名を適用しても配列と辞書の返却型・共通モデル参照・必須フィールドは元の仕様と一致する。 | — | [test_localized_schema_preserves_arrays_maps_responses_and_required_fields](../../../packages/backend/tests/test_required_design_contract.py#L64) |
| 厳格な設計チェックは和名を取得できない定義の位置を開発者に報告する。 | 和名を取得できない操作にはHTTPメソッドとパスを示す<br>和名のない新規モデルにはモデル名を示す<br>新しい項目だけの和名が不足した場合はモデル名と項目名を示す | [test_strict_design_check_identifies_the_missing_name](../../../packages/backend/tests/test_required_design_contract.py#L115) |
| 操作に和名があっても、引数の和名がなければその引数を含めて生成エラーを報告する。 | — | [test_missing_query_label_identifies_the_route_and_parameter](../../../packages/backend/tests/test_required_design_contract.py#L122) |
| 通常のOpenAPI生成は和名のない外部スキーマや追加メタデータを保持し、既知の操作を利用できる。 | — | [test_normal_openapi_keeps_unlabelled_extensions_and_non_operation_metadata](../../../packages/backend/tests/test_required_design_contract.py#L136) |
| 同じルーターを異なる接頭辞で公開しても各経路の和名、クエリの制約と明示した説明を保持する。 | — | [test_routing_prefixes_preserve_parameter_context_and_explicit_descriptions](../../../packages/backend/tests/test_required_design_contract.py#L162) |
| ソースを参照できない外部ハンドラーでは手動の操作説明と経路共通パラメータを保持する。 | — | [test_external_callable_keeps_published_schema_and_common_path_parameters](../../../packages/backend/tests/test_required_design_contract.py#L187) |
| 公開対象外の補助ルートは設計に出さず、複数の公開先で同じ応答モデルの参照を維持する。 | — | [test_openapi_ignores_hidden_routes_and_preserves_model_refs_for_each_mount](../../../packages/backend/tests/test_required_design_contract.py#L216) |
| 部署と管轄プロジェクトの利用状況に外部名簿の全ページを反映し、退会者と所属解除者を除く。 | — | [test_usage_combines_cognito_pages_without_reviving_removed_members](../../../packages/backend/tests/test_required_directory_usage.py#L14) |
| 部署の実績では直接付与した役職を保持し、他部署の利用者や存在しないグループを含めない。 | — | [test_department_usage_preserves_assigned_roles_and_excludes_other_projects](../../../packages/backend/tests/test_required_directory_usage.py#L78) |
| プロジェクトを移管すると移管先の実績に所属と役職を引き継ぎ、廃止した元の実績は開けない。 | — | [test_transferred_project_reports_only_its_current_membership](../../../packages/backend/tests/test_required_directory_usage.py#L134) |
| 従来のプロジェクト所属を実績画面に表示し、退会済みデモ利用者を標準の所属から復活させない。 | — | [test_local_directory_keeps_legacy_members_but_excludes_deleted_demo_accounts](../../../packages/backend/tests/test_required_directory_usage.py#L176) |
| 既定プロジェクトの移管後も旧グループや旧形式の所属から廃止したプロジェクトを再表示しない。 | — | [test_retired_configured_project_stays_hidden_with_stale_local_memberships](../../../packages/backend/tests/test_required_directory_usage.py#L195) |
| 外部名簿の続きがあるとき、公開カーソルで次ページに進み、各人のメールと識別子を保持する。 | — | [test_external_directory_pagination](../../../packages/backend/tests/test_required_member_directory.py#L42) |
| Cognitoで招待を受け付けた対象者のプロフィールを保存し、退会時も同じアカウントを操作する。 | 招待した利用者の氏名とメールアドレスを取得できる<br>提供者として招待した人も同じ名簿で退会できる | [test_external_invitation_and_retirement](../../../packages/backend/tests/test_required_member_directory.py#L92) |
| Cognitoで既存のメールアドレスを再招待すると競合を通知し、既存アカウントを削除しない。 | — | [test_duplicate_external_invitation_preserves_original_member](../../../packages/backend/tests/test_required_member_directory.py#L129) |
| 外部名簿が一時的に利用できなければ一覧APIはサービス障害を返し、復旧後に同じページを読める。 | — | [test_directory_temporarily_unavailable](../../../packages/backend/tests/test_required_member_directory.py#L149) |
| 招待先の役割を付与できなければ作成途中のアカウントを取り消し、同じ人を改めて招待できる。 | — | [test_failed_group_assignment_cleans_up_new_invitation](../../../packages/backend/tests/test_required_member_directory.py#L165) |
| Cognitoで登録した人を部署に所属させると、その識別子・ログイン名・役職で名簿を更新できる。 | — | [test_external_directory_source_for_membership](../../../packages/backend/tests/test_required_member_directory.py#L188) |
| 名簿に該当する利用者がいない場合は、組織への所属を作成しない。 | — | [test_unknown_cognito_member_cannot_be_assigned](../../../packages/backend/tests/test_required_member_directory.py#L230) |
| 外部名簿から退会済みの利用者を再編集したとき、対象者が見つからないことを管理者へ返す。 | — | [test_external_member_disappears_before_profile_edit](../../../packages/backend/tests/test_required_member_directory.py#L249) |
| 招待先のアカウントをまだ作成できなかった場合、復旧後に同じ内容で招待を完了できる。 | — | [test_account_creation_outage_can_be_retried](../../../packages/backend/tests/test_required_member_directory.py#L275) |
| 退会した人と同じメールで別の利用者が登録されても、以前の氏名や表示名を引き継がない。 | — | [test_external_and_locally_retired_members_listed_by_subject](../../../packages/backend/tests/test_required_member_directory.py#L296) |
| 外部名簿の退会処理後は、その利用者を組織の有効な所属として表示しない。 | — | [test_removed_cognito_group_member_stays_retired](../../../packages/backend/tests/test_required_member_directory.py#L328) |
| 外部名簿との通信・流量制限で一覧が取れない場合は、一時障害を示し、復旧後に再取得できる。 | 外部名簿の一時的な流量制限を503で返す<br>名簿サービスへの接続が途切れても同じページを再取得できる | [test_external_list_recovers_from_transient_errors](../../../packages/backend/tests/test_required_member_directory.py#L373) |
| 外部名簿で無効になった利用者を所属に追加しようとしても、有効な所属を作成しない。 | — | [test_disabled_external_user_is_not_assignable](../../../packages/backend/tests/test_required_member_directory.py#L397) |
| 再利用されたログイン名の現在の識別子が異なる場合、以前の会員としてプロフィールを変更しない。 | — | [test_external_username_lookup_keeps_distinct_subjects](../../../packages/backend/tests/test_required_member_directory.py#L420) |
| ポータルで新設したプロジェクトへ招待すると、外部グループの設定がなくても所属が作られる。 | — | [test_invitation_to_portal_project_without_external_group](../../../packages/backend/tests/test_required_member_directory.py#L448) |
| 外部のアカウントが消えた後に退会操作を繰り返しても、ポータルの会員資格は復活しない。 | — | [test_retirement_retry_after_remote_account_has_gone](../../../packages/backend/tests/test_required_member_directory.py#L474) |
| 以前の人と同じログイン名に別の識別子が割り当てられた場合、退会操作で後任を削除しない。 | — | [test_retirement_does_not_delete_replacement_username](../../../packages/backend/tests/test_required_member_directory.py#L517) |
| Cognito名簿から選んだ外部登録の利用者も、管理者が識別子とログイン名を照合して退会させられる。 | — | [test_external_only_member_can_retire](../../../packages/backend/tests/test_required_member_directory.py#L543) |
| 招待画面を開いてから対象プロジェクトが廃止されたとき、外部名簿に宛先だけの人を残さない。 | — | [test_invitation_with_unavailable_project_does_not_create_external_account](../../../packages/backend/tests/test_required_member_directory.py#L563) |
| 招待のロール付与と後片付けがともに失敗したら、復旧対象を運用担当者がログから確認できる。 | — | [test_incomplete_external_invitation_reports_required_recovery](../../../packages/backend/tests/test_required_member_directory.py#L584) |
| 既存の管理者を全ページから引き継ぎ、同じメールでも識別子が異なる利用者には付与しない。 | — | [test_external_admin_handover](../../../packages/backend/tests/test_required_member_directory.py#L616) |
| 同じ所属先の二人が通知を受け、一人が複数回開いても既読件数は本人の一件分だけ変わる。 | — | [test_independent_notification_counts](../../../packages/backend/tests/test_required_messages.py#L10) |
| 問い合わせを同じ受付番号で再送すると一件だけ残り、運営の回答は本人の履歴に反映される。 | 本文と回答が最短の二文字でも同じ受付に記録される<br>本文と回答が各二千文字でも全文を保持する | [test_retry_and_reply_in_inquiry_history](../../../packages/backend/tests/test_required_messages.py#L70) |
| 短すぎる問い合わせを訂正すると、元の受付番号で送信し直せる。 | — | [test_invalid_inquiry_does_not_consume_receipt](../../../packages/backend/tests/test_required_messages.py#L97) |
| 異なる質問を同じ受付番号に送っても元の質問を保持し、運営はその受付に回答できる。 | — | [test_receipt_reuse_and_answer_retry](../../../packages/backend/tests/test_required_messages.py#L111) |
| 二人が別々に相談すると各自の履歴には本人の受付だけが載り、管理者は双方を確認できる。 | — | [test_inquiry_history_separates_requesters](../../../packages/backend/tests/test_required_messages.py#L136) |
| 受付の確認が回答後になった場合も、同じ本文の再送は既存の回答を保持する。 | — | [test_response_retry_after_an_inquiry_has_been_answered](../../../packages/backend/tests/test_required_messages.py#L158) |
| 空白だけの問い合わせ・回答は本文として受理せず、利用者が本文を書き直すまでは履歴を変えない。 | — | [test_blank_question_and_reply_leave_history_unchanged](../../../packages/backend/tests/test_required_messages.py#L183) |
| 提供者が申請元のプロジェクトに連絡すると、利用者は対象プロジェクトと提供者を確認して既読にできる。 | — | [test_provider_notifies_an_applicant_project](../../../packages/backend/tests/test_required_messages.py#L201) |
| 同じ時刻の問い合わせも受付番号で順序を固定し、閲覧者ごとに各列のページを独立して取得する。 | — | [test_inquiry_board_pages](../../../packages/backend/tests/test_required_messages.py#L224) |
| 新しい完了履歴に埋もれた確認待ちを本人の初期ページに表示し、状態ごとの件数と順序を保つ。 | — | [test_confirmation_pages](../../../packages/backend/tests/test_required_messages.py#L277) |
| 兼務する任意属性の値を追加・訂正・解除しても既存のプロジェクトと部署の権限を保つ。 | — | [test_metadata_assignments_can_be_corrected_without_adding_projects](../../../packages/backend/tests/test_required_metadata.py#L30) |
| 任意属性の名称を公開しても所属名簿を開示せず、値のリーダーは配下の名簿のみを確認できる。 | — | [test_public_value_names_do_not_expose_rosters_and_leader_scope_stays_in_tree](../../../packages/backend/tests/test_required_metadata.py#L76) |
| 分類値の名称が公開されていても一般利用者は定義・値・所属権限を変更できない。 | 非管理者による項目の公開設定と表示名変更を拒否する<br>非管理者による新しい分類値の作成を拒否する<br>非管理者による自身への分類値のリーダー付与を拒否する | [test_non_admin_cannot_change_metadata_definition_or_grant_roles](../../../packages/backend/tests/test_required_metadata.py#L137) |
| 公開名を持つ値を商品の対象にすると、下位の値だけを持つ人には見えず直接の所属変更が反映される。 | — | [test_public_metadata_restricts_catalog_to_direct_value_members](../../../packages/backend/tests/test_required_metadata.py#L151) |
| 別項目の値への移管を拒否し、元項目の所属・役割とプロジェクト権限を維持する。 | — | [test_metadata_hierarchy_cannot_move_members_into_a_different_attribute](../../../packages/backend/tests/test_required_metadata.py#L202) |
| 未定義の項目、他項目の親、循環する親を拒否し、既存の分類値と所属を維持する。 | — | [test_invalid_attribute_hierarchy_leaves_existing_values_and_roles_intact](../../../packages/backend/tests/test_required_metadata.py#L225) |
| 利用者が所属する分類値の削除を拒否し、所属を解除した後はその値だけを削除できる。 | — | [test_value_in_use_must_be_released_before_removal](../../../packages/backend/tests/test_required_metadata.py#L246) |
| 属性のキーや表示名が公開された制約の範囲外なら入力エラーとなり項目一覧に追加しない。 | 公開契約の形式に合わない項目キーを拒否する<br>63文字を超えるキーを拒否する<br>空の表示名で属性を作成しない<br>120文字を超える表示名を拒否する | [test_invalid_metadata_keys_and_labels_are_not_registered](../../../packages/backend/tests/test_required_metadata.py#L282) |
| 利用中の値の名称を訂正しても識別子と所属を維持し、別項目への付け替えを拒否する。 | — | [test_attribute_value_identity_survives_rename_and_cannot_be_retyped](../../../packages/backend/tests/test_required_metadata.py#L292) |
| デモのOpenAPIは利用者招待の操作と入力項目を公開設計書と同じ和名で説明する。 | — | [test_demo_openapi_has_japanese_operation_and_input_labels](../../../packages/backend/tests/test_required_openapi_labels.py#L4) |
| 招待時の氏名・表示名は所属一覧に載り、管理者による変更と退会は対象者に反映される。 | 利用者として招待して会員一覧に反映する<br>提供者として招待して会員一覧に反映する | [test_invitation_profile_and_retirement](../../../packages/backend/tests/test_required_people.py#L23) |
| 本人のプロフィール変更が古い編集画面から失われず、氏名の削除を拒否し、表示名だけをクリアできる。 | — | [test_self_edit_conflict_and_clear](../../../packages/backend/tests/test_required_people.py#L82) |
| 自動承認の環境でも規約と必須の回答を確認し、受理した同意と回答を申請に保存する。 | — | [test_automatic_offer_requires_terms_and_registered_answer](../../../packages/backend/tests/test_required_products.py#L34) |
| 却下または取り下げの理由を本人が確認でき、同じ商品と環境に再申請できる。 | 提供者がプロジェクトの申請を却下すると理由が残り再申請できる<br>申請者が本人の申請を取り下げると理由が残り再申請できる | [test_request_decision_and_reapplication](../../../packages/backend/tests/test_required_products.py#L95) |
| 操作の追加・変更・削除を含む仕様を再公開すると、利用者は版ごとの説明と差分を読める。 | — | [test_spec_revision_and_release_history](../../../packages/backend/tests/test_required_products.py#L129) |
| 利用中のプロジェクトを移管すると、利用者の所属、商品の公開範囲、利用権と監視設定を引き継ぐ。 | — | [test_project_transfer_with_established_usage](../../../packages/backend/tests/test_required_products.py#L156) |
| 部署リーダーの判断だけでは承認は終わらず、提供者の最終承認で両者の理由を確認できる。 | 所属部署の上位リーダーから提供者へ回す<br>指定部署のリーダーから提供者へ回す | [test_two_stage_review](../../../packages/backend/tests/test_required_products.py#L248) |
| 限定商品のカタログは子部署の所属を反映し、所属変更後も現在の公開範囲で検索結果を返す。 | — | [test_visible_catalog_moves_with_department_membership](../../../packages/backend/tests/test_required_products.py#L309) |
| 提供者が新規受付を停止しても利用権を維持し、再掲載後は別のプロジェクトから新しく申請できる。 | — | [test_provider_stops_and_reopens_new_applications](../../../packages/backend/tests/test_required_products.py#L350) |
| 提供者が商品名を変更した後、古い版番号で削除しても新しい商品と利用者向けの掲載を保持する。 | — | [test_revision_conflict_does_not_remove_published_product](../../../packages/backend/tests/test_required_products.py#L398) |
| 限定公開と自動承認に使う部署を移管しても、移管した配下の人は商品を見つけて申請できる。 | — | [test_department_transfer_preserves_visibility_and_auto_approval](../../../packages/backend/tests/test_required_products.py#L422) |
| 同じ商品の利用申請が両方のプロジェクトにある場合、移管競合は承認結果や理由を上書きしない。 | — | [test_overlapping_project_grants_do_not_overwrite_decisions](../../../packages/backend/tests/test_required_products.py#L469) |
| 提供プロジェクトの組織を移管しても既存商品の公開名と提供の責任を後継組織から確認できる。 | — | [test_existing_api_settings_survive_project_transfer](../../../packages/backend/tests/test_required_products.py#L527) |
| 対応対象外のOpenAPI形式を登録しようとしても、公開カタログに不完全な商品は追加されない。 | — | [test_product_with_unsupported_contract_stays_out_of_catalog](../../../packages/backend/tests/test_required_products.py#L553) |
| 利用条件の表示後に規約を更新した場合、古い版への同意では申請を受け付けず、新版への同意を保存する。 | — | [test_updated_terms_require_fresh_consent](../../../packages/backend/tests/test_required_products.py#L567) |
| チームに所属していない利用者も個人ワークスペースで申請し、本人用の認証情報で承認された商品を呼べる。 | — | [test_personal_workspace_solicits_and_uses_a_single_api](../../../packages/backend/tests/test_required_products.py#L601) |
| 提供者が役職を自動承認条件にすると、申請者の実際の所属上の役職に応じて審査結果が変わる。 | 役職が指定条件に一致しなければ提供者の判断を待つ<br>所属の役職が指定条件に一致すれば自動承認する | [test_title_based_auto_approval](../../../packages/backend/tests/test_required_products.py#L664) |
| プロジェクト内で本人限定の承認を得た人は、チームの承認がなくても本人限定キーで利用できる。 | — | [test_personal_approval_as_shared_project_member](../../../packages/backend/tests/test_required_products.py#L703) |
| 部署の有効期間上限をプロジェクトが継承し、個別上限を消すと上位の値に戻る。 | — | [test_lifetime_inheritance_and_reset](../../../packages/backend/tests/test_required_usage_settings.py#L8) |
| 提供者が一部の操作、全解除、継承を順に設定すると、商品詳細で本人に示す操作も切り替わる。 | — | [test_provider_changes_and_clears_individual_operations](../../../packages/backend/tests/test_required_usage_settings.py#L45) |
| 到達時に一回だけ通知し、上限を変更すると次の呼び出しを新しい件数として集計する。 | 通知のみなら上限到達後も呼び出せて、通知は一回に限られる<br>停止ありなら上限到達の次の呼び出しを止め、設定の更新で再開する | [test_alert_threshold_and_counter_reset](../../../packages/backend/tests/test_required_usage_settings.py#L87) |
| プロジェクトの管轄が変わると、後継部署の短い上限が発行候補に反映される。 | — | [test_inherited_limit_after_department_reorganization](../../../packages/backend/tests/test_required_usage_settings.py#L133) |
| 担当リーダーが部署を停止すると配下の呼び出しも止まり、再開後は同じ認証情報で利用を続けられる。 | — | [test_project_pause_and_resume_preserves_active_key](../../../packages/backend/tests/test_required_usage_settings.py#L165) |
| 上位部署とプロジェクトを兼務してから片方を外しても、残る所属の役職と管理権限を保持する。 | — | [test_direct_and_concurrent_memberships](../../../packages/backend/tests/test_required_workspace.py#L32) |
| 新しい組織を改名し、リーダーが停止・再開すると、一覧から各時点の状態を確認できる。 | プロジェクトの停止と再開を一覧に反映する<br>部署の停止と再開を一覧に反映する | [test_unit_lifecycle](../../../packages/backend/tests/test_required_workspace.py#L80) |
| 所属のある組織は同種の移管先に統合でき、旧組織は一覧から消える。 | プロジェクトの所属を移管先に引き継ぐ<br>部署の所属と配下の組織を移管先に引き継ぐ | [test_transfer_of_affiliated_unit](../../../packages/backend/tests/test_required_workspace.py#L113) |
| 利用を開始する前に空の組織を廃止すると、組織一覧に表示されなくなる。 | — | [test_empty_unit_can_be_removed](../../../packages/backend/tests/test_required_workspace.py#L139) |
| 子部署とプロジェクトが残る部署は削除できず、移管後は両方の親が移管先に変わる。 | — | [test_in_use_department_requires_transfer](../../../packages/backend/tests/test_required_workspace.py#L150) |
| 移管先が使えない場合は変更を拒み、元の組織、親子関係、所属をすべて保持する。 | 移管元自身を指定しても組織を消さない<br>子孫の部署を移管先にして階層を循環させない<br>部署の後継にプロジェクトを指定した場合に部署の所属を維持する<br>未登録の移管先へ組織や所属を移さない | [test_invalid_transfer_preserves_directory](../../../packages/backend/tests/test_required_workspace.py#L196) |
| 重複した所属で移管が競合した場合は、両プロジェクトの既存の所属を保持する。 | — | [test_conflicting_transfer_keeps_both_projects](../../../packages/backend/tests/test_required_workspace.py#L213) |
| 親を変更できないとき、既存の部署名と親子関係は維持される。 | 部署自身を親にする編集を拒否する<br>子部署を親にする編集を拒否する<br>プロジェクトを部署の親にする編集を拒否する<br>存在しない部署への付け替えを拒否する | [test_invalid_parent_keeps_hierarchy](../../../packages/backend/tests/test_required_workspace.py#L269) |
| 所属先が既に廃止された場合は新しい所属を作らず、既存の所属を維持する。 | — | [test_missing_membership_target](../../../packages/backend/tests/test_required_workspace.py#L289) |
| 移管元で既に解除した所属があっても、後継部署で現在有効な役職とリーダー設定は保持される。 | — | [test_department_transfer_preserves_successor_leadership](../../../packages/backend/tests/test_required_workspace.py#L306) |
| 移管済みの旧組織を再度指定しても、後継組織に引き継いだ所属を二重に移管しない。 | — | [test_repeated_transfer_keeps_successor_membership](../../../packages/backend/tests/test_required_workspace.py#L333) |
| 二つのプロジェクトに別々の有効期間上限があるとき、移管競合によってどちらの設定も失われない。 | — | [test_transfer_conflicting_token_lifetime_settings](../../../packages/backend/tests/test_required_workspace.py#L358) |
| 移管元に属する承認者・分岐条件・残りの段階だけを移し、別部署と任意属性を維持する。 | — | [test_unit_transfer_preserves_review_branches_and_other_units](../../../packages/backend/tests/test_required_workspace.py#L376) |
| 旧版の出品を同じIDで更新し、再実行後も承認済みの商品がSQLiteの配送状況を返す。 | — | [test_seed_replaces_old_contract_and_calls_product](../../../packages/backend/tests/test_sample_catalog.py#L7) |
| 語句・意味の両方で業務APIを検索し、同義語を含めて順位付けする | — | [test_hybrid_retrieval](../../../packages/backend/tests/test_search_rank.py#L19) |
| 閲覧可能なOpenAPIタグの説明だけを意味検索に使う | — | [test_visible_openapi_tags_supply_custom_meaning](../../../packages/backend/tests/test_search_rank.py#L36) |
| 同じリンクを本人と担当者が開け、第三者と存在しないキーには同じ404を返す。 | — | [test_shared_task_visibility](../../../packages/backend/tests/test_task_links.py#L8) |
| 再申請の同じ段階を別キーで開き、以前のリンクでは本人が確定した判断だけを表示する。 | プロジェクトの申請を再提出する。<br>個人の申請を再提出する。 | [test_shared_review_lifecycle](../../../packages/backend/tests/test_task_links.py#L33) |
| 管理者だけが空の部署を子から削除でき、廃止した識別子は再作成できない。 | — | [test_unit_retirement](../../../packages/backend/tests/test_unit_lifecycle.py#L6) |
| 提供・利用を既存プロジェクトへ移管し、公開状態・旧URLと新URLでの認証済み呼び出しを確認する。 | — | [test_project_transfer](../../../packages/backend/tests/test_unit_lifecycle.py#L26) |
| 任意属性は所属単位で閲覧でき、グループのリーダーや役職を業務権限に引き継がない。 | — | [test_metadata_groups_and_visibility](../../../packages/backend/tests/test_user_metadata.py#L6) |
| 限定公開の任意属性条件を移管時に引き継ぎ、所属を解除すると閲覧できなくなる。 | — | [test_metadata_audience_and_transfer](../../../packages/backend/tests/test_user_metadata.py#L65) |
| 任意項目のリーダーを指定でき、非公開の親や無関係なメンバーの兼務先を開示しない。 | — | [test_configurable_visibility_fields](../../../packages/backend/tests/test_user_metadata.py#L107) |

### フロントエンド（337項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| 過去分の推定時刻と実測時刻を区別し、質問には選んだ記録の結果と識別子で答える。 | — | [test_detail_timestamps_and_answers](../../../packages/frontend/tests/test_access_log_detail.py#L33) |
| 共有用URLから記号を含む元のIDと閲覧範囲を復元し、1件だけを読み込む。 | — | [test_detail_link_preserves_scope_and_id](../../../packages/frontend/tests/test_access_log_detail.py#L50) |
| 次ページ確認用の21件目を表に出さず、最終ページで次への案内を消す。 | — | [test_log_page_shows_only_requested_rows](../../../packages/frontend/tests/test_access_log_detail.py#L64) |
| 前のページに戻る間に新しい呼び出しがあっても、検索期間を固定して同じ行を表示する。 | — | [test_paging_back_keeps_the_time_window](../../../packages/frontend/tests/test_access_log_detail.py#L96) |
| ログ取得に失敗したときも認証ヘッダーを送り、ダウンロードを中止して理由を表示する。 | — | [test_failed_log_download_reports_error](../../../packages/frontend/tests/test_access_log_download.py#L13) |
| 承認済みの申請だけを候補にし、失効した商品の直接指定では仕様を取得しない。 | — | [test_console_reads_only_approved_spec](../../../packages/frontend/tests/test_api_client.py#L15) |
| 本人に許可された操作と承認環境を選べ、操作制限のある委任認証は候補から外れる。 | — | [test_only_allowed_operations_and_environments](../../../packages/frontend/tests/test_api_client.py#L36) |
| ログインだけの実行を拒否し、選択した委任認証でOAuth交換した短期トークンを送る。 | — | [test_identity_and_delegated_token](../../../packages/frontend/tests/test_api_client.py#L67) |
| 承認済み環境だけを表示し、同時実行でも同じ商品の個人認証情報を再利用する。 | — | [test_trial_uses_approved_environments_and_reuses_personal_credential](../../../packages/frontend/tests/test_api_client.py#L97) |
| URL直接指定では入力したヘッダーと本文だけを使い、Cookieとリダイレクトを無効にする。 | — | [test_manual_request_uses_only_entered_headers](../../../packages/frontend/tests/test_api_client.py#L145) |
| 送信先やヘッダーの形式が不正な場合やGETに本文がある場合は送信前にエラーになる。 | — | [test_invalid_manual_requests_are_rejected](../../../packages/frontend/tests/test_api_client.py#L179) |
| 本人の有効な個人キーと利用可能な共有キーだけを候補にする。 | — | [test_manual_key_eligibility](../../../packages/frontend/tests/test_api_client.py#L191) |
| キーを選ぶと呼び出しURLと認証ヘッダーの重複を確認してから、選択したキーを交換する。 | — | [test_manual_key_checks_destination_before_exchange](../../../packages/frontend/tests/test_api_client.py#L210) |
| 従来キーは本人がログインしている場合だけキーIDと本人のトークンで送信する。 | — | [test_manual_legacy_key_uses_id](../../../packages/frontend/tests/test_api_client.py#L243) |
| 呼び出し先にAPI識別名を使い、既存商品で識別名が未設定ならUUIDを使う。 | — | [test_invocation_path_uses_product_slug](../../../packages/frontend/tests/test_components.py#L35) |
| チャットの候補と操作手順に、対応する商品・ガイドのリンクが付く。 | — | [test_chat_product_and_guide_are_linked](../../../packages/frontend/tests/test_components.py#L49) |
| 提供者の検索結果で一致したガイドを先頭に表示し、件数を読み上げる。 | — | [test_guide_results_render_matching_cards_only](../../../packages/frontend/tests/test_components.py#L76) |
| 登録された画面を権限で絞り、実在する入口・操作例・業務目的を掲載する。 | — | [test_guide_indexes_authorized_screens](../../../packages/frontend/tests/test_components.py#L95) |
| ガイドの条件をクリアすると全件に戻り、検索欄にフォーカスする。 | — | [test_guide_reset_restores_role_and_keyboard_focus](../../../packages/frontend/tests/test_components.py#L128) |
| ユーザー管理の手順は閲覧でき、管理画面へのボタンは管理者にだけ表示する。 | — | [test_guide_article_shows_admin_navigation_only_to_admins](../../../packages/frontend/tests/test_components.py#L165) |
| 全手順でサンプルデータから実画面の操作部品を描画し、画面例の内側だけを操作不能にする。 | — | [test_each_guide_renders_inert_example](../../../packages/frontend/tests/test_components.py#L198) |
| OpenAPIの型定義を参照し、クエリ入力欄に既定値の例を表示する。 | — | [test_operation_parameter_renders_openapi_default](../../../packages/frontend/tests/test_components.py#L229) |
| パスの予約文字をエンコードし、配列とオブジェクトを指定形式で送る。 | — | [test_operation_location_encodes_path_and_query_values](../../../packages/frontend/tests/test_components.py#L239) |
| 必須のクエリ入力が空なら、入力項目名を示して送信を止める。 | — | [test_operation_location_requires_mandatory_query](../../../packages/frontend/tests/test_components.py#L261) |
| 公開履歴の表に版番号・公開日・変更された操作を表示し、空の差分は省く。 | — | [test_publication_history_shows_release_changes](../../../packages/frontend/tests/test_components.py#L268) |
| ログインフォームに入力ラベルと自動入力の用途を示し、Enterで送信できる。 | — | [test_login_form_uses_native_labels_and_keyboard_submit](../../../packages/frontend/tests/test_components.py#L304) |
| 送信したURL・形式・本文をシェルで再現し、短期トークンは変数で参照する。 | — | [test_curl_reuses_request_without_exposing_token](../../../packages/frontend/tests/test_components.py#L328) |
| 条件を適用しても入力欄は折りたたみ、閉じた見出しには期間と絞り込み状態を表示する。 | — | [test_log_search_starts_collapsed_and_shows_active_conditions](../../../packages/frontend/tests/test_components.py#L358) |
| 参照先のJSONでキーと各値を色分けし、引用符・タグ文字・改行を含む原文を保持する。 | — | [test_schema_block_preserves_json_tokens](../../../packages/frontend/tests/test_components.py#L374) |
| 公開申請、編集画面への移動、削除、申請取り下げを実際の管理ボタンで区別する。 | — | [test_publication_button_intents](../../../packages/frontend/tests/test_components.py#L402) |
| 日本語変換中は確定せず、代表語の候補、重複排除、未登録語の拒否、削除を確認する。 | — | [test_tag_picker_respects_input_and_policy](../../../packages/frontend/tests/test_components.py#L423) |
| 現在の入力だけを分類し、手入力・重複・20件の上限を尊重してフォームに追加する。 | — | [test_generate_tags_before_save](../../../packages/frontend/tests/test_components.py#L478) |
| 停止中のAPIでも仕様だけを閲覧でき、未対応メソッドや模擬応答例なしを識別できる。 | — | [test_published_api_reference_distinguishes_example_and_suspension](../../../packages/frontend/tests/test_components.py#L541) |
| メトリクス取得が失敗しても件数とログを表示し、再読み込みで業務メニューのない利用状況が表示される。 | — | [test_dashboard_recovers_from_metrics_failure](../../../packages/frontend/tests/test_dashboard.py#L20) |
| 新しい入力を古い応答が上書きせず、検証済みのYAMLだけを対応する商品定義として再利用する。 | — | [test_definition_editor_uses_latest_input](../../../packages/frontend/tests/test_definition_editor.py#L12) |
| 選び直したYAMLの読込中は進捗を示し、過去のエラーを片付けて検証済みの本文を表示する。 | — | [test_reselect_yaml_replaces_invalid_upload](../../../packages/frontend/tests/test_definition_editor.py#L63) |
| 上限を超える貼り付けと保存直前の再編集を拒否し、別の内容の検証結果を登録に渡さない。 | — | [test_save_rechecks_changed_or_oversized_definition](../../../packages/frontend/tests/test_definition_editor.py#L117) |
| 検索中に欄を離れると、遅れて届いた結果は閉じた候補を上書きしない。 | — | [test_superseded_suggestions](../../../packages/frontend/tests/test_header_search.py#L10) |
| 両方の候補を上限まで表示し、API取得に失敗してもガイドの候補を開ける。 | — | [test_suggestions_show_ranked_links_and_handle_failure](../../../packages/frontend/tests/test_header_search.py#L32) |
| 権限別メニューの画面と追加属性を表記ゆれや別名で検索し、APIの応答前に開ける。 | — | [test_screen_shortcuts](../../../packages/frontend/tests/test_header_search.py#L66) |
| 短い入力と変換中は検索せず、上下キーで移動しEscapeや欄外への移動で候補を閉じる。 | — | [test_typing_and_keyboard_navigation](../../../packages/frontend/tests/test_header_search.py#L104) |
| 項目ごとの全条件でテキスト・選択・複数行入力の必須属性と先頭ラベルを照合する。 | — | [test_model_input_label](../../../packages/frontend/tests/test_input_labels.py#L23) |
| パスとクエリの必須指定を切り替え、列挙と自由入力の両方で実際の描画を確認する。 | — | [test_openapi_parameter_requirement](../../../packages/frontend/tests/test_input_labels.py#L48) |
| 登録済みの編集画面で、保存に必要な全入力とグループに見出しと必須指定が付く。 | — | [test_editor_required_labels](../../../packages/frontend/tests/test_input_labels.py#L75) |
| 応答を受け取れずに再送しても受付番号を再利用し、次の新規送信には別の番号を使う。 | — | [test_retry_reuses_pending_inquiry_id](../../../packages/frontend/tests/test_inquiry_form.py#L13) |
| 短すぎる本文と文字数の上限を超えた本文は運営へ送信しない。 | — | [test_invalid_question_is_not_submitted](../../../packages/frontend/tests/test_inquiry_form.py#L36) |
| 自分の履歴の2ページ目から送信すると、受付番号と先頭ページの新しい問い合わせが表示される。 | — | [test_inquiries_page_shows_receipt_and_latest_tickets](../../../packages/frontend/tests/test_inquiry_form.py#L49) |
| 直接開いた詳細でも、本文の最初に閲覧可能な一覧へのリンクが一つ表示される。 | — | [test_detail_list_return](../../../packages/frontend/tests/test_list_return.py#L12) |
| 同一商品の共有権と個人権を区別し、それぞれの識別子と版で取消を開始する。 | — | [test_managed_grant_rows](../../../packages/frontend/tests/test_managed_grants.py#L13) |
| 管理者と提供者の通知先には登録された名称を表示し、送信には識別子を使う。 | — | [test_notification_recipient_dropdown_uses_display_names](../../../packages/frontend/tests/test_notification_recipients.py#L11) |
| JSON Pointerを解決し、同名のパス共通パラメーターを操作側で上書きする | — | [test_operation_overrides_path_parameter_and_resolves_pointer](../../../packages/frontend/tests/test_openapi_fields.py#L9) |
| 管理権限の変更を取り消せ、本人の剥奪時はカタログへ、他人の変更時は最新の一覧に戻る。 | — | [test_admin_role_changes_respect_confirmation_and_actor](../../../packages/frontend/tests/test_portal_access_boundaries.py#L13) |
| 招待対象のメールアドレスと氏名を順に要求し、入力不足の招待を送信しない。 | — | [test_incomplete_invitation_is_never_submitted](../../../packages/frontend/tests/test_portal_access_boundaries.py#L43) |
| 利用目的を必須にし、個人用ワークスペースの権限をプロジェクト共有で申請できない。 | — | [test_personal_grant_cannot_be_requested_for_whole_project](../../../packages/frontend/tests/test_portal_access_boundaries.py#L60) |
| 理由なし・却下取消では送信せず、確定時に現在の承認段階と版を添えて詳細を更新する。 | — | [test_publication_review_only_submits_confirmed_stage](../../../packages/frontend/tests/test_portal_access_boundaries.py#L80) |
| パスワード再設定が必要なら再設定画面へ進み、認証アプリ確認後の通信失敗ではコードを再使用しない。 | — | [test_login_recovers_after_password_reset_and_mfa_completion_failure](../../../packages/frontend/tests/test_portal_access_boundaries.py#L107) |
| 編集破棄を取り消すとログインを保持し、確定時はCookie終了後にホスト型ログアウトへ遷移する。 | — | [test_logout_cancellation_and_hosted_signout](../../../packages/frontend/tests/test_portal_access_boundaries.py#L142) |
| 承認済み商品がない場合、停止中の場合、許可された操作がない場合、選択が失効した場合に実行欄を出さない。 | — | [test_console_hides_execution_for_ineligible_operations](../../../packages/frontend/tests/test_portal_access_boundaries.py#L169) |
| 共有先に本人が含まれるキーだけを候補にし、同じ環境の承認が重複しても一件だけ表示する。 | — | [test_binding_list_filters_users_and_deduplicates_grants](../../../packages/frontend/tests/test_portal_access_boundaries.py#L199) |
| 同じ商品の別環境や失効済みの権限を履歴から除き、承認中の商品と手入力の履歴を復元できる。 | — | [test_history_rechecks_current_project_and_environment](../../../packages/frontend/tests/test_portal_access_boundaries.py#L218) |
| 消えたキーを選んだ場合は送信を止め、履歴の同意に応じクエリと本文だけを保存し、長い応答の表示を制限する。 | — | [test_manual_key_and_request_history_consent](../../../packages/frontend/tests/test_portal_access_boundaries.py#L266) |
| 配列パスを展開し、送信対象外のヘッダーと省略可能な値を除外し、未定義や非対応のパスを送信前に拒否する。 | — | [test_openapi_execution_keeps_declared_parameter_shape](../../../packages/frontend/tests/test_portal_access_boundaries.py#L317) |
| 有効な応答スキーマだけを表示し、真偽形式では無制限と禁止を区別する。 | — | [test_openapi_response_media_skips_empty_definitions](../../../packages/frontend/tests/test_portal_access_boundaries.py#L334) |
| 初回パスワードの変更から認証アプリ登録まで、各応答のセッションを次の処理に渡す。 | — | [test_invitation_and_totp_setup](../../../packages/frontend/tests/test_portal_login.py#L19) |
| 登録済みの利用者は確認コードを間違えても同じ画面で再入力できる。 | — | [test_returning_user_retries_mfa](../../../packages/frontend/tests/test_portal_login.py#L71) |
| 再設定コードを受け取った利用者は新しいパスワードを設定してログイン画面に戻れる。 | — | [test_reset_returns_to_signin](../../../packages/frontend/tests/test_portal_login.py#L96) |
| パスワードは認証サービスへのPOST本文だけで送信し、エラーは日本語で表示する。 | — | [test_credentials_sent_to_identity_service](../../../packages/frontend/tests/test_portal_login.py#L117) |
| PKCEのstateと検証値を一度だけ使い、画面セッションの発行に成功した場合だけログインを保存する。 | 認可コードを交換しCookieと対になる画面トークンだけを保存する。<br>別のログイン試行のstateを拒否する。<br>PKCEの検証値を失った場合は交換しない。<br>更新資格のない応答から画面セッションを作らない。<br>画面セッションの発行が拒否されたらログインを成立させない。 | [test_pkce_browser_session](../../../packages/frontend/tests/test_portal_login.py#L194) |
| 複数の検証エラーを元の欄と制約値に対応させ、認証情報は保持する。 | — | [test_validation_response_preserves_fields](../../../packages/frontend/tests/test_portal_usability.py#L13) |
| 再認証、権限不足、業務上の拒否、応答形式の異常を区別する。 | — | [test_session_and_general_errors](../../../packages/frontend/tests/test_portal_usability.py#L43) |
| 編集・一度表示するキーを保護し、離脱を許可したときだけ別画面を読む。 | — | [test_leave_confirmation_and_browser_back](../../../packages/frontend/tests/test_portal_usability.py#L72) |
| 共有URLの条件を復元し、負数・全角数字・過大な桁数のページは先頭に戻す。 | — | [test_shared_catalog_url_and_page_limits](../../../packages/frontend/tests/test_portal_usability.py#L105) |
| 明示例の優先順位と、オブジェクト・配列・数値・列挙・再帰スキーマの例を確かめる。 | — | [test_body_samples_follow_openapi](../../../packages/frontend/tests/test_portal_usability.py#L130) |
| 再描画では欄のエラーを保持し、セッション切れの下書きは元の利用者だけに戻す。 | — | [test_refresh_keeps_only_same_user_draft](../../../packages/frontend/tests/test_portal_usability.py#L162) |
| 更新後の一覧ではダウンロードを続け、移動前の画面に属する操作は理由を表示して終了する。 | — | [test_queue_keeps_download_on_same_screen](../../../packages/frontend/tests/test_portal_usability.py#L207) |
| ナビと横断検索では端末幅に応じてメニューを閉じ、確認中はURLを変更しない。 | — | [test_navigation_restores_search_and_warns_on_secret](../../../packages/frontend/tests/test_portal_usability.py#L242) |
| 取り消した利用権を一覧バッジから除外し、提供一覧や検索0件では申請を読み込まない。 | — | [test_catalog_status_uses_only_active_requests](../../../packages/frontend/tests/test_portal_usability.py#L266) |
| 列挙値と選択前の空欄を描画し、数値のパス例も入力例として示す。 | — | [test_param_examples_and_enums](../../../packages/frontend/tests/test_portal_usability.py#L291) |
| 両端と近傍を残し、遠方の候補数は桁数に応じて増える。 | — | [test_graded_page_numbers](../../../packages/frontend/tests/test_portal_usability.py#L314) |
| 表のヘッダーと強調を構造化し、入力中のHTMLとリンクを実行可能な要素に変換しない。 | — | [test_description_uses_text_nodes](../../../packages/frontend/tests/test_product_description.py#L9) |
| 利用者には本人の編集欄を表示し、他者のプロフィールの読み込みと編集を制限する。 | — | [test_profile_reads_only_the_allowed_member](../../../packages/frontend/tests/test_profile_screen.py#L13) |
| プロフィール更新で読み込み時の版を送り、空に戻した表示名を解除する。 | — | [test_profile_save_preserves_revision_and_clears_blank_names](../../../packages/frontend/tests/test_profile_screen.py#L53) |
| 全画面で権限の兼務を含む各表示パターンを試し、拒否された画面のデータ取得を防ぐ。 | — | [test_quint_screen_navigation](../../../packages/frontend/tests/test_quint_screen_access.py#L14) |
| 送信中のログアウトや利用者交代で、他人の履歴や固定商品が現れない。 | — | [test_personal_history](../../../packages/frontend/tests/test_request_history.py#L12) |
| 固定済みの旧データと最近使った商品を分け、利用可能な商品のリンクだけを並べる。 | — | [test_recent_and_favorite_links](../../../packages/frontend/tests/test_request_history.py#L31) |
| 役割と業務を入力すると目的の画面に進む手順が候補に含まれる。 | 読み取り権限についての言い換えから提供APIの手順を探せる。<br>認証方式を指定すると利用者向けの発行手順を探せる。<br>ユーザー追加の操作から管理者向けの招待手順を探せる。 | [test_search_by_work_and_role](../../../packages/frontend/tests/test_required_guide.py#L85) |
| 該当する手順がないときは件数をゼロと示して再検索を案内する。 | — | [test_guide_search_no_match](../../../packages/frontend/tests/test_required_guide.py#L93) |
| ガイド一覧の各手順は操作後の確認方法と入力できない画面例を持ち、対象画面を案内する。 | — | [test_every_guide_has_an_inert_example_and_ordered_steps](../../../packages/frontend/tests/test_required_guide.py#L108) |
| 存在しない手順のリンクを開くと、記事が見つからないことが表示される。 | — | [test_missing_article_leads_back_to_the_index](../../../packages/frontend/tests/test_required_guide.py#L157) |
| 役割に合わせて日常操作と監査・管理の入口を表示する。 | 利用者には検索・申請とガイドの入口を示す。<br>提供者には出品と届いた利用申請の入口を示す。<br>管理者には利用者・組織管理と利用状況の入口を示す。<br>監査担当には監査履歴と利用状況の入口を示す。 | [test_role_navigation](../../../packages/frontend/tests/test_required_guide.py#L197) |
| 提供者のガイドでは誰でも見本を読め、担当者にだけ操作画面への入口を表示する。 | 提供者が出品ガイドを開けば、その場から提供APIの管理画面へ進める。<br>利用者も出品の見本を読めるが、担当外の管理操作には進めない。 | [test_provider_guide_keeps_its_sample_separate_from_the_real_management_screen](../../../packages/frontend/tests/test_required_guide.py#L231) |
| 起動時に配備されたAPIの入口と設定を読み込み、保存済みのログインがある場合に本人を取得する。 | 未ログインなら本人の情報を要求せずログイン設定を取得する。<br>既存のログインがあれば本人の情報を更新する。 | [test_start_loads_portal_configuration_and_restores_a_session](../../../packages/frontend/tests/test_required_guide_boot.py#L53) |
| 未読件数の更新でログイン中の利用者のベルに最新の件数を反映する。 | — | [test_notification_poll_updates_signed_in_readers_badge](../../../packages/frontend/tests/test_required_guide_boot.py#L75) |
| 未ログインまたはページが非表示のとき、ベルの個人別件数の更新を待機する。 | 未ログインなら利用者個人の未読件数を取りに行かない。<br>バックグラウンドの画面では未読表示の取得を待つ。 | [test_only_a_visible_authenticated_screen_polls_personal_notices](../../../packages/frontend/tests/test_required_guide_boot.py#L111) |
| リクエストIDを得られないAPIエラーは画面に理由を返し、対象と分類をブラウザーに記録する。 | 入力不備は内容を伝え、WARNの画面ログを記録する。<br>期限切れのログインは通知し、使えない資格情報を破棄する。<br>一時障害は対象APIとHTTP状態をERRORの画面ログに記録する。 | [test_service_error_with_no_trace_id_is_visible_to_the_operator](../../../packages/frontend/tests/test_required_guide_client.py#L38) |
| 画面で起きた処理エラーは、対象API・画面の処理・指定したリクエストIDで照合できる。 | — | [test_ui_report_can_be_correlated_to_an_api_response](../../../packages/frontend/tests/test_required_guide_client.py#L70) |
| 接続先の失敗応答がJSONでなくても、HTTP状態を含む案内を返す。 | — | [test_non_json_failure_retains_http_status](../../../packages/frontend/tests/test_required_guide_client.py#L93) |
| 認証コードはユーザープールに直接POSTし、失敗時には次の操作を日本語で案内する。 | 確認コードを認証APIへ直接送り成功を受け取る。<br>確認コードが違うときは新しいコードの入力を日本語で促す。<br>認証サービスの一時障害は日本語で再ログインを案内する。 | [test_user_pool_directly_receives_the_authenticator_code](../../../packages/frontend/tests/test_required_guide_client.py#L136) |
| 古い通信が401になっても、その間に切り替わったログインを破棄しない。 | — | [test_late_unauthorized_response_preserves_new_login](../../../packages/frontend/tests/test_required_guide_client.py#L163) |
| 検索した商品とガイドに元情報へのリンクを付け、質問への回答と操作手順を表示する。 | — | [test_chat_cites_each_product_and_guide](../../../packages/frontend/tests/test_required_guide_home.py#L13) |
| 候補を返せない回答では、その理由を伝えて商品や手順のリンクを表示しない。 | 候補がない場合は検索結果の説明だけを表示する。<br>扱えない質問には対応する範囲の案内を表示する。<br>処理の失敗時に商品や手順を表示せず案内を伝える。 | [test_chat_explains_a_reply_without_sources](../../../packages/frontend/tests/test_required_guide_home.py#L77) |
| 作成中のチャットは同じ受付番号で再確認し、確定した回答を返す。 | — | [test_polling_keeps_the_receipt_until_ready](../../../packages/frontend/tests/test_required_guide_home.py#L86) |
| 問い合わせを開くと入力欄と送信操作が現れ、送信前には受付を表示しない。 | — | [test_chat_home_opens_an_unsent_inquiry](../../../packages/frontend/tests/test_required_guide_home.py#L100) |
| ログインの各段階で必要な入力を日本語ラベルと自動入力の用途で示す。 | ログインには利用者名と現在のパスワードを入力する。<br>招待直後は新しいパスワードを確認用にも入力する。<br>再設定の開始画面では利用者名を入力して確認コードを送る。<br>再設定には届いたコードと新しいパスワードを指定する。<br>認証アプリの登録は確認コードを入力して確定する。<br>二要素認証ではアプリのコードを入力してログインする。 | [test_login_forms_explain_the_current_step](../../../packages/frontend/tests/test_required_guide_home.py#L161) |
| 質問を送ったら受付番号で回答を一度取得し、会話に元の質問と回答を残す。 | — | [test_chat_submit_keeps_the_question_and_renders_the_received_answer](../../../packages/frontend/tests/test_required_guide_home.py#L219) |
| 問い合わせを開いただけでは送信せず、入力した利用者が送信して初めて受付となる。 | — | [test_only_explicit_inquiry_submission_contacts_the_operator](../../../packages/frontend/tests/test_required_guide_home.py#L261) |
| 空の質問や受付の一時障害では、会話を再開でき問い合わせを自動送信しない。 | 空の入力はチャット受付に送らない。<br>チャットの受付障害を伝え、次の質問を入力できる状態に戻す。 | [test_chat_handles_empty_input_and_service_failure](../../../packages/frontend/tests/test_required_guide_home.py#L322) |
| 詳細から処理時間を質問し、問い合わせを送ると同じリクエストIDを本文に含める。 | — | [test_log_question_and_inquiry_refer_to_the_same_request](../../../packages/frontend/tests/test_required_guide_home.py#L361) |
| 回答の作成中は送信を無効にし、同じ質問を二重受付せずに結果を表示する。 | — | [test_waiting_for_a_chat_answer_prevents_a_second_submission](../../../packages/frontend/tests/test_required_guide_home.py#L420) |
| 問い合わせ送信が一時的に失敗したら、内容とエラーを残し利用者による再送を受け付ける。 | — | [test_failed_inquiry_can_be_reviewed_before_the_user_retries](../../../packages/frontend/tests/test_required_guide_home.py#L467) |
| 回答が長時間作成中のままなら待機を終え、あとで再試行できるよう案内する。 | — | [test_chat_pending_too_long_returns_a_retry_message](../../../packages/frontend/tests/test_required_guide_home.py#L507) |
| チャットの回答を待つ間に別画面に移った場合、遅れて届く回答で現在の画面を描画し直さない。 | — | [test_late_reply_preserves_the_readers_new_page](../../../packages/frontend/tests/test_required_guide_home.py#L520) |
| 受付を待つ間に同じ問い合わせの送信操作が重なっても、受付は一件にとどまる。 | — | [test_an_inquiry_being_submitted_cannot_be_sent_twice](../../../packages/frontend/tests/test_required_guide_home.py#L539) |
| 回答できなかった質問を個別に送信でき、失敗後に再送しても受付は一度である。 | 該当なしの質問を引き継ぐ。<br>案内範囲外の質問を引き継ぐ。 | [test_unanswered_turn_sends_its_own_question_once](../../../packages/frontend/tests/test_required_guide_home.py#L596) |
| 認証アプリに渡す利用者名・発行元・設定コードが一致し、手入力欄は閉じている。 | — | [test_registration_qr_matches_manual_code](../../../packages/frontend/tests/test_required_guide_home.py#L633) |
| 空白だけの質問に理由を表示し、入力し直すと送信できる状態に戻す。 | — | [test_chat_validates_trimmed_question](../../../packages/frontend/tests/test_required_guide_home.py#L657) |
| 利用状況の表と棒は、指定した表示指標とUTCの時間帯を示す。 | 件数の表と棒に呼び出し総数を示す。<br>エラーを選ぶと失敗した件数を示す。<br>拒否を選ぶと拒否された件数を示す。<br>平均応答時間をミリ秒で示す。 | [test_metrics_show_the_selected_measure_for_each_utc_bucket](../../../packages/frontend/tests/test_required_guide_metrics.py#L49) |
| 利用実績がない期間はUTCの範囲と空の結果を表示する。 | — | [test_empty_period_identifies_the_absence_of_calls](../../../packages/frontend/tests/test_required_guide_metrics.py#L74) |
| 全期間の件数と最大値を示し、選択期間に収まる調査先を提示する。 | エラー最多の同数の時間帯から直近を選ぶ。<br>エラーがないときは最も遅い応答を含む時間帯を選ぶ。 | [test_metrics_investigation](../../../packages/frontend/tests/test_required_guide_metrics.py#L110) |
| 日付をまたぐ棒を選ぶと、APIとプロジェクトの条件を保ってその区間のログへ移る。 | — | [test_drilldown_carries_only_the_selected_utc_interval](../../../packages/frontend/tests/test_required_guide_metrics.py#L133) |
| API・環境・プロジェクトと応答コードを選ぶと、指定の条件・期間・間隔で集計を取得する。 | 開始・終了を指定したらその区間を集計する。<br>相対期間を選んだら指定時間数のUTC区間を集計する。 | [test_selected_metric_filters_reach_the_api](../../../packages/frontend/tests/test_required_guide_metrics.py#L172) |
| 集計条件の変更と商品選択で期間・ページを保持し、氏名・所属・検索時の質問を表示する。 | — | [test_catalog_interest_filters_and_history](../../../packages/frontend/tests/test_required_guide_metrics.py#L224) |
| 所属とログアウトを表示し、ヘッダーと展開した分類に閲覧可能な画面と現在地を示す。 | — | [test_header_and_current_page_for_an_authenticated_reader](../../../packages/frontend/tests/test_required_guide_navigation.py#L21) |
| 未ログインでガイドを開くと、製品名が分かるログインフォームで案内する。 | — | [test_header_offers_signin_for_anonymous_reader](../../../packages/frontend/tests/test_required_guide_navigation.py#L63) |
| モバイルメニューの開閉は利用者と支援技術の両方に同じ状態を伝える。 | — | [test_small_screen_menu_exposes_expanded_and_collapsed_states](../../../packages/frontend/tests/test_required_guide_navigation.py#L82) |
| ライト・ダークを選ぶと選択した表示モードを文書に反映しブラウザーに記憶する。 | — | [test_theme_is_applied_and_remembered](../../../packages/frontend/tests/test_required_guide_navigation.py#L99) |
| 初回パスワードの確認結果に応じて、ログインを確定するか入力をやり直す。 | 初回のパスワードが一致するとログインを完了できる。<br>確認入力が一致しなければ認証を送信せず再入力を案内する。 | [test_initial_password_requires_confirmation_before_login](../../../packages/frontend/tests/test_required_guide_navigation.py#L130) |
| モバイルの検索でカタログへ進むと、検索語を引き継ぎメニューを閉じる。 | — | [test_search_from_mobile_navigation_opens_catalog_with_query](../../../packages/frontend/tests/test_required_guide_navigation.py#L174) |
| デモの利用者として入ると本人の所属を読み込み、ログアウトで未ログイン状態に戻る。 | — | [test_demo_login_and_logout_restore_anonymous_home](../../../packages/frontend/tests/test_required_guide_navigation.py#L195) |
| 追加確認の回答は最初のログインと同じユーザープールと継続セッションに送り、成功後にログインする。 | 認証アプリの確認コードを招待先利用者の継続セッションで送る。<br>初回パスワードを同じ利用者の継続セッションで設定する。 | [test_login_challenge_continues_the_same_user_pool_session](../../../packages/frontend/tests/test_required_guide_navigation.py#L246) |
| 認証サービスから資格情報も次の操作も返らないときは、再ログインを日本語で案内する。 | — | [test_incomplete_authentication_asks_for_a_new_login](../../../packages/frontend/tests/test_required_guide_navigation.py#L280) |
| ガイド記事のブックマークは対象の内容を表示し、元の一覧に戻れる。 | 共有されたガイドURLからAPIキーの手順を直接開ける。<br>見つからないガイドでは一覧へ戻る案内を表示する。 | [test_guide_article_can_be_opened_from_a_bookmark](../../../packages/frontend/tests/test_required_guide_navigation.py#L309) |
| 現在の利用者区分を日本語で識別できる。 | 一般利用者に利用者の役割名を表示する。<br>提供プロジェクトを担当する人には共通の利用者名を表示する。<br>全体監査権限を持つ人には監査担当の役割名を表示する。<br>全体管理権限を持つ人には管理者の役割名を表示する。 | [test_header_identifies_the_current_role](../../../packages/frontend/tests/test_required_guide_navigation.py#L356) |
| 画面を狭めるとメニューを折り畳み、十分に広くしたときはメニューを表示する。 | — | [test_mobile_breakpoint_closes_navigation_and_desktop_reveals_it](../../../packages/frontend/tests/test_required_guide_navigation.py#L365) |
| ローカルのデモでは業務の役割を選ぶか追加済み利用者のメールアドレスでログインできる。 | — | [test_demo_login_lets_the_reader_choose_a_role_or_invited_user](../../../packages/frontend/tests/test_required_guide_navigation.py#L378) |
| 画面操作の失敗を利用者と運用担当に伝え、再操作できる状態に戻す。 | 入力内容を見直すケースはWARNとし、操作をやり直せる状態に戻る。<br>予想しない画面エラーをERRORとし、利用者に結果を表示する。 | [test_failed_ui_action_releases_the_page_and_reports_its_severity](../../../packages/frontend/tests/test_required_guide_navigation.py#L416) |
| ログイン後に別の画面に進むと、最新の所属と本人の未読件数を読み込む。 | — | [test_navigation_refreshes_personal_profile_and_unread_count_after_login](../../../packages/frontend/tests/test_required_guide_navigation.py#L448) |
| 認証アプリの初回登録でコードを間違えても、同じ登録画面で新しいコードを確認してログインできる。 | — | [test_totp_enrollment_can_retry_a_mistyped_code](../../../packages/frontend/tests/test_required_guide_navigation.py#L474) |
| 処理結果や存在しないページを表示しても共通メニューから次の仕事へ移れる。 | 操作完了のメッセージを現在の画面で確認できる。<br>操作に失敗しても画面に日本語で理由を示す。<br>ブックマークの画面が存在しない場合はガイドとメニューに戻れる。 | [test_portal_feedback_and_missing_pages_preserve_navigation](../../../packages/frontend/tests/test_required_guide_navigation.py#L532) |
| パスワードを忘れた利用者は再設定フォームへ進み、コードを送る前にログインへ戻れる。 | — | [test_forgot_password_link_can_return_to_the_original_login_form](../../../packages/frontend/tests/test_required_guide_navigation.py#L569) |
| ヘッダーから用途を検索すると、その語句を指定したカタログへ移る。 | — | [test_header_search_opens_a_catalog_for_the_entered_words](../../../packages/frontend/tests/test_required_guide_navigation.py#L601) |
| 全画面の閉じるボタンで現在の通知が消え、次の通知を表示できる。 | ログイン前の完了通知を閉じる。<br>ログイン前のエラーを閉じる。<br>ログイン後の完了通知を閉じる。<br>ログイン後のエラーを閉じる。 | [test_dismiss_current_notice](../../../packages/frontend/tests/test_required_guide_navigation.py#L637) |
| 指定したUTC期間・API・環境・プロジェクト・応答コードを適用し、該当データを再読込する。 | メトリクスでは集計条件と表示指標を適用する<br>アクセスログでは条件とリクエストIDを適用し先頭ページに戻る | [test_apply_monitoring_filters](../../../packages/frontend/tests/test_required_monitoring.py#L30) |
| 開始と終了を直接選ばない場合、選択した時間数を直近のUTC期間に変換する。 | — | [test_relative_period_uses_utc](../../../packages/frontend/tests/test_required_monitoring.py#L78) |
| 集計画面の読込は組織の選択肢を取得し、期間とプロジェクトを保持してAPIの実績を表示用に渡す。 | — | [test_metrics_page_loads_organization_filter_and_period](../../../packages/frontend/tests/test_required_monitoring.py#L89) |
| URLの構成で日本語と予約文字を失わず、業務画面が指定した絞り込みを渡す。 | プロジェクト名と区間をメトリクスAPIに渡す<br>特殊文字を含む識別子を監査範囲のログAPIに渡す<br>ログ詳細に対象組織と監査範囲を渡す<br>監査の操作名とリクエストIDを保持する | [test_monitoring_api_preserves_encoded_filter_values](../../../packages/frontend/tests/test_required_monitoring.py#L146) |
| 監査ファイルの保存を開始すると指定名のリンクを開き、一時URLを解放する。 | — | [test_saved_file_uses_requested_filename_and_releases_url](../../../packages/frontend/tests/test_required_monitoring.py#L166) |
| 選択中の組織と閲覧範囲に合わせたAPIから絞り込み候補を取得する。 | 利用実績では集計の選択候補を取得する<br>本人用のアクセスログ候補を取得する<br>監査可能なアクセスログの候補を取得する | [test_available_monitoring_dimensions_follow_scope](../../../packages/frontend/tests/test_required_monitoring.py#L209) |
| ダッシュボードに役割別の件数、直近の個人履歴、UTC時間帯の実績を表示する。 | 一般利用者に利用履歴と契約数を表示する<br>提供者には管理対象のAPI件数も表示する<br>管理者のダッシュボードに管理対象件数を含める | [test_dashboard_renders_personal_history_and_role_counts](../../../packages/frontend/tests/test_required_monitoring.py#L261) |
| 業務監査の一覧に検索条件・照合用の情報と、そのページで利用可能な移動を表示する。 | 未絞り込みで記録がないときは空の結果を説明する<br>絞り込んだ1件を時刻・実行者・リクエストIDで照合できる<br>記録が続く途中のページには新旧両方向の操作を表示する | [test_audit_result_table_shows_context_and_pagination](../../../packages/frontend/tests/test_required_monitoring.py#L322) |
| 集計が未取得で本人の履歴が空の場合、件数の取得失敗と呼び出しがないことを別々に示す。 | — | [test_dashboard_retry_distinguishes_unavailable_summary_from_empty_personal_logs](../../../packages/frontend/tests/test_required_monitoring.py#L367) |
| アクセスログを表示中の期間・識別子で最後のページまで取得し、一つのJSON Linesに保存する。 | 次の開始位置がなければ一度の取得で保存する<br>各応答の開始位置で取得を継続し全ページを順番どおり保存する | [test_access_export_uses_cursor_and_preserves_current_filter](../../../packages/frontend/tests/test_required_monitoring.py#L392) |
| 個人・監査の一覧を切り替えたら以前の検索条件を解除し、閲覧可能な範囲だけを読み直す。 | 利用者の一覧は本人範囲で取得する<br>管理者の監査一覧は監査範囲で取得する<br>監査権限のない利用者には監査一覧の照会を発行しない | [test_log_navigation_requests_only_current_scope](../../../packages/frontend/tests/test_required_monitoring.py#L463) |
| サーバーが受け付ける期間だけを送信し、範囲外は終了時刻の欄で説明する。 | 開始と終了が同じ場合は適用しない<br>ちょうど31日の期間を適用する<br>31日を超えた場合はフォームに戻す | [test_validate_absolute_period_before_search](../../../packages/frontend/tests/test_required_monitoring.py#L513) |
| 時差を含む既存期間もUTCの日付と時刻で復元し、うるう日を選択済みとして表示する。 | — | [test_calendar_preserves_utc_selection_and_leap_day](../../../packages/frontend/tests/test_required_monitoring.py#L533) |
| 監視画面が読み込み中の再操作を重複実行せず、完了後は次の要求を受け付ける。 | — | [test_block_repeated_monitoring_action_until_first_completes](../../../packages/frontend/tests/test_required_monitoring_runtime.py#L10) |
| 集計操作が失敗すると対象操作を運用ログに渡し、画面に理由を示して入力を再開できる。 | — | [test_failed_monitoring_query_records_action_and_releases_screen](../../../packages/frontend/tests/test_required_monitoring_runtime.py#L48) |
| 対象プロジェクトの権限と有効期間上限に合った方式と発行条件を選べる。 | リーダーはシステム認証を選べ、標準値で60分・45分を表示する<br>メンバーは本人用の方式を選び、部署の20分上限が適用される | [test_credential_modes_and_validity](../../../packages/frontend/tests/test_required_people_credentials.py#L60) |
| アプリ認証を発行すると指定した利用者・API操作・更新時刻を発行サービスに渡す。 | — | [test_issue_app_with_selected_operation](../../../packages/frontend/tests/test_required_people_credentials.py#L90) |
| 発行済みの方式に応じて利用範囲・有効期限・呼び出し方と失効状態を確認できる。 | — | [test_key_directory_explains_each_method](../../../packages/frontend/tests/test_required_people_credentials.py#L164) |
| 対象行の更新操作は選択した認証情報を更新し、新しく発行された資格を画面に表示する。 | アプリのシークレットを更新して発行結果を確認する<br>短期Bearerを更新し新しいアクセストークンを確認する | [test_manage_issued_credential](../../../packages/frontend/tests/test_required_people_credentials.py#L223) |
| 発行先を選んで条件を取得すると、選択したプロジェクトのAPIと操作が発行画面に現れる。 | — | [test_refresh_project_conditions](../../../packages/frontend/tests/test_required_people_credentials.py#L271) |
| 個別の操作を絞らない場合でも方式・プロジェクト・指定APIとトークンの期限を保存する。 | 短期Bearerは承認済みの全APIを利用範囲にできる<br>無人実行用には特定APIの全操作を選択できる | [test_issue_whole_api_access](../../../packages/frontend/tests/test_required_people_credentials.py#L317) |
| 認証方式と対象範囲を変更すると、その方式で指定できる利用者・API操作の欄を表示する。 | プロジェクトのアプリは対象API・操作・利用者を指定できる<br>本人用Bearerで対象を全APIとすると個別の操作選択を閉じる<br>無人実行は対象API・操作を選べるが利用者指定を表示しない | [test_change_credential_scope](../../../packages/frontend/tests/test_required_people_credentials.py#L407) |
| 認証情報の失効操作を確定した場合だけ、対象行の資格を失効させる。 | 従来APIキーを選んで失効を確定できる<br>従来キーの失効を取りやめるとキーは更新されない<br>アプリの認証情報を識別子で失効できる<br>アプリの失効を取りやめると資格は更新されない | [test_revoke_selected_key](../../../packages/frontend/tests/test_required_people_credentials.py#L490) |
| 発行条件が未選択・範囲外のときは訂正対象を表示し、発行要求を送らない。 | 有効期間がプロジェクト上限を超えたら発行を止める<br>有効期間より後の更新開始を選ぶと訂正を求める<br>個別APIを選ぶ設定で対象が空なら発行しない<br>操作指定で一つも選ばない場合は対象操作の選択を求める<br>利用者を指定するアプリに対象者がいなければ発行を止める | [test_correct_incomplete_credential_form](../../../packages/frontend/tests/test_required_people_credentials.py#L564) |
| 有効期間を短くすると更新開始を指定できる上限も同じ期間までに短くなる。 | — | [test_change_expiry_updates_refresh_bounds](../../../packages/frontend/tests/test_required_people_credentials.py#L607) |
| 共有キーの一覧で利用状態と対象APIを確認し、有効な間は呼び出し方を参照できる。 | 有効な共有キーにプロジェクト全体の呼び出し方を表示する<br>失効済みの共有キーを一覧で識別できる | [test_shared_legacy_key_status_and_usage](../../../packages/frontend/tests/test_required_people_credentials.py#L668) |
| シークレット更新を取りやめた場合は既存のクライアント資格の更新を要求しない。 | — | [test_cancel_application_secret_rotation](../../../packages/frontend/tests/test_required_people_credentials.py#L688) |
| 受信者は通知の件名と本文を確認し、未読の通知だけを既読にできる。 | — | [test_recipient_reads_notice](../../../packages/frontend/tests/test_required_people_governance.py#L22) |
| 通知送信フォームは送信者の役割に合う宛先と件名・本文の入力欄を表示する。 | 管理者は全体または指定した所属先を選べる<br>提供者は申請元を宛先に選べる | [test_sender_audiences](../../../packages/frontend/tests/test_required_people_governance.py#L67) |
| 利用上限の表には対象API・環境・プロジェクトと通知のみか停止つきかを表示する。 | — | [test_alert_rule_table](../../../packages/frontend/tests/test_required_people_governance.py#L78) |
| 利用上限を保存すると選択したAPI・環境・プロジェクトの件数、期間と動作を送る。 | 通知のみのルールを保存する<br>到達後は利用を止めるルールを保存する<br>指定したルールを無効にする | [test_save_alert](../../../packages/frontend/tests/test_required_people_governance.py#L121) |
| 監査担当は業務操作の対象と判断理由、記録日時、リクエストIDを同じ行で照合できる。 | — | [test_audit_row_contains_correlation](../../../packages/frontend/tests/test_required_people_governance.py#L153) |
| 管理者は登録済み利用者の名前・所属を確認し、氏名と表示名を添えて招待できる。 | — | [test_member_directory_and_invitation](../../../packages/frontend/tests/test_required_people_governance.py#L183) |
| 通知送信時に件名・本文と選んだ配信対象をその役割で指定できる形にして送信する。 | 管理者が選択した所属先に件名と本文を配信する<br>提供者は選んだAPIの申請元に案内を配信する | [test_send_notice_to_selected_audience](../../../packages/frontend/tests/test_required_people_governance.py#L227) |
| 未読の通知を既読にすると通知一覧を再取得し、次ページの取得位置を更新できる。 | — | [test_read_and_change_notice_page](../../../packages/frontend/tests/test_required_people_governance.py#L257) |
| 管理者が招待を確定すると、指定した氏名・表示名・所属で登録し名簿を再取得する。 | — | [test_invite_and_show_members](../../../packages/frontend/tests/test_required_people_governance.py#L276) |
| 管理者が確認した場合だけ、選択した対象者の在籍終了を反映する。 | 在籍終了を確定すると選択した利用者を削除する<br>削除を取りやめると利用者を残す | [test_confirm_member_removal](../../../packages/frontend/tests/test_required_people_governance.py#L328) |
| 氏名のない利用者もログイン名とメールで識別でき、所属プロジェクトを確認できる。 | — | [test_identify_members_without_optional_names](../../../packages/frontend/tests/test_required_people_governance.py#L346) |
| 既読通知の後続ページには前の通知に戻る操作と各通知の状態が表示される。 | — | [test_later_notification_page_offers_previous_page](../../../packages/frontend/tests/test_required_people_governance.py#L374) |
| 業務監査の次ページではリクエストIDと操作の条件を保ち、対象の記録を表示する。 | — | [test_audit_history_paginates_filtered_records](../../../packages/frontend/tests/test_required_people_governance.py#L396) |
| 監査ログの全項目をページ上に置き、参照先をリンク、相談と照合をボタンで示す。 | — | [test_log_detail_navigation_and_actions](../../../packages/frontend/tests/test_required_people_logs.py#L33) |
| ログの詳細は共通のリクエストIDと主体・対象、時刻、処理時間、結果を確認できる。 | 正常な記録に開始・応答時刻とHTTP 200を示す<br>接続先が利用できなかった記録にHTTP 503と理由を示す | [test_access_log_detail](../../../packages/frontend/tests/test_required_people_logs.py#L71) |
| 詳細画面で選択中の実行について質問すると、その記録に基づく答えを読める。 | 処理時間を聞くと選んだ呼び出しのミリ秒数がわかる<br>実行者を聞くと選んだ呼び出しの主体がわかる | [test_question_about_selected_log](../../../packages/frontend/tests/test_required_people_logs.py#L110) |
| 一覧から詳細への経路はリクエストIDと個人・監査の範囲を保つ。 | 本人のアクセスログから対象リクエストの詳細へ進める<br>部署リーダーの監査範囲を保って対象リクエストの詳細へ進める | [test_detail_links_preserve_audit_scope](../../../packages/frontend/tests/test_required_people_logs.py#L134) |
| アクセスログ一覧の検索条件は閉じた状態で、結果表には記録と詳細へのリンクを表示する。 | — | [test_access_log_table_initial_disclosure](../../../packages/frontend/tests/test_required_people_logs.py#L147) |
| 詳細で応答と実行者を確認し、選んだリクエストIDを付けて問い合わせを始められる。 | — | [test_open_log_detail_and_support](../../../packages/frontend/tests/test_required_people_logs.py#L170) |
| 本人と監査担当のログは20件ずつ表示し、次ページにも同じ閲覧範囲を適用する。 | 本人の一覧を20件で区切り次ページに進める<br>監査範囲を保ったまま20件目から先の記録を取得する | [test_log_pagination_scope](../../../packages/frontend/tests/test_required_people_logs.py#L205) |
| 業務監査で指定したリクエストIDと操作を一覧取得とJSON Lines保存の両方に使用する。 | — | [test_audit_filter_and_download](../../../packages/frontend/tests/test_required_people_logs.py#L236) |
| 部署リーダーが監査履歴の行を開くと、部署と監査範囲を付けて照会し、詳細に対象リクエストを表示する。 | — | [test_department_audit_detail_scope](../../../packages/frontend/tests/test_required_people_logs.py#L280) |
| 監査行の照合ボタンに選択した行のリクエストIDだけを渡す。 | — | [test_audit_shortcut_uses_selected_id](../../../packages/frontend/tests/test_required_people_logs.py#L301) |
| 部署とプロジェクトは標準項目、任意項目は公開設定付きで一覧できる。 | 管理者には属性の追加と任意項目の編集操作が表示される<br>利用者には閲覧できる項目と値の公開範囲が表示される | [test_metadata_field_directory](../../../packages/frontend/tests/test_required_people_metadata.py#L85) |
| 雇用区分から同じ項目の値だけを一覧し、対象グループの詳細を開ける。 | — | [test_attribute_navigation_and_values](../../../packages/frontend/tests/test_required_people_metadata.py#L102) |
| 属性項目の保存はキーと表示名、値名の公開範囲を組織APIに渡して一覧に戻れる。 | 新しい分類キーと名称を登録して値の名称を全員に公開する<br>既存の分類キーを保ち表示名と値名の公開範囲を変更する | [test_save_attribute_definition](../../../packages/frontend/tests/test_required_people_metadata.py#L143) |
| 本人のプロフィールは割り当てられた値・役割を表示し、別の利用者だけの値は含めない。 | — | [test_profile_lists_assigned_values_and_roles](../../../packages/frontend/tests/test_required_people_metadata.py#L171) |
| 属性値の追加では同一項目の上位値を選び、任意属性として新しいグループを登録する。 | — | [test_create_attribute_value_with_parent](../../../packages/frontend/tests/test_required_people_metadata.py#L188) |
| 任意属性の値に利用者を割り当てると、その値を対象に役割名とリーダー権限を保存する。 | — | [test_assign_role_in_attribute_group](../../../packages/frontend/tests/test_required_people_metadata.py#L219) |
| 公開された値名は一覧で読めるが、名簿が提供されていない値の利用者や役割は表示されない。 | — | [test_public_group_value_without_roster](../../../packages/frontend/tests/test_required_people_metadata.py#L241) |
| プロフィールに本人の割当てがなければ他人の属性値や役割を表示しない。 | — | [test_profile_with_no_values](../../../packages/frontend/tests/test_required_people_metadata.py#L255) |
| 管理者がタグの説明を更新し、空行を取り除いた辞書と版番号を送信する。 | — | [test_product_tag_dictionary_editor](../../../packages/frontend/tests/test_required_people_metadata.py#L268) |
| 対象者を選んで許可操作の保存または継承を選ぶと、該当する利用者とAPIに変更を適用する。 | 個別制限を設け、参照操作だけを保存する<br>選択をすべて外して保存すると個別許可は0件になる<br>個別設定を解除して利用申請の許可範囲を継承する | [test_person_operation_policy](../../../packages/frontend/tests/test_required_people_permissions.py#L41) |
| プロジェクトのトークン上限を開き、上位上限を確認して個別上限の設定・解除ができる。 | 上位から継承していた有効期間に19分の上限を設定する<br>個別上限を空欄に戻し上位組織の上限を継承する | [test_project_token_limit](../../../packages/frontend/tests/test_required_people_permissions.py#L100) |
| 部署の一覧を開くと部署だけを10件ずつ表示し、名称から詳細へ進める。 | 最初の10件を部署の表に表示する<br>次ページには残り2件だけ表示する | [test_department_directory_pages](../../../packages/frontend/tests/test_required_people_workspace.py#L34) |
| プロジェクトの表で所属先の名称と状態を確認し、詳細画面を選べる。 | — | [test_project_directory_has_link_and_state](../../../packages/frontend/tests/test_required_people_workspace.py#L59) |
| 直接所属する利用者についてメール、氏名、表示名と役職を同じ一覧で読める。 | — | [test_directory_member_details](../../../packages/frontend/tests/test_required_people_workspace.py#L80) |
| モニタリングで呼び出し数・エラー数とAPI別、プロジェクト別の内訳を照合できる。 | — | [test_monitor_totals_and_breakdowns](../../../packages/frontend/tests/test_required_people_workspace.py#L92) |
| 所属を編集すると選んだ利用者の役職とリーダー設定が入力済みになる。 | — | [test_membership_editor_shows_current_role](../../../packages/frontend/tests/test_required_people_workspace.py#L121) |
| 新規プロジェクトには管轄部署を設定でき、部署を未指定にもできる。 | — | [test_unit_editor_offers_parent_departments](../../../packages/frontend/tests/test_required_people_workspace.py#L136) |
| 一覧の名称リンクを開くと対象組織の所属と状態をその場で確認できる。 | 管理者が部署名を選ぶと物流本部の詳細が開く<br>所属プロジェクト名を選ぶと在庫移行の詳細が開く | [test_detail_from_directory](../../../packages/frontend/tests/test_required_people_workspace.py#L178) |
| 所属編集画面で保存すると対象者、組織、役職とリーダー権限を指定して所属を更新する。 | 新規の所属にリーダー権限と役職を付ける<br>既存メンバーの役職を変え、リーダー指定を外す | [test_save_membership_for_selected_unit](../../../packages/frontend/tests/test_required_people_workspace.py#L226) |
| プロジェクトの基本設定を保存すると表示名と管轄部署を同じプロジェクトに反映する。 | — | [test_edit_project_label_and_parent](../../../packages/frontend/tests/test_required_people_workspace.py#L259) |
| リーダーが部署の利用を停止・再開すると、その部署に新しい利用状態を適用する。 | 対象組織の利用を一時停止する<br>停止している対象組織の利用を再開する | [test_workspace_use_state](../../../packages/frontend/tests/test_required_people_workspace.py#L298) |
| 部署の移管・削除では対象を確認し、確定された操作だけを組織APIに送る。 | 対象部署と引継ぎ先を確認して移管する<br>移管の確認で取りやめれば所属を移さない<br>空の部署を選んで削除を確定できる<br>部署の削除確認で取りやめれば削除しない | [test_confirm_organization_retirement](../../../packages/frontend/tests/test_required_people_workspace.py#L344) |
| 所属詳細に表示された解除操作を確定した場合だけ、選んだ組織と利用者の関連を解除する。 | 選択した組織でだけメンバーの所属を解除する<br>所属解除を取りやめるとメンバーは組織に残る | [test_remove_membership_from_detail](../../../packages/frontend/tests/test_required_people_workspace.py#L389) |
| 管理者が所属候補を読み込むと、追加の登録ユーザーを対象組織の所属先に選べる。 | — | [test_load_more_candidates_for_membership](../../../packages/frontend/tests/test_required_people_workspace.py#L419) |
| 最後の所属を外れた利用者のプロジェクト一覧は0件となり、他組織の名前を表示しない。 | — | [test_empty_project_directory](../../../packages/frontend/tests/test_required_people_workspace.py#L452) |
| 管理画面のリンク先が対象組織の情報を読み込み、選んだ仕事に対応する画面を表示する。 | 作成画面で新しいプロジェクトの名称を入力する<br>対象プロジェクトの現在の基本設定から編集を始める<br>所属追加の画面から既存利用者を選べる<br>所属編集の画面から対象者の役職を確認する<br>モニタリング画面で選択したプロジェクトのAPI利用実績を取得する | [test_workspace_screens_load_selected_project](../../../packages/frontend/tests/test_required_people_workspace.py#L508) |
| 新規作成では利用者が指定した識別子・名称と親部署を選んだ組織種別で保存する。 | 上位部署を持つ新しい部署を作成する<br>管轄部署を持つ新しいプロジェクトを作成する | [test_create_named_organization](../../../packages/frontend/tests/test_required_people_workspace.py#L562) |
| 検索し直すと先頭ページから選択した環境と入力した語句で問い合わせ、返った商品を表示対象にする。 | — | [test_search_resets_page_and_submits_filters](../../../packages/frontend/tests/test_required_product_actions.py#L67) |
| 申請すると、選択した対象・環境・目的に加えて、同意した条件の版と回答を送信する。 | 本人を対象に利用目的と利用規約への同意を送る<br>プロジェクト全員を対象に環境別の利用条件を送る | [test_application_submits_terms_and_answers](../../../packages/frontend/tests/test_required_product_actions.py#L124) |
| 掲載を開始または停止したときは掲載状態だけを更新し、最新の商品画面を読み直す。 | 下書きを公開してカタログ掲載を受け付ける<br>掲載停止は新規受付だけを止める | [test_publication_updates_listing_acceptance](../../../packages/frontend/tests/test_required_product_actions.py#L176) |
| 商品単位で一時停止・再開を確認すると、全環境に適用する指定を送る。 | 全環境の呼び出しを一時停止する<br>一時停止中の商品の呼び出しを再開する | [test_suspension_controls_all_environments](../../../packages/frontend/tests/test_required_product_actions.py#L204) |
| 商品の削除は表示した版を指定し、終了後に提供一覧へ戻る。 | — | [test_delete_listing_sends_seen_revision](../../../packages/frontend/tests/test_required_product_actions.py#L220) |
| 提供者の審査は、対象の申請・環境・プロジェクトに理由と判断時点の版を送る。 | — | [test_review_preserves_reason_and_revision](../../../packages/frontend/tests/test_required_product_actions.py#L233) |
| 新規商品を保存すると選択環境の接続先・仕様・利用条件を登録し、指定時にその商品を公開する。 | 下書きの商品を作成し直ちには公開しない<br>保存した新規商品の識別子を指定して公開する | [test_register_with_openapi_and_environment](../../../packages/frontend/tests/test_required_product_actions.py#L262) |
| 提供者が設定した承認担当の順序、回答候補、必須か任意かを本番の利用条件として保持する。 | — | [test_provider_custom_approval_order_and_questions](../../../packages/frontend/tests/test_required_product_actions.py#L316) |
| 提供者の必須条件が満たされないときは利用申請を送信せず、修正すべき項目を案内する。 | 必須の申請項目が空なら項目名を示す<br>規約への同意がなければ同意を求める | [test_application_requires_answers_and_terms](../../../packages/frontend/tests/test_required_product_actions.py#L377) |
| 限定公開の部署・プロジェクト、委任先と自動承認条件を表示時の版とともに保存する。 | — | [test_provider_policy_targets_units_and_titles](../../../packages/frontend/tests/test_required_product_actions.py#L407) |
| URLを直接指定して送ると、接続先専用のヘッダーと本文が使われ、応答状態と本文を画面で読める。 | — | [test_manual_browser_send_displays_response](../../../packages/frontend/tests/test_required_product_actions.py#L438) |
| API Docsの初回発行は選択プロジェクトと商品のみに使う短期の個人認証情報を作る。 | — | [test_trial_issues_personal_product_key](../../../packages/frontend/tests/test_required_product_actions.py#L474) |
| 商品を開くと商品別の申請と仕様を読み、提供者にはその商品用の管理設定を読み込む。 | 利用者は商品仕様、認証情報と利用申請を取得する<br>提供者は加えて公開範囲、操作の設定と部署の選択肢を取得する | [test_listing_loads_appropriate_details](../../../packages/frontend/tests/test_required_product_actions.py#L510) |
| 既存商品の仕様をJSONファイルで変更すると、入力済みの名称を維持して説明を取り込み、識別名と表示中の版を保って更新する。 | — | [test_upload_updates_existing_listing_with_openapi_metadata](../../../packages/frontend/tests/test_required_product_actions.py#L539) |
| 新規商品にAPI識別名を入力しないと必要な項目を知らせ、商品を作成しない。 | — | [test_create_requires_product_identifier](../../../packages/frontend/tests/test_required_product_actions.py#L592) |
| 停止・削除の確認を取り消したときは状態変更を送らず、商品と利用権を維持する。 | — | [test_cancel_confirmation_leaves_publication_and_grants](../../../packages/frontend/tests/test_required_product_actions.py#L610) |
| OpenAPI原本をダウンロードすると商品名の付いたYAMLファイルに登録済みの仕様全体を保存する。 | — | [test_download_preserves_original_openapi_yaml](../../../packages/frontend/tests/test_required_product_actions.py#L626) |
| URL直接指定の送信ボタンを連続して押しても通信は一度だけで、完了後は再び操作できる。 | — | [test_manual_click_prevents_duplicate_during_send](../../../packages/frontend/tests/test_required_product_actions.py#L652) |
| 部署・プロジェクトの公開先を指定しない商品で、選択した任意属性の値と限定公開の指定を一緒に保存する。 | 公開先がなくても限定公開の商品を全体公開に変更しない<br>社員という任意属性だけを公開先に指定できる | [test_metadata_only_audience_is_saved_as_restricted](../../../packages/frontend/tests/test_required_product_actions.py#L709) |
| 受信画面で設定した個人指名と段階順を保存し、判断時の商品版と理由を送信する。 | — | [test_publication_settings_and_decisions_use_displayed_revision](../../../packages/frontend/tests/test_required_product_actions.py#L743) |
| 取消理由が空なら入力欄を示し、理由を入れても確認を取り消すと利用権を維持する。 | — | [test_review_requires_reason_and_confirmation](../../../packages/frontend/tests/test_required_product_actions.py#L801) |
| 全環境の仕様変更と環境別の規約変更で終了件数を区別し、キャンセル時は送信しない。 | — | [test_save_confirms_only_affected_environments](../../../packages/frontend/tests/test_required_product_actions.py#L823) |
| 識別名、接続先、貼り付けた仕様とアップロードした仕様のエラーを区別する。 | — | [test_registration_errors_identify_correct_control](../../../packages/frontend/tests/test_required_product_actions.py#L895) |
| 割り当て済み接続先がなくても、提供プロジェクトを指定して本番URLを登録できる。 | — | [test_public_url_without_assigned_target](../../../packages/frontend/tests/test_required_product_actions.py#L926) |
| 同じ商品の申請でも他人の却下理由や所属を失ったプロジェクトを復元しない。 | — | [test_reapply_source_visibility](../../../packages/frontend/tests/test_required_product_actions.py#L956) |
| ゲートウェイの呼び出し先は商品の識別名、承認環境、利用プロジェクトで決まる。 | 識別名を指定した商品は識別名で呼び出す<br>識別名のない既存商品は従来の識別子で呼び出す | [test_gateway_url_uses_product_identity](../../../packages/frontend/tests/test_required_product_client.py#L31) |
| OpenAPIのパス・クエリを別々にエンコードし、任意の未入力値を送信対象から外す。 | — | [test_openapi_location_uses_path_and_query](../../../packages/frontend/tests/test_required_product_client.py#L39) |
| OpenAPI内部参照の型、パス共通の入力、個別操作で上書きした入力を正しく解決する。 | — | [test_openapi_schema_names_and_request_parameters](../../../packages/frontend/tests/test_required_product_client.py#L53) |
| コピー用curlは入力したURL・JSON本文・ヘッダーを保持し、アクセストークンをシェル変数で参照する。 | — | [test_curl_copy_preserves_request_and_uses_shell_token](../../../packages/frontend/tests/test_required_product_client.py#L76) |
| URLの直接指定では入力したヘッダーと本文だけを使い、ポータルの資格情報を付けずに送る。 | GETで入力したヘッダーとURLを利用する<br>PATCHでは本文と接続先専用のヘッダーを送る | [test_manual_request_uses_only_destination_credentials](../../../packages/frontend/tests/test_required_product_client.py#L109) |
| 指定したメソッドやヘッダーに合わない入力では、送信前に誤りのある項目を示す。 | GETに本文を指定したら本文のエラーを示す<br>ヘッダーの値を区切れない入力では形式を案内する | [test_client_explains_invalid_input](../../../packages/frontend/tests/test_required_product_client.py#L144) |
| 配列・オブジェクトの入力をOpenAPIに指定したシリアライズ形式と展開規則でURLに組み込む。 | 展開する配列は同名のクエリ項目を繰り返す<br>縦棒区切りの配列は一つの項目にまとめる<br>空白区切りの配列は一つの項目にまとめる<br>展開しないオブジェクトはキーと値を順番に並べる<br>展開するオブジェクトはキー別のクエリにする<br>入れ子のオブジェクトは項目名とキーを角括弧で結ぶ | [test_openapi_query_serialization](../../../packages/frontend/tests/test_required_product_client.py#L212) |
| 構造を持つ必須パスパラメータをOpenAPIのsimple形式で組み込む。 | パスの配列は要素をコンマで区切る<br>展開したパスのオブジェクトはキーと値を等号で結ぶ | [test_openapi_path_structured_parameters](../../../packages/frontend/tests/test_required_product_client.py#L251) |
| 配列を受け取る操作に無効な入力があれば、送信前に項目名と必要な形式を示す。 | 配列入力にオブジェクトを指定したときは必要な型を案内する<br>配列の記述が不完全なときはJSON形式を案内する | [test_openapi_reports_invalid_structured_input](../../../packages/frontend/tests/test_required_product_client.py#L284) |
| 操作を押すと選択した環境とプロジェクトへ認証付きで送り、応答・照合ID・コピー用curlを表示する。 | 既存の認証情報を使って短期トークンで実行する<br>初回の実行で商品専用の認証情報を発行する | [test_api_docs_runs_and_copies_curl](../../../packages/frontend/tests/test_required_product_trial.py#L115) |
| 必須入力の不足や本文の形式不正は送信前に知らせ、修正して再実行できる。 | 必須のパスパラメータを空にした場合は項目名を案内する<br>必須のJSON本文が空なら送信せずに本文の入力を求める<br>JSONとして成立しない本文では送信前に形式を案内する | [test_trial_explains_unusable_input](../../../packages/frontend/tests/test_required_product_trial.py#L197) |
| 任意本文を空で送った呼び出しでもエラー本文と応答コードを示し、照合IDがなければ監査への入口を隠す。 | — | [test_trial_shows_error_response_without_request_id](../../../packages/frontend/tests/test_required_product_trial.py#L216) |
| 実行中に同じボタンをもう一度押しても、同じ在庫の更新を重複して送信しない。 | — | [test_busy_execute_button_prevents_duplicate_request](../../../packages/frontend/tests/test_required_product_trial.py#L248) |
| カタログに商品情報とタグを表示し、検索条件には指定可能なタグを示す。 | — | [test_catalog_displays_matching_product](../../../packages/frontend/tests/test_required_product_views.py#L169) |
| カタログ末尾のページでは総件数と今回の表示範囲を確認できる。 | — | [test_catalog_last_page_shows_count](../../../packages/frontend/tests/test_required_product_views.py#L183) |
| 公開履歴は各版の公開日・バージョン・仕様差分・提供者の説明を同じ行にまとめる。 | — | [test_release_table_separates_versions](../../../packages/frontend/tests/test_required_product_views.py#L193) |
| 利用申請にはプロジェクト・対象・環境の選択肢、規約、環境別の必須項目と利用目的を表示する。 | — | [test_application_displays_environment_terms](../../../packages/frontend/tests/test_required_product_views.py#L218) |
| 既存商品を開くと識別名を固定し、環境ごとの接続先と承認条件を編集できる。 | — | [test_listing_form_preserves_provider_settings](../../../packages/frontend/tests/test_required_product_views.py#L235) |
| 商品登録では識別名・環境別接続先と仕様ファイルを入力し、下書きまたは公開を選べる。 | — | [test_listing_registration_accepts_slug_and_openapi](../../../packages/frontend/tests/test_required_product_views.py#L249) |
| 公開商品には名称、説明、利用申請への入口、API操作と公開履歴を表示する。 | — | [test_product_detail_links_to_application](../../../packages/frontend/tests/test_required_product_views.py#L260) |
| 承認済みの申請は商品・プロジェクト・理由と実行画面への入口を示す。 | — | [test_approved_request_links_to_client](../../../packages/frontend/tests/test_required_product_views.py#L276) |
| 承認待ちの申請では取り下げが可能で、実行画面への入口を表示しない。 | — | [test_pending_request_can_be_withdrawn](../../../packages/frontend/tests/test_required_product_views.py#L289) |
| API Docsは各操作の入力・成功応答・エラーとモデルを仕様どおり表示し、承認先で試行できる。 | — | [test_docs_match_openapi_operations](../../../packages/frontend/tests/test_required_product_views.py#L299) |
| クライアントには承認商品と操作の選択肢があり、手動URL送信用の独立した入力欄もある。 | — | [test_console_shows_approved_operations_and_manual_url](../../../packages/frontend/tests/test_required_product_views.py#L331) |
| 商品・環境・本人に対応する承認だけを抽出し、同じ申請先を重複して表示しない。 | — | [test_docs_offers_only_current_approved_environment](../../../packages/frontend/tests/test_required_product_views.py#L356) |
| 本人用の承認は同じ商品とプロジェクトで本人に使える個人認証情報だけを選択肢にする。 | — | [test_docs_credential_choices_respect_grant](../../../packages/frontend/tests/test_required_product_views.py#L378) |
| 一時停止している商品では実行ボタンを表示せず、直接URLを指定する別の操作は利用できる。 | — | [test_suspended_console_omits_execution](../../../packages/frontend/tests/test_required_product_views.py#L409) |
| 提供者に届いた承認待ち申請に、申請時の規約、回答、段階ごとの判断と承認・却下を表示する。 | — | [test_incoming_pending_request_shows_review_evidence](../../../packages/frontend/tests/test_required_product_views.py#L418) |
| 掲載停止の商品を申請画面で開くと利用申請を送信できない。 | — | [test_application_page_for_unlisted_product](../../../packages/frontend/tests/test_required_product_views.py#L454) |
| プロジェクトに所属していない利用者は、個人ワークスペースで利用申請を始められる。 | — | [test_application_personal_workspace](../../../packages/frontend/tests/test_required_product_views.py#L462) |
| 提供者が指定した環境で申請項目と承認段階を追加・削除すると、対応する一覧だけが更新される。 | 申請項目の追加と削除で回答欄の行数が変化する<br>承認段階の追加と削除で担当順の行数が変化する | [test_offer_editor_adds_and_removes_rows](../../../packages/frontend/tests/test_required_product_views.py#L510) |
| 環境を切り替えると、その環境の利用条件を表示し、前の環境に固有の条件を隠す。 | — | [test_application_environment_switches_terms](../../../packages/frontend/tests/test_required_product_views.py#L542) |
| 操作ごとの仕様は複数の本文形式、応答コード、説明と任意入力の例を表示する。 | — | [test_openapi_documents_response_media_and_input_examples](../../../packages/frontend/tests/test_required_product_views.py#L562) |
| 仕様に複数の型を許した場合、配列内の型の選択肢を入力欄の案内で確認できる。 | — | [test_openapi_displays_union_array_types](../../../packages/frontend/tests/test_required_product_views.py#L599) |
| APIクライアントでは、認証情報で許可した操作を選んだときだけ対応する実行欄を表示する。 | — | [test_console_changes_execution_by_selected_operation](../../../packages/frontend/tests/test_required_product_views.py#L612) |
| カタログに一致する商品がないときは0件と明示して次の検索を案内する。 | — | [test_empty_catalog_offers_new_search](../../../packages/frontend/tests/test_required_product_views.py#L642) |
| 提供一覧では公開済み商品と未掲載商品の状態を行ごとに区別できる。 | — | [test_provider_inventory_distinguishes_listing_status](../../../packages/frontend/tests/test_required_product_views.py#L651) |
| 提供者の詳細画面に現在の掲載状態に合った公開操作と、既存の利用権を別々に示す。 | — | [test_provider_publication_buttons_follow_status](../../../packages/frontend/tests/test_required_product_views.py#L682) |
| 許可された操作が限定された商品では、対象操作の入力と応答だけを実行できる。 | — | [test_operation_list_honors_user_scope](../../../packages/frontend/tests/test_required_product_views.py#L696) |
| 未承認でも商品仕様の操作・本文形式・応答を閲覧でき、その操作の実行には承認を求める。 | — | [test_docs_show_multi_media_and_approval_requirement](../../../packages/frontend/tests/test_required_product_views.py#L716) |
| 提供者の公開条件フォームは公開先なしと任意属性の値による限定公開を区別して表示する。 | 限定公開で公開先がない商品には属性値のチェックが付かない<br>社員に限定した商品では社員だけが登録済みの公開条件として選択される | [test_restricted_visibility_displays_selected_metadata_values](../../../packages/frontend/tests/test_required_product_views.py#L778) |
| 公開審査の担当者には商品への入口を、管理者には承認順の編集欄を表示する。 | — | [test_publication_inbox_shows_assigned_reviews_and_admin_settings](../../../packages/frontend/tests/test_required_product_views.py#L818) |
| 下書きの現在の担当者がガイドラインと責任者を確認し、申請に判断を記録できる。 | — | [test_publication_detail_shows_responsibility_and_current_reviewer](../../../packages/frontend/tests/test_required_product_views.py#L875) |
| 同じ担当を含む三段階でも承認済み・承認待ち・未到達を申請順に表示する。 | — | [test_owner_sees_publication_progress](../../../packages/frontend/tests/test_required_product_views.py#L905) |
| 同じ担当を含む経路の現在地、各段階の判断と申請の終了を区別できる。 | — | [test_applicant_sees_request_progress](../../../packages/frontend/tests/test_required_product_views.py#L933) |
| 明示した例の値を保ち、例がないJSON本文では参照先の型と列挙値を使う。 | — | [test_request_body_example_uses_declared_values_and_nested_types](../../../packages/frontend/tests/test_required_product_views.py#L974) |
| 個人ワークスペースの全環境が利用中・承認待ちなら詳細にも申請画面にも新規申請の入口を出さない。 | — | [test_existing_application_links](../../../packages/frontend/tests/test_required_product_views.py#L993) |
| 応答例を閲覧できる公開操作だけに模擬実行を表示する。 | — | [test_mock_responses_require_publication](../../../packages/frontend/tests/test_required_product_views.py#L1019) |
| 検索で該当商品がなくても関連する手順へ進め、提供一覧では初回登録と再検索を区別する。 | — | [test_catalog_recommends_guides_and_distinguishes_empty_inventory](../../../packages/frontend/tests/test_required_product_views.py#L1035) |
| 図を選択して条件と依存を変更し、再認証後の復元と中間段階の削除で誤った合流を作らない。 | — | [test_edit_restore_and_remove_review_node](../../../packages/frontend/tests/test_review_flow_editor.py#L14) |
| 先に終わった並列段階・条件対象外・却下理由を、申請時の担当に対応させて表示する。 | — | [test_parallel_progress_labels](../../../packages/frontend/tests/test_review_flow_editor.py#L88) |
| 最新条件の結果だけを表示し、非公開の候補、担当者なし、対象外の段階を区別する。 | — | [test_trial_result_respects_visibility_and_current_form](../../../packages/frontend/tests/test_review_flow_editor.py#L116) |
| 兼務時にも現在の権限を持つ作業だけに移動できる。 | 利用者は探索へ進む<br>提供者は担当作業へ進む<br>管理者は運営に進む<br>兼務者は双方の作業へ進む | [test_home_exposes_only_permitted_work](../../../packages/frontend/tests/test_role_workflows.py#L47) |
| 公開審査に現在の商品だけの接続確認結果・責任者・許可操作を表示する。 | 許可操作を制限しない<br>照会の操作だけを許可する<br>すべての操作を非表示にする | [test_review_material_obeys_visible_operations](../../../packages/frontend/tests/test_role_workflows.py#L67) |
| 担当外の商品と終了予定の重複登録をフォームから選べない。 | 担当外の商品には操作を表示しない<br>全環境を予約済み<br>未予約の環境だけを選択できる | [test_retirement_form_limits_environment](../../../packages/frontend/tests/test_role_workflows.py#L107) |
| 入力不足と取消では更新せず、確定時は旧版の版番号と指定した環境を送る。 | 移行先が空なら入力を求める<br>利用者が予約を取り消す<br>利用者が予約を確定する | [test_retirement_confirmation_targets_one_version](../../../packages/frontend/tests/test_role_workflows.py#L134) |
| 公開操作から生成したクライアントは最新版を示し、同名になりうる商品パスを区別する。 | — | [test_release_sdk_follows_published_contract](../../../packages/frontend/tests/test_role_workflows.py#L166) |
| 複数の申請者・所属・環境がある場合も、利用・審査確認・再申請を正しい対象に結び付ける。 | — | [test_application_actions_distinguish_project_environment_and_requester](../../../packages/frontend/tests/test_role_workflows.py#L211) |
| 画面内の入力不備と不具合を区別し、商品と本人の識別子だけを残す。 | — | [test_screen_error_context](../../../packages/frontend/tests/test_screen_logs.py#L14) |
| API呼び出しには登録済み画面の識別子だけを付加する。 | — | [test_request_carries_screen](../../../packages/frontend/tests/test_screen_logs.py#L34) |
| 独立した画面ファイルを追加すると配布物に入り、URLからデータ取得と描画までできる。 | — | [test_new_screen_is_packaged_loaded_and_rendered](../../../packages/frontend/tests/test_screen_registry.py#L19) |
| 全画面の置き場所をメニュー分類または親画面の分類と照合する。 | — | [test_screen_files_match_their_navigation_groups](../../../packages/frontend/tests/test_screen_registry.py#L86) |
| 既存の固定・詳細URLを解決し、役割に応じたメニューを従来の順序で表示する。 | — | [test_existing_routes_and_role_menus](../../../packages/frontend/tests/test_screen_registry.py#L107) |
| 別の画面が登録済みのURLを使うと重複したパスを示して失敗する。 | — | [test_duplicate_screen_path_is_rejected](../../../packages/frontend/tests/test_screen_registry.py#L134) |
| すべての画面がサーバーの認可定義に一度だけ登録される。 | — | [test_screen_policy_inventory](../../../packages/frontend/tests/test_screen_registry.py#L148) |
| 旧APIの完全な本人情報だけで互換表を参照し、現行APIの明示的な拒否を優先する。 | — | [test_old_profile_uses_projection_only_for_missing_field](../../../packages/frontend/tests/test_screen_registry.py#L158) |
| 履歴の復元は直前のURLと最新の許可を使い、拒否後は保存済みの表示を破棄する。 | — | [test_history_checks_permission_before_restoring_previous_location](../../../packages/frontend/tests/test_screen_registry.py#L174) |
| 自分の問い合わせと運営あてを分け、完了した利用申請を要対応列から除く。 | — | [test_task_board_scopes_and_pages](../../../packages/frontend/tests/test_task_board.py#L13) |
| 表示中のカードの移動だけを一度確定し、外部・キャンセル済みの移動は無視する。 | — | [test_drop_submits_only_current_card](../../../packages/frontend/tests/test_task_board.py#L63) |
| 旧版では受付順の一ページから二列を作り、権限拒否や通信失敗では旧版の一覧に切り替えない。 | — | [test_board_after_server_rollback](../../../packages/frontend/tests/test_task_board.py#L88) |
| 競合後は同じページを読み直し、古い操作や復旧失敗から業務更新を繰り返さない。 | — | [test_conflict_refresh_and_retry](../../../packages/frontend/tests/test_task_board.py#L110) |
| 全件・自分の担当・指定プロジェクトで個人宛てと他人宛ての段階を区別する。 | — | [test_assigned_review_scope](../../../packages/frontend/tests/test_task_board.py#L133) |
| 商品名が同じ利用申請でも一覧で申請元と環境を読み分け、受付番号は詳細で確認する。 | — | [test_same_name_request_cards](../../../packages/frontend/tests/test_task_board.py#L187) |
| 未読み込み時に復旧操作を示し、無効な絞り込みでも途中判断と旧履歴を表示する。 | — | [test_empty_board_and_intermediate_history](../../../packages/frontend/tests/test_task_board.py#L214) |
| 確認待ち・完了・途中判断と旧版履歴をそれぞれ選べるチケットとして表示する。 | — | [test_board_history_tickets](../../../packages/frontend/tests/test_task_board.py#L238) |
| 戻る・進むを繰り返しても同じページ、絞り込み、カードの画面内位置を維持する。 | — | [test_task_detail_history](../../../packages/frontend/tests/test_task_board.py#L287) |
| 競合から再取得した一覧に履歴が戻るときだけ、更新結果の通知を復元する。 | — | [test_conflict_notice_on_return](../../../packages/frontend/tests/test_task_board.py#L337) |
| 共有文面にはキーと件名と絶対URLを入れ、拒否されたときは手動コピーを案内する。 | — | [test_shared_task_clipboard](../../../packages/frontend/tests/test_task_board.py#L374) |
| 直接開くたびに一件を再取得し、閲覧できなくなったタスクの表示とコピー操作を消す。 | — | [test_shared_task_refresh](../../../packages/frontend/tests/test_task_board.py#L393) |
| 確認待ちが減ると存在する最終ページだけが表示され、完了列の位置を維持する。 | — | [test_awaiting_page_disappears_during_refresh](../../../packages/frontend/tests/test_task_board.py#L414) |
| 未回答は運営だけが回答でき、回答後は確認待ちの本人だけに完了操作が出る。 | — | [test_inquiry_detail_controls_follow_state](../../../packages/frontend/tests/test_task_board.py#L439) |
| プロジェクト担当の候補と未割当を表示し、個人・役割宛てには変更欄を出さない。 | — | [test_assignment_choices_and_direct_reviewer](../../../packages/frontend/tests/test_task_board.py#L456) |
| 処理中はボードの再取得に委ね、空の共有キーでは他のタスクを取得しない。 | — | [test_shared_task_refresh_uses_board_only_with_offsets](../../../packages/frontend/tests/test_task_board.py#L472) |
| 日・時間・分単位の経過を区別し、0件の列は選択した場合だけ開く。 | — | [test_task_age_and_empty_lanes](../../../packages/frontend/tests/test_task_board.py#L490) |
| 公開審査では閲覧可能な商品だけを受け取り、担当者、未割当、審査待ちを区別する。 | — | [test_review_material_and_current_owner](../../../packages/frontend/tests/test_task_board.py#L506) |
| 要対応への切替と解除でURLと一覧を更新し、他の絞り込みでは取得済みの列を保つ。 | — | [test_actionable_scope_history](../../../packages/frontend/tests/test_task_board.py#L540) |
| 共有リンクの種類に応じて審査・問い合わせ・履歴の該当レコードだけを表示する。 | — | [test_shared_task_opens_matching_detail](../../../packages/frontend/tests/test_task_board.py#L562) |
| 本人の申請を先に表示し、他の申請者が所属先に取得した利用権を別に示す。 | — | [test_personal_requests_groups_own_before_shared](../../../packages/frontend/tests/test_task_board.py#L591) |
| 部署を10件ずつ表示し、次ページとプロジェクト一覧では該当する対象だけを開ける。 | — | [test_directory_pages_filter_before_paginating](../../../packages/frontend/tests/test_workspace_screens.py#L50) |
| 直接所属の利用者をユーザー名・氏名・メールアドレス・担当ロールに分け、管理者にだけ操作列を表示する。 | — | [test_direct_members_have_aligned_table_columns](../../../packages/frontend/tests/test_workspace_screens.py#L68) |
| 権限と種類が一致する対象だけの利用統計を取得し、管理者専用の編集フォームを分離する。 | — | [test_scoped_monitor_and_edit_routes](../../../packages/frontend/tests/test_workspace_screens.py#L123) |
| 管理者にだけ移管・削除を表示し、移管先には同種の別組織だけを提示する。 | — | [test_unit_retirement_actions_are_admin_only](../../../packages/frontend/tests/test_workspace_screens.py#L158) |
| プロジェクト単位の集計であることを案内し、所属メンバーをユーザー名と氏名を含む表で表示する。 | — | [test_project_monitor_shows_members_as_a_table](../../../packages/frontend/tests/test_workspace_screens.py#L174) |

### インフラ（23項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| 業務ログの購読からS3・通知関数・SNSまでの接続と通知関数の独立監視を照合する。 | — | [test_lambda_alert_coverage](../../../packages/infra/tests/test_alerts.py#L20) |
| 複数ストリームを日本語の1通にまとめ、サイズ超過、重複配送、送信失敗を区別する。 | — | [test_alert_batch_email](../../../packages/infra/tests/test_alerts.py#L74) |
| 同一セッションの別要求を混ぜず、空ページの後の関連ログと上流の応答を本文で確認できる。 | — | [test_alert_contains_invocation_history](../../../packages/infra/tests/test_alerts.py#L151) |
| 2通目の一時失敗後は確定済みの本文と連番を使い、未送信部分だけを再送する。 | — | [test_resume_split_alert](../../../packages/infra/tests/test_alerts.py#L199) |
| 各リソース型の全件に空白以外の用途が合成されることをCDKで検査する。 | — | [test_every_resource_has_description](../../../packages/infra/tests/test_cdk_regression.py#L29) |
| 標準構成のリソース型と論理ID、スタック出力をスナップショットと照合する。 | — | [test_cloudformation_structure_matches_snapshot](../../../packages/infra/tests/test_cdk_regression.py#L40) |
| AWS Solutionsの全ルールを実行し、記録済み以外の指摘がないことを確認する。 | — | [test_cdk_nag_detects_no_new_findings](../../../packages/infra/tests/test_cdk_regression.py#L62) |
| ロジック変更で関数だけが更新され、依存変更で共有Layerだけが更新される。 | — | [test_backend_layer_changes_only_with_dependencies](../../../packages/infra/tests/test_cdk_regression.py#L78) |
| 関数コード、判定用の依存、重みを個別に更新し、他の配布物が変化しないことを確認する。 | — | [test_model_layer_changes_are_isolated](../../../packages/infra/tests/test_cdk_regression.py#L120) |
| 3環境のサンプルAPIがすべてPython 3.15で動作する構成になっている。 | — | [test_sample_functions_use_python_315](../../../packages/infra/tests/test_cdk_regression.py#L174) |
| 判定・ツール選択・生成の各関数の配備が完了してからDB移行を開始する。 | — | [test_schema_waits_for_chat_models](../../../packages/infra/tests/test_cdk_regression.py#L181) |
| API Gatewayの全HTTP統合先がFastAPIを配備したLambdaであることを確認する。 | — | [test_gateway_http_integrations_use_fastapi](../../../packages/infra/tests/test_cdk_regression.py#L195) |
| ポータルと提供元のAPI IDが異なり、3環境の登録先・IAMルート・Lambdaが対応する。 | — | [test_sample_gateway_bindings](../../../packages/infra/tests/test_cdk_regression.py#L213) |
| コミットだけの変更、単独の関数変更、共有Layer変更で発行対象と切り戻し先を照合する。 | — | [test_published_versions_follow_only_their_function_inputs](../../../packages/infra/tests/test_cdk_regression.py#L269) |
| 指定した公開版だけを固定し、移行用・未知の関数・複数指定・不正な番号を拒否する。 | — | [test_rollback_alias_selects_one_published_version](../../../packages/infra/tests/test_cdk_regression.py#L330) |
| 標準構成の全LambdaとAPIからログ一覧を再生成し、掲載版との相違を検出する。 | — | [test_published_log_inventory](../../../packages/infra/tests/test_cdk_regression.py#L353) |
| 常時稼働の構成を置かず、Lambdaのメモリ・タイムアウトとログ保存期間を制限する。 | — | [test_cost_drivers_are_bounded](../../../packages/infra/tests/test_cost.py#L13) |
| チャット処理と3モデルを分離し、予約枠を要求せず所定のメモリと作業領域で実行する。 | — | [test_chat_uses_separate_on_demand_python_functions](../../../packages/infra/tests/test_cost.py#L45) |
| 非公開S3、呼び出しの認可、キャッシュと配信の設定が設計どおりである | — | [test_access_boundaries](../../../packages/infra/tests/test_stack.py#L15) |
| すべてのリソースに管理情報を付け、タグ対応リソースには同じ値を付ける | サンプル付きの標準構成を検証<br>独自プロジェクト構成を検証 | [test_every_resource_has_ownership](../../../packages/infra/tests/test_stack.py#L175) |
| 既存リソースの論理IDと分割後の所属が対応する | — | [test_existing_resources_keep_their_logical_ids](../../../packages/infra/tests/test_stack.py#L240) |
| 提供先の所有者・環境・種類とARNを検査し、不正な接続設定で配備を進めない。 | — | [test_upstream_bindings_validate_target_and_secret](../../../packages/infra/tests/test_stack.py#L250) |
| 配備用スタックのIAMリソースを論理名で識別できる。 | — | [test_deployment_resource_names](../../../packages/infra/tests/test_stack.py#L274) |

### データベース（11項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| 実際のテーブルと列に業務名が対応し、Alembicの内部テーブルにも説明がある。 | — | [test_every_column_is_documented_including_schema_version](../../../packages/database/tests/test_design_metadata.py#L8) |
| コメントの次の行にある最初の文字列だけを業務名に対応付ける。 | — | [test_labels_follow_the_first_literal_on_each_annotated_line](../../../packages/database/tests/test_design_metadata.py#L19) |
| Aurora DSQL では公開スキーマの現行カラム名をシステムカタログから取得する | — | [test_dsql_column_names_use_the_system_catalog](../../../packages/database/tests/test_migration_columns.py#L8) |
| 構築中の索引は作り直さずに待ち、有効な索引は直ちに再利用する。 | — | [test_dsql_index_resumes_without_restarting](../../../packages/database/tests/test_migration_indexes.py#L9) |
| 失敗した構築だけを作り直し、再構築に失敗したら移行を停止する。 | — | [test_dsql_failed_index_rebuild_requires_valid_catalog](../../../packages/database/tests/test_migration_indexes.py#L20) |
| 新規構築の時間上限に達したら版を進めず、次の呼び出しで再開できる。 | — | [test_dsql_pending_index_times_out](../../../packages/database/tests/test_migration_indexes.py#L32) |
| DB定義がモデルと一致し、旧版のデータを移行できる | — | [test_schema_matches_models_and_replays](../../../packages/database/tests/test_migrations.py#L12) |
| DDLが完了して版番号の記録だけが失われた場合も、データを保持して再適用できる。 | — | [test_schema_upgrade_can_resume_after_all_ddl](../../../packages/database/tests/test_migrations.py#L67) |
| Aurora DSQL 接続では Amazon ルート CA を含むバンドルで証明書とホスト名を検証する。 | — | [test_dsql_uses_a_bundled_ca_for_full_tls_verification](../../../packages/database/tests/test_session.py#L10) |
| 移行先端の全物理表で列の型・NULL許容・主キー・一意制約が各形式仕様と一致する。 | — | [test_migrated_tables_match_quint](../../../packages/database/tests/test_table_migrations.py#L123) |
| 各版を一段ずつ適用・取消・再適用し、既存値の保持と追加表・列の値の破棄を確認する。 | — | [test_each_revision_preserves_data_and_restores_schema](../../../packages/database/tests/test_table_migrations.py#L212) |

### ブラウザーE2E（60項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| ユーザー管理で別の管理者を追加し、権限の表示を確認してから剥奪できる。 | — | [test_manage_admin_role](../../../tests/e2e/browser/test_admin_roles.py#L13) |
| 履歴保存の説明が折り返しても、両ボタンとチェック欄が別々の行に収まる。 | — | [test_wrapped_history_label_keeps_action_rows](../../../tests/e2e/browser/test_api_docs.py#L178) |
| OpenAPIの型からパス・クエリ・JSONを入力し、選択したキーでHTTPSの送料計算を実行する | — | [test_openapi_key_console](../../../tests/e2e/browser/test_api_docs.py#L213) |
| ホームから5操作で指定した呼び出しの200応答と開始・終了だけを確認できる。 | PC幅で照合する<br>スマートフォン幅で照合する | [test_five_action_trace](../../../tests/e2e/browser/test_audit_shortcut.py#L20) |
| 通常・主要ボタンは各配色で待機中だけ文字と同色のアイコンを表示する。 | — | [test_busy_icon_follows_button_color](../../../tests/e2e/browser/test_busy_icon.py#L11) |
| 入力を中止すると元の一覧が再表示され、業務更新の送信と保存結果の変更がともにゼロになる。 | — | [test_cancel_creation](../../../tests/e2e/browser/test_cancel_creation.py#L22) |
| ブラウザーで3方式を発行し、実時計で1分後に更新、シークレット変更・失効まで確認する | — | [test_credentials_console](../../../tests/e2e/browser/test_credentials_console.py#L18) |
| 提供者が公開・自動承認・委任の条件を保存し、部署リーダーが個人申請を画面から却下する | — | [test_provider_policy_console](../../../tests/e2e/browser/test_delegation_console.py#L17) |
| 200・400・1,000文字の本文を保存して再編集し、詳細とプレビューのMarkdown表示を照合する。 | — | [test_product_description_round_trip](../../../tests/e2e/browser/test_description.py#L62) |
| プロジェクト詳細の現在地と目的別リンクが一段に並び、狭幅でも末尾まで操作できる。 | — | [test_project_header_scroll](../../../tests/e2e/browser/test_layout.py#L101) |
| 6種類の権限で全メニューを開き、狭幅と広幅で余白・操作領域・横あふれを検査する。 | — | [test_role_screen_layout](../../../tests/e2e/browser/test_layout.py#L270) |
| 表内の操作を許容し、表の前後に置いた操作が境界に近すぎる場合と重なる場合を検知する。 | — | [test_table_action_clearance](../../../tests/e2e/browser/test_layout.py#L368) |
| 管理者が招待時に氏名を入力し、本人の表示名とともに兼務先に表示して監査を確認する。 | — | [test_member_profile_management](../../../tests/e2e/browser/test_member_profile_console.py#L16) |
| 雇用区分を登録して利用者に割り当てると本人のプロフィールに値が表示される。 | — | [test_metadata_assignment_console](../../../tests/e2e/browser/test_metadata_console.py#L12) |
| 管理者が部署リーダーへの公開を選ぶと、上長の一覧に部下の兼務先だけが追加される。 | — | [test_metadata_supervisor_console](../../../tests/e2e/browser/test_metadata_console.py#L56) |
| 運用担当が検証環境の実呼び出し1件と本番環境の0件を選んで照合する。 | — | [test_monthly_latency_view](../../../tests/e2e/browser/test_monthly_latency.py#L14) |
| 提供者が利用者の操作を選び、送料1,400円のHTTPS応答と権限変更直後の転送停止を照合する | — | [test_person_operation_console](../../../tests/e2e/browser/test_operation_console.py#L18) |
| デモの提供者と利用者が公開・申請・承認・実行・権限取消を画面で完了できる | — | [test_user_flow](../../../tests/e2e/browser/test_portal.py#L29) |
| ログイン直後のチャットで商品と手順を調べ、運営への問い合わせを明示的に送信できる。 | — | [test_home_chat_and_inquiry](../../../tests/e2e/browser/test_portal.py#L34) |
| 入力中の画面・API・手順の候補を開き、候補を選ばず検索しても関連記事を読める。 | — | [test_header_search_suggestions](../../../tests/e2e/browser/test_portal.py#L124) |
| 利用者が問い合わせ画面から送信すると受付番号が表示され、再訪しても回答待ちの履歴を確認できる。 | — | [test_submit_from_inquiries](../../../tests/e2e/browser/test_portal.py#L180) |
| 24業務・20拠点の公開480件を全件照合し、PC・スマートフォンの検索とページ送りを確認する | — | [test_large_catalog](../../../tests/e2e/browser/test_portal.py#L234) |
| 11月の外観変更を反映した明暗テーマの文字コントラストとキーボード操作を確認する | — | [test_console_visual_modes](../../../tests/e2e/browser/test_portal.py#L359) |
| 3役で利用状況、ユーザー管理、名称で選んだ宛先への通知、ログ保存、掲載終了を確認する。 | — | [test_governance_console](../../../tests/e2e/browser/test_portal.py#L482) |
| スマートフォンで本人確認すると別タブでもカタログを開け、ログアウトは両方に反映される。 | — | [test_portal_login_on_mobile](../../../tests/e2e/browser/test_portal.py#L674) |
| 登録用QRを先に表示し、設定コードを開いてコピー・再収納してから登録できる。 | — | [test_mfa_registration_codes](../../../tests/e2e/browser/test_portal.py#L747) |
| 申請前の商品詳細閲覧が管理画面に反映され、閲覧者と所属プロジェクトを確認できる。 | — | [test_catalog_interest_screen](../../../tests/e2e/browser/test_portal.py#L816) |
| 商品を公開し、利用者が商品詳細から利用申請できる | — | [test_publish_and_apply_from_product_page](../../../tests/e2e/browser/test_product_publication.py#L19) |
| 本番の公開URLと検証の割り当て済み接続先を保存し、再編集時に両方を表示する。 | — | [test_save_public_destination](../../../tests/e2e/browser/test_product_publication.py#L159) |
| 不正な商品定義は選択直後に修正箇所を表示し、修正したYAMLと変換後のJSONで公開申請できる。 | — | [test_check_definition_before_publication](../../../tests/e2e/browser/test_product_publication.py#L229) |
| 本人が却下行から3操作で本番の個人申請を再提出し、重複申請は拒否される。 | PCで再申請する<br>スマートフォンで再申請する | [test_reapply_shortcut](../../../tests/e2e/browser/test_reapply_shortcut.py#L19) |
| 承認待ちの共有申請は詳細と直接URLで再提出できず、環境・対象を切り替えると申請できる。 | — | [test_application_status_by_target](../../../tests/e2e/browser/test_reapply_shortcut.py#L50) |
| 全項目の条件を表示部品に渡し、両配色でラベル先頭の赤い記号が必須時だけ見える。 | — | [test_required_label_colors](../../../tests/e2e/browser/test_rendered_input_labels.py#L18) |
| 実行レポートの画像をオフラインで拡大し、キーボード・タッチ・印刷でも確認できる | — | [test_report_image_viewer](../../../tests/e2e/browser/test_report_images.py#L14) |
| 利用者が承認待ちの申請を取り下げると画面に反映され、同じ環境に再申請できる。 | — | [test_withdraw_pending](../../../tests/e2e/browser/test_requirement_flows.py#L58) |
| 提供者が入力を保持したまま形式を修正し、同じ利用者で再ログインして編集を再開できる。 | — | [test_editor_keeps_input_on_error_and_session_expiry](../../../tests/e2e/browser/test_requirement_flows.py#L101) |
| 利用者が商品画面で旧版と新版の版番号、追加された操作と提供者の説明を確認できる。 | — | [test_release_history](../../../tests/e2e/browser/test_requirement_flows.py#L140) |
| 部署リーダーの判断が済むまで提供者は承認できず、最終承認後に呼び出しが成功する。 | — | [test_ordered_review](../../../tests/e2e/browser/test_requirement_flows.py#L206) |
| 拒否を記録した対象APIを管理者が一時停止し、許可済みの呼び出しだけを対象別に止められる。 | — | [test_admin_stops_target_after_denial](../../../tests/e2e/browser/test_requirement_flows.py#L295) |
| 利用者が2ページ目の1件を開き、同じリクエストIDで質問と問い合わせを送れる。 | — | [test_access_log_detail_and_support](../../../tests/e2e/browser/test_requirement_flows.py#L343) |
| 月をまたぐ日付の選択・時刻の直接入力・不正な期間の修正・相対期間への復帰を確認する。 | — | [test_access_log_calendar_period](../../../tests/e2e/browser/test_requirement_flows.py#L402) |
| 部署リーダーが配下の別人の呼び出しを監査し、リーダー解除後は詳細を再表示できない。 | — | [test_lead_access_audit](../../../tests/e2e/browser/test_requirement_flows.py#L449) |
| 監査担当が他の利用者のアクセスと業務監査を同じIDで照合し、両方の記録を保存できる。 | — | [test_auditor_cross_checks_exports](../../../tests/e2e/browser/test_requirement_flows.py#L489) |
| 提供者が商品ごとのトークンの上限を短縮すると、利用者による上限超過の発行を拒否する。 | — | [test_provider_shortens_token_lifetime](../../../tests/e2e/browser/test_requirement_flows.py#L544) |
| 申請者が自分の一覧から中間承認後の現在地と残りの担当を確認できる。 | — | [test_applicant_tracks_review](../../../tests/e2e/browser/test_requirement_flows.py#L570) |
| 通知から公開承認依頼と問い合わせを開き、判断と回答が保存された列を確認する。 | — | [test_notification_task_board](../../../tests/e2e/browser/test_requirement_flows.py#L607) |
| 審査ボードで同僚を指名し、自分への引継ぎ後だけ本人が承認できる。 | — | [test_assign_review_from_board](../../../tests/e2e/browser/test_requirement_flows.py#L711) |
| 古い確認待ちが初期表示され、完了のページ移動と回答確認を経ても正しい列に一度だけ現れる。 | — | [test_confirmation_page_boundary](../../../tests/e2e/browser/test_requirement_flows.py#L781) |
| 幅320pxで部署が未登録・1件・複数件のとき、説明や一覧と作成操作の余白を保つ。 | — | [test_mobile_department_directory](../../../tests/e2e/browser/test_requirement_flows.py#L868) |
| 12件の要対応をスマホ幅で選べ、空の列も件数ボタンから確認できる。 | — | [test_compact_task_board](../../../tests/e2e/browser/test_requirement_flows.py#L901) |
| 図で並列・合流・条件を編集し、公開ポリシーと環境別の利用条件に保存する。 | — | [test_design_review_flow](../../../tests/e2e/browser/test_review_flow.py#L13) |
| 申請・監査画面で実際に取得したAPIが、共通または画面別の静的候補に含まれる。 | — | [test_observed_screen_usage](../../../tests/e2e/browser/test_screen_usage.py#L12) |
| 検証環境の持続レートと集中件数を保存・解除し、設定APIの結果と照合する。 | — | [test_provider_changes_traffic_limits](../../../tests/e2e/browser/test_traffic_limits.py#L12) |
| 役割と検索語で使い方を絞り込み、手順から対象画面を開ける | — | [test_usage_guide](../../../tests/e2e/browser/test_usage_guide.py#L17) |
| 担当する役割で記事を開き、各手順の説明・赤枠・確認結果を読み、案内された業務画面に移れる。 | — | [test_guide_walkthrough](../../../tests/e2e/browser/test_usage_guide.py#L137) |
| 提供者が旧版の終了を予約し、利用者が通知から新版の利用を申請できる。 | — | [test_migrate_to_new_version](../../../tests/e2e/browser/test_version_migration.py#L14) |
| 管理者が組織階層と兼務を設定し、リーダーがキー・利用状況・停止と再開を操作する | — | [test_workspace_key_console](../../../tests/e2e/browser/test_workspace_console.py#L30) |
| finance の利用者には所属先が1件だけ表示され、未所属の詳細URLを開いても情報は表示されない | — | [test_consumer_project_directory](../../../tests/e2e/browser/test_workspace_console.py#L215) |
| 管理画面で部署を移管して子部署を引き継ぎ、未使用の子部署を削除できる。 | — | [test_retire_workspace_units](../../../tests/e2e/browser/test_workspace_console.py#L240) |
| 狭幅・中幅・広幅で部署の件数と作成操作が表の左右に揃い、説明と表から間隔が空く。 | — | [test_department_directory_layout](../../../tests/e2e/browser/test_workspace_console.py#L281) |

### 開発ツール（297項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| 組織削除のE2Eを追加すると、別の要件を同時に編集しても未登録として検出する。 | — | [test_orphan_journey_cannot_pass_with_unrelated_requirement](../../../packages/tools/tests/test_acceptance_history.py#L40) |
| 12商品から24商品への期待値変更は、同じ検査を参照する全要件に新しい理由を求める。 | — | [test_history_requires_each_owning_requirement](../../../packages/tools/tests/test_acceptance_history.py#L55) |
| 配備後のテストをPR受入と区別し、廃止した配備先テストの参照が残れば検出する。 | — | [test_deployed_test_requires_its_actual_deployment_link](../../../packages/tools/tests/test_acceptance_history.py#L85) |
| 商品台帳の整形だけなら通り、テストを変えずに商品を追加した場合も参照元の理由を求める。 | — | [test_implementation_change_without_test_change_requires_history](../../../packages/tools/tests/test_acceptance_history.py#L100) |
| 組織処理の説明だけの変更は許可し、実行条件の変更と原本指定の解除には理由を求める。 | — | [test_source_binding_survives_formatting_and_requires_reason_to_remove](../../../packages/tools/tests/test_acceptance_history.py#L116) |
| PRの必須計画ジョブは取得した全履歴とPRのベースSHAから受入テストを逆引きする。 | — | [test_verify_requires_history_comparison](../../../packages/tools/tests/test_acceptance_history.py#L133) |
| 別モジュールの判定と上位fixtureの変更を検出し、未使用関数と説明だけの変更を除外する。 | — | [test_shared_imports_and_fixtures_follow_each_git_revision](../../../packages/tools/tests/test_acceptance_history.py#L148) |
| テストクラスから相対インポートした関数とfixtureをたどり、別モジュールの判定変更を検出する。 | — | [test_class_case_tracks_relative_helpers_and_injected_fixtures](../../../packages/tools/tests/test_acceptance_history.py#L189) |
| 標準構成の接続を描き、認可経路の変更と生成モデルの切り離しを反映する。 | — | [test_overview_tracks_deployed_routes_and_models](../../../packages/tools/tests/test_architecture_overview.py#L18) |
| 地域別の値を対象地域とその他に分け、公式値の変更・行の欠落・重複を検出する。 | — | [test_region_and_quota_drift](../../../packages/tools/tests/test_aws_quotas.py#L24) |
| テンプレートと許可操作から必要な公式表だけを読み、取得失敗時には掲載版を維持する。 | — | [test_stack_and_policy_select_sources](../../../packages/tools/tests/test_aws_quotas.py#L44) |
| 管理者がいないときだけメールで招待し、作成したユーザーの識別子を次のジョブに渡す。 | — | [test_invite_delivers_password_by_email](../../../packages/tools/tests/test_bootstrap_admin.py#L29) |
| 管理者が既にいるときは招待と権限付与の両方を省く。 | — | [test_existing_admin_skips_writes_in_both_jobs](../../../packages/tools/tests/test_bootstrap_admin.py#L55) |
| 同名ユーザーが存在して作成に失敗したときは権限付与用の出力を残さない。 | — | [test_collision_never_adopts_an_existing_account](../../../packages/tools/tests/test_bootstrap_admin.py#L64) |
| 招待と同じプールとユーザーなら初回ログイン用の管理権限を付与する。 | — | [test_grant_only_invited_user](../../../packages/tools/tests/test_bootstrap_admin.py#L75) |
| 招待後に同名の別ユーザーに置き換わったときは権限を付与しない。 | — | [test_replaced_user_cannot_be_promoted](../../../packages/tools/tests/test_bootstrap_admin.py#L97) |
| 招待後にスタックのプールが置き換わったときはユーザーを操作しない。 | — | [test_pool_replacement_stops_grant](../../../packages/tools/tests/test_bootstrap_admin.py#L108) |
| 招待先を設定していないときはアカウントを作成しない。 | — | [test_missing_recipient_stops_before_creation](../../../packages/tools/tests/test_bootstrap_admin.py#L117) |
| AWS CLI の照会結果を読み取り、グループ追加で応答が空でも成功する。 | — | [test_cli_returns_json_and_handles_empty_responses](../../../packages/tools/tests/test_bootstrap_admin.py#L126) |
| AWS CLI が失敗したときは操作名を示し、引数の招待先を例外に含めない。 | — | [test_cli_error_hides_invitation_address](../../../packages/tools/tests/test_bootstrap_admin.py#L139) |
| 全要件の関係者・目的・成功条件をレビュー対象にし、運用判断待ちを分ける。 | — | [test_business_purpose_scope_covers_all_requirements_and_conditions](../../../packages/tools/tests/test_business_traceability.py#L31) |
| 無関係・欠測・対象外・運用判断待ちを成功した業務目的として集計しない。 | — | [test_trace_rejects_unrelated_missing_and_pending_evidence](../../../packages/tools/tests/test_business_traceability.py#L58) |
| 正例と改善対象で、関係者・目的・検証範囲・観測結果を同じ形式で示す。 | — | [test_improved_requirements_keep_actor_purpose_scope_and_observation](../../../packages/tools/tests/test_business_traceability.py#L96) |
| 同じコミットの全要件追跡表を要件別証跡と一緒に公開する。 | — | [test_business_traceability_is_published_with_requirement_evidence](../../../packages/tools/tests/test_business_traceability.py#L117) |
| 収集順が変わっても重複や漏れなく分割し、同じファイルの条件を同じ組に置く。 | — | [test_partition_is_complete_stable_and_keeps_variants](../../../packages/tools/tests/test_ci_browser_shards.py#L40) |
| 各組が全収集結果と選択結果を保存し、担当外のテストを実行しない。 | — | [test_collection_records_all_nodes_and_runs_only_its_shard](../../../packages/tools/tests/test_ci_browser_shards.py#L48) |
| 両組のJUnit・実行分岐・画面証跡を再実行せずに既存形式へ合算する。 | — | [test_merge_preserves_all_nodes_arcs_and_evidence](../../../packages/tools/tests/test_ci_browser_shards.py#L62) |
| 収集済みの条件が欠落・重複しているJUnitを合格として集約しない。 | — | [test_missing_or_duplicate_junit_is_rejected](../../../packages/tools/tests/test_ci_browser_shards.py#L77) |
| 組の欠落・異なる先端コミット・未収集の条件を拒否する。 | — | [test_missing_or_foreign_shard_is_rejected](../../../packages/tools/tests/test_ci_browser_shards.py#L94) |
| 分岐のない計測・欠けた計測・異なる内容の同名画面証跡を拒否する。 | — | [test_coverage_and_artifact_collision_are_rejected](../../../packages/tools/tests/test_ci_browser_shards.py#L112) |
| 分割実行でも既存のカバレッジ計測器とJUnit出力規約を使用する。 | — | [test_run_shard_uses_same_coverage_runner](../../../packages/tools/tests/test_ci_browser_shards.py#L133) |
| 不正な分割数や番号を拒否し、正しい場合だけ同じ先端で実行または合算する。 | — | [test_cli_rejects_invalid_shards_and_dispatches](../../../packages/tools/tests/test_ci_browser_shards.py#L145) |
| 誤った分割番号・分割数・重複収集・未識別JUnitを拒否する。 | — | [test_manifest_metadata_and_unidentified_junit_are_rejected](../../../packages/tools/tests/test_ci_browser_shards.py#L169) |
| 説明文のみの変更は既存の全体カバレッジを引き継ぎ、実行環境の準備を省ける。 | — | [test_docs_reuse_complete_report](../../../packages/tools/tests/test_ci_scope.py#L21) |
| 要件の受入層と同時変更を合わせ、参照不明や削除では全検証に戻す。 | — | [test_requirement_scope_includes_acceptance_suites](../../../packages/tools/tests/test_ci_scope.py#L29) |
| 単体テストの変更は該当層に絞り、複数層の変更は両方を選ぶ。 | — | [test_component_tests_and_mixed_changes](../../../packages/tools/tests/test_ci_scope.py#L49) |
| CSSは画面の検証を行い、認証クライアントの変更ではCognitoの画面操作も確認する。 | — | [test_css_and_authentication_have_different_consumers](../../../packages/tools/tests/test_ci_scope.py#L62) |
| 画面のビルド処理を変えるとCSS解析とコード解析の規則も検査する。 | — | [test_frontend_builder_runs_stylesheet_and_design_policy_tests](../../../packages/tools/tests/test_ci_scope.py#L72) |
| インフラの実装変更ではCDK・監査・AWSの画面連携に必要な環境を用意する。 | — | [test_infra_and_aws_require_browser_and_assets](../../../packages/tools/tests/test_ci_scope.py#L81) |
| 計測対象コードの変更時は以前に実行行を記録した層も再計測する。 | — | [test_measured_source_invalidates_suites_that_executed_it](../../../packages/tools/tests/test_ci_scope.py#L90) |
| 保存結果がない層は比較元での補完対象にし、PRの実行対象とは区別する。 | — | [test_missing_coverage_never_becomes_a_partial_baseline](../../../packages/tools/tests/test_ci_scope.py#L99) |
| 未知の領域・依存ロック・CI定義を変更した場合は全検証を選ぶ。 | — | [test_unknown_or_shared_input_runs_all_checks](../../../packages/tools/tests/test_ci_scope.py#L111) |
| 日本語と空白を含むパスの移動と削除を移動元も含めて判定する。 | — | [test_git_diff_includes_deleted_and_both_renamed_paths](../../../packages/tools/tests/test_ci_scope.py#L125) |
| 全領域の実行行と未実行行を区別し、未読込のモデルとインフラの入口も分母に含める。 | — | [test_coverage_includes_all_runtime_layers_and_unexecuted_files](../../../packages/tools/tests/test_ci_scope.py#L147) |
| 画面変更時はその画面を実行した別の層を再計測し、無関係な層の結果を再利用する。 | — | [test_changed_screen_invalidates_only_suites_that_executed_it](../../../packages/tools/tests/test_ci_scope.py#L188) |
| 旧形式または異なる計測条件の結果は再利用せず、同じ条件の結果だけを使う。 | — | [test_cache_requires_same_coverage_policy](../../../packages/tools/tests/test_ci_scope.py#L202) |
| 比較元でブラウザーのタイムアウトだけが起きた場合に限り再計測する。 | — | [test_baseline_retry_requires_only_browser_timeouts](../../../packages/tools/tests/test_ci_scope.py#L213) |
| エージェントとモデルの変更で単体・API結合・構造・型・配布物の検査を選ぶ。 | — | [test_agent_sources_select_agent_consumers_and_deployment_checks](../../../packages/tools/tests/test_ci_scope.py#L228) |
| 移動前と同じ範囲の総カバレッジを比較に使い、古いパスのスイート別結果は再利用しない。 | — | [test_moved_agent_reuses_only_aggregate_baseline](../../../packages/tools/tests/test_ci_scope.py#L244) |
| 間接依存の更新は利用パッケージに絞り、移動した依存は変更前と変更後の両方を検証する。 | — | [test_lock_changes_follow_transitive_old_and_new_consumers](../../../packages/tools/tests/test_ci_scope.py#L261) |
| Lambdaが使う各依存宣言と推移的なロック変更は、合成と監査の両方を選ぶ。 | — | [test_lambda_dependency_changes_select_the_audit](../../../packages/tools/tests/test_ci_scope.py#L290) |
| mainは同じ計測条件で索引もある層だけを引き継ぎ、定期検証は全層を実行する。 | — | [test_main_remeasures_missing_parts_and_all_nightly](../../../packages/tools/tests/test_ci_scope.py#L304) |
| テンプレートだけの差分でも正本が指定する受入層を実行し、AWS試験を限定しない。 | — | [test_template_plan_includes_canonical_acceptance](../../../packages/tools/tests/test_ci_scope.py#L338) |
| 独立ジョブで取得したパッケージのJUnitとカバレッジを再実行せず全体に合算する。 | — | [test_parallel_package_reports_are_combined_without_rerunning](../../../packages/tools/tests/test_ci_scope.py#L365) |
| フック用リポジトリの生成処理を変えるとフックとツールの回帰テストを選ぶ。 | — | [test_git_hook_fixture_scope](../../../packages/tools/tests/test_ci_scope.py#L391) |
| 計測器、共有ログ、ビルドや検証ツールの変更が必要な消費側の検証を選ぶ。 | — | [test_shared_build_and_runtime_changes_select_consumers](../../../packages/tools/tests/test_ci_scope.py#L397) |
| ブラウザーの失敗は集約前に拒否し、成功した並列スイートのJUnitを一度だけ統合する。 | — | [test_partial_browser_result_blocks_aggregation](../../../packages/tools/tests/test_ci_scope.py#L440) |
| 受入テストの参照先が存在しない場合は実行計画を作らない。 | — | [test_invalid_acceptance_reference_stops_plan](../../../packages/tools/tests/test_ci_scope.py#L468) |
| 正常コードを変更せず、一時コピーの変更行を記録して重複する置換元を拒否する。 | — | [test_mutate_requires_unique_anchor](../../../packages/tools/tests/test_compare_decision_types.py#L12) |
| 期待する行と診断種別が一致する場合だけ検出済みとして数える。 | Pyrightの引数型違反<br>tyの引数型違反<br>mypyの引数型違反 | [test_relevant_diagnostic_requires_rule_and_line](../../../packages/tools/tests/test_compare_decision_types.py#L32) |
| チェッカーが全ファイルを成功扱いしても、変異を見逃したらゲートを失敗させる。 | — | [test_regression_fails_on_missing_diagnostic](../../../packages/tools/tests/test_compare_decision_types.py#L39) |
| 各検査器の実際の出力形式を読み、対象ファイル・行・規則が一致した診断だけを数える。 | JSONのゼロ起点の行と規則名を照合する<br>GitLab形式の行と規則名を照合する<br>JSON Linesの注記を除き、エラー行と規則名を照合する | [test_diagnostic_output_counts_only_matching_file_and_rule](../../../packages/tools/tests/test_compare_decision_types.py#L62) |
| 配布元と補完後を同一環境で比較し、配布元用設定から補完スタブだけを除く。 | — | [test_upstream_uses_same_interpreter_without_local_stubs](../../../packages/tools/tests/test_compare_decision_types.py#L111) |
| すべての試行で方向と判定幅が揃う場合だけ改善・悪化を報告する。 | — | [test_paired_measurements](../../../packages/tools/tests/test_compare_generation.py#L10) |
| 実行順、同一生成器、出力差異、入力や依存の差、未完走での判定を確認する。 | — | [test_generation_rejects_changed_conditions](../../../packages/tools/tests/test_compare_generation.py#L26) |
| 検査の直前の説明と実行条件を対応付け、シェル文字列内の偽コメントを無視する。 | — | [test_workflow_comments_follow_steps](../../../packages/tools/tests/test_completion.py#L10) |
| ブランチの下限・低下幅を合成し、非同期テストとクラスの説明を定義行から取得する。 | — | [test_rule_changes_and_test_edits_reach_document](../../../packages/tools/tests/test_completion.py#L30) |
| 旧方式で測った成果物は比較元に階層付き画面がなく計測器の他の部分が一致するときだけ使う。 | — | [test_flat_baseline_requires_equivalent_file_selection](../../../packages/tools/tests/test_coverage_baseline.py#L8) |
| 開発ツール移動前の2種類の配置と移動後の配置で、比較元のビルダーを選ぶ。 | — | [test_baseline_resolves_its_own_frontend_builder](../../../packages/tools/tests/test_coverage_baseline.py#L63) |
| 計測器の冒頭だけが旧コメント形式なら保存済みの比較値を使い、処理が変われば再計測する。 | — | [test_baseline_matches_previous_japanese_header_only](../../../packages/tools/tests/test_coverage_baseline.py#L76) |
| 新しい計測ディレクトリが比較元に存在せず他の設定が一致するときだけ計測結果を再利用する。 | — | [test_new_package_preserves_only_equivalent_baseline](../../../packages/tools/tests/test_coverage_baseline.py#L94) |
| 固定の作成ルートが増減したとき、一覧の親と必須の中止ケースの対応漏れを検出する。 | — | [test_creation_routes_have_cancellation_cases](../../../packages/tools/tests/test_creation_requirements.py#L7) |
| 全保証を層間義務へ接続し、有限検査と実装適合性の範囲を生成する。 | — | [test_cross_layer_guarantees_connect_models_and_implementation](../../../packages/tools/tests/test_cross_layer_refinement.py#L12) |
| 未接続・空虚・存在しない仮定を合格にしない。 | — | [test_cross_layer_rejects_unconnected_false_and_missing_assumptions](../../../packages/tools/tests/test_cross_layer_refinement.py#L25) |
| 承認伝播・認証迂回・環境混線・失効競合・二重確定・通知活性を区別する。 | — | [test_cross_layer_counterexamples_cover_required_failures](../../../packages/tools/tests/test_cross_layer_refinement.py#L37) |
| Verifyで生成し、同一コミットの要件証跡として公開する。 | — | [test_cross_layer_report_is_required_and_published](../../../packages/tools/tests/test_cross_layer_refinement.py#L54) |
| 各層の仮定・再生先・変異の欠落を識別し、不正な保証をレポートに載せない。 | — | [test_cross_layer_rejects_each_broken_reference](../../../packages/tools/tests/test_cross_layer_refinement.py#L65) |
| 空の出力先で生成した台帳が掲載版とバイト単位で一致する。 | — | [test_crypto_inventory_matches_published_page](../../../packages/tools/tests/test_crypto_inventory.py#L10) |
| 検証側だけの方式変更と評価から漏れた用途を個別に検出する。 | — | [test_unreviewed_algorithm_requires_reassessment](../../../packages/tools/tests/test_crypto_inventory.py#L18) |
| コミットフックが規約に沿った件名を許可し、規約外の件名を理由付きで拒否する。 | — | [test_commit_message_hook](../../../packages/tools/tests/test_delivery_contracts.py#L14) |
| mainへのマージを検証した後だけOIDCで配備し、PRでは検証を実行する。 | — | [test_merge_deploy_workflow](../../../packages/tools/tests/test_delivery_contracts.py#L32) |
| 変異後のアサーション失敗を検出に数え、収集エラーやスキップを検出件数から除く。 | — | [test_mutation_verdict](../../../packages/tools/tests/test_delivery_contracts.py#L61) |
| 同じ業務テストでも期待した観測点だけを検出とし、別の理由・対象・未実行を拒否する。 | — | [test_mutation_matches_failed_observation](../../../packages/tools/tests/test_delivery_contracts.py#L75) |
| 配備元のコミットに関数別タグを作り、再実行と既存タグの衝突を区別する。 | — | [test_release_tags_record_published_commit](../../../packages/tools/tests/test_delivery_contracts.py#L95) |
| 同じ実行を記録した障害が終了していても二つ目のIssueを起票しない。 | — | [test_repeat_of_recorded_run](../../../packages/tools/tests/test_deploy_issue_feedback.py#L58) |
| 同じ試験の別実行が失敗した場合は独立した実行へのリンクを一度記録する。 | — | [test_separate_board_failure](../../../packages/tools/tests/test_deploy_issue_feedback.py#L63) |
| 番号が前方一致する実行や利用者による参照では新規障害の通知を抑止しない。 | — | [test_unrelated_reference](../../../packages/tools/tests/test_deploy_issue_feedback.py#L69) |
| 既存記録を取得できなければ通知処理を失敗させて再試行可能にする。 | — | [test_listing_failure](../../../packages/tools/tests/test_deploy_issue_feedback.py#L78) |
| RFC 6238 の公開テストベクトルから Cognito 用の6桁コードを生成する。 | — | [test_totp_reference_vector](../../../packages/tools/tests/test_deployed_account.py#L8) |
| スタック出力の HTTPS 配信元を受け付け、別ホストやパスを含む設定を拒否する。 | — | [test_portal_origin](../../../packages/tools/tests/test_deployed_account.py#L13) |
| Bearerの送信先にはHTTPSのAPI Gateway標準エンドポイントだけを受け付ける。 | — | [test_gateway_origin](../../../packages/tools/tests/test_deployed_account.py#L22) |
| 専用ユーザーの識別子と一般利用者権限がすべて一致した場合に確認を通過する。 | — | [test_only_expected_consumer](../../../packages/tools/tests/test_deployed_account.py#L37) |
| 認証後試験の失敗で本文やローカル変数を出力せず、失敗した検査の行を識別できる。 | — | [test_deployed_failure_reports_only_source_location](../../../packages/tools/tests/test_deployed_account.py#L53) |
| 全APIの入出力を出力し、再生成時に不要な文書を取り除く | — | [test_all_routes_inputs_outputs_and_cleanup](../../../packages/tools/tests/test_design.py#L14) |
| 各ルートと画面を一度だけ掲載し、各アクションのCedar条件がOpenAPIの定義と一致する。 | — | [test_cedar_permissions_match_openapi_and_routes](../../../packages/tools/tests/test_design.py#L61) |
| 全画面と全APIを掲載し、画面固有の取得・送信・未特定の通信を両方向から確認できる。 | — | [test_screen_api_usage_in_both_directions](../../../packages/tools/tests/test_design.py#L124) |
| 各テーブルの定義から同じ物理名のQuint仕様を開ける。 | — | [test_database_definitions_link_each_table_model](../../../packages/tools/tests/test_design.py#L176) |
| CRUD表の全APIを個別設計書の根拠と照合できる | — | [test_crud_matrices_cover_all_routes_and_match_per_api_evidence](../../../packages/tools/tests/test_design.py#L187) |
| ORMの操作と条件付きAWS書き込みを設計解析で追跡できる | — | [test_sqlalchemy_and_conditional_aws_writes](../../../packages/tools/tests/test_design.py#L224) |
| 相対インポートと再帰をたどり、動的SQLを識別できる | — | [test_sql_sources_relative_import_recursion_and_dynamic_sql](../../../packages/tools/tests/test_design.py#L246) |
| UTF-8の正常な文書を許可し、異常な符号化や改行を検出する | — | [test_text_policy](../../../packages/tools/tests/test_design.py#L266) |
| OpenAPIの通信上の項目名を保ち、用途に応じた和名を表示する | — | [test_openapi_preserves_wire_names_and_labels_them_in_context](../../../packages/tools/tests/test_design.py#L273) |
| 過去に保存した独自項目を返しつつ、公開する入れ子の型をフィールド宣言から取得する。 | — | [test_nested_contracts_preserve_legacy_records_and_follow_field_annotations](../../../packages/tools/tests/test_design.py#L299) |
| 移管する4表の取得・追加・削除を識別し、単純削除では移管先への書き込みに到達しない。 | — | [test_unit_transfer_and_delete_crud](../../../packages/tools/tests/test_design.py#L324) |
| 型が不明な行は要確認に残し、再代入された引数による条件では書き込み候補を残す。 | — | [test_unknown_row_and_reassigned_guard_remain_conservative](../../../packages/tools/tests/test_design.py#L349) |
| 通常の公開操作、転送、別名、稼働確認を各々の根拠へ分け、SQL更新先の未解決を拒否する。 | — | [test_route_proofs_distinguish_fallbacks_from_explicit_contracts](../../../packages/tools/tests/test_design.py#L361) |
| 複数の認証方式と許可しない追加項目を、公開仕様どおりに記載する。 | — | [test_security_and_schema_docs_preserve_alternatives](../../../packages/tools/tests/test_design.py#L408) |
| 登録した全検査の成功を必要とし、失敗・スキップ・未収集を証跡に区別して残す。 | — | [test_development_rule_results](../../../packages/tools/tests/test_dev_rules.py#L11) |
| 開発要件の重複した検査、欠番、壊れた参照を拒否し、実行結果の保存まで確認する。 | — | [test_development_rule_registration](../../../packages/tools/tests/test_dev_rules.py#L38) |
| アーキテクチャテストを追加したら、その検査に対応する完了条件を登録する。 | — | [test_architecture_checks_have_development_rules](../../../packages/tools/tests/test_dev_rules.py#L86) |
| 現在は対象のない決済・ワークフローにも正例と違反例を与え、実際の規則で区別する。 | — | [test_rules_with_no_current_targets_detect_violations](../../../packages/tools/tests/test_dev_rules.py#L101) |
| 正常なコードと規則を一つ破ったコードを同じ判定に渡し、想定箇所と理由を照合する。 | — | [test_development_lints_distinguish_concrete_edits](../../../packages/tools/tests/test_dev_rules.py#L132) |
| Task の導入版と環境別の変数・シークレットをワークフローの値で掲載する。 | — | [test_entrypoints_follow_workflow_changes](../../../packages/tools/tests/test_entrypoints.py#L8) |
| 全ケースのID・操作列・期待値・seed・モデルSHAをPythonから同じ順序で生成する。 | — | [test_python_case_generation_is_deterministic_and_direct](../../../packages/tools/tests/test_formal_case_generation.py#L21) |
| 空生成・一状態への打切り・seedずれ・再生先のない領域を合格にしない。 | — | [test_generation_rejects_empty_truncated_seed_and_missing_driver](../../../packages/tools/tests/test_formal_case_generation.py#L32) |
| 独立正本の期待状態を変えると実装由来の分岐を使わず再生SHAと期待値が変わる。 | — | [test_requirement_change_updates_expected_trace](../../../packages/tools/tests/test_formal_case_generation.py#L44) |
| 実装ドライバーへ渡す状態列にケースID・seed・モデルSHA・期待値SHAを保持する。 | — | [test_replay_states_keep_generation_metadata](../../../packages/tools/tests/test_formal_case_generation.py#L56) |
| 比較元の作業ツリーに新しい生成器がなくてもpytestプラグインを読み込める。 | — | [test_pytest_plugin_delays_generated_case_import_for_rollback](../../../packages/tools/tests/test_formal_case_generation.py#L64) |
| 無関係なモデル、生成JSONの編集、表示段落の例外では業務ルールの変更を通さない。 | — | [test_business_policy_requires_its_quint_domain](../../../packages/tools/tests/test_formal_changes.py#L44) |
| 表示段落には理由と実装テストを求め、開発工程の指定は開発者の方針に限る。 | — | [test_implementation_only_policy_requires_category_reason_and_test](../../../packages/tools/tests/test_formal_changes.py#L56) |
| 既存の業務ルールを表示例外に置き換えたり要件ごと削除したりすると元のモデル差分が必要になる。 | — | [test_removed_quint_policy_cannot_downgrade_to_display](../../../packages/tools/tests/test_formal_changes.py#L84) |
| 要件の改名や段落の並べ替えは許可し、相手ブランチだけのモデル更新を借用できない。 | — | [test_renamed_item_and_other_branch_use_merge_base](../../../packages/tools/tests/test_formal_changes.py#L99) |
| 参照ケースの追加・既存操作の更新を認め、共通宣言や他の履歴だけの変更を拒否する。 | — | [test_referenced_run_requires_a_changed_history](../../../packages/tools/tests/test_formal_changes.py#L118) |
| 同じモデルの別方針を更新しても、削除した方針のケースに差分が必要になる。 | — | [test_removed_clause_requires_its_own_case_in_the_same_domain](../../../packages/tools/tests/test_formal_changes.py#L183) |
| 新しいモデルの宣言を差分として認め、不正な形式参照はCLIで理由を返して拒否する。 | — | [test_new_model_and_invalid_reference_at_cli](../../../packages/tools/tests/test_formal_changes.py#L196) |
| 文言修正の理由は指定した既存条件だけに有効で、次のPRには引き継がれない。 | — | [test_editorial_reason_is_scoped_to_existing_condition](../../../packages/tools/tests/test_formal_changes.py#L215) |
| 要件を変えずに参照モデルを変えると失敗し、別の要件への履歴追記では解除されない。 | — | [test_model_change_requires_referencing_history](../../../packages/tools/tests/test_formal_changes.py#L235) |
| 条件IDの下に説明と箇条書きを併記しても、続く複数の検証先を同じ条件に対応させる。 | — | [test_condition_contains_multiple_paragraphs_and_list](../../../packages/tools/tests/test_formal_changes.py#L248) |
| 表題を直しても登録済みの要件IDを変更した場合は拒否する。 | — | [test_requirement_id_survives_title_edit](../../../packages/tools/tests/test_formal_changes.py#L256) |
| 操作列の途中打切りと無関係な項目だけの読取りを拒否し、全状態差分の観測を受理する。 | — | [test_formal_trace_requires_each_changed_step_to_be_observed](../../../packages/tools/tests/test_formal_trace_contract.py#L8) |
| 全再生先と7種の必須非等価変異を一つの決定的な証跡にする。 | — | [test_complete_replay_and_mutation_scope_passes](../../../packages/tools/tests/test_formal_verification.py#L54) |
| 形式ケースに対応するテストを一件削除しても合格にしない。 | — | [test_replay_rejects_deleted_test](../../../packages/tools/tests/test_formal_verification.py#L64) |
| 成功した別ケースへ形式ケースIDを付け替えても合格にしない。 | — | [test_replay_rejects_unrelated_reassignment](../../../packages/tools/tests/test_formal_verification.py#L73) |
| 再生ケースをskipしても実行済みにしない。 | — | [test_replay_rejects_skip](../../../packages/tools/tests/test_formal_verification.py#L86) |
| 実行アサーションを削除した再生証跡を合格にしない。 | — | [test_replay_rejects_assertion_removal](../../../packages/tools/tests/test_formal_verification.py#L96) |
| 操作直後の観測を一件削除した再生証跡を合格にしない。 | — | [test_replay_rejects_observation_removal](../../../packages/tools/tests/test_formal_verification.py#L109) |
| 完走数を短くした操作列を合格にしない。 | — | [test_replay_rejects_truncated_trace](../../../packages/tools/tests/test_formal_verification.py#L122) |
| 以前の実装コミットで作った証跡を再利用できない。 | — | [test_replay_rejects_stale_commit](../../../packages/tools/tests/test_formal_verification.py#L133) |
| 有限モデルの証明ログを一件省略しても合格にしない。 | — | [test_replay_rejects_omitted_proof](../../../packages/tools/tests/test_formal_verification.py#L144) |
| 追加探索の完走結果を受理し、種・版・期待値・観測・実行結果が異なる場合は理由を識別する。 | — | [test_sampled_trace_rejects_inconsistent_provenance](../../../packages/tools/tests/test_formal_verification.py#L158) |
| 証跡未作成・破損時に出力先へ理由を残し、呼出元への終了値も失敗とする。 | — | [test_verification_command_writes_failure_reason_and_returns_error](../../../packages/tools/tests/test_formal_verification.py#L204) |
| 必須変異の重複、誤った層、存在しない対象をそれぞれ証跡に明記する。 | — | [test_mandatory_mutation_catalog_rejects_ambiguity_and_wrong_layer](../../../packages/tools/tests/test_formal_verification.py#L224) |
| 元のHEADと同じツリーで独立した履歴を作り、空のリモートに作成・早送りできる。 | 完全な履歴から初期化する<br>深さ1の履歴から初期化する | [test_independent_history](../../../packages/tools/tests/test_git_hook_fixture.py#L22) |
| 結果ファイルや画面が欠けたら不合格とし、そろった場合は画像・実行日時・リソースを表示する。 | — | [test_html_report_tracks_missing_results_and_renders_artifacts](../../../packages/tools/tests/test_html_report.py#L9) |
| 別の操作で同じ500を観測しても、未検証の操作とステータスを報告する。 | — | [test_missing_status_is_scoped_to_the_operation](../../../packages/tools/tests/test_http_contracts.py#L15) |
| デモを含むバックエンド仕様を生成し、公開商品ごとにその仕様・テスト・URL接頭辞を対応させる。 | — | [test_contract_runner_measures_every_published_api](../../../packages/tools/tests/test_http_contracts.py#L30) |
| 商品テストのHTTP応答を実測し、仕様に未観測のステータスが増えたら操作と番号を報告する。 | — | [test_contract_measurement_uses_real_responses](../../../packages/tools/tests/test_http_contracts.py#L55) |
| HTTP本文の契約違反でテストが失敗した場合、過去の計測レポートがあっても検証を失敗にする。 | — | [test_contract_measurement_propagates_a_failing_test](../../../packages/tools/tests/test_http_contracts.py#L75) |
| パスの説明や共通パラメーターだけの仕様は、検査済みの操作がないため拒否する。 | — | [test_contract_requires_public_operations](../../../packages/tools/tests/test_http_contracts.py#L106) |
| 計測処理がレポートを書かなかった場合は、同じ仕様の過去の合格結果を採用しない。 | — | [test_measurement_fails_if_the_current_report_is_absent](../../../packages/tools/tests/test_http_contracts.py#L113) |
| 各リソースを所属別に掲載し、配列・参照・埋め込みJSONを項目ごとの行に展開する。 | — | [test_component_parameter_sheet](../../../packages/tools/tests/test_infrastructure_docs.py#L11) |
| 所属が欠けたリソースは論理IDを示して生成を止める。 | — | [test_missing_component_identifies_resource](../../../packages/tools/tests/test_infrastructure_docs.py#L77) |
| 空白だけの用途は、該当するリソース名を示して設計書の生成を止める。 | — | [test_missing_resource_description](../../../packages/tools/tests/test_infrastructure_docs.py#L85) |
| ネストした定義と設定値を同じ行に掲載し、同じ英文を一度だけ翻訳して説明の変更分を更新する。 | — | [test_schema_translation_delta](../../../packages/tools/tests/test_infrastructure_docs.py#L97) |
| 東京用の索引でスキーマを解決し、取得済みの配布物を検証して再利用する。 | — | [test_region_schemas_and_verified_download](../../../packages/tools/tests/test_infrastructure_docs.py#L170) |
| AWS CDKの同一リソースに属する説明だけを補い、明記された候補と制約を保つ。 | — | [test_documentation_fills_missing_nested_descriptions](../../../packages/tools/tests/test_infrastructure_docs.py#L192) |
| 直接変更とマージを一度ずつ数え、変更した条件と削除直前に読めた原本を表示する。 | — | [test_first_parent_changes_and_deleted_requirement](../../../packages/tools/tests/test_integration_history.py#L28) |
| 識別子導入前の原本を区別し、履歴を途中まで取得した作業ツリーで全件とは判定しない。 | — | [test_pre_identifier_and_incomplete_checkout](../../../packages/tools/tests/test_integration_history.py#L57) |
| 固定AC導入後の業務実装変更だけを更新漏れとし、コメント変更は除外する。 | — | [test_semantic_runtime_change_without_requirement_is_unresolved](../../../packages/tools/tests/test_integration_history.py#L77) |
| 業務実装と固定ACを同じ統合差分で変えた場合は整合と判定する。 | — | [test_semantic_runtime_change_with_requirement_is_aligned](../../../packages/tools/tests/test_integration_history.py#L103) |
| 二件のIssueが同じ失敗から回復し、既存の成功を維持する候補だけを採用する。 | — | [test_accepts_shared_reproduction](../../../packages/tools/tests/test_issue_feedback.py#L8) |
| 対象が直っても元の成功が失敗や未実行になった場合は候補を棄却する。 | — | [test_rejects_lost_success](../../../packages/tools/tests/test_issue_feedback.py#L27) |
| 再現失敗・既存の成功・一意なケース識別子が欠ける証跡を拒否する。 | — | [test_requires_comparable_observations](../../../packages/tools/tests/test_issue_feedback.py#L35) |
| 修正前に指定した観測点のアサーションだけが失敗したときに修正候補を採用する。 | — | [test_requires_observed_assertion](../../../packages/tools/tests/test_issue_feedback.py#L56) |
| 固定課題の成功・未実行・別の失敗を区別し、根拠が違う回答も誤りにする。 | — | [test_skill_comparison_requires_verdict_and_evidence](../../../packages/tools/tests/test_issue_feedback.py#L84) |
| 各課題を同じ予算・シードで比較し、解析不能な回答を誤答として記録する。 | — | [test_skill_comparison_records_paired_trials](../../../packages/tools/tests/test_issue_feedback.py#L102) |
| 同じ依存を別の場所で同期してもLayerが一致し、依存を更新したときだけ内容が変わる。 | — | [test_layer_rebuild_is_reproducible](../../../packages/tools/tests/test_lambda_layer.py#L32) |
| 各Layerが対応する依存群をロックから取り出し、正しいPythonの版で同期する。 | — | [test_each_lambda_layer_exports_its_locked_dependencies](../../../packages/tools/tests/test_lambda_layer.py#L57) |
| 関数と2層の展開後サイズを合算し、上限の1バイト手前まで配備を許可する。 | — | [test_model_package_limit_includes_all_uncompressed_layers](../../../packages/tools/tests/test_lambda_layer.py#L86) |
| 共通ログのwheelを2回配布して同じZIPになり、版とモジュールをLayerだけから読み込める。 | — | [test_logging_wheel_layer_is_reproducible](../../../packages/tools/tests/test_lambda_layer.py#L103) |
| 認可・アクセス・非同期処理・モデル・DB移行のイベントが正しい出力元に対応する。 | — | [test_route_and_lambda_log_inventory](../../../packages/tools/tests/test_log_inventory.py#L8) |
| 二つ目の操作の要件欠落を検出し、廃止操作にも変更原本内の受入先を求める。 | — | [test_each_changed_operation_requires_its_acceptance](../../../packages/tools/tests/test_operation_requirements.py#L17) |
| スキーマの制約変更と、非掲載ルートの処理変更の影響先を区別する。 | — | [test_contract_includes_referenced_schema_and_handler](../../../packages/tools/tests/test_operation_requirements.py#L34) |
| 別ファイルの共通関数は追跡し、未使用関数と整形だけの変更を操作差分から除外する。 | — | [test_contract_follows_called_helpers_only](../../../packages/tools/tests/test_operation_requirements.py#L64) |
| 五つの転送メソッド、接続確認、旧在庫パスを実際のアプリの登録から取得する。 | — | [test_registered_gateway_probe_and_default_mount](../../../packages/tools/tests/test_operation_requirements.py#L101) |
| 両コミットを別の作業ツリーで読み取り、未対応の追加操作で失敗しても比較元を片付ける。 | — | [test_compare_uses_the_merge_base_and_cleans_worktree](../../../packages/tools/tests/test_operation_requirements.py#L114) |
| 標準構成の上限件数が税込500円に収まり、もう1件で予算を超える。 | — | [test_monthly_performance_budget](../../../packages/tools/tests/test_performance_budget.py#L11) |
| 予算・p95・成功率・母数を満たす試行だけから最大の成功件数毎秒を表示する。 | — | [test_measured_performance_budget](../../../packages/tools/tests/test_performance_budget.py#L25) |
| 月途中、欠測、試行なし、請求未確定と、タイムアウトを含む実績の境界を区別する。 | — | [test_monthly_observations_and_final_invoice](../../../packages/tools/tests/test_performance_budget.py#L51) |
| 月次判定の根拠が不正・曖昧なら達成判定を生成せず、標準外の観測を分母から外す。 | — | [test_monthly_result_rejects_invalid_measurements](../../../packages/tools/tests/test_performance_budget.py#L107) |
| 負の単価・予算・試行数から性能値を作らず、環境や月が欠けたCLI入力も拒否する。 | — | [test_bad_cost_inputs_and_incomplete_month_options_are_rejected](../../../packages/tools/tests/test_performance_budget.py#L156) |
| 未マージから証跡公開まで、同じ版で実際に実行された最初の未完了工程を表示する。 | — | [test_progress_tracks_actual_deployment](../../../packages/tools/tests/test_pr_progress.py#L8) |
| 取得エラーや実行記録がない場合に完了を表示しない。 | — | [test_unknown_progress_is_incomplete](../../../packages/tools/tests/test_pr_progress.py#L112) |
| 通常・squash・rebaseのPRを統合順に保存し、失敗後は未保存のPRから再開する。 | — | [test_publish_each_merged_pull_once](../../../packages/tools/tests/test_publish_evidence.py#L13) |
| mainの公開ジョブだけが専用環境を使い、Gitの認証と成果物の読み取りを分離する。 | — | [test_evidence_publish_credentials](../../../packages/tools/tests/test_publish_evidence.py#L164) |
| 生JUnitと要件別証跡のアップロードは、対応するマスキングの成功を要求する。 | — | [test_artifacts_upload_after_masking](../../../packages/tools/tests/test_publish_evidence.py#L197) |
| 壊れたHTTP証跡やXMLの本文・末尾も伏せ、バイナリと通常の説明を保つ。 | — | [test_mask_mixed_evidence_before_publication](../../../packages/tools/tests/test_publish_evidence.py#L215) |
| 証跡がまだない場合は終了し、通常ファイルの誤指定は拒否し、出力先のログを伏せる。 | — | [test_mask_command_checks_publication_directory](../../../packages/tools/tests/test_publish_evidence.py#L244) |
| 無効な演習入力をAWS接続前に拒否する。 | 本番と演習が同じアカウントなら拒否する。<br>予備費込みの見積もりが残予算を超えたら拒否する。<br>承認されていない切り戻しを拒否する。<br>演習用以外のエイリアスを拒否する。 | [test_recovery_drill_rejects_invalid_input_without_aws](../../../packages/tools/tests/test_recovery_drill.py#L60) |
| 事前確認はAWSの認証先だけを照合し、別アカウントで停止する。 | — | [test_recovery_drill_preflight_and_wrong_account](../../../packages/tools/tests/test_recovery_drill.py#L69) |
| 隔離先で確認したエイリアスの更新番号を指定し、更新後の版を読み戻す。 | — | [test_recovery_drill_rolls_back_only_the_compared_alias](../../../packages/tools/tests/test_recovery_drill.py#L83) |
| 許可済み復旧点の出所を確認し、同じ実行を再試行しても一度だけ新規復元を要求する。 | — | [test_recovery_drill_restores_only_the_allowed_fixture](../../../packages/tools/tests/test_recovery_drill.py#L115) |
| 手動起動の既定値とOIDC前の入力検査を照合する。 | — | [test_recovery_drill_workflow_only_runs_manually](../../../packages/tools/tests/test_recovery_drill.py#L152) |
| 演習の対象・復旧点・残予算・ロールの誤りと切替の未反映を識別する。 | — | [test_recovery_drill_rejects_untrusted_inputs_and_rollbacks](../../../packages/tools/tests/test_recovery_drill.py#L171) |
| 復元中は同じジョブを監視し、失敗・時間切れ・元クラスター上書きを完了扱いしない。 | — | [test_restore_distinguishes_failure_timeout_and_original_cluster](../../../packages/tools/tests/test_recovery_drill.py#L211) |
| PRの行カバレッジを対象ブランチの最低値と許容低下幅の両方で判定する。 | 下限と低下幅がともに境界なら合格する<br>低下がなくても最低行カバレッジ未満なら失敗する<br>下限を満たしていても低下幅を超えたら失敗する<br>低下幅の判定を無効にしたルールでは下限だけを使う<br>改善した計測は低下幅の判定に合格する | [test_branch_gate](../../../packages/tools/tests/test_required_ci_coverage.py#L77) |
| 複数のルールから厳しい下限と有効な低下幅を選び、行数から正確な割合を得る。 | — | [test_combined_branch_rules_and_exact_measurement](../../../packages/tools/tests/test_required_ci_coverage.py#L94) |
| 保存済みの合算結果を再利用し、取得できない場合だけ比較元コミットを計測する。 | — | [test_baseline_prefers_saved_aggregate_and_measures_missing](../../../packages/tools/tests/test_required_ci_coverage.py#L105) |
| GitHubのブランチルールをJSONで読み、取得したルールから下限を取り出す。 | — | [test_github_rules_are_requested_as_json](../../../packages/tools/tests/test_required_ci_coverage.py#L119) |
| マージ済みPRの計測はツリーの一致と有効な成果物を確認できた場合だけ使用する。 | 同一ツリーの検証済みPRの計測を取得する<br>マージ時に内容が変わったPRの計測を再利用しない<br>有効期限切れの計測を再利用しない | [test_baseline_download_verifies_source_and_artifact](../../../packages/tools/tests/test_required_ci_coverage.py#L155) |
| mainの指定SHAに成功した計測があればPRを検索せずにその成果物を使う。 | — | [test_main_baseline_precedes_merged_pr](../../../packages/tools/tests/test_required_ci_coverage.py#L200) |
| 空の計測や行数の矛盾、計測方針が欠落した成果物を比較元として認めない。 | — | [test_reject_impossible_coverage_baselines](../../../packages/tools/tests/test_required_ci_coverage.py#L218) |
| 要件コマンドが日本語の要件、定義元、共通用語を二つの索引に反映する。 | — | [test_documents_command_generates_linked_indexes](../../../packages/tools/tests/test_required_ci_documents.py#L55) |
| 共通語彙の定義が欠けている要件を索引作成時に不合格とする。 | — | [test_documents_command_rejects_malformed_requirements](../../../packages/tools/tests/test_required_ci_documents.py#L66) |
| 差分の実行予定とJUnit結果を照合し、要件ページと機械判定用XMLの両方を生成する。 | 成功した対象ケースを合格にする<br>失敗を要件ページとJUnitに記録する<br>テストエラーを不合格として記録する<br>対象テストのスキップで未完了とする<br>実行計画にない層は対象外とする | [test_requirement_evidence_command](../../../packages/tools/tests/test_required_ci_documents.py#L126) |
| 同じ単体テストが元の実装で成功し変異で失敗した場合だけ検出に数える。 | 値の変化で対象のテストが失敗すれば検出する<br>変更後も成功するテストを検出に含めない<br>元の実装で失敗するテストを検出に含めない<br>スキップを変異の検出に含めない | [test_local_mutation_compares_target_before_and_after](../../../packages/tools/tests/test_required_ci_mutation.py#L39) |
| 定義だけの差分を層単位で合算し、共通処理や動的定義の変更は全層に戻す。 | — | [test_catalogue_diff_selects_only_affected_layers](../../../packages/tools/tests/test_required_ci_mutation.py#L56) |
| 少数の層は個別に、全層は最大8組で、重複や漏れなく同じ順序で並列実行する。 | — | [test_parallel_groups_cover_each_selected_layer_once](../../../packages/tools/tests/test_required_ci_mutation.py#L81) |
| 変異の対象外のファイルでも同じ配布単位を検査し、実行器を変更した場合は全層を選ぶ。 | — | [test_mutation_layer_selection_tracks_package_and_runner_changes](../../../packages/tools/tests/test_required_ci_mutation.py#L95) |
| 対象別の定義ファイルをすべて実行器に登録し、共通処理の変更では全層を検査する。 | — | [test_every_mutation_catalog_is_selected](../../../packages/tools/tests/test_required_ci_mutation.py#L105) |
| 複数の定義ファイルの変更を合算し、新規ファイルや動的な変更は全層で検証する。 | — | [test_changed_catalog_layers_combines_files](../../../packages/tools/tests/test_required_ci_mutation.py#L118) |
| PR用の実行計画と比較元で補完する計測を分けてGitHubの出力に記録する。 | PRテンプレートのみでも要件に指定した受入層を実行する<br>画面の単体テストの追加ではフロントのスイートだけを選択する | [test_plan_records_changed_suites_and_baseline_gaps](../../../packages/tools/tests/test_required_ci_plan.py#L89) |
| パッケージ別ジョブと集約ジョブのJUnitを残し、合算したXMLに両方の実行行を反映する。 | — | [test_selected_suites_retain_separate_measurements_and_combined_result](../../../packages/tools/tests/test_required_ci_plan.py#L108) |
| テストが失敗したスイート名を示して不合格にし、そのJUnitを保存する。 | — | [test_suite_failure_reports_which_run_failed](../../../packages/tools/tests/test_required_ci_plan.py#L133) |
| 比較元の計測は分岐点のクリーンな作業ツリーで行い、PR側の編集を保持する。 | 全体の比較元には分岐点のテストの行数を使う<br>欠けたスイートだけを比較元で補完する | [test_baseline_measurement_uses_clean_checkout](../../../packages/tools/tests/test_required_ci_plan.py#L158) |
| 変更した分野が必要とするテストと検査を差分計画に含める。 | 共有するガイド検索の変更は推論、画面、APIの検証に波及する<br>共通のガイド本文を変えたら画面と推論の両方を検証する<br>ブラウザー型スタブの変更は型検査とフロント単体を選ぶ<br>スタック全体の変更はインフラ単体と合成・監査を選ぶ<br>共通のログ形式を変えたらAPIと推論・開発ツールの利用箇所も検証する<br>フックの変更はフック検証を起動する<br>要件定義の追加は全層の受入テストを選ぶ<br>生成設計書の変更では設計生成とツール検証を選ぶ<br>サンプルAPIの変更は専用テストと配備・契約の検証を選ぶ<br>実行Layerの変更時は合成と依存監査を実行する<br>推論用配布物の変更時はモデル単体とリソースを検査する<br>チャットジョブの変更時はエージェント単体とAPIの連携を検証する<br>判定ハンドラーの変更時は独立したモデルと配備先のテストを選ぶ<br>AWSの画面操作テストにはエミュレーターとブラウザーを用意する<br>画面操作テストの変更時は画面とブラウザーを用意する<br>API設計の生成変更は生成とツール単体を検証する<br>デモ商品の変更は実際の画面とAWSで確認する<br>構造規則のテストを変更するとそのスイートを起動する | [test_changed_consumer_plan_keeps_each_required_check](../../../packages/tools/tests/test_required_ci_plan.py#L347) |
| 文書だけを変更した場合も検証済みの計測と今回の受入結果を区別する。 | — | [test_document_only_plan_remeasures_acceptance_suite](../../../packages/tools/tests/test_required_ci_plan.py#L357) |
| 完了条件のCI成果物は適用ルールの値を示し、検証したコミットのソースにリンクする。 | — | [test_quality_document_links_selected_commit_and_live_policy](../../../packages/tools/tests/test_required_ci_plan.py#L376) |
| 各パッケージ自身のpytest計測ファイルを読み、実測した行と分岐の達成度で判定する。 | 両方向を通る単体テストの計測で行と分岐の基準を満たす<br>一方向しか通らない単体テストの計測を不合格にする | [test_package_gate_reads_own_suite_measurement](../../../packages/tools/tests/test_required_ci_plan.py#L412) |
| 単体テストを片方だけ変更したとき、比較元の他方の計測を再利用し合算結果に含める。 | — | [test_plan_preserves_untouched_suite_cache](../../../packages/tools/tests/test_required_ci_plan.py#L435) |
| 一方のLambdaの単体テストだけを更新すると、そのパッケージをCIの行列と計画に含める。 | エージェントの単体テスト変更はエージェントのジョブで検証する<br>モデルの単体テスト変更はモデルのジョブで検証する | [test_independent_lambda_package_job_matches_changed_suite](../../../packages/tools/tests/test_required_ci_plan.py#L477) |
| 新規ロックは全検査、バックエンドの推移的な依存更新は配布物の合成・監査を選ぶ。 | — | [test_cli_plans_a_transitive_backend_lock_update](../../../packages/tools/tests/test_required_ci_plan.py#L503) |
| 変更したテキストの符号化と改行が規約に一致するときだけ受け付ける。 | 日本語のUTF-8とLFを許可する<br>UTF-8のBOMを拒否する<br>UTF-8として読めないバイトを拒否する<br>途中のCRLFを拒否する<br>末尾の改行がない文書を拒否する<br>末尾に改行が二つある文書を拒否する | [test_text_encoding_and_terminator](../../../packages/tools/tests/test_required_ci_text.py#L65) |
| ステージ済みの不正な日本語名の文書を特定し、修正をステージしたら画像とともに許可する。 | — | [test_staged_text_uses_index_and_ignores_binary](../../../packages/tools/tests/test_required_ci_text.py#L70) |
| PR差分は未変更の既存違反を除外し、全体検査は既存違反も検出する。 | — | [test_pull_request_range_and_full_checkout](../../../packages/tools/tests/test_required_ci_text.py#L86) |
| 配備対象ブランチでは規約どおりの文書だけをステージしていても直接コミットを拒否する。 | mainでの直接コミットを拒否する<br>masterでの直接コミットを拒否する | [test_staged_protects_release_branches](../../../packages/tools/tests/test_required_ci_text.py#L115) |
| 独自の接続先を指定すると配布物を作り、その接続設定で合成または配備する。 | 合成ではモデルを配信しない<br>配備では指定した承認条件とモデルを使用する | [test_cdk_receives_packaged_app_and_bindings](../../../packages/tools/tests/test_required_delivery_operations.py#L55) |
| ビルドだけを選ぶとSPAとAPIとモデルの配布物を準備して終了する。 | — | [test_build_prepares_all_delivery_artifacts](../../../packages/tools/tests/test_required_delivery_operations.py#L74) |
| デモではDBを最新まで移行してから指定したループバックのポートでAPIを起動する。 | — | [test_demo_uses_local_port_after_migration](../../../packages/tools/tests/test_required_delivery_operations.py#L81) |
| 二拠点に全商品を一度ずつ公開し、再投入時は未公開に戻った一商品だけを再公開する。 | — | [test_seed_publishes_each_edition_and_reuses_existing_inventory](../../../packages/tools/tests/test_required_delivery_operations.py#L94) |
| 監査を実行すると合成で得たCSVの各指摘を成果物から読める。 | — | [test_audit_retains_the_generated_report](../../../packages/tools/tests/test_required_delivery_operations.py#L151) |
| 各レイヤーの実配布バージョンを監査し、途中で指摘があっても全件を調べて失敗する。 | 全レイヤーの監査成功を受け入れる<br>判定モデルの指摘を失敗として報告する | [test_audits_all_packaged_lambda_dependencies](../../../packages/tools/tests/test_required_delivery_operations.py#L175) |
| 別の階層のメタデータやパッケージ本体だけでは依存を識別できず、監査を失敗にする。 | — | [test_empty_layer_cannot_pass_dependency_audit](../../../packages/tools/tests/test_required_delivery_operations.py#L206) |
| 専用のエミュレーターが起動中に終了したらテストを開始せずプロセスを回収する。 | — | [test_emulator_startup_failure_stops_before_pytest](../../../packages/tools/tests/test_required_delivery_operations.py#L219) |
| 同期は件数だけを確認でき、反映時は同一メールの別人を区別し照合の失敗した属性を保存しない。 | — | [test_directory_sync_previews_then_confirms_each_subject](../../../packages/tools/tests/test_required_delivery_operations.py#L235) |
| 同期CLIは指定した環境と保存モードで照合し、運用者に処理の件数を表示する。 | 省略時は反映候補の件数を表示する<br>反映の指定時は保存件数を表示する | [test_directory_command_reports_preview_or_apply](../../../packages/tools/tests/test_required_delivery_operations.py#L289) |
| ヘルスチェックに成功すると隔離環境でpytestを起動し、失敗コードを返して専用資格情報を破棄する。 | — | [test_emulator_runs_selected_tests_then_removes_credentials](../../../packages/tools/tests/test_required_delivery_operations.py#L306) |
| 見本商品の仕様を更新すると各商品に日本語の操作とスキーマが揃い、廃止した仕様は消える。 | — | [test_sample_api_documents_follow_catalog_and_remove_retired_files](../../../packages/tools/tests/test_required_delivery_operations.py#L350) |
| 契約の生成を選ぶとAPIの操作とテーブルの日本語カラム定義をJSONで取得できる。 | — | [test_contracts_command_exports_openapi_and_column_names](../../../packages/tools/tests/test_required_delivery_operations.py#L372) |
| エミュレーターが認証情報を準備しない場合は待機を打ち切り、pytestを起動せず終了する。 | — | [test_emulator_timeout_cleans_up_without_running_pytest](../../../packages/tools/tests/test_required_delivery_operations.py#L386) |
| 初回登録の各ジョブを再実行しても、既存の管理者がいればCognitoの更新を行わない。 | 既存の管理者がいると招待メールを送信しない<br>既存の管理者がいるとグループを変更しない | [test_bootstrap_workflow_can_be_retried_without_changing_admins](../../../packages/tools/tests/test_required_delivery_operations.py#L414) |
| API配布物は移行とガイドを含み、固定依存から作る四つのLayerは再ビルドしても一致する。 | — | [test_backend_build_includes_migrations_and_reproducible_layers](../../../packages/tools/tests/test_required_delivery_packaging.py#L88) |
| パッケージ初期化・相対参照・移行資材を含め、他の関数専用のモジュールを除外する。 | — | [test_function_bundle_isolates_handler_imports](../../../packages/tools/tests/test_required_delivery_packaging.py#L155) |
| ビルドは判定資材を専用Layerに収め、生成関数の配布物にはサーバーとそのライセンスを同梱する。 | — | [test_model_package_pins_native_server_and_carries_its_license](../../../packages/tools/tests/test_required_delivery_packaging.py#L183) |
| 取得したコミットが固定版と異なる場合は生成サーバーを配布物に含めない。 | — | [test_model_package_rejects_unexpected_source_revision](../../../packages/tools/tests/test_required_delivery_packaging.py#L221) |
| 生成用の2モデルだけをS3へ送り、各モデルが同一版なら次の配備で再取得・再送信を省く。 | — | [test_model_publisher_reuses_identical_uploaded_version](../../../packages/tools/tests/test_required_delivery_packaging.py#L263) |
| ダウンロードした重みが公表済みチェックサムに一致しなければアップロードしない。 | — | [test_model_publisher_rejects_damaged_weights](../../../packages/tools/tests/test_required_delivery_packaging.py#L299) |
| 階層化された画面と補助モジュールを同じパスで配信し、画面CSSを共通CSSの後に置く。 | — | [test_screen_assets_preserve_nested_imports_and_style_order](../../../packages/tools/tests/test_required_delivery_packaging.py#L312) |
| SPAの設定・画面・ブラウザー実行環境を同じ配信元に配置し、再ビルドでは検証済み資材を使う。 | — | [test_frontend_build_serves_runtime_locally_and_reuses_verified_assets](../../../packages/tools/tests/test_required_delivery_packaging.py#L329) |
| 判定用の重み・トークナイザーを個別に照合し、どちらかが破損していればLayerを完成させない。 | 判定モデルの重みが固定ハッシュと異なる場合は配布を止める<br>トークナイザーだけが固定ハッシュと異なる場合も配布を止める | [test_decision_layer_rejects_each_damaged_input](../../../packages/tools/tests/test_required_delivery_packaging.py#L416) |
| 旧API向け配布物の画面集合が、要件から導いた全権限の組合せと一致する。 | — | [test_projected_screen_permissions](../../../packages/tools/tests/test_required_delivery_packaging.py#L431) |
| 実行予定の単体テストにJUnit結果がなければ、要件を未実行として不合格にする。 | — | [test_unexecuted_requirement_fails](../../../packages/tools/tests/test_requirement_evidence.py#L27) |
| 要件別MarkdownとJUnitの認証値を伏せ、curl・応答コード・照合IDは維持する。 | — | [test_evidence_masks_credentials](../../../packages/tools/tests/test_requirement_evidence.py#L36) |
| 同じ要件の一部の条件だけをスキップしても要件を合格にしない。 | — | [test_skipped_requirement_fails](../../../packages/tools/tests/test_requirement_evidence.py#L100) |
| ブラウザーの成功結果には対応する実画像を必要とし、画像を相対リンクから参照できる。 | — | [test_required_browser_capture](../../../packages/tools/tests/test_requirement_evidence.py#L117) |
| 差分対象外を成功から区別し、テスト未登録の要件と消えた関数を検知する。 | — | [test_scope_and_missing_definition](../../../packages/tools/tests/test_requirement_evidence.py#L166) |
| 収集エラーや破損したJUnitがあれば、取得済みの結果を残してCIを失敗させる。 | — | [test_junit_errors_survive_reporting](../../../packages/tools/tests/test_requirement_evidence.py#L185) |
| 収集した条件の一部だけが成功したJUnitでは、実行予定の要件を合格にしない。 | — | [test_missing_parameter_result_fails](../../../packages/tools/tests/test_requirement_evidence.py#L199) |
| 要件別レポートから検証時点のコミットにある日本語名の原本へ移動できる。 | — | [test_evidence_links_verified_requirement](../../../packages/tools/tests/test_requirement_evidence.py#L210) |
| 要件に指定した形式ケースだけを差分対象外でも掲載し、欠落・重複や二重実行時の失敗を隠さない。 | — | [test_requirement_uses_only_its_replay_case](../../../packages/tools/tests/test_requirement_evidence.py#L221) |
| 未知のドメインや二重登録を拒否し、補助関数や無関係な装飾子を再生先に数えない。 | — | [test_replay_catalogue_rejects_missing_and_duplicate_drivers](../../../packages/tools/tests/test_requirement_evidence.py#L293) |
| 同じ権限ケースの単体・結合を別々に記録し、片側だけの登録を拒否する。 | — | [test_cedar_evidence_requires_both_levels](../../../packages/tools/tests/test_requirement_evidence.py#L315) |
| 不正な受入テストの指定や構文エラーを記録し、同じソースにある他の関数も未確認とする。 | — | [test_invalid_and_unreadable_test_definitions_are_reported](../../../packages/tools/tests/test_requirement_evidence.py#L337) |
| 差分計画・再生・AWSの必須JUnitを取り違えず、欠落と成功時の実測値を証跡に残す。 | — | [test_required_junit_sources_at_cli](../../../packages/tools/tests/test_requirement_evidence.py#L356) |
| 今回収集できた一条件が成功しても、要件に指定した別の条件が消えたら未完了とする。 | — | [test_required_parameter_ids_survive_collection_changes](../../../packages/tools/tests/test_requirement_evidence.py#L402) |
| 必須の受入層が実行対象から外れると、全件合格のゲートが失敗する。 | — | [test_complete_gate_rejects_excluded_suite](../../../packages/tools/tests/test_requirement_evidence.py#L436) |
| 同じ要件内の別テストでは受入条件を満たせず、指定テストごとの結果を証跡から引ける。 | — | [test_acceptance_targets_link_to_exact_results](../../../packages/tools/tests/test_requirement_evidence.py#L441) |
| 分岐で実行した条件と補助関数の照合だけを記録し、ループと期待例外を正しく数える。 | — | [test_assertions_follow_executed_branches](../../../packages/tools/tests/test_requirement_evidence.py#L475) |
| 要求と応答の認証値を伏せ、操作・入力・実際の本文と空応答を区別する。 | — | [test_asserted_http_hides_credentials_and_preserves_response](../../../packages/tools/tests/test_requirement_evidence.py#L516) |
| 全REQ/ACを有限モデルか実装契約へ一意に分類し、対象と理由の欠落を拒否する。 | — | [test_every_acceptance_condition_has_one_verification_class](../../../packages/tools/tests/test_requirement_formalization.py#L61) |
| 商品呼出の全境界を許可・拒否に分類し、他環境の承認状態が結果を変えないことを確認する。 | — | [test_invocation_reference_rule_covers_boundaries_and_isolates_environments](../../../packages/tools/tests/test_requirement_formalization.py#L80) |
| 承認の全到達状態で本人・早期合流を拒否し、別環境の進捗を参照しない。 | — | [test_approval_reference_rule_rejects_self_early_join_and_foreign_progress](../../../packages/tools/tests/test_requirement_formalization.py#L88) |
| ポータル9操作の全属性境界を独立規則で分類し、操作別の許可範囲を固定する。 | — | [test_portal_reference_rule_covers_every_action_and_attribute_boundary](../../../packages/tools/tests/test_requirement_formalization.py#L117) |
| 矛盾・未分類境界・空虚な許可禁止・環境間干渉の各変異を区別して拒否する。 | — | [test_requirement_quality_rejects_contradiction_missing_boundary_vacuity_and_interference](../../../packages/tools/tests/test_requirement_formalization.py#L151) |
| 到達可能な決定と受入条件の検証先がないモデルを合格にしない。 | — | [test_requirement_quality_rejects_empty_or_incomplete_classification](../../../packages/tools/tests/test_requirement_formalization.py#L184) |
| 利用権・承認・認可の確定違反を具体的な入力付きで生成する。 | — | [test_quality_counterexamples_cover_priority_domains](../../../packages/tools/tests/test_requirement_formalization.py#L196) |
| 全受入条件と形式ケースを双方向に照合し、未接続や不完全な操作列を拒否する。 | — | [test_quality_scope_covers_every_acceptance_condition_and_formal_domain](../../../packages/tools/tests/test_requirement_formalization.py#L221) |
| 本文の定義を一度だけ掲載し、両方の一覧から日本語名の要件を開ける。 | — | [test_indexes_follow_sources](../../../packages/tools/tests/test_requirements.py#L29) |
| リポジトリの閲覧用MarkdownはPython正本から再生成し、直接編集を拒否する。 | — | [test_repository_markdown_follows_python_model](../../../packages/tools/tests/test_requirements.py#L51) |
| Python要件の出力先、固定ID、業務規則、観測点と検証先を宣言時に検査する。 | — | [test_python_model_rejects_incomplete_declarations](../../../packages/tools/tests/test_requirements.py#L95) |
| 条件または操作で未定義の用語を使うと、その用語を示して失敗する。 | — | [test_undefined_term_in_condition_or_result_fails](../../../packages/tools/tests/test_requirements.py#L123) |
| 標準名・別名の衝突と必須項目の欠落、同一キーの重複を検出する。 | — | [test_vocabulary_rejects_ambiguous_or_missing_names](../../../packages/tools/tests/test_requirements.py#L131) |
| 別々の要件で同じ用語を再定義すると失敗する。 | — | [test_duplicate_definition_fails](../../../packages/tools/tests/test_requirements.py#L154) |
| 見出しと異なるファイル名と、理由が空欄の要件をそれぞれ拒否する。 | — | [test_wrong_filename_and_empty_section_fail](../../../packages/tools/tests/test_requirements.py#L162) |
| 実際のPR相当の差分で編集・改名・テンプレートを除外し、新規要件だけを受け付ける。 | — | [test_feature_requires_added_requirement](../../../packages/tools/tests/test_requirements.py#L174) |
| 表題を直しても要件IDで索引を開け、開発規約と品質目標を別の一覧から参照できる。 | — | [test_stable_requirement_and_development_indexes](../../../packages/tools/tests/test_requirements.py#L210) |
| 既存の要件IDで受入条件を増やすと機能追加を記録でき、同じ条件の移動だけでは通らない。 | — | [test_existing_requirement_can_add_an_acceptance_condition](../../../packages/tools/tests/test_requirements.py#L251) |
| 再生成の前後で欠落・余分・重複を区別し、有効な閲覧版だけを残す。 | — | [test_source_inventory_rejects_missing_duplicate_and_obsolete_paths](../../../packages/tools/tests/test_requirements.py#L283) |
| 全登録ルートの権限、親画面、認証手順、ガイド手順を掲載し、再生成すると同じ仕様書になる。 | — | [test_screen_specs_cover_registered_routes_and_guide_steps](../../../packages/tools/tests/test_screen_specs.py#L9) |
| 検索入力と検索結果、並列取得した本人情報と所属の対応を、それぞれの描画部品まで照合する。 | — | [test_screen_state_sources_and_components](../../../packages/tools/tests/test_screen_specs.py#L31) |
| 部署・プロジェクトの各画面で許可される操作と手動送信の条件を実装から区別する。 | — | [test_workspace_actions_and_manual_destinations](../../../packages/tools/tests/test_screen_usage.py#L12) |
| 共有部品が登録したハンドラーだけに呼び出し元の引数とクロージャーを引き継ぐ。 | — | [test_only_registered_callback_keeps_captured_arguments](../../../packages/tools/tests/test_screen_usage.py#L56) |
| 同一オリジンとの前方一致が正常復帰の必要条件である場合だけ経路を限定する。 | — | [test_manual_prefix_requires_unconditional_rejection](../../../packages/tools/tests/test_screen_usage.py#L75) |
| テーマ生成はCSSの文字列とコメントを除外し、入れ子の変数と代替値を取得する。 | — | [test_stylesheet_uses_only_variable_references](../../../packages/tools/tests/test_stylesheet.py#L6) |
| メール補完はドライランで保存せず、確認したsubだけのメールを更新し氏名を保持する。 | — | [test_sync_uses_verified_subject_and_preserves_names](../../../packages/tools/tests/test_sync_member_emails.py#L19) |
| 境界値を許容し、片方だけが基準未満なら表示上の丸めで合格にしない。 | — | [test_coverage_compares_exact_line_and_branch_counts](../../../packages/tools/tests/test_unit_coverage.py#L6) |
| 他スイートの結果で単体の未計測を補わず、未実行・分岐なし計測・下限未達を区別する。 | — | [test_gate_uses_only_the_packages_own_unit_run](../../../packages/tools/tests/test_unit_coverage.py#L17) |

### AWSエミュレーターE2E（17項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| AWS EmulatorのCognito利用者とシステムのトークンを発行し、HTTPS到達・拒否・秘密更新を確認する | — | [test_client_tokens_reach_https](../../../tests/e2e/aws/test_credential_tokens.py#L40) |
| HTTP境界値とLambdaの実行ログから、5xx・例外・タイムアウトだけを抽出する。 | — | [test_lambda_error_filter](../../../tests/e2e/aws/test_lambda_alerts.py#L12) |
| 5種類の障害の実ログをフィルタからSNS購読先まで照合し、識別子と原因を追跡する。 | — | [test_sns_error_delivery](../../../tests/e2e/aws/test_lambda_alerts.py#L39) |
| 合成したテンプレートから移行 Lambda を構築し、関数 ZIP と依存 Layer を登録できる | — | [test_deploy_migration_lambda](../../../tests/e2e/aws/test_migration_deployment.py#L29) |
| 配布する関数 ZIP と依存 Layer の組み合わせで移行処理が DSQL 方言で全リビジョンを適用し、再実行できる | — | [test_run_packaged_migration_on_postgresql](../../../tests/e2e/aws/test_migration_deployment.py#L84) |
| 配備用コードとLayerだけでモデルを読み込み、外部パッケージの読み込み元を確認する。 | 判定用の依存からネイティブ推論ライブラリを読み込む<br>生成用の依存からモデル取得用SDKを読み込む | [test_model_imports_from_deployment_packages](../../../tests/e2e/aws/test_model_packages.py#L31) |
| 配備用コードとLayerだけでワーカーを読み込み、同梱ガイドを使って回答を生成できる。 | — | [test_agent_imports_from_worker_deployment_package](../../../tests/e2e/aws/test_model_packages.py#L85) |
| Cognitoで識別した2人が画面で承認し、在庫照会・取消・監査まで進める | — | [test_cognito_browser](../../../tests/e2e/aws/test_portal.py#L185) |
| 承認した呼び出しを接続先へ転送し、権限取消後は遮断する | 検証環境の在庫を照会する<br>本番環境の在庫を照会する<br>利用者がLambdaへ接続する<br>システムがLambdaへ接続する<br>利用者がHTTPS先へ接続する | [test_approved_calls_reach_upstream](../../../tests/e2e/aws/test_portal.py#L237) |
| 6種類を個別に登録・公開・承認して実行し、HTTPSの受信・業務応答・監査記録を照合する | — | [test_marketplace_contracts](../../../tests/e2e/aws/test_portal.py#L417) |
| 承認済みのHTTPS接続先が停止したとき、502と監査・アクセスログを同じIDで追跡できる | — | [test_upstream_unavailable](../../../tests/e2e/aws/test_portal.py#L488) |
| AWS Emulatorで氏名付き招待と本人編集を行い、Cognitoの識別子とトークンが継続して使える。 | — | [test_cognito_member_lifecycle](../../../tests/e2e/aws/test_portal.py#L557) |
| 構築したS3・API Gateway・Lambdaのタグを取得し、在庫APIが商品を返す | — | [test_deployed_resources](../../../tests/e2e/aws/test_resources.py#L16) |
| DSQLクラスターが削除保護付きで稼働状態になる | — | [test_create_dsql_cluster](../../../tests/e2e/aws/test_resources.py#L83) |
| 公開時にOpenAPI仕様の世代をS3に個別保存する | — | [test_openapi_archive_versions](../../../tests/e2e/aws/test_resources.py#L102) |
| 登録済みのLambda配布ZIPをCPythonで実行し、全商品のヘルスチェックと業務応答を検証する。 | — | [test_packaged_sample_products](../../../tests/e2e/aws/test_resources.py#L119) |
| EmulatorのCognitoと共有・本人キーでHTTPS接続先を呼び、別人・範囲外・失効を拒否する | — | [test_scoped_keys_reach_https](../../../tests/e2e/aws/test_scoped_keys.py#L62) |
