"""要件をMarkdownから独立したPython宣言として保持する。"""

import re
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING or __package__:
    from . import creation_requirements
    from .policies import Observation, Policy
else:
    creation_requirements = import_module("creation_requirements")
    Observation = import_module("policies").Observation
    Policy = import_module("policies").Policy


@dataclass(frozen=True)
class RequirementSource:
    """要件の識別子と説明・理由・方針を表す。"""

    path: str
    identifier: str
    title: str
    background: str
    purpose: str
    conditions: tuple[Policy, ...]
    acceptance: str
    rejected: str | None = None

    def __post_init__(self) -> None:
        path = Path(self.path)
        if (
            not re.fullmatch(r"REQ-[0-9]{3,}", self.identifier)
            or path.is_absolute()
            or ".." in path.parts
            or path.suffix != ".md"
        ):
            raise ValueError(f"{self.identifier}: 要件IDと出力先を確認してください")
        keys = [condition.key for condition in self.conditions]
        if not keys or len(set(keys)) != len(keys):
            raise ValueError(f"{self.identifier}: 固定の受入条件IDが重複または欠落しています")
        for condition in self.conditions:
            if (
                not re.fullmatch(r"AC-[0-9]{2,}", condition.key)
                or not condition.text.strip()
                or not condition.observations
            ):
                raise ValueError(f"{self.identifier}: 受入条件の固定ID・業務規則・検証先が必要です")

    def render(self) -> str:
        """人が閲覧するMarkdownを決定的に生成する。"""
        sections = [
            ("背景", self.background),
            ("なぜ必要か", self.purpose),
            (
                "決めた方針",
                "\n\n".join(
                    [
                        *(condition.render() for condition in self.conditions),
                        "### 受入テスト",
                        self.acceptance,
                    ]
                ),
            ),
        ]
        if self.rejected is not None:
            sections.append(("却下した方針", self.rejected))
        lines = [f"# {self.title}", f"<!-- {self.identifier} -->"]
        for heading, content in sections:
            lines.extend(("", f"## {heading}", "", content))
        return "\n".join(lines) + "\n"


REQUIREMENTS = (
    RequirementSource(
        path="REQ-091.md",
        identifier="REQ-091",
        title="品質目標\u3000利用費用・ログ保存期間・ポータルの信頼境界を管理する",
        background=r"""APIの低利用時にも生じる固定費と、ログが保持される期間を配備前に確認する。

### 運用目標の測定

|指標|測定方法|目標値|
|---|---|---|
|応答時間|標準負荷は東京のCloudFront経由で配備サンプルを呼ぶ。入口から応答完了までを環境別に測り、コールドスタートと失敗も含める。AC-08の処理時間は遅延の切り分けに使う。|月間p95 1,000 ms以内|
|可用性|同じ観測点から有効な利用資格と入力で送った要求のうち、期待した応答を受けた割合。タイムアウト・429・5xxを失敗に含め、0件は未測定とする。|月間99.5%以上|
|RPO・RTO|復旧演習で失われた更新の時間幅と、利用再開までの時間を記録する。|未決定|
|月額費用|UTC暦月の請求をApplication=TsugiteAPIで集計し、タグのない利用分と共有CDK資産を按分する。税を含め、一時クレジットを差し引く前の円額で照合する。|500円以内|

[標準負荷と費用内訳](../../../deploy/config/performance-budget.toml)を読み、`python -m packages.tools.operations.performance_budget` で月間件数を再計算する。対象は配備サンプルの商品APIへの通常呼び出し。読取90%・更新10%、レスポンス転送量・ログ・Lambda実行量は設定の千件当たり数量以内とする。トークン発行、配備・E2E、静的配信、チャット、通知と保存を月間枠に含める。費用項目が枠を超えたら実額で再計算する。台帳にない請求はその他に含める。

ピーク性能は同じ構成で同時数1・2・4・8を順に測り、各試行1,000件以上、p95・成功率・1件当たりの従量費をすべて満たした中で最大の成功件数/秒とする。各試行の経過秒数、全要求の応答時間（タイムアウトは打切りまでの時間）、失敗数、使用量から求めた税込従量費を `--samples` に渡す。試験自体のAWS費用も月額に含め、残予算が不足する月は実行しない。実測がない場合は件数を設計上限、ピークを未測定とする。

### 復旧演習の目標

| 障害と対象 | 演習の目標 | 達成判定 |
|---|---|---|
| 不具合のあるリリース。データは健全 | RPO 0、RTO 1時間 | 確定済み更新が全件残り、正常版で認証・検索・承認・商品転送が再開できる。 |
| 東京リージョン内での論理破損・誤削除。DSQLと対応するS3仕様版 | RPO 24時間、RTO 8時間 | 隔離環境で確定更新と対応する仕様版を復元し、権限と監査履歴を照合する。 |

隔離先の合成データで、利用者とCognitoの対応、署名・入口鍵、権限、監査履歴と仕様版を確認する。RPOは障害時刻と連続して再現できた最後の確定更新の時刻との差、RTOは利用不能から検知・判断・復元・切替を経て業務再開を確認するまでの時間とする。演習結果と費用を確認してから正式な運用目標を決める。リージョン全損は対象外とする。

[復旧演習の手動実行手順](../../../deploy/README.md#復旧演習の手動実行)に従い、本番と別アカウントの合成データに対してGitHub Actionsを手動起動する。操作前に実行者が残予算・見積もり・予備費を照合する。

### 運用目標の見直し案（未採用）

以下は次回の運用レビューに向けた案である。現行の標準負荷は上表に従う。追加の数値は達成実績、配備パラメーター、CIの合格条件のいずれにも使用しない。

#### 測定対象とエラーバジェット

先に合意できるのは、観測点、母数、期待応答、集計期間、欠測の扱いである。東京からCloudFrontを経由し、UTC暦月・同一の観測点・操作種別・環境で集計する。要求開始から応答完了までを測り、タイムアウトは打切り時刻までを記録する。各試行を1件とし、再試行が成功しても最初の失敗を残す。実利用・専用の合成試験・負荷試験に別々の母数を持たせる。到達しなかった要求も数えるため、入口の件数を呼出元の試行数と突き合わせる。

| 対象 | 初期値または候補 | 根拠と測り方 |
|---|---|---|
| 標準サンプルへの商品API転送 | 現行の月間p95 1,000 ms以内、可用性99.5%以上 | 正常な利用資格・入力の全試行が母数。読取90%・更新10%、コールドスタートと失敗を含む。転送先を含む往復時間に加え、正常完了だけのp95、上流の時間と結果を同じ要求IDで記録する。任意の商品には上流固有の時間があるため、商品・操作別に分布を確認してから目標を提案する。 |
| ポータルの対話操作 | 本番候補はカタログ検索・詳細表示のp95 2秒、申請・承認のp95 3秒、各操作の可用性99.5% | ブラウザーで操作を開始して結果表示・更新完了までを1件とする。商品転送の既存1秒に、追加のAPI往復・描画の余裕を置いた仮説。読取と更新、初回読込とログイン済み操作を分け、操作に必要なすべての結果を確認する。 |
| 正常な要求と利用制限 | 可用性バジェット0.5%。別枠で意図した拒否の正答率100%を候補とする | 正当な要求の予期しない401・403・429、5xx、タイムアウト、誤った応答内容は失敗。あらかじめ権限不足・失効・制限超過と分かる試行は、規定の拒否応答を受けた件数／該当試行数で評価し、誤許可・誤拒否も数える。拒否の件数・理由・p95を併記する。429だけから意図した拒否を推定しない。期待が特定できない記録は件数を明示し、達成判定を保留する。 |

商品提供環境は `sandbox`（拒否と境界の動作確認）、`staging`（本番候補を同条件で比較するリリース前試験）、`production`（月間判定）ごとに表示する。ポータルには配備先と操作名を付け、商品を選ばない操作の提供環境は「該当なし」とする。ポータルの配備先と商品の提供環境は別軸である。AC-08の閲覧可能な全ステータスの月間p95を引き続き表示し、入口・ブラウザーの測定とは列を分ける。

適格な試行数を N とすると99.5%の許容失敗数は ⌊N/200⌋。1,000件で5件、6件目で超過する。残数は許容数から実失敗数を引き、負数も表示する。最近順位法のp95では閾値を超えられるのは ⌊N/20⌋ 件まで。可用性と遅延を個別に判定する。0件は未測定、月途中は暫定。月間候補の評価開始は、区分ごとに完結したUTC月・1,000件以上・観測欠落なしを目安とする（現行の負荷試験の最小件数を借用）。少数時も失敗数と実測分布は表示する。低頻度の承認は月を混ぜず、複数月の参考分布と演習結果を添えて再審議する。

#### 月額費用と規模の見直し

全環境合算の現行上限は税込500円。標準サンプルの単価・為替・税・付随費用は上記の費用モデルから再計算する。標準負荷以外の利用が月間枠を超えたら先に枠を引き直す。以下は規模ごとの管理上限案と2026-12-05時点の試算で、請求額は未確認である。

| 月の標準呼び出し数 | 試算（税込） | 月額管理上限案 | 判断 |
|---:|---:|---:|---|
| 1,000件 | 328.55円 | 350円 | 試行利用。見込みとの差額を付随費用の振れに充てる。 |
| 10,000件 | 434.28円 | 450円 | 通常利用。ログ量・転送量・DSQL利用量の月途中の傾向を照合する。 |
| 15,000件 | 493.02円 | 500円 | 余裕は約7円。残予算に収まるときだけ負荷試験を行う。 |
| 20,000件 | 551.76円 | 500円 | 上限超過。追加予算を仮定せず、利用量か1件当たり費用を見直す。 |

現行前提は通常呼出以外の月間分316.80円、通常呼出1件0.011748円、上限15,594件。読取90%・更新10%、1ドル160円・税係数1.10、無料枠・一時クレジットを見込まない。実請求は同一UTC月のタグ付き明細、未タグ・共有資産按分、税・換算額を照合する。CloudWatch Logs、Firehose・S3、DSQLの保存・DPU・復旧点、Secrets Managerの2鍵、Cognito、配備・試験を含め、その他費用を請求明細と突合する。新たな常時稼働資源、NAT、外部監視SaaSを前提にしない。

#### 証跡と画面・CIの改善案

- 性能試験で確認できた値は、ローカルPostgreSQL 17の計2,000万行で3検索のp95が0.52／1.00／1.41 ms、CIが0.56／0.65／0.97 ms。順に監査リクエスト照合、商品別監査履歴、本人の呼び出し履歴で、ウォームアップ後各20回。ネットワーク、コールドスタート、DSQL、描画を含む時間は別途測る。[性能試験の実行記録](https://github.com/tsuji-tomonori/tsugite-api/pull/130)
- 偏った2万件の既知分布は最近順位法と閲覧境界の検証用。配備後E2Eは専用利用者のsandboxでAPIの件数とp95を画面と照合する。12月5日には公開承認POSTの502が障害メールで2件確認された。いずれからも本番の月間母数・可用性は算出できない。[集計試験](https://github.com/tsuji-tomonori/tsugite-api/pull/226)・[公開承認の障害](https://github.com/tsuji-tomonori/tsugite-api/issues/238)
- 画面案。最初に「どの業務が予算を消費したか」を示す。対象月・観測点・配備先／提供環境・操作・期待結果・実利用／試験をそろえ、実測p95／目標、成功／適格試行、残失敗数、意図した拒否／不明／観測欠落、証跡日時を表示する。候補値には「試算」を明記し、集計不能と目標超過を区別する。既存の時間帯からログを開く導線に同じ条件を渡し、既存の閲覧範囲を適用する。費用と復旧は請求月・演習日単位の別欄とし、業務の成功率に混ぜない。[時間帯とログの導線](https://github.com/tsuji-tomonori/tsugite-api/pull/230)
- CI案。PRでは匿名の固定入力で月境界、0件・少数、95%境界、失敗5／6件、正当な要求の429と意図した429、応答欠落、権限・環境分離を検証する。配備後は既存E2Eの件数・p95・月・環境・観測範囲・コミットを個人情報なしの証跡に出す。月末に東京観測の入口試行数と記録数を照合し、実利用・専用試験を別集計する。負荷試験は既存の同時数1・2・4・8の結果と費用、復旧は演習記録、請求は翌月の明細を照合する。候補値は参考判定に限定し、観測欠落や請求未確定を合格にしない。""",
        purpose=r"""常時稼働する資源の追加や、ログの保持期限の設定漏れを見つけるため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""標準構成はNATゲートウェイ、EC2インスタンス、RDS DBインスタンス、Lambdaのプロビジョンド同時実行を使わない。""",
                (
                    Observation(
                        "実装検証",
                        ("test_cost_drivers_are_bounded",),
                        r"""配備テンプレート：合成したCloudFormationの資源種別とエイリアス設定を検査する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""HTTPアクセスログを90日、関数ログを30日保持する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_cost_drivers_are_bounded",),
                        r"""配備テンプレート：合成したロググループの保持日数を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""ポータルの入口をCloudFrontに限定する。正当な利用者トークンを持つ呼び出し元がオリジンへ直接アクセスする場合も拒否する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_portal_origin_with_valid_access_token",),
                        r"""信頼境界：正規入口と直接アクセスで同じ利用資格を使用し、許可範囲を比較する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""Aurora DSQLのクラスターは削除保護を有効にして作成し、稼働状態でもその設定を維持する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_create_dsql_cluster",),
                        r"""配備テンプレート：削除保護を指定して作成したクラスターがACTIVEになった時点で設定を取得する。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""すべてのLambdaのログをJSONで記録する。運用担当者はHTTP 5xx、未処理例外、タイムアウトが発生したとき、障害ログをS3ファイル単位でまとめたSNSメールを受信できる。件名に件数、本文に日本時間・エラー詳細・ストリームURLを表示する。本文上限を超える場合は同じバッチ識別子と連番で分け、匿名化済みの全量をメールで読めるようにする。宛先は配備設定で一度指定する。

通知時に取得できる同じLambda実行IDの前後の記録を本文に含める。上流HTTPが失敗した場合は、ポータルの応答と上流のメソッド・応答コード・接続先・転送先を区別する。URLの認証情報、クエリ、個別のパスは伏せる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_lambda_alert_coverage",
                            "test_alert_batch_email",
                            "test_lambda_error_filter",
                            "test_sns_error_delivery",
                            "test_resume_split_alert",
                            "test_alert_contains_invocation_history",
                            "test_upstream_redirect_diagnostics",
                        ),
                        r"""配備テンプレート：全Lambdaから通知先までの接続と、配備されるコードがSNSに渡す本文を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-06",
                r"""業務LambdaのJSONログを共通のロググループに集約する。メール送信用Lambdaだけは障害の再通知ループを防ぐため診断ログを分ける。アプリの各関数は実行名・版・エイリアスと処理対象を記録する。署名検証済みJWTのセッションIDと利用者IDにより、APIから非同期ワーカー・モデル・商品APIまで追跡できる。HTTPの操作・パス引数・クエリは確認済みの項目を記録し、自由入力や資格情報を伏せる。例外のフレームと応答ステータスは同じJSONイベントに記録する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_verified_session_logs_survive_refresh",
                            "test_trace_fields_and_parameter_privacy",
                            "test_identity_and_parameter_privacy",
                            "test_model_worker_error_has_request_context",
                            "test_lambda_alert_coverage",
                        ),
                        r"""信頼境界：JWT更新、共有グループへの配備、例外と機微な入力の記録結果を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-07",
                r"""本人照会、プロフィール変更、認証情報の発行・画面からの交換、従来キーを画面のID指定で利用する場合は、同じログインで発行したアクセストークンとブラウザーのセッションCookieを照合する。更新資格はログイン成立時だけ利用し、CookieはJavaScriptから参照できず、ログアウト、再ログイン、期限切れでブラウザーでの利用を終了する。移行前の画面セッションには再ログインを求める。承認済みの外部アプリは既存のクライアント認証を使用する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_browser_session_lifecycle", "test_browser_selected_legacy_key"),
                        r"""信頼境界：正規の本人照会とCookieの欠落・不一致、認証情報発行・交換の拒否をHTTP応答で検証する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_old_browser_session_requires_sign_in",),
                        r"""業務画面：旧セッションの本人照会拒否を境に保護された一覧を隠し、同じ利用者の再ログイン後に一覧へ戻る。Cookieの属性と同一性はAPI試験で照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_interactive_exchange_requires_registered_credential",),
                        r"""画面からの交換で失効済みと他人の認証情報を拒否することを確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_oauth_exchange_keeps_original_token_valid",),
                        r"""交換後も直前のトークンが本来の期限まで使えることを観測する。""",
                    ),
                ),
            ),
            Policy(
                "AC-08",
                r"""運用担当者は対象月と提供環境を選び、閲覧可能な呼び出しの月間p95応答時間と母数を確認できる。UTCの月初以上・翌月初未満の全ステータスを対象に、応答時間を昇順に並べて件数の95%を切り上げた順位を採用する。0件は該当なしと表示する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_monthly_latency", "test_monthly_latency_view"),
                        r"""表示のみ：アクセス記録を既存の閲覧規則で集計し、偏った2万件の分布を含む既知値と照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_authorizer_and_department_snapshot",),
                        r"""認可を経た呼出が実行時点の部署に属し、別の環境の集計に混じらないことを検証する。""",
                    ),
                ),
            ),
            Policy(
                "AC-09",
                r"""標準構成の費用モデルでは、独立した入口鍵と署名鍵の2件分、および付随費用を先に計上する。残予算を通常呼び出し1件の従量費で割り、整数に切り下げた件数までを月間設計上限とする。固定分で超過した場合は上限0件かつ予算超過と表示する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_monthly_performance_budget",
                            "test_measured_performance_budget",
                            "test_cost_drivers_are_bounded",
                        ),
                        r"""配備テンプレート：鍵の個数と費用前提を照合し、予算境界と負荷試験の合否を既知値で確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-10",
                r"""運用担当者は東京の標準サンプルをCloudFront経由で呼び出した実績から、環境別のUTC暦月のp95と成功率を確認する。失敗・タイムアウトも母数に含める。月途中、試行なし、呼出元の件数との不一致、確定請求の欠落を区別し、税込の月額費用は共有資産按分を含む確定額で個別に判定する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_monthly_observations_and_final_invoice",),
                        r"""運用実測：呼出元の記録と確定請求を集計する処理を境界値で検査する。実運用の達成には対象月の観測と請求の根拠が必要である。""",
                    ),
                ),
            ),
            Policy(
                "AC-11",
                r"""運用担当者は、本番と別アカウントで、残予算に演習費と予備費が収まるときに限り、リリースの切り戻しまたは復旧点の復元を手動で開始できる。対象の公開版または復元ジョブと結果を確認できる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_recovery_drill_workflow_only_runs_manually",
                            "test_recovery_drill_rejects_invalid_input_without_aws",
                            "test_recovery_drill_preflight_and_wrong_account",
                            "test_recovery_drill_rolls_back_only_the_compared_alias",
                            "test_recovery_drill_restores_only_the_allowed_fixture",
                        ),
                        r"""運用実測：固定の費用とAWS応答を使い、手動起動、隔離先、費用、切替後の版と復元先を照合する。業務再開と復旧目標は実際の演習で確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_drill_comparison",),
                        r"""運用実測：合成した移行前後の行と演習後の監査・新規書込みを比較し、模擬結果と未測定の実績を区別する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_drill_observation_defects",),
                        r"""運用実測：接続先、版、権限、失われた更新、費用、撤収の欠落を合成した演習記録で検出する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/tools/tests/test_recovery_evidence.py::test_drill_observation_defects`
- 受入テスト `packages/tools/tests/test_recovery_evidence.py::test_drill_comparison`
- 受入テスト `packages/backend/tests/test_operation_effects.py::test_authorizer_and_department_snapshot`
- 受入テスト `packages/tools/tests/test_recovery_drill.py::test_recovery_drill_workflow_only_runs_manually`
- 受入テスト `packages/tools/tests/test_recovery_drill.py::test_recovery_drill_rejects_invalid_input_without_aws`
- 受入テスト `packages/tools/tests/test_recovery_drill.py::test_recovery_drill_preflight_and_wrong_account`
- 受入テスト `packages/tools/tests/test_recovery_drill.py::test_recovery_drill_rolls_back_only_the_compared_alias`
- 受入テスト `packages/tools/tests/test_recovery_drill.py::test_recovery_drill_restores_only_the_allowed_fixture`
- 受入テスト `packages/tools/tests/test_performance_budget.py::test_monthly_observations_and_final_invoice`
- 受入テスト `packages/tools/tests/test_performance_budget.py::test_monthly_performance_budget`
- 受入テスト `packages/tools/tests/test_performance_budget.py::test_measured_performance_budget`


- 配備後テスト `tests/e2e/deployed/test_portal.py::test_deployed_monthly_latency`

- 受入テスト `tests/e2e/browser/test_monthly_latency.py::test_monthly_latency_view` / `monthly-latency.png`

- 受入テスト `packages/backend/tests/test_monthly_latency.py::test_monthly_latency`
- 公開操作 `portal/monthlyLatency` → `packages/backend/tests/test_monthly_latency.py::test_monthly_latency`

- 受入テスト `packages/backend/tests/test_auth.py::test_browser_selected_legacy_key`

- 受入テスト `packages/backend/tests/test_auth.py::test_browser_session_lifecycle`
- 受入テスト `tests/e2e/browser/test_portal.py::test_old_browser_session_requires_sign_in` / `stale-session.png`
- 公開操作 `portal/open_browser_session_api_auth_session_post` → `packages/backend/tests/test_auth.py::test_browser_session_lifecycle`
- 公開操作 `portal/close_browser_session_api_auth_session_delete` → `packages/backend/tests/test_auth.py::test_browser_session_lifecycle`

- 受入テスト `packages/backend/tests/test_auth.py::test_verified_session_logs_survive_refresh`
- 受入テスト `packages/backend/tests/test_request_logs.py::test_trace_fields_and_parameter_privacy`
- 受入テスト `packages/logging/tests/test_logging.py::test_identity_and_parameter_privacy`
- 受入テスト `packages/backend/tests/test_request_logs.py::test_model_worker_error_has_request_context`　必須条件 `function-error` `transport-error`
- 受入テスト `packages/backend/tests/test_chat_api.py::test_async_chat_resolves_public_product_through_worker`
- 公開操作 `portal/start_chat_api_chat_post` → `packages/backend/tests/test_chat_api.py::test_async_chat_resolves_public_product_through_worker`
- 受入テスト `packages/backend/tests/test_required_credentials.py::test_oauth_exchange_keeps_original_token_valid`
- 公開操作 `portal/oauth_exchange_api_credentials__key_id__token_exchange_post` → `packages/backend/tests/test_required_credentials.py::test_oauth_exchange_keeps_original_token_valid`
- 受入テスト `packages/backend/tests/test_credential_lifecycle.py::test_interactive_exchange_requires_registered_credential`
- 公開操作 `portal/exchange_api_auth_token_post` → `packages/backend/tests/test_credential_lifecycle.py::test_interactive_exchange_requires_registered_credential`

- 受入テスト `tests/e2e/aws/test_lambda_alerts.py::test_lambda_error_filter`
- 受入テスト `tests/e2e/aws/test_lambda_alerts.py::test_sns_error_delivery`

- 受入テスト `packages/infra/tests/test_alerts.py::test_lambda_alert_coverage`
- 受入テスト `packages/infra/tests/test_alerts.py::test_resume_split_alert`
- 受入テスト `packages/infra/tests/test_alerts.py::test_alert_contains_invocation_history`
- 受入テスト `packages/backend/tests/test_request_logs.py::test_upstream_redirect_diagnostics`
- 受入テスト `packages/infra/tests/test_alerts.py::test_alert_batch_email`

- 受入テスト `tests/e2e/aws/test_resources.py::test_create_dsql_cluster`

- 受入テスト `packages/backend/tests/test_auth.py::test_portal_origin_with_valid_access_token`

- 受入テスト `packages/infra/tests/test_cost.py::test_cost_drivers_are_bounded`

### 変更履歴

- 2026-12-29 AC-08 規則変更なし：test_monthly_latency_view で、月間p95の対象月と提供環境を入力後、メトリクスの条件を直接適用しても入力が残ることを確認する。
- 2026-12-28 AC-07・AC-08 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-08 規則変更なし：月間の応答時間を確認する受入テストの移動手順だけを共通ナビに合わせ、運用目標と計測値の扱いを保つ。

- 2026-12-21 規則変更なし：test_identity_and_parameter_privacy で移管事前確認の宛先と一覧に表示中の組織のキーをログに実値で記録しないことを確認する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-06 規則変更なし：合成の入力で、資格情報型の文字列と自由入力の伏せ字、対応するモデル障害の追跡ID・例外フレームを別々の観測点で照合する。
- 2026-12-10 AC-07 規則変更なし：旧セッションの本人照会が拒否されたとき、画面に再ログインを案内し、再ログイン後に同じ一覧を確認する試験を追加する。
- 2026-12-07 規則変更なし：test_monthly_latency_view でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。
- 2026-12-08 AC-11 隔離先と費用を確認する手動復旧演習を追加し、障害別の演習目標を承認した。

- 2026-11-29 配備コードで検証している費用、ログ保持と入口の信頼境界を明示した。
- 2026-11-29 CDKと初期のエミュレーター検証で使用してきたDSQLの削除保護を運用品質の受入条件に含めた。
- 2026-11-29 独立した提供元Gatewayとログを許容する一方、常時課金の資源を追加していないことを確認する。
- 2026-11-30 非同期索引の有効化を待てるように、配備時の移行関数だけ実行上限を900秒とし、APIと認証関数の60秒上限を引き続き検証する。
- 2026-12-01 全Lambdaの障害ログを管理者が受け取り、ログストリームから原因を追跡できるようにした。
- 2026-12-01 セッションに属する複数の呼び出しを共通ログで照合するため、識別子の伝播と入力の記録条件を追加した。
- 2026-12-01 セッションを伝播する非同期チャットの受入テストで、元の質問を商品利用状況の明細からも照合する。
- 2026-12-02 AC-07 ブラウザーの本人照会と認証情報発行を同一ログインに結び付け、既存の外部連携を維持する。
- 2026-12-02 画面での従来キー選択にもセッションを照合し、秘密値による外部利用と区別する。
- 2026-12-04 ブラウザーセッションと認証情報交換の試験で新しい認証APIの配置を参照する。
- 2026-12-04 セッション追跡の受入テストで、共通形式で標準エラーに書いたJSONを読み取り、トークン更新前後の識別子を照合する。
- 2026-12-04 アプリケーションが出力した5種類の障害ログについて、通知本文とストリームを特定できることを検証する。
- 2026-12-05 AC-08 既存の閲覧範囲で環境別の月間p95と母数を測定する。
- 2026-12-05 AC-08 配備後に専用利用者で月間p95と件数を取得し、CloudFront経由の応答と表示を照合する。
- 2026-12-05 AC-09 月額500円で比較できるように標準負荷、達成判定、費用の集計範囲を定めた。
- 2026-12-05 AC-05・AC-06 障害メール未達を受け、S3ファイルごとの通知と送信処理の独立監視を採用した。
- 2026-12-05 AC-05 予約同時実行を割り当てられない環境でも、S3の条件付き書き込みでファイルごとの送信を調停し、失敗時に再試行する。
- 2026-12-05 AC-05 再公開時の502をメールで診断するため、同じ実行の記録と接続先のHTTP応答を追加した。
- 2026-12-05 運用レビュー用に母数・エラーバジェット・復旧・規模別費用と必要な実測を整理した。
- 2026-12-06 AC-08 集計画面の再描画後も選択した月と環境を維持し、送信先の集計条件と一致させる。
- 2026-12-07 AC-10 月間の呼出元の試行、税込の確定請求の観測方法と、入力不足の場合の判定を追加した。
- 2026-12-09 規則変更なし：共通クライアント経由でセッション更新の受入試験を行う。
- 2026-12-23 CDK共通試験に空の互換下限を入力しても、通知・呼出履歴の関連付け・費用の検査条件は維持する。
- 2026-12-27 AC-07 規則変更なし：画面からの交換で失効済みと他人の認証情報を拒否することを確認する。
- 2026-12-27 AC-07 規則変更なし：交換後も直前のトークンが本来の期限まで使えることを観測する。
- 2026-12-27 AC-08 規則変更なし：認可を経た呼出が実行時点の部署に属し、別の環境の集計に混じらないことを検証する。
- 2026-12-27 AC-11 規則変更なし：運用実測：合成した移行前後の行と演習後の監査・新規書込みを比較し、模擬結果と未測定の実績を区別する。
- 2026-12-27 AC-11 規則変更なし：運用実測：接続先、版、権限、失われた更新、費用、撤収の欠落を合成した演習記録で検出する。""",
    ),
    RequirementSource(
        path="REQ-107.md",
        identifier="REQ-107",
        title="**利用者**は、作業を再開するとき、APIクライアントで前回の**API操作**を準備できる",
        background=r"""API仕様で選んだ操作をクライアントで試すときや、前日の呼び出しをもう一度行うときに商品や環境を選び直していた。""",
        purpose=r"""選び直しによる環境の取り違えを防ぎ、初回試行と繰り返しの呼び出しを少ない操作で始めるため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""API仕様の選択をクライアントに引き継ぎ、商品・操作・環境・プロジェクトを表示する。未承認の環境については仕様から商品の利用申請に進める。""",
                (
                    Observation(
                        "実装検証",
                        ("test_openapi_key_console",),
                        r"""表示のみ：リンクをたどって商品の識別子、操作と環境を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""APIクライアントは最近使った商品を実行順（新しい順）に表示し、見出しの下のタブから実行履歴を開ける。商品を選ぶとお気に入りを追加・解除でき、保存した商品は専用の一覧から開ける。本人の端末の直近30件の実行履歴から手動または仕様ベースの入力フォームを復元する。送信には本人の操作が必要で、認証ヘッダーは保存しない。クエリや本文などの入力値の保存は送信ごとに選択できる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_openapi_key_console",
                            "test_personal_history",
                            "test_recent_and_favorite_links",
                            "test_manual_history_preserves_only_opted_in_inputs",
                        ),
                        r"""表示のみ：再読込後の入力値と固定状態、利用者を切り替えたときの履歴を照合する。復元だけでは送信せず、利用者が明示して再実行したときの結果と新しい実行IDも照合する。直接入力では、保存を選んだときだけクエリと本文を復元し、認証ヘッダーは保存または復元しない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_console_history_stays_in_browser_context",),
                        r"""表示のみ：同じ利用者の共有タブで同じ履歴を開き、独立したブラウザーの保存領域には引き継がず、元の履歴を維持することを合成応答で照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_api_docs.py::test_openapi_key_console` / `operation-context.png` / `request-resume.png` / `history-rerun-result.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/frontend/tests/test_request_history.py::test_personal_history`
- 受入テスト `packages/frontend/tests/test_request_history.py::test_recent_and_favorite_links`
- 受入テスト `tests/e2e/browser/test_manual_history_opt_in.py::test_manual_history_preserves_only_opted_in_inputs` / `manual-history-false.png` / `manual-history-true.png` / `manual-history-rerun.png`
- 受入テスト `tests/e2e/browser/test_console_history_context.py::test_console_history_stays_in_browser_context` / `history-origin-context.png` / `history-shared-tab.png` / `history-isolated-context.png` / `history-origin-retained.png`

### 変更履歴

- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-02 規則変更なし：APIクライアントと実行履歴で、入力方法と履歴を選ぶタブの並びをそろえる。
- 2026-12-26 AC-02 規則変更なし：実行履歴で日時・結果・操作を比較し、選んだ履歴の入力だけを取り出して送信前に確認できるようにした。

- 2026-12-22 規則変更なし：承認済みの商品仕様で操作を初めに閉じ、既存の画面操作試験では対象操作を明示的に展開する。実行権限・送信契約は変更しない。

- 2026-12-21 AC-02 規則変更なし：業務デモ第7編の実行・履歴・復元前後を3画面幅の明暗で撮影し、同じ入力の新しい実行IDを照合する。
- 2026-12-17 AC-02 規則変更なし：同じ利用者の共有タブと独立したブラウザーの保存領域で、実行履歴の表示を照合する。
- 2026-12-17 AC-02 規則変更なし：test_manual_history_preserves_only_opted_in_inputs で、復元後に明示して再実行すると新しい応答が返り、保存した入力だけが送られることを確認する。

- 2026-12-17 AC-02 規則変更なし：URL直接入力で選んだ保存範囲と復元時の送信・認証情報の境界を検証する。
- 2026-12-14 AC-02 規則変更なし：履歴から入力を復元しただけでは送信されず、狭幅のキー操作で再実行した結果と新しい実行IDを照合する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。

- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-11-30 仕様を読んだ直後と翌日の再実行で商品・操作・環境を選び直さずに済むようにした。
- 2026-12-01 共通の受入テストで、API詳細から呼び出す前に本文入力例・履歴保存・実行の配置を確認するようにした。
- 2026-12-01 入力例から実行し、履歴・実行画面の操作を引き続き検証する。
- 2026-12-02 AC-02 規則変更なし：端末内の固定を「お気に入り」と表示し、最近使った商品と実行履歴の導線を区別した。
- 2026-12-02 共通の実行画面を使う受入テストで、curlコピーの完了表示と業務操作履歴ボタンとの間隔を確認する。
- 2026-12-02 AC-02 規則変更なし：お気に入りだけがあり実行履歴がない場合も、両方の導線と空状態を区別して表示することを検査する。
- 2026-12-05 規則変更なし：同じ受入テストで、実際の呼び出しに進む前に模擬応答と送信・利用記録が0件であることを照合した。
- 2026-12-05 公開商品の画面からPython SDKを取得し、公開版と操作を照合する。
- 2026-12-05 承認済みAPIと直接入力の切替、送信前の宛先と失効後の拒否を確認する。
- 2026-12-05 受入テスト「test_openapi_key_console」を更新し、商品詳細の利用状態と対象を表示し、承認済みの環境とプロジェクトをAPIクライアントに引き継ぐ。""",
    ),
    RequirementSource(
        path="REQ-115.md",
        identifier="REQ-115",
        title="**提供者**は、用途を説明するとき、**商品**の説明をMarkdownで編集できる",
        background=r"""提供者は、商品の使い方や戻り値の見方を利用者に説明する。""",
        purpose=r"""長い説明の中でも、利用者が手順と注意点を読み分け、項目ごとの意味を表で確認できるようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""登録・編集画面で1,000文字までの説明を複数行で入力し、プレビューで文字数と書式を確認できる。商品詳細は見出し、箇条書き、太字、表を表示し、編集画面は保存したMarkdownを復元する。カタログとチャットの候補には説明を短く抜粋する。入力されたHTMLは文字として表示する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_product_description_round_trip",
                            "test_description_uses_text_nodes",
                            "test_chapter10_previews_unsaved_markdown",
                        ),
                        r"""表示のみ：200・400・1,000文字の登録と更新を通じて、保存後の原文と見出し・リスト・表の構造を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_product_description_literal_tag_round_trip",),
                        r"""表示のみ：1,000文字の登録プレビュー、保存後、再編集で、通常のタグは文字のまま、Markdownの太字は構造を持つことを照合する。 1,001文字の場合は入力を保持し、変更確認と更新を送らず、訂正して一度だけ更新できる。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_description.py::test_chapter10_previews_unsaved_markdown` / `unsaved-markdown-preview.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_description.py::test_product_description_round_trip` / `description-200.png` / `description-400.png` / `description-1000.png`
- 受入テスト `packages/frontend/tests/test_product_description.py::test_description_uses_text_nodes`
- 受入テスト `tests/e2e/browser/test_product_description_literal_tag.py::test_product_description_literal_tag_round_trip` / `description-literal-before.png` / `description-literal-saved.png` / `description-literal-edit.png` / `description-literal-too-long.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：商品説明の入力とMarkdownの表示例を同じ段階に置き、未保存の書式と文字数を確認できるようにした。

- 2026-12-22 AC-01 規則変更なし：未保存のMarkdownを編集し、見出し・箇条書き・太字のプレビューと書き込みがないことを6表示で照合する。

- 2026-12-19 規則変更なし：通常幅と狭幅の明暗で箇条書きと表の構造をプレビュー、保存後、再編集で確認する。
- 2026-12-18 AC-01 規則変更なし：test_product_description_literal_tag_round_trip で、1,001文字は欄で案内し、訂正後だけ更新することを確認する。

- 2026-12-17 AC-01 規則変更なし：登録から保存・再編集まで通常のタグが文字のまま残ることを明暗・2幅で照合する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-02 保存前の確認に合わせ、接続先・承認条件の展開と編集内容の確認を通る受入手順に更新した。

- 2026-12-01 商品説明を段落・見出し・表を使って読めるようにし、長さの異なる説明を実際の画面で確認するために追加した。""",
    ),
    RequirementSource(
        path="dev-rules/開発者は、テストケースを追加するとき、単体テストの検出力を検証できる.md",
        identifier="REQ-073",
        title="**開発者**は、**テストケース**を追加するとき、**単体テスト**の検出力を検証できる",
        background=r"""**単体テスト**は、実行成功だけでは回帰の検出力を判断しにくい。""",
        purpose=r"""重要な仕様を意図的に壊したときにテストが失敗することを確かめるため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""バックエンド、フロントのコンポーネント・関数、インフラを検証する。必要に応じた画面スナップショット、CDKのスナップショットとCDK-Nag、コスト・タグの明示的なアサーションを使う。変更したテストはローカルでミューテーションを検証する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_gate_uses_only_the_packages_own_unit_run",
                            "test_packages_have_collected_tests_and_metadata",
                            "test_mutation_verdict",
                            "test_cdk_nag_detects_no_new_findings",
                            "test_cloudformation_structure_matches_snapshot",
                            "test_components_cannot_import_pages_and_pages_cannot_define_widgets",
                            "test_model_files_match_registered_tables",
                        ),
                        r"""カバレッジと変異の検出は実際のpytest結果とCI設定を検査する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_coverage_requires_real_inputs",),
                        r"""開発工程：各条件が個別に結果を変える入力の組、期限の境界、連続する遷移を網羅し、未観測の入力を検出する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""各パッケージには単体テストとパッケージ別のアーキテクチャテストを置く。CIではパッケージ自身の単体テストで実行した行（C0）が90%以上、分岐（C1）が85%以上であることをそれぞれ判定する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_gate_uses_only_the_packages_own_unit_run",
                            "test_packages_have_collected_tests_and_metadata",
                            "test_mutation_verdict",
                            "test_cdk_nag_detects_no_new_findings",
                            "test_cloudformation_structure_matches_snapshot",
                            "test_components_cannot_import_pages_and_pages_cannot_define_widgets",
                            "test_model_files_match_registered_tables",
                        ),
                        r"""カバレッジと変異の検出は実際のpytest結果とCI設定を検査する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""画面はページから共有部品を組み立て、共有部品からページへの依存を検査する。データベースでは登録済みテーブルとモデルファイルの対応を検査する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_gate_uses_only_the_packages_own_unit_run",
                            "test_packages_have_collected_tests_and_metadata",
                            "test_mutation_verdict",
                            "test_cdk_nag_detects_no_new_findings",
                            "test_cloudformation_structure_matches_snapshot",
                            "test_components_cannot_import_pages_and_pages_cannot_define_widgets",
                            "test_model_files_match_registered_tables",
                        ),
                        r"""カバレッジと変異の検出は実際のpytest結果とCI設定を検査する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""変更提案では、変異定義を追加・修正した層と、実装・テストの変更が影響する層を合わせて検証する。最大8組に分配する。ブラウザー検査が一組に偏る場合は層の中のケースを分け、選ばれたケースを重複なくすべて実行する。層または分割ごとに結果を保存し、いずれかが失敗した場合は変異検証を不合格とする。共通の実行器を変更した場合と定期検証では全層を実行する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_catalogue_diff_selects_only_affected_layers",
                            "test_mutation_targets_match_current_sources",
                            "test_parallel_groups_cover_each_selected_case_once",
                            "test_parallel_groups_separates_slow_browser_work",
                            "test_mutation_work_argument_keeps_exact_baselines",
                            "test_mutation_workflow_fails_if_any_part_fails",
                        ),
                        r"""開発工程：差分で選ばれた層と、分割後も各ケースを一度ずつ実行し、実際の手順が失敗した分割を合格にしないことを照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""Gitで管理するファイルの配置と拡張子を用途別に検査する。生成設計書は生成器の出力と照合し、余分なファイル、欠落、手編集を検出する。データベースの業務キーと繰り返し列、各層の外部入出力の依存先も検査する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_repository_file_layout",
                            "test_published_design_matches_clean_generation",
                            "test_tables_preserve_relational_keys",
                            "test_io_adapters_stay_in_their_layer",
                        ),
                        r"""開発工程：登録済みのファイル・ORM定義・import・再生成した実ファイルを照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/architecture/core/test_decision_witness.py::test_coverage_requires_real_inputs`
- 受入テスト `tests/architecture/core/test_layout.py::test_repository_file_layout`
- 受入テスト `tests/architecture/tools/test_generated_files.py::test_published_design_matches_clean_generation`
- 受入テスト `tests/architecture/database/test_relational_design.py::test_tables_preserve_relational_keys`
- 受入テスト `tests/architecture/core/test_dependencies.py::test_io_adapters_stay_in_their_layer`

- 受入テスト `packages/tools/tests/test_required_ci_mutation.py::test_mutation_targets_match_current_sources`
- 受入テスト `packages/tools/tests/test_required_ci_mutation.py::test_parallel_groups_cover_each_selected_case_once`
- 受入テスト `packages/tools/tests/test_required_ci_mutation.py::test_parallel_groups_separates_slow_browser_work`
- 受入テスト `packages/tools/tests/test_required_ci_mutation.py::test_mutation_work_argument_keeps_exact_baselines`
- 受入テスト `packages/tools/tests/test_required_ci_mutation.py::test_mutation_workflow_fails_if_any_part_fails`

- 受入テスト `packages/tools/tests/test_required_ci_mutation.py::test_catalogue_diff_selects_only_affected_layers`

- 受入テスト `packages/tools/tests/test_unit_coverage.py::test_gate_uses_only_the_packages_own_unit_run`
- 受入テスト `tests/architecture/core/test_packages.py::test_packages_have_collected_tests_and_metadata`

- 受入テスト `packages/tools/tests/test_delivery_contracts.py::test_mutation_verdict`
- 受入テスト `packages/infra/tests/test_cdk_regression.py::test_cdk_nag_detects_no_new_findings`
- 受入テスト `packages/infra/tests/test_cdk_regression.py::test_cloudformation_structure_matches_snapshot`
- 受入テスト `tests/architecture/frontend/test_frontend_screens.py::test_components_cannot_import_pages_and_pages_cannot_define_widgets`
- 受入テスト `tests/architecture/database/test_persistence.py::test_model_files_match_registered_tables`""",
        rejected=r"""ミューテーションテストを毎回のCIで実行する方法は採用しない。

### 変更履歴

- 2026-12-28 AC-04 規則変更なし：ガイドの書き換えで変異を適用できなくなったため、test_mutation_targets_match_current_sources で全定義の置換元が一意かを検査する。新版への移行の変異は「関連するAPIを開く」の操作名だけを置き換える。
- 2026-12-28 AC-04 規則変更なし：Verify 52245723359・52257651121 の実測で時間を過小に見積もっていた8層の重みを補正する。全件の割り当て、上限8組と各組の合否条件は変えず、test_parallel_groups_separates_slow_browser_work で長い単体試験と通常の試験を区別する。
- 2026-12-16 AC-05 規則変更なし：既存の生成設計書の一致検査に、新設した運用計測と復旧演習の計画を含める。

- 2026-12-23 AC-04 規則変更なし：同じ件数でも長い実画面試験が一組に重なるため、配置には実測を参考にした試験別の時間を用いる。既存の区分、最大8組、各組40分、全件の照合と不合格判定は変えない。

- 2026-12-23 AC-04 規則変更なし：ブラウザーの変異検証が長い手順は、既存の8組と40分の上限を変えず、層内を少なくとも5区分に分ける。選んだケースの全件一致、個別の実行結果と失敗の伝播を保つ。

- 2026-12-11 AC-04：選ぶ層や最大8組を変えず、ブラウザー検査の多い層だけを分割する。全件の一致、分割の指定、失敗の伝播を検証する。

- 2026-11-25 #55・#56 が導入したDB・フロントの配置規則を、既存の検証要件に反映した。
- 2026-11-25 パッケージをまたぐ計測で未検証の分岐を見逃さないよう、独立したC0・C1の基準を定めた。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 変異ケースを1件追加しただけで全層が起動するため、定義と実行器の差分を分けて検証する方針を加えた。
- 2026-11-29 変異一覧の英語名を統一し、変更層の選択テストから呼ぶ関数を改名した。
- 2026-12-01 作業用ファイルや手編集が掲載版に残ることと、業務キーや入出力の境界が崩れることを変更時に検出するため。
- 2026-12-03 応答型の依存境界と、分割した変異定義から変更層を選ぶ条件を受入テストで照合する。
- 2026-12-04 開発工程の設計書検査で、暗号技術台帳の欠落、混入、手編集を再生成結果との比較で検出する。
- 2026-12-23 CDK共通試験に空の互換下限を入力し、既存のリソース型・論理IDと出力を維持したまま、候補と稼働版を別の追加出力として照合する。
- 2026-12-27 AC-01 規則変更なし：開発工程：各条件が個別に結果を変える入力の組、期限の境界、連続する遷移を網羅し、未観測の入力を検出する。""",
    ),
    RequirementSource(
        path="dev-rules/開発者は、テーブルを変更するとき、形式仕様と移行の整合性を検証できる.md",
        identifier="REQ-074",
        title="**開発者**は、**テーブル**を変更するとき、**形式仕様**と移行の整合性を検証できる",
        background=r"""<!-- 形式モデル tables/*.qnt -->

**テーブル**は業務操作と移行処理の両方から変更される。""",
        purpose=r"""列の型や制約を変えたとき、旧版のデータを保てるか、承認や移管などの操作が許された行だけを変更するかを確認するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""業務表と移行版管理表にはそれぞれ同名のQuintモデルを置く。変更提案では対象テーブルの定義と形式仕様の差分を照合し、各有限モデルの到達状態で不変条件が成り立つことをTLCで検査する。アプリの受入操作で観測した読み書きをテーブルごとのCRUDと照合する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_each_physical_table_has_one_model",
                            "test_table_verification_blocks_merge",
                        ),
                        r"""開発工程：物理表と仕様が一対一であり、モデル検査またはCRUD照合の失敗時には検証ジョブが失敗することを確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_administrator_storage_guards",),
                        r"""開発工程：未初期化・外部名簿・保存済み・削除済みを区別し、有効管理者・所属・版と監査を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_sql_translation",),
                        r"""開発工程：発行SQLの引数と述語を実行位置から取り出し、未対応の構文と型・位置の変更を主張ID付きで拒否する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_sql_database_examples",),
                        r"""開発工程：利用権の環境・共有範囲と取消の版競合で、実DBの対象行・更新列と変換結果の最初の差を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""各移行版で既存表にデータを入れて進め、取消ができる場合は直前の版に戻し、再び進める。両版に存在する列の値を保持し、取り消した移行で取り除かれた表・列の値は、再適用時にその移行で定義した初期状態となる。移行022は停止理由表が空なら往復し、停止理由がある場合は取消を拒否してスキーマ・データ・版番号を保持する。移行023も監査の新しい項目が空なら往復し、記録済みの公開版・承認根拠があれば取消を拒否する。先端では全表のカラム、主キーと一意制約をモデルと照合する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_each_revision_preserves_data_and_restores_schema",
                            "test_recorded_stop_reasons_refuse_downgrade_without_changing_database",
                            "test_migrated_tables_match_quint",
                            "test_recorded_invocation_snapshot_refuses_downgrade_without_changes",
                            "test_recorded_inquiry_title_refuses_downgrade_without_changes",
                            "test_recorded_new_audit_fields_refuse_downgrade",
                            "test_provider_inquiry_history_prevents_a_destructive_downgrade",
                        ),
                        r"""開発工程：SQLiteとPostgreSQLで移行前後のスキーマと実データを比較し、記録済みの停止理由、または公開版・承認根拠を失う取消では失敗後のスキーマ、データ、版も照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_interrupted_revision_matrix",),
                        r"""開発工程：全版のDDL、補填、版記録を自動確定の前後で中断し、退避からの復元と二重起動でも保存列と初期値を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_credentials_backfill_resumes_before_version_record",),
                        r"""開発工程：移行005の補填後かつ版記録前で中断し、再実行による発行時刻と旧履歴の上書きを検出する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_partial_migration_is_not_published",),
                        r"""開発工程：版番号だけ先行した場合や必要な列・索引がない場合に権限付与と初期登録を進めない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_dsql_catalog_blocks_unfinished_index",),
                        r"""開発工程：DSQLの列と索引のカタログを模擬し、構築中の索引を配備完了の判定に使わない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_saved_rows_and_conversion",),
                        r"""開発工程：復元すべき履歴の欠落、二重投入と初期値の誤りを検出する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_migration_evidence_requires_both_edges",),
                        r"""開発工程：中断位置の欠落、確定前の公開と再実行の不一致を証跡で検出する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""検索経路を変更したとき、代表的な受入操作が発行したSELECTの実行計画を保存する。未審査の走査、使われなかった二次索引、既存キーの左端列と重複する二次索引を検出すると、変更提案の検証を失敗させる。全件取得や低頻度の移管で許容する走査は、SQLと理由を対応付ける。""",
                (
                    Observation(
                        "実装検証",
                        ("test_query_plan_regressions", "test_table_verification_blocks_merge"),
                        r"""開発工程：索引を除いた検索と使われない索引を検出し、必須の検証ジョブで実行計画を保存する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""DDLまたは測定対象の検索を変更したとき、移行済みのローカルPostgreSQLに監査履歴・呼び出し履歴を各1,000万件投入する。リクエスト照合、商品別監査履歴、本人の呼び出し履歴で、期待件数と検索条件の索引利用を確認する。ウォームアップ後20回の検索時間の95パーセンタイルが250ミリ秒を超えた場合、または対象表を全件走査した場合はCIを失敗させる。通常の商品に加え、履歴の半数を占める商品の先頭と深い位置、1時間集計、ダウンロードの先頭・途中・最終ページを同じデータで検査する。各操作の履歴取得はSQL 1文とし、結果の順序・件数と次ページの有無を照合する。全期間集計は全走査を許容し、ウォームアップ後3回の最大20秒を上限とする。実行計画、SQL回数と各回の測定値を保存する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_database_scale_gate", "test_database_scale_regressions"),
                        r"""開発工程：DDLの差分判定と必須ジョブを照合し、走査と応答時間の回帰を検出する。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""全物理テーブル、FastAPIに実登録した非OpenAPIを含む全操作、SQL更新経路を列挙し、抽象モデルの定理、実Python・SQL・HTTPの適合性試験、静的抽出、根拠付き対象外を区別する。制約除去、誤った状態遷移、移行時のデータ欠落、拒否時の更新、例外後の部分確定を代表変異として実際に注入する。静的抽出だけで実装全体の正しさを判定しない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_all_tables_writes_and_routes_have_refinement_obligations",
                            "test_required_refinement_mutations_are_executed_by_the_required_gate",
                        ),
                        r"""開発工程：実登録とPython正本から詳細化義務の一覧を生成し、代表変異の対象テストが必須CIで失敗することを確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_queries_keep_sample_result_sets",),
                        r"""開発工程：全商品APIと既定経路の応答の行集合・列・重複数を読み取り専用DBと照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_operation_requires_own_commit",),
                        r"""開発工程：操作別のSQL、取引境界と確定行を照合し、別操作・同値更新・中断による代用を拒否する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_operation_rejects_forbidden_access",),
                        r"""開発工程：未知のSQL、参照を許可しない表、拒否時の業務変更があれば検査を失敗させる。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_target_confines_identity_and_environment",),
                        r"""開発工程：申請・プロフィールの本人、商品版、環境が異なる行の変更を検出する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_requests_match_visible_rows_and_columns",),
                        r"""開発工程：同じ商品の別環境、別版、別人・別組織の権限を並べ、申請一覧に含むべき行と公開列の過不足を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_conflicting_product_edit",),
                        r"""開発工程：利用申請の判定から確定までに別接続が商品を更新した場合に、版の競合を見逃さず先行更新だけを保つ。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_only_target_assertion_kills_mutation",),
                        r"""開発工程：異なる検査式・中断・準備や実行の異常を検出数から除く。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_required_defect_evidence",),
                        r"""開発工程：SQL・取引の差と個々の検査式でPR・定期共通の必須変異を判定し、検査式の除去で生存する欠陥を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_read_result_projection",),
                        r"""開発工程：読取専用の成功応答と発行SQLを操作ごとに結び、公開列・一覧の重複・ダウンロード時の内部情報を照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/architecture/database/test_operation_contract.py::test_read_result_projection`
- 受入テスト `tests/architecture/database/test_sql_proofs.py::test_sql_database_examples`
- 受入テスト `tests/architecture/database/test_sql_proofs.py::test_sql_translation`
- 受入テスト `tests/architecture/database/test_migration_resumption.py::test_migration_evidence_requires_both_edges`
- 受入テスト `tests/architecture/database/test_migration_resumption.py::test_saved_rows_and_conversion`
- 受入テスト `packages/backend/tests/test_migrate.py::test_dsql_catalog_blocks_unfinished_index`
- 受入テスト `packages/backend/tests/test_migrate.py::test_partial_migration_is_not_published`
- 受入テスト `packages/database/tests/test_table_migrations.py::test_credentials_backfill_resumes_before_version_record`
- 受入テスト `packages/database/tests/test_table_migrations.py::test_interrupted_revision_matrix`
- 受入テスト `tests/architecture/database/test_defect_evidence.py::test_required_defect_evidence`
- 受入テスト `tests/architecture/database/test_defect_evidence.py::test_only_target_assertion_kills_mutation`
- 受入テスト `tests/architecture/database/test_defect_evidence.py::test_conflicting_product_edit`
- 受入テスト `packages/backend/tests/test_operation_effects.py::test_requests_match_visible_rows_and_columns`
- 受入テスト `tests/architecture/database/test_operation_contract.py::test_target_confines_identity_and_environment`
- 受入テスト `tests/architecture/database/test_operation_contract.py::test_administrator_storage_guards`
- 受入テスト `tests/architecture/database/test_operation_contract.py::test_operation_rejects_forbidden_access`
- 受入テスト `tests/architecture/database/test_operation_contract.py::test_operation_requires_own_commit`
- 受入テスト `tests/architecture/database/test_operation_contract.py::test_queries_keep_sample_result_sets`
- 受入テスト `packages/backend/tests/test_migrate.py::test_grants_public_tables_without_altering_the_schema`
- 受入テスト `packages/database/tests/test_migration_indexes.py::test_provider_inquiry_uses_dsql_index_jobs`
- 受入テスト `packages/database/tests/test_migrations.py::test_stop_reason_upgrade_keeps_old_events_and_protects_recorded_reasons`
- 受入テスト `packages/database/tests/test_table_migrations.py::test_provider_inquiry_history_prevents_a_destructive_downgrade`
- 受入テスト `packages/backend/tests/test_governance.py::test_admin_metrics_across_pages`
- 公開操作 `portal/metrics_api_metrics_get` → `packages/backend/tests/test_governance.py::test_admin_metrics_across_pages`

- 受入テスト `tests/architecture/database/test_table_contracts.py::test_database_scale_gate`
- 受入テスト `tests/architecture/database/test_table_contracts.py::test_database_scale_regressions`

- 受入テスト `tests/architecture/database/test_table_contracts.py::test_query_plan_regressions`

- 受入テスト `tests/architecture/database/test_table_contracts.py::test_each_physical_table_has_one_model`
- 受入テスト `tests/architecture/database/test_table_contracts.py::test_table_verification_blocks_merge`
- 受入テスト `tests/architecture/database/test_refinement_evidence.py::test_all_tables_writes_and_routes_have_refinement_obligations`
- 受入テスト `tests/architecture/database/test_refinement_evidence.py::test_required_refinement_mutations_are_executed_by_the_required_gate`
- 受入テスト `packages/database/tests/test_table_migrations.py::test_each_revision_preserves_data_and_restores_schema`
- 受入テスト `packages/database/tests/test_table_migrations.py::test_recorded_stop_reasons_refuse_downgrade_without_changing_database`
- 受入テスト `packages/database/tests/test_table_migrations.py::test_recorded_invocation_snapshot_refuses_downgrade_without_changes`
- 受入テスト `packages/database/tests/test_table_migrations.py::test_recorded_new_audit_fields_refuse_downgrade`
- 受入テスト `packages/database/tests/test_table_migrations.py::test_recorded_inquiry_title_refuses_downgrade_without_changes`
- 受入テスト `packages/database/tests/test_table_migrations.py::test_migrated_tables_match_quint`""",
        rejected=r"""列名だけを比較し、保存済みの値を確かめずに移行成功と判定する方法は採用しない。

### 変更履歴

- 2026-12-24 AC-03 規則変更なし：監視設定の一覧と同じ対象の設定表を一度だけ読む実計画を審査し、呼び出し履歴の要求IDと期間拒否参照の両索引を必須とする。別のSQL、追加の設定走査、履歴の全走査、重複排除の作業表は合格にしない。

- 2026-12-23 規則変更なし：初期状態の代入と次状態の操作を分離し、QuintからTLA+への変換に対応する。同じ操作列・期待状態・不変条件を維持する。

- 2026-12-23 規則変更なし：停止理由の移行試験では移行021に実在する旧列だけで監査イベントを登録し、後続の途中承認列を前提にしない。従来の旧履歴保全と、理由保存後の取消拒否を検証する。

- 2026-12-23 規則変更なし：DSQLでは提供元受付表の3索引を既存の非同期構築・完了確認で有効化する。構築が失敗すれば移行を確定させない。

- 2026-12-23 規則変更なし：管理者の提供元受付を時刻・IDの索引順に取り、ページの件数・オフセット・閲覧の条件は変えない。移行027の4索引のDSQL非同期構築と、SELECT・UPDATEの実際の実行計画を照合する。

- 2026-12-23 規則変更なし：新しい提供元受付表の実行権限を既存の配備移行で付与する。表のCRUD正本どおり参照・作成・更新のみを許可し、削除とチャット用ロールの権限は追加しない。

- 2026-12-23 規則変更なし：移行027の提供元に明示共有した受付の独立表、移行・逆移行、保全と担当失効を比較する。

- 2026-12-23 AC-02：移行024・025で実行した仕様のバージョンと途中承認の記録を旧履歴へ補完せず、記録を消す取消を拒否する。

- 2026-12-23 AC-02 移行026は旧問い合わせの件名を未設定として維持する。件名付きの受付が存在する状態では、件名列を落とす切り戻しを拒否し、データと版を変えない。

- 2026-12-23 AC-02 規則変更なし：環境別本人操作の制限表と期間上限の観測列を追加し、旧データに規則や観測を補わず、有効な記録がある版は取り消せないことを照合する。

- 2026-12-21 AC-02：tables/access_rights.qnt と tables/invocation_logs.qnt を移行023と照合する。古い行を補完せず、新しい監査情報を保存した後の取り消しでは元のデータと版を保つ。

- 2026-12-21 AC-02：tables/stop_reasons.qnt と移行022を照合する。既存行がある状態で空の停止理由表を往復し、理由が記録済みなら取消を拒否してスキーマ・データ・版番号を保持することを確認する。

- 2026-12-12 AC-05 規則変更なし：層間検証の参照先は、ファイルの有無だけでなく、参照する関数または所属クラスのメソッドが定義されていることまで受入テストで照合する。

- 2026-12-09 利用権テーブルの形式仕様で状態の定義域と残り段階数の非負条件を検査する。

- 2026-12-08 AC-05を追加し、全物理表・全実登録操作・SQL更新経路を抽象定理と実装適合性に分け、代表5変異とともに生成証跡へ記録する。

- 2026-12-01 問い合わせの回答後に利用者が完了を確認できるよう、確認待ちの列を追加し既存行を保持する移行を検証する。

- 2026-11-29 テーブルごとの仕様と実装のずれ、戻し時のデータ消失を検出するため追加した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-30 実際の検索条件に対する索引不足と過剰な追加を変更提案で検出するため、索引と実行計画の照合を追加した。
- 2026-12-01 大量の履歴を検索した場合の索引利用と処理時間をDDL変更時に実測するため、性能検証を追加した。
- 2026-12-01 AC-04の規則変更なし：同一のデータ投入を再利用し、人気商品・深いページ・集計・出力の回帰を検出するため検証対象を追加した。
- 2026-12-01 商品利用記録の表の追加・取消、追記専用の権限と検索再取得の一意性を検証する。
- 2026-12-01 tables/assets.qnt に自動分類フラグの追加と切り戻しを定義し、既存商品の手動タグを保持するための移行を検証する。
- 2026-12-04 大量データ検査が監査・アクセスログ・組織統計の新しい実装ファイルを追跡する。
- 2026-12-05 商品・環境別の送信枠の追加に伴い、tables/upstream_limits.qnt と tables/alembic_version.qnt で共有予約と移行版019の往復を検証する。
- 2026-12-05 要対応件数を絞り込む索引を追加し、問い合わせ・商品の公開状態・利用申請のQuint仕様と第020版の移行を照合する。
- 2026-12-05 商品の版グループと環境別終了予定の追加を、移行021・モデル・assetsのQuint仕様で照合する。
- 2026-12-27 AC-05 規則変更なし：全商品APIと既定経路の応答の行集合・列・重複数を読み取り専用DBと照合する。
- 2026-12-27 AC-05 規則変更なし：操作別のSQL、取引境界と確定行を照合し、別操作・同値更新・中断による代用を拒否する。
- 2026-12-27 AC-05 規則変更なし：未知のSQL、参照を許可しない表、拒否時の業務変更があれば検査を失敗させる。
- 2026-12-27 AC-01 規則変更なし：未初期化・外部名簿・保存済み・削除済みを区別し、有効管理者・所属・版と監査を確認する。
- 2026-12-27 AC-05 規則変更なし：申請・プロフィールの本人、商品版、環境が異なる行の変更を検出する。
- 2026-12-27 AC-05 規則変更なし：開発工程：同じ商品の別環境、別版、別人・別組織の権限を並べ、申請一覧に含むべき行と公開列の過不足を確認する。
- 2026-12-27 AC-05 規則変更なし：全商品APIの結果を見本データと公開したパラメーターから別に計算し、SQLと実応答を照合する。
- 2026-12-27 AC-05 規則変更なし：受信中の別取引による取消だけを送信側と分離し、同じ関数名で発行元や応答が異なる更新を拒否する。
- 2026-12-27 AC-05 規則変更なし：開発工程：利用申請の判定から確定までに別接続が商品を更新した場合に、版の競合を見逃さず先行更新だけを保つ。
- 2026-12-27 AC-05 規則変更なし：開発工程：異なる検査式・中断・準備や実行の異常を検出数から除く。
- 2026-12-27 AC-05 規則変更なし：開発工程：SQL・取引の差と個々の検査式でPR・定期共通の必須変異を判定し、検査式の除去で生存する欠陥を確認する。
- 2026-12-27 AC-02 規則変更なし：移行で一意制約を外した場合と発行時刻が欠けた場合の検査式に識別子を付け、他の失敗と区別する。
- 2026-12-27 AC-02 規則変更なし：開発工程：全版のDDL、補填、版記録を自動確定の前後で中断し、退避からの復元と二重起動でも保存列と初期値を照合する。
- 2026-12-27 AC-02 規則変更なし：開発工程：移行005の補填後かつ版記録前で中断し、再実行による発行時刻と旧履歴の上書きを検出する。
- 2026-12-27 AC-02 規則変更なし：開発工程：版番号だけ先行した場合や必要な列・索引がない場合に権限付与と初期登録を進めない。
- 2026-12-27 AC-02 規則変更なし：開発工程：DSQLの列と索引のカタログを模擬し、構築中の索引を配備完了の判定に使わない。
- 2026-12-27 AC-02 規則変更なし：開発工程：復元すべき履歴の欠落、二重投入と初期値の誤りを検出する。
- 2026-12-27 AC-02 規則変更なし：開発工程：中断位置の欠落、確定前の公開と再実行の不一致を証跡で検出する。
- 2026-12-27 AC-01 規則変更なし：版管理表の有限モデルの上限を実際の先端と照合し、移行の物理検査を権限付与の前にも行う。
- 2026-12-27 AC-02 規則変更なし：新旧の実装・DB版の組み合わせと移行後の保護列を、配備直前の検査と退避からの復元に結び付ける。
- 2026-12-27 AC-01 規則変更なし：開発工程：発行SQLの引数と述語を実行位置から取り出し、未対応の構文と型・位置の変更を主張ID付きで拒否する。
- 2026-12-27 AC-01 規則変更なし：開発工程：利用権の環境・共有範囲と取消の版競合で、実DBの対象行・更新列と変換結果の最初の差を照合する。
- 2026-12-27 AC-05 規則変更なし：開発工程：読取専用の成功応答と発行SQLを操作ごとに結び、公開列・一覧の重複・ダウンロード時の内部情報を照合する。""",
    ),
    RequirementSource(
        path="dev-rules/開発者は、ポータルを初めて配備したとき、最初の管理者を招待できる.md",
        identifier="REQ-075",
        title="**開発者**は、**ポータル**を初めて**配備**したとき、最初の**管理者**を招待できる",
        background=r"""初回配備の直後には、ポータルで利用者を招待できる管理者がいない。""",
        purpose=r"""担当者が自分の認証情報で初回ログインし、利用者と組織の管理を始めるため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""開発者が GitHub Actions から手動で実行すると、CD ロールで Cognito に管理者を作成する。本人のメールアドレスをログイン名にし、仮パスワードを同じ宛先に届ける。管理者が登録済みなら追加を終了する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_invite_delivers_password_by_email",
                            "test_grant_only_invited_user",
                            "test_existing_admin_skips_writes_in_both_jobs",
                        ),
                        r"""初回招待の設定と外部からの応答を運用コマンドで確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/tools/tests/test_bootstrap_admin.py::test_invite_delivers_password_by_email`
- 受入テスト `packages/tools/tests/test_bootstrap_admin.py::test_grant_only_invited_user`
- 受入テスト `packages/tools/tests/test_bootstrap_admin.py::test_existing_admin_skips_writes_in_both_jobs`""",
        rejected=r"""配備のたびに管理者を追加する方法と、既存の一般利用者を初回管理者に昇格させる方法は採用しない。

### 変更履歴

- 2026-11-25 開発ツールとアーキテクチャテストをパッケージ構成に合わせて移設したため、受入テストの参照先を更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。

- 2026-11-28 最初の管理者も個人アカウントでログインできるようにした。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。""",
    ),
    RequirementSource(
        path="dev-rules/開発者は、ポータルを配備するとき、APIを単一の入口で提供できる.md",
        identifier="REQ-076",
        title="**開発者**は、**ポータル**を**配備**するとき、**API**を単一の入口で提供できる",
        background=r"""ポータルはAWS内で画面・認証・API・データベースを運用する。""",
        purpose=r"""アクセスの入口を集約し、利用の少ない時間帯に常時稼働の費用を増やさないため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""CloudFrontを入口とし、非公開S3、API Gateway、Lambda、Cognito、Aurora DSQLを利用する。従量課金を基本とし、NATゲートウェイを必要としない構成にする。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_access_boundaries",
                            "test_cost_drivers_are_bounded",
                            "test_portal_origin_with_valid_access_token",
                            "test_gateway_authorizer_rechecks_each_invocation",
                        ),
                        r"""CloudFrontとオリジンの制限は合成テンプレートと実ハンドラーで確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 配備後テスト `tests/e2e/deployed/test_origin_boundary.py::test_deployed_origin_boundary`
- 配備後テスト `tests/e2e/deployed/test_portal.py::test_public_cloudfront_api`
- 配備後テスト `tests/e2e/deployed/test_portal.py::test_authenticated_origin_boundary`

- 受入テスト `packages/infra/tests/test_stack.py::test_access_boundaries`
- 受入テスト `packages/infra/tests/test_cost.py::test_cost_drivers_are_bounded`
- 受入テスト `packages/backend/tests/test_auth.py::test_portal_origin_with_valid_access_token`
- 受入テスト `packages/backend/tests/test_gateway_event.py::test_gateway_authorizer_rechecks_each_invocation`

配備後は、同じスタックのヘルスチェックが CloudFront 経由で 200、API Gateway 直アクセスで入口拒否の 403 になることを Deploy to AWS で確認する。さらに `tests/e2e/deployed/test_portal.py::test_authenticated_origin_boundary` は、MFA後の同じアクセストークンで `GET /api/me` を呼び、CloudFront の 200 と専用利用者の本人情報、API Gateway の入口拒否の 403 を照合する。""",
        rejected=r"""外部SaaSや常時稼働するNATゲートウェイを前提とする構成は採用しない。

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
- 2026-12-23 CDK共通試験に空の互換下限を入力し、既存の入口、暗号化、費用の判定を続ける。""",
    ),
    RequirementSource(
        path="dev-rules/開発者は、判定モデルを配備するとき、重みを専用レイヤーで更新できる.md",
        identifier="REQ-077",
        title="**開発者**は、判定モデルを**配備**するとき、重みを専用**レイヤー**で更新できる",
        background=r"""チャットで日本語を判定する関数は、推論用の重みとトークナイザーを使う。""",
        purpose=r"""初回推論でのダウンロードをなくし、重みと推論ライブラリを個別に更新できるようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""固定した重みとトークナイザーのハッシュをビルド時に照合し、uvで管理する依存と別のレイヤーに格納する。判定関数は起動後にローカルのファイルから推論する。配備前に関数本体と全レイヤーの展開後サイズを合算し、上限に達する配布物はビルドを失敗させる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_model_layer_changes_are_isolated",
                            "test_model_imports_from_deployment_packages",
                            "test_model_package_limit_includes_all_uncompressed_layers",
                            "test_decision_worker_loads_weights_and_tokenizer_from_layer",
                            "test_generation_worker_reuses_downloaded_versioned_weights",
                            "test_decision_layer_rejects_each_damaged_input",
                        ),
                        r"""重み・依存・ZIPの合算サイズは生成した配布物で確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/infra/tests/test_cdk_regression.py::test_model_layer_changes_are_isolated`
- 受入テスト `tests/e2e/aws/test_model_packages.py::test_model_imports_from_deployment_packages`
- 受入テスト `packages/tools/tests/test_lambda_layer.py::test_model_package_limit_includes_all_uncompressed_layers`
- 受入テスト `packages/model/tests/test_required_model.py::test_decision_worker_loads_weights_and_tokenizer_from_layer`
- 受入テスト `packages/model/tests/test_required_model.py::test_generation_worker_reuses_downloaded_versioned_weights`
- 受入テスト `packages/tools/tests/test_required_delivery_packaging.py::test_decision_layer_rejects_each_damaged_input`""",
        rejected=r"""検索語生成と回答生成のモデルはそれぞれ単体で上限を超えるため、S3から実行環境ごとに初回だけ取得する。

### 変更履歴

- 2026-12-09 規則変更なし：モデル資材の破損を検査する配備テストの共通入力に、チャット検索が参照するガイド定義を追加した。

- 2026-12-08 配備用コードとLayerの読み込み検査で、子プロセスの終了コードを明示的に照合して証跡に載せる。

- 2026-11-25 判定モデルが依存を含めても容量内に収まることを確認し、初回推論時のS3取得を省く配備方法を追加した。
- 2026-11-25 開発ツールの移設に合わせて参照先を更新し、判定資材のハッシュ照合とローカル読み込み、生成用の重みの再利用を受入条件に加えた。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-12-03 推論関数が共通ログを専用レイヤーから読み込み、重みとモデル依存を個別に更新できることを検証する。
- 2026-12-23 モデルの配備先を合成するCDK共通試験に空の互換下限を入力し、モデルと資材の更新範囲は変更しない。""",
    ),
    RequirementSource(
        path="dev-rules/開発者は、変更提案に新しい要件を含めるとき、要件ファイルから要件一覧と用語一覧を生成できる.md",
        identifier="REQ-078",
        title="**開発者**は、**変更提案**に新しい要件を含めるとき、**要件ファイル**から要件一覧と用語一覧を生成できる",
        background=r"""**要件ファイル**は機能変更の起点になる。""",
        purpose=r"""新しい機能に対応する要件をレビューでき、用語や索引を二重に管理せずに済むようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""要件と受入条件に固定IDを付ける。要件名は変更でき、却下した案は比較記録がある場合に残す。共通用語は独立した定義から、製品・品質目標と開発規約の索引は原本から生成する。機能追加には新規要件、または既存要件に追加した受入条件を求める。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_stable_requirement_and_development_indexes",
                            "test_existing_requirement_can_add_an_acceptance_condition",
                        ),
                        r"""開発工程：表題変更後の索引と、一時リポジトリの機能追加・移動を検査する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""機能追加を示すブランチ名、PRの件名・本文、個別コミットの件名を照合する。要件ごとに変更理由を記録し、受入条件を検証するテストと証跡をひも付ける。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_indexes_follow_sources",
                            "test_feature_requires_added_requirement",
                            "test_feature_signals_require_new_item",
                            "test_changed_item_requires_new_reason",
                        ),
                        r"""変更されたMarkdown原本とGit差分から生成する索引を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""公開操作を追加・変更・廃止したときは、操作識別子と受入テストを同じ変更の要件原本に記録する。DB移行や配備設定だけを変更したときも、要件を更新するか変更の影響がない理由を示す。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_each_changed_operation_requires_its_acceptance",
                            "test_contract_follows_called_helpers_only",
                            "test_data_and_deployment_change_declares_impact",
                        ),
                        r"""開発工程：公開操作ごとの仕様・実装差分と受入先、DB移行と配備設定の差分を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_registered_gateway_probe_and_default_mount",),
                        r"""開発工程：実登録した疎通確認と既定のマウントを公開操作から逆引きする。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""全E2Eの関数を要件原本の受入テストまたは配備後テストへ逆引きする。参照するテストの実行内容（同じファイル内の共通関数とfixtureを含む）が変わるときは、参照元の各要件に変更理由を記録する。テストの参照を追加または解除した場合も、該当要件の変更理由を確認する。実装原本に指定したファイルはテストだけでは検知できない単独変更も照合する。PRの分類や別要件の更新で検査を省略しない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_implementation_change_without_test_change_requires_history",
                            "test_history_requires_each_owning_requirement",
                            "test_orphan_journey_cannot_pass_with_unrelated_requirement",
                            "test_shared_imports_and_fixtures_follow_each_git_revision",
                        ),
                        r"""開発工程：Gitの分岐点と変更先を比較し、共有テストの一部だけを更新した場合と、要件から漏れた新規E2Eを検出する。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""用語原本の各概念に日本語の定義と一意の標準英語名を付け、旧表記・別名も同じ原本に登録する。たとえば **商品** `asset`、**掲載内容** `listing`、**所属** `affiliation`、**通知** `notice` を区別する。要件で日本語の直後に英語名を併記したときは原本と照合し、用語一覧は原本から生成する。

Pythonの関数・メソッドは snake_case、JavaScriptの関数・メソッドは lowerCamelCase、両言語のクラスは PascalCase とする。実装の識別子では登録済みの別名を単語単位で検出する。外部ライブラリが要求するメソッド名と公開済みOpenAPIの型名は対象の宣言を特定して保持する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_python_identifiers_follow_vocabulary",
                            "test_identifier_rules_detect_nested_and_async_declarations",
                            "test_vocabulary_rejects_ambiguous_or_missing_names",
                        ),
                        r"""開発工程：ソースの宣言と用語原本を照合し、標準名と別名の衝突や命名の不一致を検出する。""",
                    ),
                ),
            ),
            Policy(
                "AC-06",
                r"""mainの初回コミットから第一親の統合差分を全件列挙し、要件原本と固定ACの導入時点を区別して、各差分を整合、更新漏れ、影響なしに分類する。固定AC導入後の業務実装はコメント、書式、docstringを除いたPython構文で比較し、要件原本を伴わない構文差分を未解決としてMain qualityを失敗させる。判定件数、対象SHA、変更理由、根拠、変更したREQ/ACと検証先をコードから成果物へ生成し、手動台帳やJSON/YAMLを正本にしない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_first_parent_changes_and_deleted_requirement",
                            "test_pre_identifier_and_incomplete_checkout",
                            "test_semantic_runtime_change_without_requirement_is_unresolved",
                            "test_semantic_runtime_change_with_requirement_is_aligned",
                        ),
                        r"""開発工程：一時Git履歴で第一親、固定AC前後、要件同時更新、コメントだけの変更、業務実装だけの変更を再現し、最新mainの全履歴を必須CIで再集計する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/tools/tests/test_operation_requirements.py::test_registered_gateway_probe_and_default_mount`
- 受入テスト `packages/tools/tests/test_acceptance_history.py::test_implementation_change_without_test_change_requires_history`

- 受入テスト `packages/tools/tests/test_acceptance_history.py::test_history_requires_each_owning_requirement`
- 受入テスト `packages/tools/tests/test_acceptance_history.py::test_orphan_journey_cannot_pass_with_unrelated_requirement`
- 受入テスト `packages/tools/tests/test_acceptance_history.py::test_shared_imports_and_fixtures_follow_each_git_revision`

- 受入テスト `packages/tools/tests/test_requirements.py::test_stable_requirement_and_development_indexes`
- 受入テスト `packages/tools/tests/test_requirements.py::test_existing_requirement_can_add_an_acceptance_condition`

- 受入テスト `packages/tools/tests/test_requirements.py::test_indexes_follow_sources`
- 受入テスト `packages/tools/tests/test_requirements.py::test_feature_requires_added_requirement`
- 受入テスト `tests/architecture/core/test_requirement_maintenance.py::test_feature_signals_require_new_item`
- 受入テスト `tests/architecture/core/test_requirement_maintenance.py::test_changed_item_requires_new_reason`

- 受入テスト `packages/tools/tests/test_operation_requirements.py::test_each_changed_operation_requires_its_acceptance`
- 受入テスト `packages/tools/tests/test_operation_requirements.py::test_contract_follows_called_helpers_only`
- 受入テスト `tests/architecture/core/test_requirement_maintenance.py::test_data_and_deployment_change_declares_impact`

- 実装原本 `packages/tools/design/requirement_terms.py`
- 実装原本 `tests/architecture/frontend/javascript_names.cjs`
- 受入テスト `tests/architecture/core/test_identifiers.py::test_python_identifiers_follow_vocabulary`
- 受入テスト `tests/architecture/core/test_identifiers.py::test_identifier_rules_detect_nested_and_async_declarations`
- 受入テスト `packages/tools/tests/test_requirements.py::test_vocabulary_rejects_ambiguous_or_missing_names`

- 受入テスト `packages/tools/tests/test_integration_history.py::test_first_parent_changes_and_deleted_requirement`
- 受入テスト `packages/tools/tests/test_integration_history.py::test_pre_identifier_and_incomplete_checkout`
- 受入テスト `packages/tools/tests/test_integration_history.py::test_semantic_runtime_change_without_requirement_is_unresolved`
- 受入テスト `packages/tools/tests/test_integration_history.py::test_semantic_runtime_change_with_requirement_is_aligned`""",
        rejected=r"""一覧用のマップを手で更新する方法や、既存要件の編集だけでfeatブランチの条件を満たす運用は採用しない。

### 変更履歴

- 2026-12-21 AC-05 規則変更なし：移管・廃止の内部識別子を用語原本（asset、affiliation）に合わせ、公開の応答名は変更しない。

- 2026-11-25 #40 がブランチ名だけの検査を通過したため、機能を示す別の記録と変更理由も検査する。
- 2026-11-25 開発ツールとアーキテクチャテストをパッケージ構成に合わせて移設したため、受入テストの参照先を更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 一つの原本で別の公開操作の変更を見落とさず、移行と配備設定の変更も照合するため。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 組織削除 #40 の後追い記録と、#76 で共通テストを参照する原本に旧件数が残った事例から、テスト起点の逆引きを追加した。
- 2026-11-29 用語の対訳を一意に定義し、要件・用語一覧・実装の命名を同じ原本から検査するため。
- 2026-12-04 ブラウザーに配布するJavaScriptの構文木検査で、コンソールへの直接出力も検出する。
- 2026-12-06 AC-04 テスト関数外の共通処理の変更と受入先の参照変更を逆引き検査に含め、既存テストだけでは検出できなかった差分を拒否する。
- 2026-12-07 用語のJSON中間物を廃止し、Python正本から用語一覧と命名規則を直接検査する。
- 2026-12-07 AC-03・AC-04 公開・非掲載操作から直接・間接に呼ぶ共通関数と、別ファイルのfixture・helperを受入先へ逆引きする。
- 2026-12-08 AC-06を追加し、初回から最新mainまでの統合差分を固定ACの導入時点と業務実装の構文差分で分類し、未解決を必須CIで拒否する。
- 2026-12-27 AC-03 規則変更なし：実登録した疎通確認と既定のマウントを公開操作から逆引きする。""",
    ),
    RequirementSource(
        path="dev-rules/開発者は、変更提案を取り込むとき、配備を自動実行できる.md",
        identifier="REQ-079",
        title="**開発者**は、**変更提案**を取り込むとき、**配備**を自動実行できる",
        background=r"""**配備**はコード検証と異なる権限を必要とする。""",
        purpose=r"""レビュー中の変更が本番に反映されることを防ぎ、取り込み後のテスト重複も避けるため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""PRでCIとカバレッジを検証し、mainへの取り込み後にCDを実行する。GitHubのmain Environmentに指定したロールをOIDCで使用し、CDKの配備にDB移行を含める。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_merge_deploy_workflow",
                            "test_deploy_migration_lambda",
                            "test_run_packaged_migration_on_postgresql",
                        ),
                        r"""配備ワークフローの依存順とマイグレーションの実行結果を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""カバレッジを検査した回は、Verifyの概要で行カバレッジ率とXMLを含むline-coverage成果物へのリンクを確認できる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_merge_deploy_workflow",
                            "test_deploy_migration_lambda",
                            "test_run_packaged_migration_on_postgresql",
                        ),
                        r"""配備ワークフローの依存順とマイグレーションの実行結果を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""標準構成の配備では、検証環境の配送追跡サンプルを固定の商品IDで初回だけ登録する。配備後は専用利用者が検索し、一覧APIの商品ID・名称と画面の詳細リンクが登録内容に一致することを確認する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_catalog_sample_is_installed_once",),
                        r"""開発工程：移行したDBで初回登録と再実行時の既存商品の保持を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""配備は同じPRの検証成功、検証済みツリーとの一致、統合コミットでの計測成功を条件とする。本番E2Eを含む配備経路の失敗はActionsの実行ごとに一つのIssueに記録する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_release_policy_workflows",
                            "test_repeat_of_recorded_run",
                            "test_separate_board_failure",
                        ),
                        r"""開発工程：配備前の照合と失敗時の通知条件を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""本番のアプリケーションLambdaは関数ごとに配布物・Layer・版に含まれる実行設定の変更時だけ新しい版を発行する。公開元のmainコミットを版の説明と関数別のGitタグで追跡し、運用者は旧版を保持したまま対象関数のliveエイリアスを固定・解除できる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_published_versions_follow_only_their_function_inputs",
                            "test_release_tags_record_published_commit",
                        ),
                        r"""開発工程：発行対象、旧版保持、切り戻し条件とGitタグの参照先を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-06",
                r"""切り戻しは1回の配備につき1関数とする。運用者が `deploy/rollback.json` に関数名と正の公開番号を指定する（例：`{"backend": 2}`）。空の `{}` で固定を解除する。他の固定版への変更は一度解除してから行う。移行関数は常に新版を使い、DBは前進させた状態を保つ。

毎回のPRで比較元mainの実装を現行の署名・認可・ジョブ・モデル・商品API契約に照合し、新版で書いた申請を旧版で更新して新版で読み直す。新旧の画面とAPI、ジョブの送信元とワーカーを双方向に組み合わせる。さらに移行関数を除く9関数について、比較元mainの履歴にある最新の公開タグを照合する。固定中と解除時には指定した公開タグも対象にする。タグが比較元mainの履歴にない場合、配備構成やモデル資材の定義が異なる場合、対象のテストに失敗した場合は配備を止める。

新しい範囲別設定は、両経路の読取りと認可に対応した版を先に配備し、正式検証と配備後E2Eが同じコミットで成功してから保存できる。公開候補と稼働版を区別し、互換処理を持たない版や、対応する公開元を確認できない版を有効化の根拠にしない。確定した下限は削除・引下げ・同番号の公開元差し替えができない。1回に1関数の切り戻し条件は維持する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_rollback_alias_selects_one_published_version",
                            "test_recovery_contracts",
                            "test_scoped_floor_and_live_alias_from_real_cdk_synthesis",
                            "test_ci_guard_checks_bootstrap_and_same_source_deployed_e2e",
                            "test_scope_compatibility_keeps_floor_and_unrelated_pins",
                            "test_deployed_scoped_write_status_matches_configuration",
                        ),
                        r"""開発工程：エイリアスと全PRの切り戻しに加え、稼働版・先行検証・互換下限を照合する。配備後の本人照会の保存可否は非固定のバックエンドで下限の有無と一致させる。互換下限以上の固定版の真偽値は確認するが、有効化の証明には使わない。下限が空の場合は旧固定版の項目なしと無効を区別する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_previous_deployment",),
                        r"""開発工程：配備・公開タグと配備後E2Eを確認した実行から、固定したバックエンドまたは直近の公開版を選ぶ。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_release_evidence",),
                        r"""開発工程：実際の新旧アプリと移行前後のDBで再送・更新・承認回数・新列を比較し、非互換なら配備前に停止する。""",
                    ),
                ),
            ),
            Policy(
                "AC-07",
                r"""主ブランチへの配備と既存の定期検査が完了したときは、別ジョブで同一コミットの全編を生成し、生成失敗を明示する。配備と配備後試験がともに成功した同じ実行を確認し、主ブランチ先端、配備先の画面、撮影元、全映像の版が一致した場合だけ、非公開保管先で参照を切り替える。発行前に三役の代表手順を隔離環境で確認し、発行後に配備先で利用者の再生と権限外の拒否を確認する。切り戻し指定中は動画を無効にする。再実行や並行発行で古い結果に戻さない。ポータルで配信する動画は45日、アクセスログは7日で期限を迎える。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_guide_publication_workflow",
                            "test_guide_requires_matching_deployment",
                            "test_guide_activation_order",
                            "test_guide_upload_before_activation",
                            "test_private_guide_storage",
                            "test_guide_video_storage",
                            "test_frontend_build_serves_runtime_locally_and_reuses_verified_assets",
                        ),
                        r"""開発工程：配備の成功条件、取得と書込みの権限、条件付き更新、保存失敗と切り戻し時の結果を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-08",
                r"""主ブランチへのマージで AC-07 の発行、三役の読み戻しと配備先の再生確認が成功したときだけ、再生した実行の完成版を保存する。全役割の映像・日本語字幕・チャプター・索引だけをZIPに同梱し、索引と全ファイルの一致を確認する。ポータルの閲覧権限と保存期限は配信用の動画に適用する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_guide_publication_workflow",
                            "test_guide_video_storage",
                            "test_guide_zip_source",
                            "test_guide_zip_contents",
                        ),
                        r"""開発工程：発行時の検査、再生した実行と取り出した索引の一致、同梱範囲と全内容を検査する。""",
                    ),
                ),
            ),
            Policy(
                "AC-09",
                r"""GitHub にログインせずに最新版と過去のマージ版を取得できるよう、AC-08 のZIPをコミットごとに GitHub Releases の通常リリースで公開する。README から最新版を直接取得できる。公開後は認証なしでZIPを取得し、タグの対象コミット、SHA-256 と全内容を照合する。再実行で公開済みの版を上書きせず、定期検査で追加・削除しない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_guide_publication_workflow",
                            "test_guide_zip_release",
                            "test_guide_zip_latest",
                        ),
                        r"""開発工程：通常リリースの公開条件、最新版と版指定のリンク、タグと匿名取得したファイルの一致、再実行時の扱いを検査する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/architecture/frontend/test_video_release.py::test_guide_publication_workflow`
- 受入テスト `tests/architecture/frontend/test_video_release.py::test_guide_requires_matching_deployment`
- 受入テスト `tests/architecture/frontend/test_video_release.py::test_guide_activation_order`
- 受入テスト `tests/architecture/frontend/test_video_release.py::test_guide_upload_before_activation`
- 受入テスト `tests/architecture/frontend/test_video_zip.py::test_guide_zip_source`
- 受入テスト `tests/architecture/frontend/test_video_zip.py::test_guide_zip_contents`
- 受入テスト `tests/architecture/frontend/test_video_zip.py::test_guide_zip_release`
- 受入テスト `tests/architecture/frontend/test_video_zip.py::test_guide_zip_latest`
- 受入テスト `packages/infra/tests/test_guide_videos.py::test_private_guide_storage`
- 受入テスト `tests/e2e/aws/test_guide_videos.py::test_guide_video_storage`
- 受入テスト `packages/tools/tests/test_required_delivery_packaging.py::test_frontend_build_serves_runtime_locally_and_reuses_verified_assets`
- 受入テスト `tests/architecture/core/test_recovery_contracts.py::test_release_evidence`
- 受入テスト `tests/architecture/core/test_recovery_contracts.py::test_previous_deployment`
- 受入テスト `packages/infra/tests/test_cdk_regression.py::test_rollback_alias_selects_one_published_version`
- 受入テスト `packages/infra/tests/test_scope_compatibility.py::test_scoped_floor_and_live_alias_from_real_cdk_synthesis`
- 受入テスト `packages/infra/tests/test_scope_compatibility.py::test_ci_guard_checks_bootstrap_and_same_source_deployed_e2e`
- 受入テスト `packages/infra/tests/test_scope_compatibility.py::test_scope_compatibility_keeps_floor_and_unrelated_pins`
- 受入テスト `packages/tools/tests/test_deployed_account.py::test_deployed_scoped_write_status_matches_configuration`
- 受入テスト `tests/architecture/core/test_recovery_contracts.py::test_recovery_contracts`


- 受入テスト `packages/infra/tests/test_cdk_regression.py::test_published_versions_follow_only_their_function_inputs`
- 受入テスト `packages/tools/tests/test_delivery_contracts.py::test_release_tags_record_published_commit`
- 配備後テスト `tests/e2e/deployed/test_portal.py::test_consumer_login_and_catalog`
- 受入テスト `tests/architecture/core/test_ci_scope.py::test_release_policy_workflows`
- 受入テスト `packages/tools/tests/test_deploy_issue_feedback.py::test_repeat_of_recorded_run`
- 受入テスト `packages/tools/tests/test_deploy_issue_feedback.py::test_separate_board_failure`

- 受入テスト `packages/backend/tests/test_migrate.py::test_catalog_sample_is_installed_once`

- 受入テスト `packages/tools/tests/test_delivery_contracts.py::test_merge_deploy_workflow`
- 受入テスト `tests/e2e/aws/test_migration_deployment.py::test_deploy_migration_lambda`
- 受入テスト `tests/e2e/aws/test_migration_deployment.py::test_run_packaged_migration_on_postgresql`""",
        rejected=r"""機能ブランチから本番へ直接配備する方法は採用しない。

### 変更履歴

- 2026-12-29 AC-09 GitHub アカウントなしでマージ版を一括取得できるよう、通常リリースにZIPを添付し、最新版の導線と匿名取得した内容を検査する。
- 2026-12-29 AC-08 管理者編を含む完成版を一般的な展開ツールで開けるよう、保存形式をZIPに変更し、撮影素材の混入と版の取り違えを防ぐ。
- 2026-12-29 AC-07 規則変更なし：ポータルの権限と保存期限は維持し、test_guide_video_storage で同じ配信先からのZIP用読み戻しも検査する。
- 2026-12-28 AC-08 マージ時に配備した操作動画を後から一式で取得できるよう、非公開の GitHub Packages に実行ごとに保存し、読み戻しと保存期限を検査する。
- 2026-12-28 AC-07 配備後の実画面と映像の版違いを防ぎ、同じ配備の成功と編集済みの全編を確認してから発行する。
- 2026-12-26 AC-03 規則変更なし：配備後の専用利用者がサイドバーのカタログから検索する手順に合わせ、固定サンプルの商品ID・名称と詳細リンクの照合を維持した。

- 2026-12-24 AC-06 規則変更なし：互換版 f1cec92498ba36530664a7a194860815119e0f91 のCloudFormation管理出力で互換下限が空、プロトコルが scoped-write-v1、backend 90・api-auth 51 が同じ公開元コミットの稼働版であることを観測した。同じ先行版の正式Verify・主線品質検証・配備と配備後E2E全5件の成功（Deploy 51433229733）を確認したため、その実測値だけを次の配備で使う互換下限に登録する。

- 2026-12-24 AC-06 規則変更なし：配備後の専用利用者が既に取得した本人照会で範囲別設定の保存可否を配備設定と照合する。非固定版では空の下限は偽、実測下限の登録後は真を必須とし、固定旧版の項目なし・偽と互換固定版の真偽値を区別する。固定版を有効化の証明には用いず、下限未満への切戻しも拒否する。

- 2026-12-24 AC-06 規則変更なし：互換下限を照合するCLIを開発ツールへ分け、配備判断に渡す同一ソースSHA、空配列と取得失敗の区別、切り戻しの条件を保つ。

- 2026-12-24 AC-06 規則変更なし：両経路の読取・判定に対応した先行版は互換マーカーのみを公開する。下限なしでは本番の新規保存を開かず、旧基盤の新規有効化拒否を備えた同じCDK合成で照合する。

- 2026-12-23 AC-04 規則変更なし：統合コミットのブラウザー測定が必要なときは、同じ版の全6組が成功し、独立収集と一致してから合算する。配備前の判定順序は維持する。
- 2026-12-16 AC-04 規則変更なし：統合コミットのブラウザー測定が必要な場合、両組の成功と独立収集の一致を前提に配備前の計測を合算する。
- 2026-12-12 AC-03 規則変更なし：専用利用者はホームで目的の見出しを閉じず、子項目「APIカタログ」から一覧を開いて従来どおり通信と商品を照合する。
- 2026-11-25 #36 のカバレッジの確認先を記録した。
- 2026-11-25 開発ツールとアーキテクチャテストをパッケージ構成に合わせて移設したため、受入テストの参照先を更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。

- 2026-11-28 配備後に検索できる既知の商品と画面の詳細リンクを照合するため、初回登録の条件を追加した。
- 2026-11-29 配備前に統合コミットの計測を確認し、失敗した配備を追跡するため条件を追加した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 関数単位で安全に切り戻すため、発行条件と公開元を追跡する条件を追加した。
- 2026-11-29 既知の商品を検索する #99 の配備後検証を実際のテスト関数へひも付けた。
- 2026-11-29 mainで同じツリーの検証済み計測を引き継ぐため、配備前に確認する集計ジョブの依存条件を更新した。
- 2026-11-29 カタログへの移動をリンクに統一したため、配備後の検索検証でも同じナビゲーションリンクを選択する。
- 2026-11-30 画面への入口を目的別に変更したため、共通ナビゲーションから対象機能へ移動して検証する。
- 2026-12-01 旧版の固定・解除を配備差分として検証し、移行済みDBでの往復と現行の接続契約を毎回確認する。
- 2026-12-01 配備前に必須の回復検査で、問い合わせの競合・再送・列の観測結果も照合する。
- 2026-12-01 初期商品をYAMLの配布物から登録し、S3の保存内容と照合する。
- 2026-12-03 共通ログの更新時に全10関数の公開版が切り替わり、移行関数が両方のレイヤーで動作することを検証する。
- 2026-12-03 #119・#120 の二重起票を受けて、同じ実行の再通知と別実行の初回通知を検証する。
- 2026-12-05 規則変更なし：配備後のログイン・検索テストで、左メニューにカタログが現在地として展開されることも確認する。
- 2026-12-06 AC-06 規則変更なし：復旧ケースの期待状態をPythonから直接取得し、切り戻しを含む全操作の観測値をQuintと照合するため。
- 2026-12-23 AC-06 保存済みの範囲別設定を読めない版へ戻さないため、互換版の稼働後だけ新規保存を許し、有効化後は下限未満へ戻せないことを別条件として検証する。
- 2026-12-27 AC-03 規則変更なし：再配備の検査を初回登録の取引外で行い、準備や確認のSQLと確定した変更を分離する。
- 2026-12-27 AC-06 規則変更なし：障害再生の必須CIで競合する要求の操作順と結果の照合も検査する。
- 2026-12-27 AC-01 規則変更なし：版・列と索引の確認が済むまで初回登録に進まないことを検査する。
- 2026-12-27 AC-06 規則変更なし：開発工程：配備・公開タグと配備後E2Eを確認した実行から、固定したバックエンドまたは直近の公開版を選ぶ。
- 2026-12-27 AC-06 規則変更なし：開発工程：実際の新旧アプリと移行前後のDBで再送・更新・承認回数・新列を比較し、非互換なら配備前に停止する。""",
    ),
    RequirementSource(
        path="dev-rules/開発者は、変更提案を検証するとき、テストケースごとの結果を確認できる.md",
        identifier="REQ-080",
        title="**開発者**は、**変更提案**を検証するとき、**テストケース**ごとの結果を確認できる",
        background=r"""**変更提案**に対し、どの条件を検証したかを知る必要がある。""",
        purpose=r"""仕様のどこが壊れたかを、実装を読まずに特定できるようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""**テストケース**にE2Eを含めて簡潔な日本語の説明を付け、アーキテクチャテストで検査する。レポートには成否・実行時間・該当する画面を含める。""",
                (
                    Observation(
                        "実装検証",
                        ("test_report_image_viewer", "test_unexecuted_requirement_fails"),
                        r"""JUnitと表示する画像・日本語の説明をレポートで確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""バックエンドと各サンプル商品の公開仕様にIBMのREST設計規則を適用し、500のJSON本文には `error_code` を必須とする。操作ごとに仕様で宣言した各ステータスの実応答を検査し、未到達のステータスがあれば変更提案を不合格とする。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_catalog_search_failure",
                            "test_product_http_contract",
                            "test_missing_status_is_scoped_to_the_operation",
                        ),
                        r"""公開仕様の各HTTPステータスを操作ごとに実応答と照合し、500の本文も検査する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_report_images.py::test_report_image_viewer` / `viewer.png`
- 受入テスト `packages/tools/tests/test_requirement_evidence.py::test_unexecuted_requirement_fails`

- 受入テスト `packages/backend/tests/test_http_contract.py::test_catalog_search_failure`
- 受入テスト `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `bundle-recipes/below_limit_compact_bundles_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `bundle-recipes/detail_bundles__bundle_code__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `business-calendar/detail_calendar__business_date__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `business-calendar/next_day_calendar_next_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `count-variances/below_limit_minor_variances_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `count-variances/detail_variances__count_id__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `counter-holds/below_limit_expiring_holds_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `counter-holds/detail_holds__hold_id__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `emergency-dispatch/below_limit_nearby_dispatches_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `emergency-dispatch/detail_dispatches__dispatch_id__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `exchange-rates/below_limit_rates_below_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `exchange-rates/detail_rates__currency__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `library-loans/below_limit_due_soon_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `library-loans/detail_loans__loan_id__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `meeting-rooms/below_limit_small_rooms_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `meeting-rooms/detail_rooms__room_id__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `museum-collection/below_limit_early_works_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `museum-collection/detail_exhibits__accession__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `packing-cartons/below_limit_light_duty_cartons_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `packing-cartons/detail_cartons__carton_code__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `parcel-tracking/below_limit_light_parcels_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `parcel-tracking/detail_parcels__parcel__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `pick-waves/below_limit_short_waves_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `pick-waves/detail_waves__wave_id__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `power-meters/below_limit_low_usage_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `power-meters/detail_meters__meter_id__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `presale-quotas/below_limit_limited_presales_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `presale-quotas/detail_presales__presale_id__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `purchase-orders/detail_orders__order_id__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `purchase-orders/preview_order_orders_post` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `rail-services/below_limit_on_time_services_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `rail-services/detail_trains__train_id__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `receipt-inspections/below_limit_low_defect_lots_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `receipt-inspections/detail_inspections__inspection_id__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `return-grading/below_limit_budget_resales_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `return-grading/detail_appraisals__return_id__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `service-intervals/below_limit_upcoming_services_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `service-intervals/detail_service_plans__plan_id__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `shelf-replenishment/below_limit_small_refills_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `shelf-replenishment/detail_refills__refill_id__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `store-directory/below_limit_small_stores_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `store-directory/detail_stores__store_code__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `warehouse-stock/below_limit_low_stock_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `warehouse-stock/detail_items__sku__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `weather-stations/below_limit_dry_stations_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `weather-stations/detail_observations__station_id__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `web-assortments/below_limit_expiring_listings_get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 公開操作 `web-assortments/detail_listings__listing_id__get` → `packages/sample_api/tests/test_http_contract.py::test_product_http_contract`
- 受入テスト `packages/tools/tests/test_http_contracts.py::test_missing_status_is_scoped_to_the_operation`""",
        rejected=r"""テスト関数名だけで業務上の期待結果を説明する運用は採用しない。

### 変更履歴

- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-23 規則変更なし：共用HTTP契約テストで「単一の実型またはnull」の列挙を解釈し、従来の有効な入力と422の検出条件を維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-11-25 開発ツールとアーキテクチャテストをパッケージ構成に合わせて移設したため、受入テストの参照先を更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。

- 2026-11-26 エラー仕様とその実装・テストの片側だけを変更した場合にも検出できるよう、HTTP契約の検査を追加した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-12-01 全サンプル商品について、公開定義に記載した入力例で呼び出した実応答を契約と照合する。
- 2026-12-04 カタログ検索失敗の試験で探索用APIを参照する。""",
    ),
    RequirementSource(
        path="dev-rules/開発者は、変更提案を検証するとき、変更の影響があるパッケージを検査できる.md",
        identifier="REQ-081",
        title="**開発者**は、**変更提案**を検証するとき、変更の影響がある**パッケージ**を検査できる",
        background=r"""**パッケージ**をまたぐ参照がある。""",
        purpose=r"""利用側の回帰を検出し、無関係なテストの実行を省くため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""Verifyは変更パスと依存する利用側に応じて対象テストと合成・エミュレーター検証を選ぶ。要件原本の変更では、登録された受入テストの層を変更範囲に加える。削除や参照不明時は全体を検証する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_requirement_scope_includes_acceptance_suites",
                            "test_workspace_dependency_changes_verify_consumers",
                            "test_imported_modules_verify_their_actual_consumers",
                        ),
                        r"""開発工程：要件の受入テストと実装の依存先が差分計画に含まれることを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""エージェント、推論モデル、バックエンド、データベース、サンプルAPIの単体テストは、差分で選んだパッケージ単位で並列実行する。統合ジョブはそのJUnitとカバレッジを取り込む。""",
                (
                    Observation(
                        "実装検証",
                        ("test_parallel_package_reports_are_combined_without_rerunning",),
                        r"""開発工程：選ばれたパッケージのJUnitとカバレッジを再実行せずに統合することを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""HTTP契約の検査はすべての変更提案で実行し、その回の計測で各操作に定義した応答を確認する。統合ジョブは契約検査と選択したパッケージのテストがすべて成功した場合に合格する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_http_contract_failure_blocks_the_aggregate_job",
                            "test_measurement_fails_if_the_current_report_is_absent",
                        ),
                        r"""開発工程：契約検査の結果を切り替え、当回の計測や契約検査の合格が欠けると失敗することを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""PR本文の編集時は要件検査を再実行し、同じ先端コミットの検証結果を照合する。mainの計測には同一ツリーで検証済みの結果を使い、不足分を再計測する。定期検証では全層を計測する。基準ルールが欠けた場合は合格にしない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_main_remeasures_missing_parts_and_all_nightly",
                            "test_release_policy_workflows",
                            "test_combined_branch_rules_and_exact_measurement",
                            "test_pr_coverage_checks_latest_exact_verify",
                        ),
                        r"""開発工程：比較元の受け継ぎ、定期検証の全件実行、基準欠落時の判定を確認する。GitHubの成功絞り込みで結果が欠ける場合も、同じ先端の最新Verifyの完了と成功を照合し、古い成功・別のワークフロー・未完了で代用しない。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/tools/tests/test_ci_scope.py::test_main_remeasures_missing_parts_and_all_nightly`

- 受入テスト `packages/tools/tests/test_ci_scope.py::test_requirement_scope_includes_acceptance_suites`

- 受入テスト `tests/architecture/core/test_ci_scope.py::test_release_policy_workflows`
- 受入テスト `packages/tools/tests/test_required_ci_coverage.py::test_combined_branch_rules_and_exact_measurement`
- 受入テスト `packages/tools/tests/test_required_ci_coverage.py::test_pr_coverage_checks_latest_exact_verify`　必須条件 `success` `failed` `pending`

- 受入テスト `tests/architecture/core/test_ci_scope.py::test_http_contract_failure_blocks_the_aggregate_job`
- 受入テスト `packages/tools/tests/test_http_contracts.py::test_measurement_fails_if_the_current_report_is_absent`
- 受入テスト `tests/architecture/core/test_ci_scope.py::test_workspace_dependency_changes_verify_consumers`
- 受入テスト `tests/architecture/core/test_ci_scope.py::test_imported_modules_verify_their_actual_consumers`
- 受入テスト `tests/architecture/core/test_ci_scope.py::test_verify_skips_unrelated_packages_even_without_coverage`
- 受入テスト `packages/tools/tests/test_ci_scope.py::test_parallel_package_reports_are_combined_without_rerunning`

### 変更履歴

- 2026-12-28 AC-03 規則変更なし：動画の試写を合否集約に追加したため、HTTP契約の失敗・未実行・中断を再現する試験では試写の成功を前提にする。
- 2026-12-24 AC-01 規則変更なし：配備互換の判定を開発ツールから参照する変更に合わせ、判定処理を変えたときもインフラと開発ツールの両方を検査することを実importの検査で確認する。
- 2026-12-23 AC-04 規則変更なし：定期検証のブラウザー試験を全件のまま6組に分け、行列・実行・合算の組数が一致することを確認する。再利用条件と品質の閾値は変更しない。
- 2026-12-16 AC-04 規則変更なし：定期検証のブラウザー試験を全件のまま二組で計測する。同じコミットの名簿、全結果、分岐計測を揃えて合算し、欠落した組を再利用で補わない。
- 2026-12-14 AC-04 規則変更なし：GitHubの成功絞り込みに依存せず完了結果を照合する。計測のツリー、検査、閾値は変更しない。
- 2026-12-12 AC-03 規則変更なし：HTTP契約の集約検査を共通化し、失敗・中断・未実行を引き続き不合格とすることを同じ受入テストで確認する。

- 2026-11-25 #28 の差分検証で利用側も含める条件を明記した。#54 の並列検証で収集する証跡も追記した。
- 2026-11-25 開発ツールとアーキテクチャテストをパッケージ構成に合わせて移設したため、受入テストの参照先を更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 公開仕様に合わない変更を検知するため、HTTP契約検査を統合ジョブの合格条件に加えた。
- 2026-11-29 検査の取りこぼしを防ぎ、PR本文の編集で実装検証を再起動しないため合格条件を更新した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 要件更新時も影響範囲に合わせて検証するため、受入テストから対象層を選ぶよう変更した。
- 2026-12-01 形式検証を差分計画と並列に実行し、同じ実行の再生結果を必須判定と証跡に使うことを検査するため。
- 2026-12-03 AC-02 バックエンド単体テストも独立ジョブで実行し、取得したJUnitと分岐カバレッジを再実行せず統合することを既存の受入テストで検証する。
- 2026-12-11 AC-02 集約側がバックエンドのJUnitとカバレッジを取り込み、単体試験を再実行しないことを受入テストで確認する。規則と対象は変更しない。""",
    ),
    RequirementSource(
        path="dev-rules/開発者は、変更提案を検証するとき、要件ごとの結果と証跡を確認できる.md",
        identifier="REQ-082",
        title="**開発者**は、**変更提案**を検証するとき、要件ごとの結果と**証跡**を確認できる",
        background=r"""**証跡**を要件ごとにレビューする。""",
        purpose=r"""何を検証し、どの条件が未確認かを判断するため。監査時に検証結果の出所をたどれるよう、手動の追記や他のCIによる書き込みを防ぎ、自動公開を続ける。公開用の秘密鍵を使えるジョブは、main上で公開用Environmentを参照するものに限る。""",
        conditions=(
            Policy(
                "AC-01",
                r"""Verifyのrequirement-evidence成果物で、要件原本、判定、JUnit、指定画像を確認する。未実行・スキップ・必須画像の欠落は検証未完了とする。マージ後は対応するVerifyの証跡をevidenceブランチに保存する。監査・アクセスログの生サンプルはVerify成果物で確認する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_unexecuted_requirement_fails",
                            "test_acceptance_targets_link_to_exact_results",
                            "test_required_browser_capture",
                            "test_evidence_links_verified_requirement",
                        ),
                        r"""要件原本・画像・JUnit・マージコミットに対応する証跡を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""通常・squash・rebaseの各マージで、mainの統合コミットとPRの検証済みheadを対応付け、未保存のPRを統合順に一度ずつ保存する。途中で取得や照合に失敗した場合は、そのPRから再開する。直接更新とrebase途中のコミットは保存対象外とする。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_publish_each_merged_pull_once",
                            "test_successful_attempt_uses_exact_archived_id",
                            "test_incorrect_evidence_fails_closed",
                        ),
                        r"""開発工程：Git履歴と検証結果を照合し、異常後の再実行で証跡の重複や取りこぼしがないことを確認する。再実行で同名の成果物が複数あるときは、作成日時に加えてPR・先端・JUnitの合否を照合する。不適合だけの場合は保存しない。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""受入テストに必須と記した条件識別子は、JUnitに同じテスト関数の成功結果が必要である。""",
                (
                    Observation(
                        "実装検証",
                        ("test_required_parameter_ids_survive_collection_changes",),
                        r"""開発工程：条件が消えて今回の収集件数も減ったときに、対象要件を未完了とする。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""各ケースの本文に日本語の確認内容、結果、実行したアサーション、検査時の数値・真偽値、回数を表示する。各ケースに再実行コマンドを載せ、HTTP応答を照合した場合は、対応する要求の再現用curl・実測ステータス・応答本文・検査式を組にする。画面の検査には指定した画像を添える。準備通信や生ログは本文に載せず、アサーションの記録が欠けた成功ケースはCIで拒否する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_item_requires_observed_evidence",),
                        r"""開発工程：ケースごとにJUnitの検査条件と本文を照合し、通信履歴だけの成功ケースを未完了とする。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""mainの証跡公開ジョブは、evidence-publish Environmentの秘密鍵で専用GitHub Appのインストールトークンを発行し、evidenceに通常のpushで追記する。標準トークンはPRと検証成果物の読み取りに使う。Environmentの許可ブランチをmainに限定する。evidenceの更新制限の例外は専用Appだけとし、ブランチ削除・強制pushの禁止と直線履歴のルールには例外を設けない。これにより公開ジョブも過去の証跡履歴を消去できない。""",
                (
                    Observation(
                        "実装検証",
                        ("test_evidence_publish_credentials",),
                        r"""開発工程：公開ジョブの実行条件、Environment、標準トークンの読み取り権限とGitに渡すAppトークンを検査する。""",
                    ),
                ),
            ),
            Policy(
                "AC-06",
                r"""要件別の証跡は生成時と既存成果物の公開前に認証値を伏せる。APIキーとして検出される形式の識別子は伏せるが、過去の実行記録に含まれるcurlの操作・HTTPステータス・リクエストの照合IDを維持する。マスキングの処理に失敗した成果物は公開しない。デモ動画は隔離環境の架空セッションで許可した画面だけを撮影し、認証情報を除く。失敗時は素材を残さず、通常のCI証跡への混入を拒否する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_demo_capture", "test_demo_artifacts_stay_private"),
                        r"""開発工程：撮影前の画面検査、失敗時の素材破棄と通常の証跡への混入防止を確認する。製品の静的配布物と画面の資材目録には、録画専用の字幕・媒体・実演スクリプトを含めない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_evidence_masks_credentials",),
                        r"""開発工程：MarkdownとJUnitの認証値を伏せ、対応する操作と実測値を残せることを確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_publish_each_merged_pull_once",),
                        r"""開発工程：過去の未保存成果物をマスクしてから履歴に追記できることを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-07",
                r"""全要件について、関係者と達成したいこと、業務目的、受入条件、形式モデルまたは実装検証の対象、実行した観測結果を双方向にたどれるようにする。無関係なテスト、未実行、対象範囲の欠落、判断待ち、適用外を確認済みに数えない。適用外には実行計画上の理由を表示する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_business_purpose_scope_covers_all_requirements_and_conditions",
                            "test_trace_rejects_unrelated_missing_and_pending_evidence",
                            "test_improved_requirements_keep_actor_purpose_scope_and_observation",
                            "test_business_traceability_is_published_with_requirement_evidence",
                        ),
                        r"""開発工程：Python要件正本とJUnitの指定済み観測だけから、全要件の業務目的レビュー範囲と要件別の達成判定を生成する。""",
                    ),
                ),
            ),
            Policy(
                "AC-08",
                r"""第04編の試写では、AC-06の撮影条件を守り、架空のAPIを検索して仕様を確認し、利用申請するまでの5手順を操作ガイドと照合する。申請したAPI・プロジェクト・環境と承認結果が応答と画面で一致した場合だけ、手動審査の「承認待ち」と自動承認の「利用中」を区別して字幕付きMP4を生成する。不一致なら動画も撮影素材も残さない。""",
                (
                    Observation(
                        "実装検証",
                        ("test_apply_demo", "test_apply_recording_rejects_another_result"),
                        r"""開発工程：隔離した実画面で2経路の操作対象・結果と字幕を照合し、応答の差し替えを拒否して素材を破棄することを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-09",
                r"""隔離デモで操作の撮影を有効にしたときは、AC-06の条件を操作の前後で個別に検査し、クリック・入力・選択・キーボード操作を手順、役割、実行、コミット、時刻、表示領域、検証結果と結び付ける。字幕の画像を流用せず、操作前後の静的な写しごとに対象の位置と画像の寸法を測る。スクロールや倍率の変更に追従し、消えた対象を強調しない。目録に入力値を含めず、別実行の画像や未確認の結果を混ぜない。撮影が無効なら操作用の素材を生成せず、通常の証跡とガイドを維持する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_demo_capture", "test_apply_demo"),
                        r"""開発工程：合成の申請を2経路で操作して、手順ごとの前後の画像と時刻、表示倍率と対象の移動・消失、機密値や認証欄の拒否、撮影無効時の素材不在を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_demo_target_remeasured_per_image",
                            "test_demo_step_contract_has_no_free_text",
                            "test_parallel_demo_runs_are_isolated",
                        ),
                        r"""開発工程：目録で画像ごとの座標変換を照合し、自由入力、検査失敗、並列撮影の別実行に属する画像の混在を拒否する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_demo_series_links_synthetic_request",
                            "test_demo_series_refuses_mixed_cases",
                        ),
                        r"""開発工程：録画とは独立した合成の台本目録で、別申請・掲載版・提供環境・世代の混在や別のガイド導線を拒否する。""",
                    ),
                ),
            ),
            Policy(
                "AC-10",
                r"""受入条件と観測先を組み合わせた固定IDで、仮定、保証範囲、実装、テスト、実行した検査式と検出した欠陥を双方向に引ける。変更提案の先端で収集したテスト、実登録操作、永続化経路、物理表、制約、移行版を比較元と照合する。削除には対象IDと理由を求め、未実行や別の実装版で得た結果を合格にしない。有限モデル、実装観測、一般定理、実環境での測定は別々に示す。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_current_inventory_keeps_both_existing_traces",
                            "test_obligation_denominator_rejects_replacement",
                            "test_obligation_graph_requires_executed_assertions",
                            "test_graph_connects_actual_sql_and_detects_omissions",
                        ),
                        r"""開発工程：全受入条件を観測先ごとに識別し、仮定・適用範囲・実行した式・変更影響を逆引きする。実登録・移行版・収集ケースの減少や別コミットの結果を検出する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_shortened_case_keeps_approval",),
                        r"""開発工程：取消の反例を短縮し、同じ入力から同じ試験を生成して正常版と最終確認を忘れた版で比較する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_proof_replay",),
                        r"""開発工程：独立再検査の対象SHA、公理と依存先を主張ごとに照合し、具体例と一般証明を区別する。""",
                    ),
                ),
            ),
            Policy(
                "AC-11",
                r"""AC-06・AC-09を満たす完成版は20業務と全ガイド手順を同じ版の合格した隔離試験に結び、実画面の対象・役割・進捗と結果を示す。日本語字幕、チャプター、役割別と全体の通し版、要件・試験と手順から引ける時刻索引を実尺から生成する。欠落・重複・時刻不整合・破損がある版の発行を拒否し、動画で受入判定を代替しない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_video_workflows_cover_current_guide_and_scenes",
                            "test_video_timeline_requires_every_frame_and_caption",
                            "test_video_rejects_failed_skipped_and_mixed_results",
                            "test_video_rejects_live_configuration_and_secrets",
                            "test_caption_controls_belong_to_the_current_shot",
                            "test_video_distribution_rejects_corrupt_and_extra_files",
                        ),
                        r"""開発工程：ガイドと合格した隔離試験から、業務順・役割・字幕・時刻索引を検証し、欠落・重複・失敗・機密・別実行・破損を拒否する。""",
                    ),
                ),
            ),
            Policy(
                "AC-12",
                r"""PRでは変更した画面または撮影元に対応する業務を試写する。申請・審査・実行の引き継ぎは合わせて確認し、共通部または判定できない変更は全編を対象とする。通常のブラウザー試験と証跡の集約を維持し、試写の検査結果もPRの合否に含める。試写の素材は実行者専用の一時領域で処理し、PRの公開成果物に映像を残さない。生成時間と保管量を記録する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_guide_preview_selection",
                            "test_guide_publication_workflow",
                        ),
                        r"""開発工程：画面定義と撮影元から影響範囲を確かめ、全件への切り替えと試写の合否を検査する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/architecture/frontend/test_video_release.py::test_guide_preview_selection`
- 受入テスト `tests/architecture/frontend/test_video_release.py::test_guide_publication_workflow`
- 受入テスト `tests/architecture/core/test_proof_contracts.py::test_proof_replay`
- 受入テスト `tests/architecture/core/test_decision_witness.py::test_shortened_case_keeps_approval`
- 受入テスト `packages/tools/tests/test_requirement_evidence.py::test_acceptance_targets_link_to_exact_results`
- 受入テスト `packages/tools/tests/test_requirement_evidence.py::test_evidence_masks_credentials`
- 受入テスト `tests/e2e/browser/test_demo_capture.py::test_demo_capture` / `demo-check.png`
- 受入テスト `tests/e2e/browser/test_demo_capture.py::test_apply_demo` / `apply-demo-check.png`
- 受入テスト `tests/architecture/frontend/test_demo_metadata.py::test_demo_target_remeasured_per_image`
- 受入テスト `tests/architecture/frontend/test_demo_metadata.py::test_demo_step_contract_has_no_free_text`
- 受入テスト `tests/architecture/frontend/test_demo_metadata.py::test_parallel_demo_runs_are_isolated`
- 受入テスト `tests/architecture/frontend/test_demo_metadata.py::test_demo_series_links_synthetic_request`
- 受入テスト `tests/architecture/frontend/test_demo_metadata.py::test_demo_series_refuses_mixed_cases`
- 受入テスト `tests/architecture/frontend/test_guide_coverage.py::test_video_workflows_cover_current_guide_and_scenes`
- 受入テスト `tests/architecture/frontend/test_guide_coverage.py::test_video_timeline_requires_every_frame_and_caption`
- 受入テスト `tests/architecture/frontend/test_video_evidence.py::test_video_rejects_failed_skipped_and_mixed_results`
- 受入テスト `tests/architecture/frontend/test_video_evidence.py::test_video_rejects_live_configuration_and_secrets`
- 受入テスト `tests/architecture/frontend/test_video_evidence.py::test_caption_controls_belong_to_the_current_shot`
- 受入テスト `tests/architecture/frontend/test_video_evidence.py::test_video_distribution_rejects_corrupt_and_extra_files`
- 受入テスト `packages/tools/tests/test_publish_evidence.py::test_apply_recording_rejects_another_result`
- 受入テスト `packages/tools/tests/test_publish_evidence.py::test_demo_artifacts_stay_private`

- 受入テスト `packages/tools/tests/test_publish_evidence.py::test_evidence_publish_credentials`

- 受入テスト `packages/tools/tests/test_verified_artifact.py::test_successful_attempt_uses_exact_archived_id`
- 受入テスト `packages/tools/tests/test_verified_artifact.py::test_incorrect_evidence_fails_closed`　必須条件 `missing-pr` `wrong-pr` `missing-sha` `failed` `error`
- 受入テスト `packages/tools/tests/test_publish_evidence.py::test_publish_each_merged_pull_once`
- 受入テスト `tests/architecture/tools/test_item_evidence.py::test_item_requires_observed_evidence`

- 受入テスト `packages/tools/tests/test_requirement_evidence.py::test_unexecuted_requirement_fails`
- 受入テスト `packages/tools/tests/test_requirement_evidence.py::test_required_browser_capture`
- 受入テスト `packages/tools/tests/test_requirement_evidence.py::test_evidence_links_verified_requirement`

- 受入テスト `packages/tools/tests/test_requirement_evidence.py::test_required_parameter_ids_survive_collection_changes`
- 受入テスト `packages/tools/tests/test_business_traceability.py::test_business_purpose_scope_covers_all_requirements_and_conditions`
- 受入テスト `packages/tools/tests/test_business_traceability.py::test_trace_rejects_unrelated_missing_and_pending_evidence`
- 受入テスト `packages/tools/tests/test_business_traceability.py::test_improved_requirements_keep_actor_purpose_scope_and_observation`
- 受入テスト `packages/tools/tests/test_business_traceability.py::test_business_traceability_is_published_with_requirement_evidence`
- 受入テスト `packages/tools/tests/test_obligation_inventory.py::test_current_inventory_keeps_both_existing_traces`
- 受入テスト `packages/tools/tests/test_obligation_inventory.py::test_obligation_denominator_rejects_replacement`
- 受入テスト `packages/tools/tests/test_obligation_inventory.py::test_obligation_graph_requires_executed_assertions`
- 受入テスト `packages/tools/tests/test_obligation_inventory.py::test_graph_connects_actual_sql_and_detects_omissions`

### 変更履歴

- 2026-12-29 AC-08・AC-09 規則変更なし：第04編のタグ検索で条件を開く操作を省いたため、test_apply_demo でキーワード入力・タグ選択のどちらからも直ちに検索でき、撮影する操作数が同じになることを確認する。
- 2026-12-29 AC-12 規則変更なし：test_guide_publication_workflow で、PRの試写からはマージ版のZIPを公開できないことを検査する。AC-07 では通常リリースの公開を含む98要件・310受入条件を照合する。
- 2026-12-28 AC-12 規則変更なし：test_guide_publication_workflow で、PRの試写にはパッケージ保存の権限も処理も渡さないことを確認する。AC-07ではパッケージの保存を含む98要件・309受入条件を照合する。
- 2026-12-28 AC-11 規則変更なし：全体表示の業務画面を撮影計画と照合し、操作の前後・部署とプロジェクトの違いを指定する。見本の画面名を検査しない変異を検出する。
- 2026-12-28 AC-11 規則変更なし：字幕の操作名を各場面の表示と照合する。結果画面で消えた操作を案内する変異や認証タブ名が旧表記に戻る変異を検出する。アクセスログの手順2は利用者の画面例と動画で同じ採取箇所を使う。
- 2026-12-28 AC-12 試写で変更した業務と引き継ぎを検査し、配備後の全編は別途照合する。AC-07では今回の追加を含む98要件・308受入条件を確認する。
- 2026-12-28 AC-11 撮影した順序に依存せずに20業務を再現するため、編集後の動画・字幕と要件への対応を検査する。AC-07ではこの追加を含む98要件・304受入条件を照合する。

- 2026-12-27 AC-10 条件ごとの検証義務を実行した検査式から逆引きし、対象の削除や古い結果の混入による見かけ上の成功を防ぐ。
- 2026-12-27 AC-07 規則変更なし：商品の各ページをURLで開く条件を加え、98要件・302受入条件の目的を照合する。
- 2026-12-26 AC-09 規則変更なし：共通のデモ操作を左ナビの分類と段階ごとの登録画面に合わせ、通常の画面と同じ経路をたどる。

- 2026-12-23 AC-07 規則変更なし：提供元へ明示共有した受付を含む全295条件を業務目的に照合する。

- 2026-12-23 AC-07 規則変更なし：8件の実機能の受入条件と業務目的の追跡を拡張し、総数を更新する。

- 2026-12-23 規則変更なし：環境別の部署条件とトークン上限の追加2受入条件を、正式な要件単位の確認範囲に含める。
- 2026-12-23 AC-07 規則変更なし：個別属性値の追加条件により業務目的追跡の分母と実行先を更新する。

- 2026-12-23 AC-07 規則変更なし：初回公開の受領表示の REQ-065 AC-05 を業務目的との照合対象に加え、98要件・286受入条件を漏れなく数える。

- 2026-12-23 AC-07 規則変更なし：同じ仕様のパス入力を一時的に引き継ぐREQ-007 AC-04を業務目的との照合に加え、既存条件を維持する。

- 2026-12-23 AC-07 規則変更なし：担当部署のUTC実績を追加したREQ-005 AC-02を業務目的の確認対象に加え、既存要件や運用判断の区分を維持する。

- 2026-12-23 AC-07 規則変更なし：REQ-028 AC-05の既存2試験を維持し、第8編の本人ログ・運営宛・空欄と確定受付を検証する第三の観測先も正式な対応に含める。

- 2026-12-22 AC-07 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、REQ-028 AC-05 の既存調査と、選択した失敗から本人ログに進む実画面検証の両方を業務目的に照合する。
- 2026-12-21 AC-06 規則変更なし：通常のガイド・認証画面を残し、動画専用の字幕・媒体・実演スクリプトの実名と録画先が製品の静的配布物や画面資材目録に含まれないことを確認する。

- 2026-12-21 AC-07 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、組織の所属集計と移管・廃止の事前確認を含む監査条件を含む98要件・283受入条件を照合する。
- 2026-12-21 AC-07 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、監査の実行時に記録する公開版・承認根拠を含む98要件・280受入条件が業務目的に照合されることを確認する。

- 2026-12-21 規則変更なし：停止理由の受入条件2件を対象件数に含め、全条件との照合を維持する。

- 2026-12-20 AC-07 規則変更なし：利用上限の確定時刻・履歴を区別する REQ-043 AC-03 の結合・画面検証を追加し、98要件・277受入条件を照合する。

- 2026-12-20 AC-07 規則変更なし：有効な利用権を表示する REQ-028 AC-06 の結合・画面試験を追跡表に照合し、98要件・276受入条件を確認する。

- 2026-12-20 AC-07 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、所属プロジェクトの調査時間帯を扱う REQ-028 AC-05 とその実画面の検証先を加え、98要件・275受入条件を照合する。

- 2026-12-18 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、提供一覧へ戻る追加検証が対応表に含まれることを照合する。

- 2026-12-17 AC-07 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、ブラウザーの所要時間を表示する REQ-009 AC-07 を含め、98要件・274受入条件を照合する。

- 2026-12-17 AC-07 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、提供一覧と既存商品詳細の一対を扱う REQ-040 AC-06 を含む98要件・273受入条件と二つの実装検証先を照合する。

- 2026-12-17 AC-07 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、REQ-056 AC-05 の監査履歴の再試行を含む四つの検証先の完全一致を確認する。要件と受入条件の総数は変えない。

- 2026-12-16 AC-07 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で監査履歴の二面表示と一覧復帰の REQ-056 AC-05 を含む98要件・272受入条件を照合する。

- 2026-12-16 AC-07 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、タスクの二面表示と選択の REQ-094 AC-11 を含む98要件・271受入条件と、その実装検証先を照合する。

- 2026-12-16 AC-09 規則変更なし：三編の合成台本を同じ申請と掲載版、提供環境、申請世代に結び、既存目録の形式と録画条件を変えずに混在を検出する。

- 2026-12-15 AC-09 字幕用の画像だけでは操作の前後や別実行の素材の混在を検証できないため、操作ごとの撮影と目録の照合を独立した受入条件に追加する。AC-06 の秘匿と AC-08 の試写条件を維持し、test_business_purpose_scope_covers_all_requirements_and_conditions の対象を98要件・270受入条件に更新する。

- 2026-12-15 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、申請の取下げ（REQ-029 AC-03）、環境別の条件（REQ-038 AC-04）、監査一覧（REQ-056 AC-04）、利用申請の試写（REQ-082 AC-08）を含む98要件・269受入条件を照合する。

- 2026-12-14 AC-08 誤った申請結果を教材に残さないため、実操作と字幕の根拠を照合する。Chromium・日本語フォント・FFmpeg（libx264）を用意し、`uv run --locked --all-packages python -m tests.support.demo_apply` で2本を `build/demo-media` に試作する。既存の出力は上書きしない。

- 2026-12-14 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、利用申請の試写を独立して検証する REQ-082 AC-08 を含む98要件・266受入条件を照合する。

- 2026-12-14 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、取下げ前に申請対象を区別する REQ-029 AC-03 を含む98要件・268受入条件を照合する。

- 2026-12-14 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、環境別の利用条件を事前確認する REQ-038 AC-04 を含む98要件・267受入条件を照合する。

- 2026-12-14 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、監査一覧を読みやすくする REQ-056 AC-04 を含む98要件・266受入条件を照合する。

- 2026-12-14 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、利用状態を見分ける REQ-038 AC-03 を含む98要件・265受入条件を照合する。

- 2026-12-14 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、認証情報の絞り込み REQ-018 AC-03 を含む98要件・264受入条件を照合する。

- 2026-12-14 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、同じ相談の質問位置を保つ REQ-033 AC-05 を含む98要件・263受入条件を照合する。

- 2026-12-14 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、認証手続きの進捗表示 REQ-025 AC-04 を含む98要件・262受入条件を照合する。

- 2026-12-14 AC-06 規則変更なし：認証値が録画に残らないよう、撮影と公開前の検査を追加する。

- 2026-12-14 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions で、カーソル式名簿の REQ-063 AC-02 を含む98要件と261受入条件の照合を確認する。

- 2026-12-13 規則変更なし：test_business_purpose_scope_covers_all_requirements_and_conditions に、登録中止を含む260受入条件と REQ-040 AC-05 の実画面検証先を反映した。

- 2026-12-13 AC-07 規則変更なし：プロフィールの入力とプレビューの照合を追加し、業務目的の検査に含める。

- 2026-12-13 AC-07 規則変更なし：狭いカタログの表内スクロールを加え、業務目的の照合対象が98要件・258受入条件と一致することを検査する。

- 2026-12-13 AC-07 規則変更なし：ポータルの業務範囲外の要件を除き、業務目的の照合対象を98要件・257受入条件に更新した。
- 2026-12-12 AC-07 規則変更なし：REQ-034 AC-04の申請要約を加え、業務目的の照合対象を99要件・258受入条件に更新した。
- 2026-12-12 AC-07 規則変更なし：REQ-067 AC-02の表示検証を加え、業務目的の照合対象を99要件・257受入条件に更新した。
- 2026-12-12 規則変更なし：継手マークの表示条件を1件追加したため、業務目的と受入条件の照合対象が254件から255件に増えた。業務規則と運用判断は変更しない。
- 2026-12-11 AC-02・AC-06 規則変更なし：同じ検証時の成否が異なる同名成果物を識別し、対応PR・先端・合否が不適合の証跡を公開しない。

- 2026-12-11 AC-07 規則変更なし：REQ-049 AC-02を追加したため、98要件・254受入条件を業務目的の追跡範囲として照合する。

- 2026-12-10 AC-02・AC-06 規則変更なし：開発ルールの掲載先を移した後も、同じ検証コミットの開発ルール証跡がなければ公開しないことを照合する。

- 2026-12-09 規則変更なし：開発要件の受入条件を追加したため、業務目的の追跡範囲を253条件で照合する。

- 2026-12-08 AC-07 規則変更なし：REQ-091 AC-11を反映し、98要件・252受入条件の追跡範囲を照合する。

- 2026-12-08 AC-07 規則変更なし：REQ-089 AC-08を反映し、全98要件・251受入条件の業務目的と観測結果を同じ形式検証成果物へ保存する。

- 2026-12-08 AC-04 実行した操作と、その結果として検査したHTTP応答の内容を同じ箇所で確認できるようにする。

- 2026-12-08 AC-07 全要件の関係者・業務目的・成功条件・検証対象・観測結果を双方向に結び、欠測・判断待ち・適用外を達成と区別する。
- 2026-12-08 AC-04・AC-06 準備通信を検証結果と取り違えず、実行したアサーションをケース単位で読めるようにする。
- 2026-12-07 受入条件の観測先と実際のテスト結果を双方向に結び、他のテストしか成功していない場合を未完了とする。

- 2026-11-25 #26・#59・#61 を踏まえ、マージ時点の要件原本と保存された証跡を相互にたどるため。
- 2026-11-25 開発ツールとアーキテクチャテストをパッケージ構成に合わせて移設したため、受入テストの参照先を更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。

- 2026-11-28 マージ方式ごとの証跡保存と再実行の判定を明記した。

- 2026-11-28 必須条件が収集対象から消えても要件の検証未完了を報告するため。
- 2026-11-28 判定だけでは確認できなかった操作結果を要件ごとの本文で読めるようにした。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 受入テストの一覧を組み立てる関数名を統一し、パラメーター条件の検証から参照する名前を更新した。
- 2026-11-29 AC-05 証跡の更新者と鍵を使える範囲を限定し、公開権限と履歴保護を分けるため。
- 2026-11-29 AC-04 実際のAPI操作と照合元・照合先を要件ページで直接確かめられるようにした。
- 2026-11-29 AC-02・AC-05・AC-06 秘密と誤認される値を含む証跡でも履歴を破壊せずに復旧し、認証情報が公開されないようにした。
- 2026-12-03 AC-02・AC-05 公開リポジトリのイベント制限下でも証跡を保存するため、mainへのpushでの起動と、統合直後にPR一覧への反映が遅れた場合の再照合を検証する。
- 2026-12-04 #199 の証跡保存で成功状態の検索が0件になったため、実行結果を直接照合し、失敗実行を除外する条件を受入テストで検証する。
- 2026-12-05 AC-02・AC-05 複数のPRを一括マージしても、統合元のPRと検証結果をGit履歴から一意に照合して保存する。
- 2026-12-27 AC-10 規則変更なし：同じ受入試験に複数の画面を指定した場合は、画面の組と検査式の一致を確認して一つの検証結果として数える。
- 2026-12-27 AC-10 規則変更なし：全操作の実行SQL、読取列、確定行、許可範囲と検証義務を既存の証跡から逆引きする。
- 2026-12-27 AC-10 規則変更なし：開発工程：取消の反例を短縮し、同じ入力から同じ試験を生成して正常版と最終確認を忘れた版で比較する。
- 2026-12-27 AC-10 規則変更なし：開発工程：独立再検査の対象SHA、公理と依存先を主張ごとに照合し、具体例と一般証明を区別する。""",
    ),
    RequirementSource(
        path="dev-rules/開発者は、変更提案を準備するとき、コミットメッセージの形式を検証できる.md",
        identifier="REQ-083",
        title="**開発者**は、**変更提案**を準備するとき、**コミットメッセージ**の形式を検証できる",
        background=r"""**コミットメッセージ**は、変更を後から探す手がかりになる。""",
        purpose=r"""履歴に同じ形式で変更の目的を残すため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""Conventional Commits形式のテンプレートを用意し、コミット時のフックで形式に合わないメッセージを止める。""",
                (
                    Observation(
                        "実装検証",
                        ("test_commit_message_hook",),
                        r"""コミットメッセージを実際のGitフックに渡して確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/tools/tests/test_delivery_contracts.py::test_commit_message_hook`""",
        rejected=r"""テンプレートの案内だけに依存する運用は採用しない。

### 変更履歴

- 2026-11-25 開発ツールとアーキテクチャテストをパッケージ構成に合わせて移設したため、受入テストの参照先を更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。""",
    ),
    RequirementSource(
        path="dev-rules/開発者は、変更提案を準備するとき、分野別の完了条件を確認できる.md",
        identifier="REQ-084",
        title="**開発者**は、**変更提案**を準備するとき、分野別の**完了条件**を確認できる",
        background=r"""**完了条件**は分野ごとに異なる。""",
        purpose=r"""実装者とレビュー担当者が同じ基準で判断するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""ワークフローの実行条件と説明、ブランチのカバレッジルール、テスト定義の日本語説明から、各分野の検査内容と定義元を生成する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_rule_changes_and_test_edits_reach_document",
                            "test_workflow_comments_follow_steps",
                        ),
                        r"""CIとテストの定義元から生成した完了条件の文書を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""各PRでワークフローとテストから掲載版を再生成し、差分を検査する。ブランチルールで決まるカバレッジの適用値は、そのPRの成果物に記録する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_rule_changes_and_test_edits_reach_document",
                            "test_quality_document_links_selected_commit_and_live_policy",
                        ),
                        r"""開発工程：掲載版の参照先とPR成果物の適用値を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""マージ前は最新の要件検査・選択した検証・変異検出の成功が必要である。マージ後は統合コミットの配備、本番E2E、証跡保存が成功した時点で開発完了とする。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_release_policy_workflows",
                            "test_rule_changes_and_test_edits_reach_document",
                        ),
                        r"""開発工程：完了の定義に掲載する段階と、対応するワークフローを照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""開発要件を固定IDごとに自然言語で一つずつ定め、文書の分野別ディレクトリに、守る規則を表すファイル名で掲載する。対象と必要な理由を明記し、数値を規定する場合は根拠と参照資料を示す。分野別索引と完了条件の一覧を正本から生成する。登録した判定ツールは毎回実行し、未収集・失敗・スキップは不合格とする。実行したコミットと結果を証跡に保存する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_development_rule_results", "test_development_rule_registration"),
                        r"""開発工程：分類・対象・理由・数値根拠の欠落と掲載版の差分を拒否する。今回のJUnitで合格・失敗・エラー・スキップ・未収集・対象なしを区別し、参照が壊れた検査を前回の成功で代用しない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_external_retry_policy",),
                        r"""合成SDK：提供元へのLambda接続・資格情報取得・チャット用Lambda接続それぞれの明示した総試行回数とSDKに渡る設定を同時に確認する。実通信での再試行回数を計測するものではない。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_domain_import_graph",
                            "test_feature_graph_reports_cycle_in_dependency_order",
                        ),
                        r"""配布コードの画面とAPIで機能間の循環がないことを確認する。合成の正例は通過し、短いモジュール名・相対参照・完全修飾名で作った循環はインポート順に拒否理由を出す。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/architecture/core/test_ci_scope.py::test_release_policy_workflows`

- 受入テスト `packages/tools/tests/test_completion.py::test_rule_changes_and_test_edits_reach_document`
- 受入テスト `packages/tools/tests/test_completion.py::test_workflow_comments_follow_steps`
- 受入テスト `packages/tools/tests/test_required_ci_plan.py::test_quality_document_links_selected_commit_and_live_policy`

- 受入テスト `packages/tools/tests/test_dev_rules.py::test_development_rule_results`　必須条件 `pass` `skip` `error` `failure` `missing` `no-target`
- 受入テスト `packages/tools/tests/test_dev_rules.py::test_development_rule_registration`

### 変更履歴

- 2026-12-23 AC-03 規則変更なし：6分割したブラウザー試験が必要な回では、全組の成功と独立収集の一致を集約の条件とする。配備、本番E2E、証跡保存までを完了とする条件は変えない。
- 2026-12-16 AC-03 規則変更なし：集約の必須条件にブラウザーの選択時の成功と、非選択時のスキップを別々に照合する受入検査を加えた。
- 2026-12-11 AC-04 規則変更なし：DEV-004で配布時の画面モジュール名でも循環を拒否し、インポート方向に沿った経路を報告する。

- 2026-12-11 AC-04 規則変更なし：DEV-027の対象ごとに、明示した総試行回数と合成SDKへ渡す設定を照合する。

- 2026-12-11 AC-04 規則変更なし：合成JUnitで合否・未収集の表示を個別に照合し、参照が壊れたときに保存済みの成功を残さないことを検証する。

- 2026-11-25 #35 で導入した分野別の完了の定義を開発者の要件にした。
- 2026-11-25 開発ツールとアーキテクチャテストをパッケージ構成に合わせて移設したため、受入テストの参照先を更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 掲載版を実装から検査し、ブランチのカバレッジ基準はPRごとの成果物に記録するようにした。
- 2026-11-29 マージ前とマージ後の成否を区別するため、完了条件を二段階にした。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 mainで同じツリーの検証済み計測を引き継ぐため、配備前に確認する集計ジョブの依存条件を更新した。
- 2026-12-09 AC-04 規則変更なし：Python正本から固定ID別の掲載版を生成し、適用対象がない検査と実例による合格を区別する。
- 2026-12-09 個別の開発要件と実行した判定ツールを同じ証跡で追跡できるようにした。
- 2026-12-10 AC-04 文書配下の掲載先と、あるべき状態を表すファイル名を明記する。固定IDの保持、欠落と重複、旧配置の混入を検査する。
- 2026-12-11 AC-04 分野別の掲載先、守る規則を表す名前、対象・理由・数値根拠を明記し、生成した索引と掲載内容を検査する。
- 受入テスト `tests/architecture/core/test_development_policy.py::test_external_retry_policy`　必須条件 `provider-lambda` `provider-secret` `chat-lambda`
- 受入テスト `tests/architecture/core/test_development_policy.py::test_domain_import_graph`
- 受入テスト `packages/tools/tests/test_dev_rules.py::test_feature_graph_reports_cycle_in_dependency_order`　必須条件 `frontend` `api`""",
    ),
    RequirementSource(
        path="dev-rules/開発者は、実装設計書を更新するとき、APIとデータベースの仕様を自動生成できる.md",
        identifier="REQ-085",
        title="**開発者**は、**実装設計書**を更新するとき、**API**とデータベースの仕様を自動生成できる",
        background=r"""**開発者**が参照する設計は、実装変更に追随する必要がある。""",
        purpose=r"""APIの入出力やデータ操作と設計書の食い違いを減らすため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""**実装設計書**はOpenAPI、モデル、ソースの構文解析から生成する。和名は定義元で記述し、テーブルとAWSサービスのCRUD表を分ける。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_all_routes_inputs_outputs_and_cleanup",
                            "test_crud_matrices_cover_all_routes_and_match_per_api_evidence",
                            "test_unit_transfer_and_delete_crud",
                        ),
                        r"""FastAPIの登録情報、モデル・SQLの定義と生成文書を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""各PRでAPI・DB設計書を実装から再生成し、掲載版との差分を検査する。DB定義書の各テーブルから、物理名に対応する形式仕様を開ける。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_all_routes_inputs_outputs_and_cleanup",
                            "test_database_definitions_link_each_table_model",
                        ),
                        r"""開発工程：再生成されるページとテーブル別の仕様へのリンクを照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""暗号技術台帳は認証実装と合成した配信設定から決定的に生成し、照合した公式資料、移行判断、回帰テストを用途ごとに参照できる。各PRで再生成して掲載版を照合し、評価と異なる暗号設定には再照合を求める。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_crypto_inventory_matches_published_page",
                            "test_unreviewed_algorithm_requires_reassessment",
                        ),
                        r"""開発工程：再生成結果の一致と未評価の方式変更の拒否を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""開発者はPythonでAPI・画面の権限と許可条件を定義する。CIはポータルのOpenAPIからCedarを再生成して配備原本と照合し、配布時にも同じ定義から生成する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_generated_cedar_matches_openapi",
                            "test_cedar_generation_reads_conditions_and_rejects_unknown_attributes",
                        ),
                        r"""開発工程：出力のバイト一致、条件変更の反映、未定義属性の拒否を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-06",
                r"""Cedarの権限一覧には、OpenAPIの認可定義に従ってアクションごとの許可条件、対象APIと画面を掲載する。商品APIの転送条件と専用の認証処理を使う経路も識別できる。""",
                (
                    Observation(
                        "実装検証",
                        ("test_cedar_permissions_match_openapi_and_routes",),
                        r"""開発工程：全ルート・画面の割り当てと掲載したCedar条件を認可定義に照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-07",
                r"""画面仕様書は、ポータルの画面登録と認可定義から、分類・URL・親画面・閲覧権限・描画と読込の実装を掲載する。ログインの各状態と、ガイドにある操作例の手順・画面定義を参照できる。CIで掲載版と再生成結果を照合する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_screen_specs_cover_registered_routes_and_guide_steps",),
                        r"""開発工程：登録画面と権限の全件、認証状態、ガイドの手順を掲載版と照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-09",
                r"""開発者は画面から呼び出すAPIと、APIを呼び出す画面を相互に参照できる。画面と通信処理の実装をたどり、共通操作、対応を検出できなかった操作、送信先が動的な通信を区別して生成する。組織画面では登録ルート・操作部品・権限をたどり、手動送信ではキー選択時の送信先制限と任意URLを区別する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_screen_api_usage_in_both_directions",
                            "test_workspace_actions_and_manual_destinations",
                        ),
                        r"""開発工程：全画面と全APIの掲載、双方向の一致、共有処理と送信先未特定の表示を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-10",
                r"""画面仕様書からフロントエンドの起動・ビルドの実装を参照できる。各画面の入力・API応答から共有状態のキー、表示する部品までをコードから生成した表で確認できる。静的に特定できない箇所は区別する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_screen_specs_cover_registered_routes_and_guide_steps",
                            "test_screen_state_sources_and_components",
                        ),
                        r"""開発工程：全画面の表を確認し、検索入力・応答と並列取得したプロフィールの表示先を照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_screen_usage.py::test_observed_screen_usage` / `observed-audit.png`

- 受入テスト `packages/tools/tests/test_screen_specs.py::test_screen_specs_cover_registered_routes_and_guide_steps`
- 受入テスト `packages/tools/tests/test_screen_specs.py::test_screen_state_sources_and_components`

- 受入テスト `packages/tools/tests/test_crypto_inventory.py::test_crypto_inventory_matches_published_page`
- 受入テスト `packages/tools/tests/test_crypto_inventory.py::test_unreviewed_algorithm_requires_reassessment`

- 受入テスト `packages/tools/tests/test_design.py::test_all_routes_inputs_outputs_and_cleanup`
- 受入テスト `packages/tools/tests/test_design.py::test_crud_matrices_cover_all_routes_and_match_per_api_evidence`
- 受入テスト `packages/tools/tests/test_design.py::test_unit_transfer_and_delete_crud`
- 受入テスト `packages/tools/tests/test_design.py::test_database_definitions_link_each_table_model`

- 受入テスト `tests/architecture/tools/test_generated_files.py::test_generated_cedar_matches_openapi`
- 受入テスト `tests/architecture/tools/test_generated_files.py::test_cedar_generation_reads_conditions_and_rejects_unknown_attributes`

- 受入テスト `packages/tools/tests/test_design.py::test_cedar_permissions_match_openapi_and_routes`

- 受入テスト `packages/tools/tests/test_design.py::test_screen_api_usage_in_both_directions`

- 受入テスト `packages/tools/tests/test_screen_usage.py::test_workspace_actions_and_manual_destinations`""",
        rejected=r"""文書用の対応表を別に保守する方法や、正規表現でコードを解析する方法は採用しない。

### 変更履歴

- 2026-12-28 AC-09 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：共通メニューから申請と監査を開く手順に合わせ、実際の通信と画面別API対応表を照合する。

- 2026-12-24 AC-01 規則変更なし：移管対象に加わった範囲別操作ルールの5表を静的照合する。移管先への書込がない単純廃止、元のルール削除と互換マーカーの後処理、事前確認の読取専用を区別する。

- 2026-12-24 AC-09 規則変更なし：プロジェクト一覧・ページ送りから利用権件数のGETを相互参照し、部署、プロジェクト詳細、その他の経路へ誤って帰属させない。

- 2026-12-23 AC-09 規則変更なし：担当部署のUTC実績のGETはリーダーの部署モニターだけに対応付ける。一覧・詳細・プロジェクト・旧URLで追加しないことを静的に照合する。

- 2026-12-21 AC-09 規則変更なし：test_screen_api_usage_in_both_directions と test_workspace_actions_and_manual_destinations で、所属集計と事前確認のGETを正しい画面・管理者のみに対応づける。test_unit_transfer_and_delete_crud で、既存の移管・削除のCRUDと、共有課題照会を含む事前確認の読取専用を照合する。

- 2026-12-20 AC-09 規則変更なし：利用状況で本人の有効な件数を取得するGETも、画面とAPIの対応を両方向から照合する。

- 2026-12-20 AC-09 規則変更なし：利用状況で所属先を絞る際に使う既存の利用申請と所属先のGETを、画面・API対応の双方向検査で独立して照合する。

- 2026-12-19 AC-09 規則変更なし：届いた申請と自分の申請には、そこで呼び出さない公開審査の確定APIを対応付けないことを照合する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-09 規則変更なし：所属の一括移管に伴い、4表の読取・作成・削除を各実装関数で照合する。

- 2026-11-25 開発ツールとアーキテクチャテストをパッケージ構成に合わせて移設したため、受入テストの参照先を更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 実装と掲載版の差分検査を追加し、各テーブルから形式仕様を参照できるようにした。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-12-04 AC-03 暗号方式と移行判断の食い違いを各PRで検出するため、技術台帳を自動生成の対象に加えた。
- 2026-12-04 AC-05 ポータルと商品呼び出しの許可条件をPythonから配備物まで追跡できるようにした。
- 2026-12-04 AC-06 権限を変更したときに対象API・画面と許可条件を同じ定義から確認できるようにした。
- 2026-12-05 AC-07 画面の追加・変更を仕様書に反映し、閲覧権限と操作例を同じページで確認できるようにした。
- 2026-12-05 AC-01 移管先に追加する行の型と、単純削除では到達しない移管処理を区別してCRUD表に反映する。
- 2026-12-05 AC-09 画面またはAPIの変更が影響する箇所を、フロントエンドとバックエンドの実装から双方向に確認できるようにした。
- 2026-12-05 AC-01・AC-09 規則変更なし：Cognitoの認証実行を分類し、申請・監査画面の通信を静的候補と照合する。
- 2026-12-05 AC-09 規則変更なし：画面ごとの操作条件と手動送信の範囲を区別し、既存のブラウザー通信記録で組織操作の検出漏れを照合する。
- 2026-12-05 AC-06 規則変更なし：権限の説明をCedarコメントと共有し、対象画面の役割と画面仕様書へのリンクを掲載する。
- 2026-12-05 規則変更なし：画面仕様書の操作例はマニュアルのパス、手順番号と画面定義からたどる。
- 2026-12-05 チャットを独立画面に移したため、画面・API対応表の受入テストでホームとチャットを個別に照合する。
- 2026-12-06 AC-10 入力から画面表示までの対応と起動経路を実装から確認できるようにした。
- 2026-12-06 AC-10 役割別ホームから独立したチャットの入力、API応答、結果表示を照合する。
- 2026-12-27 AC-01 規則変更なし：移管で型を引き継ぐINSERTのSQL発行元を設計書に反映する。""",
    ),
    RequirementSource(
        path="dev-rules/開発者は、実装設計書を更新するとき、コンポーネントごとのインフラ設定を確認できる.md",
        identifier="REQ-086",
        title="**開発者**は、**実装設計書**を更新するとき、**コンポーネント**ごとのインフラ設定を確認できる",
        background=r"""**コンポーネント**ごとに、配備するリソースと設定をレビューする。""",
        purpose=r"""リソースの所属と、参照先や配列の各要素を含む設定値を照合するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""CDKが合成したCloudFormationテンプレートを読み、所属ごとにNameタグを使ったリソース一覧を生成する。各リソースの節に、タイプ、日本語の用途、設定値の表、実際に付与するタグの表を載せる。用途はCDKのDescriptionに必須とし、全リソースを対象にしたCDKアサーションと、そのテストの存在をアーキテクチャテストで検査する。配備時に解決される値は参照式を表示する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_component_parameter_sheet",
                            "test_missing_component_identifies_resource",
                            "test_every_resource_has_description",
                        ),
                        r"""開発工程：合成したCloudFormationとリソース設定表を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""CIは指定リージョンのAWS仕様を使い、各リソースの設定表に「設定項目・定義・設定値」の順で掲載する。AWSの公開仕様に定義がない項目はその旨を明示する。同じ英文の訳は再利用し、説明が変わった分だけ翻訳する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_schema_translation_delta", "test_region_schemas_and_verified_download"),
                        r"""開発工程：スキーマの入れ子、設定項目と定義の対応、取得元の照合、再生成時の翻訳件数を確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/tools/tests/test_infrastructure_docs.py::test_component_parameter_sheet`
- 受入テスト `packages/tools/tests/test_infrastructure_docs.py::test_missing_component_identifies_resource`

- 受入テスト `packages/tools/tests/test_infrastructure_docs.py::test_schema_translation_delta`
- 受入テスト `packages/tools/tests/test_infrastructure_docs.py::test_region_schemas_and_verified_download`

- 受入テスト `packages/infra/tests/test_cdk_regression.py::test_every_resource_has_description`""",
        rejected=r"""複数の設定をJSONのまま一つのセルにまとめると、個々の項目の値を比較しにくい。

### 変更履歴

- 2026-11-25 開発ツールとアーキテクチャテストをパッケージ構成に合わせて移設したため、受入テストの参照先を更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 AC-01・AC-02 設定変更のレビューでリソース名と許容値を照合できるよう、CIでNameタグを表示し、AWS仕様と日本語訳を差分生成する。
- 2026-11-29 AC-01・AC-02 リソースの必要性と配備設定を一か所でレビューできるよう、用途を必須化し、定義とタグを各リソースの節に移した。
- 2026-12-23 CDK共通試験に空の互換下限を入力しても、リソース用途の必須検査を維持する。""",
    ),
    RequirementSource(
        path="dev-rules/開発者は、形式仕様を確認するとき、ドメインと不変条件を一覧で確認できる.md",
        identifier="REQ-087",
        title="**開発者**は、**形式仕様**を確認するとき、**ドメイン**と**不変条件**を一覧で確認できる",
        background=r"""Quintで表した**ドメイン**と**不変条件**を、開発者が日本語で読みたい。""",
        purpose=r"""PRをレビューするときに、どの業務をどこまで形式検証しているかを一覧で把握し、元の条件式を確認できるようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""モジュールとTLCが検査する不変条件の直前に日本語のドキュメントコメントを書く。Quintが出力するJSONとソースマップから、ドメイン、モデルの対象、不変条件と定義へのリンクを生成する。Verifyは必須コメントの欠落とコミット済み文書との差分を検出し、文書とリンク先のQuint定義を成果物に保存する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_verify_runs_models_and_replays",),
                        r"""開発工程：文書生成と差分の検査が毎回のVerifyで動き、一覧と定義元が成果物に含まれる設定を確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/architecture/core/test_formal_contracts.py::test_verify_runs_models_and_replays`""",
        rejected=r"""識別子と和名の対応表を別ファイルに置く方式は、定義の変更時に二か所の更新が要るため採用しない。

### 変更履歴

- 2026-11-26 PRのレビューで形式仕様の対象と不変条件を日本語で確認できるように追加した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-12-01 形式検証を差分計画と並列に実行し、同じ実行の再生結果を必須判定と証跡に使うことを検査するため。
- 2026-12-07 AC-01 規則変更なし：形式ケースの検査をモジュール実行し、Python正本とQuint出力を同じ経路で比較するため。
- 2026-12-07 AC-01 規則変更なし：形式ケース正本の成果物パスをテスト層外へ移し、同じ64ケースを保存するため。
- 2026-12-07 AC-01 規則変更なし：全受入条件の検証区分をコード生成したclassification.mdとして形式検証成果物へ保存するため。
- 2026-12-07 AC-01 規則変更なし：要件品質の反例・適用範囲・判断待ちをコード生成したrequirement-quality.mdとして同じ形式検証成果物へ保存するため。
- 2026-12-08 AC-01 規則変更なし：形式検証の再生証跡と必須変異の照合結果を同じ形式検証成果物へ保存するため。
- 2026-12-08 AC-01 規則変更なし：全要件の業務目的と観測結果の成果物を同じ形式検証実行へ追加したため。""",
    ),
    RequirementSource(
        path="dev-rules/開発者は、環境別の利用権を検証するとき、サンプル商品のAPIを呼び出すことができる.md",
        identifier="REQ-088",
        title="**開発者**は、環境別の**利用権**を検証するとき、サンプル商品の**API**を呼び出すことができる",
        background=r"""サンプルを含む構成では環境別の接続先から商品を試せる。""",
        purpose=r"""承認された環境と商品を使い、実際の入力と応答を確認するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""検証・準本番・本番の接続先で商品ごとのベースパスを指定する。[生成された商品仕様](../../../generated/sample-api/)の全商品が各5つの業務操作とGET /healthを提供する。公開用OpenAPIはFastAPIの定義と一致し、別商品の操作をその商品のパスでは呼び出せない。""",
                (
                    Observation(
                        "Quint",
                        ("grants.scopeTest",),
                        r"""商品・環境・プロジェクトが異なる呼び出しは転送しない。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_generated_product_contracts",
                            "test_each_product_operation_through_lambda",
                            "test_approved_calls_reach_upstream",
                            "test_packaged_sample_products",
                            "test_marketplace_contracts",
                        ),
                        r"""配布ZIPの全商品と代表6商品の承認後のHTTPS応答、実際のOpenAPI、環境別の接続先とLambdaの応答を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""サンプルを含む配備では、ポータルが利用権を確認し、独立した提供元のHTTP APIをIAM署名付きで呼ぶ。環境別の登録済み接続先名と商品のベースパスを維持する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_sample_gateway_bindings",
                            "test_sample_gateway_signed_forwarding",
                            "test_sample_gateway_environment_path",
                        ),
                        r"""開発工程：配備テンプレートと転送テストで2個のAPI ID、3環境の転送先、IAM署名と在庫の応答を照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 実装原本 `docs/examples/marketplace.json`

- 受入テスト `tests/e2e/aws/test_resources.py::test_packaged_sample_products`
- 受入テスト `tests/e2e/aws/test_portal.py::test_marketplace_contracts`
- 受入テスト `packages/infra/tests/test_cdk_regression.py::test_sample_gateway_bindings`
- 受入テスト `packages/backend/tests/test_integrations.py::test_sample_gateway_signed_forwarding`
- 受入テスト `packages/sample_api/tests/test_stock_lambda.py::test_sample_gateway_environment_path`
- 配備後テスト `tests/e2e/deployed/test_origin_boundary.py::test_sample_gateway_requires_signature`

- 公開操作 `warehouse-stock/list_items_items_get` → `packages/sample_api/tests/test_stock_lambda.py::test_stock_response`
- 受入テスト `packages/sample_api/tests/test_stock_lambda.py::test_stock_response`

- 受入テスト `packages/sample_api/tests/test_products.py::test_generated_product_contracts`
- 受入テスト `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 受入テスト `tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_grant_history`

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-08 既存のサンプルで転送前の利用権取消を扱うモデルを共有する。

- 2026-11-25 #27 の在庫サンプルを #58 の12商品・3環境の構成へ更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 在庫一覧の実装が宣言した応答モデルを返すようにし、既存のLambda応答との互換性を照合した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 商品・プロジェクト・環境と取消履歴を独立して照合する。
- 2026-11-29 AC-01 規則変更なし：#76 で24商品になった後も残っていた旧件数を取り除いた。対象は生成した商品仕様の全件で、利用権の境界は同じ。
- 2026-11-29 商品台帳を変えた場合は、商品固有の操作と環境別検証の両方を照合する。
- 2026-11-29 AC-02 サンプルを実際の提供元HTTP APIとして試せるよう、ポータルとの分離と署名付き転送を検査する。
- 2026-11-29 提供元用Gatewayが署名なしの直接呼び出しを拒否することを本番配備後にも確認する。
- 2026-12-01 切り戻し対象のサンプル関数で、検証・準本番・本番それぞれのGatewayイベントを再生する。
- 2026-12-01 配備ZIPを実行した際の業務応答とJSONログを個別に読み取り、全商品の操作と追跡IDを照合する。
- 2026-12-01 利用権の拒否・許可を同一ログインのトレースIDで照合し、商品・環境・プロジェクトと、接続先のパラメータまたは例外情報を検査する。
- 2026-12-02 Cognitoの更新資格で開いた画面セッションを使い、既存の利用権と業務操作を検証する。
- 2026-12-03 各環境の商品APIが配布用ZIPと共通ログレイヤーで応答し、呼び出しのログを記録することを検証する。
- 2026-12-07 規則変更なし：test_grant_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-23 CDK共通試験に空の互換下限を入力し、サンプル提供元の既存環境と入口の照合を維持する。""",
    ),
    RequirementSource(
        path="dev-rules/開発者は、要件の方針を変更するとき、形式仕様とテストケースの対応を検証できる.md",
        identifier="REQ-089",
        title="**開発者**は、**要件**の方針を変更するとき、**形式仕様**と**テストケース**の対応を検証できる",
        background=r"""<!-- 形式モデル recovery/interleavings.qnt -->
<!-- 形式モデル recovery/releasepair.qnt -->

<!-- 形式モデル compositions/authority.qnt -->

<!-- ADR Quintで業務規則を検査する範囲 -->

**要件**を記述し、**形式仕様**を実装と独立に管理する。""",
        purpose=r"""要件に書いた制約がモデルや実装の検査から抜けた変更を、配備前に検出するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""方針の各段落でモデルのケースか実装検証の理由と受入テストを示す。有限モデルの到達状態を検査し、全ての名前付きケースを生成した期待値とともに実装に再生する。未登録のケース、再生先の欠落、古い生成結果をPRで拒否する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_formal_requirement_coverage",
                            "test_verify_runs_models_and_replays",
                            "test_every_acceptance_condition_has_one_verification_class",
                            "test_invocation_reference_rule_covers_boundaries_and_isolates_environments",
                            "test_requirement_quality_rejects_contradiction_missing_boundary_vacuity_and_interference",
                            "test_requirement_quality_rejects_empty_or_incomplete_classification",
                            "test_quality_counterexamples_cover_priority_domains",
                            "test_quality_scope_covers_every_acceptance_condition_and_formal_domain",
                            "test_formal_trace_requires_each_changed_step_to_be_observed",
                        ),
                        r"""全原本と再生先を走査し、CIの必須工程と生成差分を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""Verifyは変更した方針段落と参照ケースをPRの分岐点から照合する。権限・承認・状態遷移を変更する場合、参照ケースまたはその操作の定義と、そのケースの入力・期待状態の履歴の両方に差分を求める。表示だけの変更では理由と受入テストを照合する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_business_policy_requires_its_quint_domain",
                            "test_implementation_only_policy_requires_category_reason_and_test",
                            "test_referenced_run_requires_a_changed_history",
                            "test_removed_clause_requires_its_own_case_in_the_same_domain",
                        ),
                        r"""開発工程：一時GitリポジトリでPRの対象外の差分、例外の根拠、参照ケースの定義と生成履歴の差分を観測する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""差分CIでバックエンド全体を実行しない場合も、要件が指定した形式ケースの再生結果を掲載する。通常のJUnitと重なるケースは一度だけ掲載し、片方の失敗、スキップ、欠落を合格にしない。""",
                (
                    Observation(
                        "実装検証",
                        ("test_requirement_uses_only_its_replay_case",),
                        r"""開発工程：異なる実行計画、重複、再生結果の欠落を含むJUnitから要件別の判定と掲載件数を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""既存条件の文言のみを直す場合は、該当IDと理由を新しく記録する。モデルを変えた場合は、そのモデルを参照する要件に変更履歴を残す。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_editorial_reason_is_scoped_to_existing_condition",
                            "test_model_change_requires_referencing_history",
                            "test_condition_contains_multiple_paragraphs_and_list",
                        ),
                        r"""開発工程：別の条件・過去の理由・参照元の履歴不足を検出し、複数段落と箇条書きを読み取る。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""同じ版での同時判断、処理中の期限到達、外部保存後のコミット失敗、確定応答の消失、配備・切り戻しの版混在を再現する。各形式仕様に違反状態と到達可能な回復経路を持ち、PRでは全経路に対応する実装テストの成功を要求する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_recovery_contracts",
                            "test_recovery_report_rejects_incomplete_results",
                            "test_only_known_legacy_authorizer_expectation_is_adapted",
                            "test_unknown_authorizer_contract_is_not_accepted",
                        ),
                        r"""開発工程：Quintの操作列、実装の観測点、未実行・重複・スキップを含む実行結果とCIの必須判定を照合する。切り戻し先の既知の内部呼出し期待と現行の環境拘束を区別し、未知形式を拒否する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_interleaving_evidence",),
                        r"""開発工程：競合の再生で接続別の応答、確定差分、監査・送信・認可・再試行の件数と実装の版を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_release_evidence",),
                        r"""開発工程：切り戻し後の再配備、承認の再送と旧列廃止前の照合・退避および別領域への復元をQuintの操作列と照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-06",
                r"""独立したPython正本から固定seedでケースID、操作列、各操作直後の期待状態、モデルSHAと期待値SHAを決定的に生成し、中間JSON/YAMLを介さず実装ドライバーへ渡す。空生成、一状態への打切り、seedずれ、再生先欠落、期待値の不追従を必須CIで拒否し、各操作の観測と実装SHAをJUnitへ記録する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_python_case_generation_is_deterministic_and_direct",
                            "test_generation_rejects_empty_truncated_seed_and_missing_driver",
                            "test_requirement_change_updates_expected_trace",
                            "test_replay_states_keep_generation_metadata",
                        ),
                        r"""開発工程：Python正本の全ケースを再生成して実装へ再生し、生成条件の負例と観測メタデータを照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-07",
                r"""形式ケースの全再生先について、テストの存在・実行成功・実行アサーション・各操作直後の観測・完走数・固定seed・モデルSHA・期待値SHA・同一実装SHAを必須Verifyで照合する。テスト削除、別ケースへの付替え、skip、アサーション削除、観測削除、操作列打切り、証明省略、古い証跡を個別に拒否する。承認条件、Cedar権限、DB制約、環境分離、拒否時状態、期限境界、二重判断の非等価変異を実際に注入して全件検出し、範囲と未検証をコードから証跡へ生成する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_complete_replay_and_mutation_scope_passes",
                            "test_replay_rejects_deleted_test",
                            "test_replay_rejects_unrelated_reassignment",
                            "test_replay_rejects_skip",
                            "test_replay_rejects_assertion_removal",
                            "test_replay_rejects_observation_removal",
                            "test_replay_rejects_truncated_trace",
                            "test_replay_rejects_omitted_proof",
                            "test_replay_rejects_stale_commit",
                        ),
                        r"""開発工程：Python正本と再生JUnit・TLC証明ログ・変異カタログを同一コミットで照合し、欠損ごとの負例と7種の業務変異を必須CIで観測する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_example_independence",),
                        r"""開発工程：モデルと実装の共通の誤りを検出するため、独立した業務例と実測が混ざった試験を拒否する。""",
                    ),
                ),
            ),
            Policy(
                "AC-08",
                r"""認証、利用権DB、Cedar、承認、転送、監査、版管理、回復の保証と仮定を層間の安全性・活性義務へ接続する。孤立・空虚・偽の仮定を拒否し、有限状態検査、実装適合性試験、一般化した定理証明、未証明部分を証跡で区別する。承認伝播、認証迂回、環境混線、失効競合、二重確定、通知活性の反例を再生する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_cross_layer_guarantees_connect_models_and_implementation",
                            "test_cross_layer_rejects_unconnected_false_and_missing_assumptions",
                            "test_cross_layer_counterexamples_cover_required_failures",
                            "test_cross_layer_report_is_required_and_published",
                        ),
                        r"""開発工程：独立Python正本の保証・仮定・反例を形式ケース、実装試験、変異へ接続し、保証水準を生成証跡で確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_authority_composition",),
                        r"""開発工程：有限の共通入力で複数の方針が許容する結果を交差し、矛盾、欠落、到達不能と他環境の干渉を区別する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_protected_statements",),
                        r"""開発工程：比較元のLean命題と型・遷移の同時改変や公開定理の脱落を拒否する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_translation_refusal",),
                        r"""開発工程：管理者の解除条件で未対応の集合構文を識別し、古い変換結果を除外する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_sql_receipts",),
                        r"""開発工程：対象SQL・DDL・変換器が違う証跡を無効にし、実DBの照合と定理の再検査の両方を求める。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/architecture/database/test_sql_proofs.py::test_sql_receipts`
- 受入テスト `tests/architecture/core/test_proof_contracts.py::test_translation_refusal`
- 受入テスト `tests/architecture/core/test_proof_contracts.py::test_protected_statements`
- 受入テスト `tests/architecture/core/test_recovery_contracts.py::test_release_evidence`
- 受入テスト `tests/architecture/core/test_recovery_contracts.py::test_interleaving_evidence`
- 受入テスト `tests/architecture/core/test_decision_witness.py::test_example_independence`
- 受入テスト `tests/architecture/core/test_decision_witness.py::test_authority_composition`
- 受入テスト `tests/architecture/core/test_authorizer_rollback_contract.py::test_only_known_legacy_authorizer_expectation_is_adapted`
- 受入テスト `tests/architecture/core/test_authorizer_rollback_contract.py::test_unknown_authorizer_contract_is_not_accepted`
- 受入テスト `tests/architecture/core/test_recovery_contracts.py::test_recovery_contracts`
- 受入テスト `tests/architecture/core/test_recovery_contracts.py::test_recovery_report_rejects_incomplete_results`

- 受入テスト `packages/tools/tests/test_formal_changes.py::test_editorial_reason_is_scoped_to_existing_condition`
- 受入テスト `packages/tools/tests/test_formal_changes.py::test_model_change_requires_referencing_history`
- 受入テスト `packages/tools/tests/test_formal_changes.py::test_condition_contains_multiple_paragraphs_and_list`

- 受入テスト `packages/tools/tests/test_requirement_evidence.py::test_requirement_uses_only_its_replay_case`
- 受入テスト `tests/architecture/core/test_formal_contracts.py::test_formal_requirement_coverage`
- 受入テスト `tests/architecture/core/test_formal_contracts.py::test_verify_runs_models_and_replays`
- 受入テスト `packages/tools/tests/test_requirement_formalization.py::test_every_acceptance_condition_has_one_verification_class`
- 受入テスト `packages/tools/tests/test_requirement_formalization.py::test_invocation_reference_rule_covers_boundaries_and_isolates_environments`
- 受入テスト `packages/tools/tests/test_requirement_formalization.py::test_requirement_quality_rejects_contradiction_missing_boundary_vacuity_and_interference`
- 受入テスト `packages/tools/tests/test_requirement_formalization.py::test_requirement_quality_rejects_empty_or_incomplete_classification`
- 受入テスト `packages/tools/tests/test_requirement_formalization.py::test_quality_counterexamples_cover_priority_domains`
- 受入テスト `packages/tools/tests/test_requirement_formalization.py::test_quality_scope_covers_every_acceptance_condition_and_formal_domain`
- 受入テスト `packages/tools/tests/test_formal_case_generation.py::test_python_case_generation_is_deterministic_and_direct`
- 受入テスト `packages/tools/tests/test_formal_case_generation.py::test_generation_rejects_empty_truncated_seed_and_missing_driver`
- 受入テスト `packages/tools/tests/test_formal_case_generation.py::test_requirement_change_updates_expected_trace`
- 受入テスト `packages/tools/tests/test_formal_case_generation.py::test_replay_states_keep_generation_metadata`
- 受入テスト `packages/tools/tests/test_formal_trace_contract.py::test_formal_trace_requires_each_changed_step_to_be_observed`
- 受入テスト `packages/tools/tests/test_formal_verification.py::test_complete_replay_and_mutation_scope_passes`
- 受入テスト `packages/tools/tests/test_formal_verification.py::test_replay_rejects_deleted_test`
- 受入テスト `packages/tools/tests/test_formal_verification.py::test_replay_rejects_unrelated_reassignment`
- 受入テスト `packages/tools/tests/test_formal_verification.py::test_replay_rejects_skip`
- 受入テスト `packages/tools/tests/test_formal_verification.py::test_replay_rejects_assertion_removal`
- 受入テスト `packages/tools/tests/test_formal_verification.py::test_replay_rejects_observation_removal`
- 受入テスト `packages/tools/tests/test_formal_verification.py::test_replay_rejects_truncated_trace`
- 受入テスト `packages/tools/tests/test_formal_verification.py::test_replay_rejects_omitted_proof`
- 受入テスト `packages/tools/tests/test_formal_verification.py::test_replay_rejects_stale_commit`
- 受入テスト `packages/tools/tests/test_formal_changes.py::test_business_policy_requires_its_quint_domain`
- 受入テスト `packages/tools/tests/test_formal_changes.py::test_implementation_only_policy_requires_category_reason_and_test`
- 受入テスト `packages/tools/tests/test_formal_changes.py::test_referenced_run_requires_a_changed_history`
- 受入テスト `packages/tools/tests/test_formal_changes.py::test_removed_clause_requires_its_own_case_in_the_same_domain`
- 受入テスト `packages/tools/tests/test_cross_layer_refinement.py::test_cross_layer_guarantees_connect_models_and_implementation`
- 受入テスト `packages/tools/tests/test_cross_layer_refinement.py::test_cross_layer_rejects_unconnected_false_and_missing_assumptions`
- 受入テスト `packages/tools/tests/test_cross_layer_refinement.py::test_cross_layer_counterexamples_cover_required_failures`
- 受入テスト `packages/tools/tests/test_cross_layer_refinement.py::test_cross_layer_report_is_required_and_published`""",
        rejected=r"""用語の一致だけで対応済みとする方法では、実行されない性質やケースの欠落を検出できない。

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：REQ-038 AC-05 の実装検証にAPI操作一覧の見出し・操作間隔を確認する test_resize_keeps_keyboard_position を加え、受入条件の観測先を照合する。
- 2026-12-29 AC-01 規則変更なし：REQ-079 AC-09 の通常リリースを実装検証に加え、有限状態モデル108条件・実装適合性202条件を照合する。
- 2026-12-28 AC-01 規則変更なし：REQ-079 AC-08 のパッケージ保存を実装検証に加え、有限状態モデル108条件・実装適合性201条件を照合する。
- 2026-12-28 AC-01 規則変更なし：動画に関する受入条件と guidevideos.permittedEditionsTest を含む有限状態モデル108条件・実装適合性200条件を照合する。
- 2026-12-28 AC-01 規則変更なし：REQ-082 AC-11の動画と時刻索引の検証を含め、有限状態モデル107条件・実装適合性197条件を照合する。
- 2026-12-27 規則変更なし：受入条件から検査式までの逆引きを加えたため、全件の検証区分と形式領域の集計を照合する。

- 2026-12-27 AC-01 規則変更なし：商品ページの移動を実装検証に加え、受入条件302件の検証区分とREQ-038 AC-05の観測先を確認する。
- 2026-12-24 AC-05 規則変更なし：切り戻し先のコミットが持つ明示的なAuthorizerの旧版呼出し期待と現行の環境拘束を区別する。旧版の既知の内部呼出し期待以外はすべて現行の契約を使用し、未知形式を拒否する。

- 2026-12-23 AC-01 規則変更なし：提供元の割当と件名を含む形式ケースの新旧を照合する。

- 2026-12-23 AC-01 規則変更なし：実機能の追加受入8条件に対し既存有限モデルと実装適合性の固定分母を正確に更新する。

- 2026-12-23 規則変更なし：環境別の部署条件と上限のモデル・名前付き操作列を追加し、要件との全数照合に登録する。
- 2026-12-23 AC-01 規則変更なし：個別属性値の新しい受入条件に対応し、形式・実装適合性の固定分母と検出力を維持する。

- 2026-12-23 AC-01 規則変更なし：初回公開の受領表示の REQ-065 AC-05 を実装適合性に加え、全286受入条件の分類と実装適合性189条件を照合する。有限状態モデルと既存の証明は維持する。

- 2026-12-23 AC-01 規則変更なし：同じ仕様のパス入力を一時的に引き継ぐREQ-007 AC-04を実装適合性に加え、有限状態モデルと既存の証明を維持する。

- 2026-12-23 AC-01 規則変更なし：REQ-040 AC-05 の登録開始を確かめる観測先を加え、登録破棄の既存観測先とあわせて照合する。有限仕様と受入条件の件数は変えない。

- 2026-12-23 AC-01 規則変更なし：REQ-005 AC-02を現行の担当範囲と集計を保つ実装適合性の1条件として照合する。有限状態の条件・ケース・状態数は変更しない。

- 2026-12-23 AC-01 規則変更なし：REQ-028 AC-05の既存2試験を維持し、第8編の本人ログ・運営宛・空欄と確定受付を検証する第三の観測先も正式な対応に含める。

- 2026-12-22 AC-01 規則変更なし：test_quality_scope_covers_every_acceptance_condition_and_formal_domain で、REQ-028 AC-05 の既存調査と本人ログへの実画面検証の両方を実装適合性として照合する。
- 2026-12-21 AC-01 規則変更なし：test_quality_counterexamples_cover_priority_domains と test_quality_scope_covers_every_acceptance_condition_and_formal_domain で、組織管理に追加した3条件の管理者境界と、実装で確認する所属集計・影響の検査先を照合する。
- 2026-12-21 AC-01 規則変更なし：test_quality_counterexamples_cover_priority_domains、test_quality_scope_covers_every_acceptance_condition_and_formal_domain、test_complete_replay_and_mutation_scope_passes で、監査の記録が変更後も不変であることを調べる形式ケースを追加し、全280条件・67ケース・37領域・429状態を照合する。

- 2026-12-21 規則変更なし：停止理由の形式領域を追加し、有限モデル・再生・実装観測の全件照合を維持する。

- 2026-12-20 AC-01 規則変更なし：REQ-043 AC-03 の画面と既存の履歴詳細を結ぶ実装検証を加え、全277受入条件（有限91、実装186）を照合する。

- 2026-12-20 AC-01 規則変更なし：REQ-028 AC-06 の読み取り表示を新たな実装適合性として追跡し、全276条件の有限モデル91条件・実装適合性185条件を照合する。

- 2026-12-20 AC-01 規則変更なし：test_quality_counterexamples_cover_priority_domains と test_quality_scope_covers_every_acceptance_condition_and_formal_domain で、REQ-028 AC-05 の画面表示を実装適合性に分類し、有限モデル91条件と実装適合性184条件を照合する。

- 2026-12-18 規則変更なし：test_quality_scope_covers_every_acceptance_condition_and_formal_domain で、提供一覧に戻る追加検証を同じ実行可能な契約として照合する。

- 2026-12-17 AC-01 規則変更なし：test_quality_counterexamples_cover_priority_domains と test_quality_scope_covers_every_acceptance_condition_and_formal_domain で、新しい所要時間の表示を実装適合性に加え、有限モデル91条件と実装適合性183条件を照合する。

- 2026-12-17 AC-01 規則変更なし：test_quality_counterexamples_cover_priority_domains と test_quality_scope_covers_every_acceptance_condition_and_formal_domain で、REQ-040 AC-06 の提供一覧と既存商品詳細を加え、有限モデル91条件と実装適合性182条件を照合する。

- 2026-12-17 AC-01 規則変更なし：test_quality_scope_covers_every_acceptance_condition_and_formal_domain で、REQ-056 AC-05 の実装検証に監査履歴の再試行を加えた四つの検証先が揃うことを確認する。受入条件の総数と有限モデルは変えない。

- 2026-12-16 AC-01 規則変更なし：test_quality_counterexamples_cover_priority_domains と test_quality_scope_covers_every_acceptance_condition_and_formal_domain で、REQ-056 AC-05 を実装適合性に加え、有限モデル91条件と実装適合性181条件を照合する。

- 2026-12-16 AC-01 規則変更なし：test_quality_counterexamples_cover_priority_domains と test_quality_scope_covers_every_acceptance_condition_and_formal_domain で、REQ-094 AC-11 の二面表示を実装適合性に加え、271受入条件のうち有限モデル91条件・実装適合性180条件を照合する。

- 2026-12-16 AC-01 規則変更なし：test_quality_scope_covers_every_acceptance_condition_and_formal_domain で、名簿の一時障害後に復帰する受入試験を REQ-063 AC-02 の実装検証先に含め、既存2件と合わせた全3件の一致を確認する。

- 2026-12-15 規則変更なし：test_quality_counterexamples_cover_priority_domains と test_quality_scope_covers_every_acceptance_condition_and_formal_domain で、操作前後の撮影記録（REQ-082 AC-09）を実装適合性に加え、有限モデル91条件・実装適合性179条件を照合する。

- 2026-12-15 規則変更なし：test_quality_counterexamples_cover_priority_domains と test_quality_scope_covers_every_acceptance_condition_and_formal_domain で、申請の取下げ、環境別の条件、監査一覧、利用申請の試写を実装適合性として照合し、有限モデル91条件・実装適合性178条件を追跡する。

- 2026-12-14 規則変更なし：test_quality_counterexamples_cover_priority_domains と test_quality_scope_covers_every_acceptance_condition_and_formal_domain で利用申請の試写（REQ-082 AC-08）を実装適合性に加え、有限モデル91条件・実装適合性175条件を照合する。

- 2026-12-14 規則変更なし：test_quality_counterexamples_cover_priority_domains と test_quality_scope_covers_every_acceptance_condition_and_formal_domain で取下げ前の対象を実装適合性として照合し、有限モデル91条件・実装適合性177条件を追跡する。

- 2026-12-14 規則変更なし：test_quality_scope_covers_every_acceptance_condition_and_formal_domain と test_quality_counterexamples_cover_priority_domains で、表示のみの REQ-038 AC-04 を実装適合性176件に含め、有限状態の対象と混同しない。

- 2026-12-14 規則変更なし：test_quality_counterexamples_cover_priority_domains と test_quality_scope_covers_every_acceptance_condition_and_formal_domain で監査一覧の表示を実装適合性として照合し、有限モデル91条件・実装適合性175条件を追跡する。

- 2026-12-14 規則変更なし：test_quality_counterexamples_cover_priority_domains と test_quality_scope_covers_every_acceptance_condition_and_formal_domain で一覧の利用状態を実装適合性として照合し、有限モデル91条件・実装適合性174条件を追跡する。

- 2026-12-14 規則変更なし：test_quality_counterexamples_cover_priority_domains と test_quality_scope_covers_every_acceptance_condition_and_formal_domain で認証情報の絞り込みを実装適合性として照合し、有限モデル91条件・実装適合性173条件を追跡する。

- 2026-12-14 規則変更なし：test_quality_counterexamples_cover_priority_domains と test_quality_scope_covers_every_acceptance_condition_and_formal_domain で相談内の質問位置を実装適合性として照合し、有限モデル91条件・実装適合性172条件を追跡する。

- 2026-12-14 規則変更なし：test_quality_counterexamples_cover_priority_domains と test_quality_scope_covers_every_acceptance_condition_and_formal_domain で認証手続きの進捗表示を実装適合性として照合し、有限モデル91条件・実装適合性171条件を追跡する。

- 2026-12-14 規則変更なし：test_quality_counterexamples_cover_priority_domains と test_quality_scope_covers_every_acceptance_condition_and_formal_domain で名簿の操作位置を実装適合性として照合し、有限モデル91条件・実装適合性170条件を追跡する。

- 2026-12-13 規則変更なし：test_quality_counterexamples_cover_priority_domains と test_quality_scope_covers_every_acceptance_condition_and_formal_domain に新しい画面の観測を反映し、有限モデル91条件を維持して実装適合性169条件を照合した。

- 2026-12-13 AC-01 規則変更なし：プロフィールの表示条件を実装適合性として検証し、有限状態モデルと分けて集計する。

- 2026-12-13 AC-01 規則変更なし：狭いカタログの表示条件を実装適合性に加え、有限状態モデル91件と実装適合性167件の計258条件を照合する。

- 2026-12-13 AC-01 規則変更なし：業務範囲外の表示検証を除き、有限状態モデル91件と実装適合性166件の計257受入条件を照合する。
- 2026-12-12 AC-01 規則変更なし：REQ-034 AC-04を実装適合性の167件目に加え、有限状態モデル91件と合わせて258受入条件を照合する。
- 2026-12-12 AC-01 規則変更なし：REQ-067 AC-02を実装適合性の166件目に加え、有限状態モデル91件と合わせて257受入条件を照合する。
- 2026-12-12 規則変更なし：継手マークの表示検証を実装適合性の164件目に加えた。有限状態モデルの91条件と既存の反例の判定は変更しない。
- 2026-12-11 AC-01 規則変更なし：REQ-049 AC-02は表示の実装適合性で確認するため、全254受入条件を有限状態モデル91件と実装適合性163件に分けて照合する。

- 2026-12-09 規則変更なし：開発要件の受入条件を追加したため、有限状態91条件と実装適合性162条件を照合する。

- 2026-12-08 AC-08 転送前に利用権を確認する要件判断を反映し、失効競合を安全性の検証義務へ接続した。

- 2026-12-08 AC-01 規則変更なし：AC-08を反映し、全251受入条件のうち91件を有限状態モデル、160件を実装適合性として照合する。

- 2026-12-08 AC-08を追加し、認証から監査・回復までの層間保証を安全性・活性義務へ接続する。有限検査・実装適合性・未証明部分を分け、失効の線形化点は仕様判断待ちのまま二案の反例を生成する。

- 2026-12-08 AC-01 規則変更なし：REQ-082 AC-07を反映し、全250受入条件のうち91件を有限状態モデル、159件を実装適合性として照合する。

- 2026-12-08 AC-01 規則変更なし：REQ-078 AC-06を反映し、全249受入条件のうち91件を有限状態モデル、158件を実装適合性として照合する。

- 2026-12-08 AC-07を追加し、全248受入条件のうち91件を有限状態モデル、157件を実装適合性として照合する。全再生先の実行・観測・SHA・完走を検査して8種の証跡欠損を個別に拒否し、7種の必須非等価変異を実際に注入する。

- 2026-12-08 AC-06を追加し、固定seed・モデルSHA・期待値SHAを持つ全Pythonケースを中間ファイルなしで実装へ渡し、空生成・打切り・seedずれ・再生先欠落を拒否する。

- 2026-12-08 AC-01 規則変更なし：AC-06を反映し、全247受入条件のうち91件を有限状態モデル、156件を実装適合性として双方向に照合する。

- 2026-12-08 AC-01 規則変更なし：REQ-074の詳細化証跡を追加した結果を反映し、全246受入条件のうち91件を有限状態モデル、155件を実装適合性として双方向に照合する。

- 2026-12-08 形式ケースの再生証跡を照合するテストで、実行したアサーションの記録を必須にする。

- 2026-12-01 要件方針の変更時にQuintの構文木を比較できるよう、差分検査を比較元とQuintが揃うジョブで実行する。

- 2026-12-01 問い合わせ回答の競合・再送・列取得も必須の回復検査でモデルと実装を照合する。

- 2026-11-30 同一版・逐次・単一資源の失敗に偏っていた検証に、旧画面と新API、旧APIと移行済みDBの組合せを加える。

- 2026-11-26 要件・形式モデル・Python実装を同じPRで照合するために追加した。
- 2026-11-28 業務ルールと無関係な形式仕様の変更で検査を通過することを防ぐため、PR差分を照合する。
- 2026-11-28 変更した方針を、実装に再生する参照ケースの履歴と照合する。
- 2026-11-28 差分CIの計画にかかわらず、再生した形式ケースを要件別の証跡で確認するため。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 要件別の再生ケースを抽出するテストが参照する一覧関数名を統一した。
- 2026-12-01 形式検証を差分計画と並列に実行し、同じ実行の再生結果を必須判定と証跡に使うことを検査するため。
- 2026-12-01 障害時の検証から、比較元や固定版に対する切り戻し契約の実行が外れないようにした。
- 2026-12-04 形式ケースに対応する単体・結合の再生先を受入条件ごとに確認し、片側の欠落を検出する。
- 2026-12-04 要件から再生する形式ケースと通常の実装検証をそれぞれ集計する。
- 2026-12-06 AC-05 規則変更なし：復旧ケースの期待状態をPythonから直接取得し、切り戻しを含む全操作の観測値をQuintと照合するため。
- 2026-12-07 AC-01 規則変更なし：形式ケースの正本をJSONからPythonオブジェクトへ移し、同じ63ケースを再生するため。
- 2026-12-07 AC-01 規則変更なし：形式検証の用語索引をJSON読込からPython語彙正本の直接利用へ移すため。
- 2026-12-08 AC-01 規則変更なし：全245受入条件と64ケース・35領域・405状態を双方向に照合し、未接続・欠落・短い操作列を生成証跡で拒否する。
- 2026-12-07 規則変更なし：受入テスト「test_formal_requirement_coverage」がPython正本の受入条件・観測点を直接読み、形式ケースと実装の再生先を照合する。
- 2026-12-07 規則変更なし：運用実測の区分を品質目標に限定し、理由と実装検証先が必要なことを test_implementation_only_policy_requires_category_reason_and_test で確認する。
- 2026-12-07 AC-01 規則変更なし：Python要件と受入条件のID形式、出力先、空の検証先と観測点を正本の初期化時に検査する。
- 2026-12-07 AC-01・AC-02・AC-04 規則変更なし：形式ケース正本をテスト層外へ移し、生成・履歴差分・再生から直接参照するため。
- 2026-12-07 AC-01 規則変更なし：全245受入条件を有限モデルまたは実装適合性へ分類し、商品呼出の矛盾・未分類境界・空虚性・環境間干渉を独立Python参照規則で拒否する。
- 2026-12-07 AC-01 操作列の途中打切りや、変化と無関係な状態だけを読む再生テストを必須CIで拒否する。
- 2026-12-07 AC-01 規則変更なし：利用権・承認・ポータル認可の違反を具体的な入力と適用範囲に分け、確定違反と要件判断待ちを生成証跡で区別する。
- 2026-12-27 AC-08 規則変更なし：領域間の矛盾、承認、掲載と利用停止、別環境、期限到達を同じ状態で検査し、実行した検査式から不足を調べる。
- 2026-12-27 AC-08 規則変更なし：開発工程：有限の共通入力で複数の方針が許容する結果を交差し、矛盾、欠落、到達不能と他環境の干渉を区別する。
- 2026-12-27 AC-07 規則変更なし：開発工程：モデルと実装の共通の誤りを検出するため、独立した業務例と実測が混ざった試験を拒否する。
- 2026-12-27 AC-05 規則変更なし：二接続の操作段階を形式仕様と再生で照合し、SQLSTATE 40001の模擬を実際の競合と分ける。
- 2026-12-27 AC-05 規則変更なし：開発工程：競合の再生で接続別の応答、確定差分、監査・送信・認可・再試行の件数と実装の版を照合する。
- 2026-12-27 AC-05 規則変更なし：開発工程：切り戻し後の再配備、承認の再送と旧列廃止前の照合・退避および別領域への復元をQuintの操作列と照合する。
- 2026-12-27 AC-08 規則変更なし：開発工程：比較元のLean命題と型・遷移の同時改変や公開定理の脱落を拒否する。
- 2026-12-27 AC-08 規則変更なし：開発工程：管理者の解除条件で未対応の集合構文を識別し、古い変換結果を除外する。
- 2026-12-27 AC-08 規則変更なし：開発工程：対象SQL・DDL・変換器が違う証跡を無効にし、実DBの照合と定理の再検査の両方を求める。
- 2026-12-27 AC-08 規則変更なし：管理者・転送・申請版の一般定理を有限検査の集計から分け、再検査した命題と保証の限界を参照する。""",
    ),
    RequirementSource(
        path="dev-rules/開発者は、配備の資材を作るとき、固定した依存関係からLambdaのレイヤーを再生成できる.md",
        identifier="REQ-090",
        title="**開発者**は、**配備**の資材を作るとき、固定した依存関係からLambdaの**レイヤー**を再生成できる",
        background=r"""**レイヤー**を複数の関数が使う。""",
        purpose=r"""関数コードと依存ライブラリの配備差分を判別するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""ロックした依存関係からレイヤーを作る。同じ入力から再生成したZIPは同じハッシュになり、関数コードだけの変更では依存レイヤーは変わらない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_layer_rebuild_is_reproducible",
                            "test_backend_layer_changes_only_with_dependencies",
                        ),
                        r"""依存を固定して作ったレイヤーのZIP内容とハッシュを比較する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""Lambdaが使う依存宣言またはロック済みの依存が変わった場合、CIは各レイヤーのZIPに含まれるパッケージとバージョンを監査する。いずれかのレイヤーで指摘があれば検証は失敗する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_lambda_dependency_changes_select_the_audit",
                            "test_audits_all_packaged_lambda_dependencies",
                        ),
                        r"""開発工程：依存変更時の差分選択と、実配布物ごとの監査対象と成否を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""配布用ワーカーと実行時依存レイヤーだけを読み込んで、同梱ガイドからマニュアルの回答を生成できる。""",
                (
                    Observation(
                        "実装検証",
                        ("test_agent_imports_from_worker_deployment_package",),
                        r"""開発工程：独立したPythonプロセスでワーカーの読み込み元、回答種別、ガイドの識別子を確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/aws/test_model_packages.py::test_agent_imports_from_worker_deployment_package`

- 受入テスト `packages/tools/tests/test_ci_scope.py::test_lambda_dependency_changes_select_the_audit`
- 受入テスト `packages/tools/tests/test_required_delivery_operations.py::test_audits_all_packaged_lambda_dependencies`

- 受入テスト `packages/tools/tests/test_lambda_layer.py::test_layer_rebuild_is_reproducible`
- 受入テスト `packages/infra/tests/test_cdk_regression.py::test_backend_layer_changes_only_with_dependencies`

### 変更履歴

- 2026-12-08 ワーカーの配備パッケージ検査で、子プロセスの終了コードを明示的に照合して証跡に載せる。

- 2026-11-25 #17 の再現可能なレイヤー配布を受入条件にした。
- 2026-11-25 開発ツールとアーキテクチャテストをパッケージ構成に合わせて移設したため、受入テストの参照先を更新した。
- 2026-11-25 判定モデルも専用レイヤーで配布するため、用語にデータを含めた。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 Lambdaに配布する依存の更新を漏れなく監査するため、検査の対象と合格条件を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 配布物だけでエージェントを起動できることを検証した 7cf805d3 の実行条件を反映した。
- 2026-11-29 ハンドラー別に分けたバックエンド配布物の変更と、共有Layerの変更を区別して検証するため、受入テストの配布物パスを更新した。
- 2026-12-03 共通ログのwheelから同じレイヤーを再生成でき、ワーカーがそのレイヤーからログを読み込むことを検証する。
- 2026-12-23 CDK共通試験に空の互換下限を入力しても、依存だけでレイヤーが変わる条件を引き続き検証する。""",
    ),
    RequirementSource(
        path="リーダーは、プロジェクトで無人実行するとき、システム認証を発行できる.md",
        identifier="REQ-001",
        title="**リーダー**は、**プロジェクト**で無人実行するとき、**システム認証**を発行できる",
        background=r"""**システム認証**は定期処理で使う。""",
        purpose=r"""プロジェクトが管理するバッチを、人のログイン状態から独立して実行するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""プロジェクトの管理権限を持つメンバーが発行する。クライアント資格は固定の失効日を持たず、呼び出しに使うトークンは短期とする。資格の更新・失効で旧資格による利用を止める。""",
                (
                    Observation(
                        "実装検証",
                        ("test_project_leader_rotates_and_retires_system_credential",),
                        r"""業務画面：プロジェクトを管理するリーダーがシステム認証を発行し、指定した短期トークンで合成データを取得する。資格とトークンの期限は既存の実装・形式でも確認する。""",
                    ),
                    Observation(
                        "Quint",
                        ("exchange.exchangeTest",),
                        r"""利用者資格の有無とシークレット更新後の交換を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_issue_use_and_retire_credentials",),
                        r"""シークレット交換と旧資格の失効応答を実際の発行手順で確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""シークレット更新後は旧シークレットでの交換と旧トークンでの実行を拒否する。新しいシークレットで有効な範囲のトークンを取得できる。""",
                (
                    Observation(
                        "実装検証",
                        ("test_project_leader_rotates_and_retires_system_credential",),
                        r"""業務画面：シークレットを更新し、旧資格・旧トークンが受理されず、新しい資格で通常の呼び出しができることを合成データで確認する。""",
                    ),
                    Observation(
                        "Quint",
                        ("exchange.exchangeTest",),
                        r"""アプリ認証は本人資格を要求し、システム認証は本人資格なしで交換する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""同じ発行済み資格はシークレット更新後に再使用しても拒否される。""",
                (
                    Observation(
                        "実装検証",
                        ("test_project_leader_rotates_and_retires_system_credential",),
                        r"""業務画面：更新後と失効後で、すでに発行した資格・トークンが受理されないことを合成データで確認する。""",
                    ),
                    Observation(
                        "Quint",
                        ("credentials.rotatedTest",),
                        r"""同じ発行済み資格はシークレット更新後に再使用しても拒否される。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_client_tokens_reach_https",),
                        r"""シークレット交換と旧資格の失効応答を実際の発行手順で確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_system_credential_lifecycle.py::test_project_leader_rotates_and_retires_system_credential` / `system-issue-ready.png` / `system-credential-actions.png` / `system-credential-rotated.png` / `system-credential-retired.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_system_credential_lifecycle.py::test_leader_prepares_approved_system_credential_without_issuing` / `leader-system-before-issue.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_credentials_console.py::test_credentials_console` / `credentials.png`
- 受入テスト `tests/e2e/aws/test_credential_tokens.py::test_client_tokens_reach_https`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_exchange_contract`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_operation_policy`
- 受入テスト `packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials`　必須条件 `system-project`
- 公開操作 `portal/issue_api_credentials_post` → `packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials`""",
        rejected=r"""固定の失効日がないクライアント資格を業務APIのBearerとして送る方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01・AC-02・AC-03 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：システム認証で管理対象のプロジェクトと承認済みの利用環境を照合できるようにした。再取得後に対象のプロジェクトを確認してから認証方式を選ぶ。

- 2026-12-23 規則変更なし：test_project_leader_rotates_and_retires_system_credential と test_credentials_console の既存発行・更新・失効を維持し、秘密の表示と閉じ方を明示操作に合わせる。test_leader_prepares_approved_system_credential_without_issuing は承認済み環境を選択した発行前と、秘密を閉じた発行結果を照合する。

- 2026-12-23 AC-01 規則変更なし：test_leader_prepares_approved_system_credential_without_issuing で、同じ検証用利用権の最終承認後にシステム認証を設定し、発行前に戻る画面を3画面幅の明暗で照合する。

- 2026-12-20 AC-03 規則変更なし：担当プロジェクトのリーダーが狭幅・通常幅の明暗でクライアント認証情報と短期トークンの説明・期間を確認し、発行・更新・失効の同じ合成試験を行う。秘密表示中は失敗時も撮影せず、閉じてから証跡を残す。

- 2026-12-14 規則変更なし：共通の test_credentials_console で発行後の秘密を閉じ、390px幅でアプリの利用者・許可操作と有効期間を確認する。既存の発行・失効・認可の試験は維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01・AC-02・AC-03 規則変更なし：リーダーの発行、短期トークン、更新前後、失効をポータル画面と合成データで照合する。

- 2026-12-09 規則変更なし：対象商品の操作を一括照合し、発行可能な認証情報の範囲を維持する。

- 2026-12-07 規則変更なし：test_credentials_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-07 規則変更なし：共通試験test_credentials_consoleで秘密の表示が閉じたことを確認してから失効操作の画面例を取得する。

- 2026-11-25 afe1cbe で検証している資格更新の失効範囲を明記した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 発行操作に対応する認証方式の条件別の実行結果を証跡に求める。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 シークレット更新後に旧世代による再試行が拒否されることを検査する。交換に使った旧シークレットを同じ認証方式で再試行する場合を検査する。
- 2026-12-02 APIキーの名称に統一した発行・失効操作で、従来と同じ利用条件・トークン更新を検証する。
- 2026-12-02 画面用Cookieを持たない外部アプリがクライアント認証で商品を呼び出し、利用権取消後に拒否されることを検証する。
- 2026-12-02 試験で利用者本人の照会の成功を待ってから、認証情報の発行・更新・失効を操作する。
- 2026-12-04 受入テスト「credentials_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 認証情報の発行を専用画面から行い、中止後の再入力と発行後の一覧表示を受入テストで確認する。
- 2026-12-05 受入テスト「credentials_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-07 規則変更なし：test_exchange_contract、test_operation_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="リーダーは、利用申請の判断を委任されたとき、承認または却下を決定できる.md",
        identifier="REQ-002",
        title="**リーダー**は、**利用申請**の判断を委任されたとき、**承認**または**却下**を決定できる",
        background=r"""**リーダー**には担当範囲がある。""",
        purpose=r"""提供者が指定した部署の事情を知る人に申請判断を任せるため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""提供者が指定した申請元部署のリーダーに判断を委任する。委任を受けた本人の申請は判断できない。""",
                (
                    Observation(
                        "Quint",
                        ("review.orderedTest",),
                        r"""部署承認の前後で承認担当と呼び出しの可否が変わる。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_provider_policy_console",
                            "test_leader_reviews_first_delegated_stage",
                            "test_delegation_search_and_personal_isolation",
                        ),
                        r"""委任された部署と本人の所属は実際の名簿で確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""委任判断者は自分が途中承認した同じ申請の判断時点の申請者、利用目的、個人または所属全員の範囲、保存した理由と次段階を確認できる。記録は判断と同時に確定し、古い未記録情報や後の変更から推測しない。本人以外の判断履歴を追加で開示せず、最終承認前の利用開始を許可しない。""",
                (
                    Observation(
                        "Quint",
                        ("intermediatereview.reviewSnapshotTest",),
                        r"""判断と履歴の失敗・実確定・古い版での競合、本人だけの読取、最終承認前後を別々に再生する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_leader_reviews_first_delegated_stage",),
                        r"""同じ申請の途中承認と履歴を記録し、次担当への継続、他人の履歴拒否、最終承認後の状態を照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_quint_intermediate_review.py::test_intermediate_review_snapshot_history`
- 受入テスト `tests/e2e/browser/test_leader_review_scene.py::test_leader_reviews_first_delegated_stage` / `intermediate-review-receipt.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_leader_review_scene.py::test_leader_reviews_first_delegated_stage` / `delegated-review-before-confirmation.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_delegation_console.py::test_provider_policy_console` / `delegate.png`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_draft_keeps_settings_by_environment` / `environment-product-delegation.png`　必須条件 `mobile-dark` `mobile-light` `wide-dark` `wide-light`
- 受入テスト `packages/backend/tests/test_org_access.py::test_delegation_search_and_personal_isolation`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_ordered_history`""",
        rejected=r"""リーダーによる自己承認は採用しない。

### 変更履歴

- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：下書きと公開商品の「公開範囲」から判断を委任する部署を確認する。
- 2026-12-26 AC-01 規則変更なし：test_provider_policy_console の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-23 AC-02 追加：途中承認の判断時点の申請情報・次担当を保存して本人履歴を表示する。

- 2026-12-22 AC-01 規則変更なし：test_leader_reviews_first_delegated_stage で、委任先の判断前に同じ受付・承認範囲・目的・空の理由と保存済みの次担当を表示し、第1段階だけの承認では利用できず、提供者の最終承認後に同じ資格で利用できることを照合する。

- 2026-12-19 規則変更なし：商品の委任先と環境別の承認条件を別々の画面で読み戻す試験を追加した。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-07 規則変更なし：test_provider_policy_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 部署・提供者・申請者の審査順と役割を型で区別する。
- 2026-11-29 委任先の審査画面で承認・却下理由を入力し、確認後に却下する手順に合わせた。
- 2026-12-02 試験で委任先の却下に対する応答の成功と、その後の画面と権限を確かめる。
- 2026-12-04 受入テスト「provider_policy_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「provider_policy_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 確定ダイアログで選択された監査理由と、従来の操作経路を確認する。
- 2026-12-05 操作開始・判断前・完了の全画面を、役割・画面幅・コミットとともに受入テストで保存する。
- 2026-12-07 規則変更なし：test_ordered_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="リーダーは、担当するプロジェクトの呼び出しを調べるとき、配下のアクセスログを監査できる.md",
        identifier="REQ-003",
        title="**リーダー**は、担当する**プロジェクト**の呼び出しを調べるとき、配下の**アクセスログ**を監査できる",
        background=r"""部署やプロジェクトのリーダーは、メンバーから問い合わせを受けたとき、担当範囲で発生したAPI呼び出しを調べる。""",
        purpose=r"""利用者が自分の実行結果を確認する画面と、リーダーが組織の記録を調べる画面では、閲覧できる記録の範囲が異なる。""",
        conditions=(
            Policy(
                "AC-01",
                r"""アクセスログ画面には本人の呼び出しを表示する。監査履歴画面では、プロジェクトリーダーは担当プロジェクトの記録を、部署リーダーは呼び出し時点で担当部署の配下にあった課やプロジェクトの記録を確認できる。一覧、詳細、ダウンロードの取得時に現在のリーダー権限を確認する。担当を外れた利用者が詳細画面を再読み込みすると、閲覧を拒否する。""",
                (
                    Observation(
                        "Quint",
                        ("audit.personalLogTest",),
                        r"""本人画面では管理権限を持つ利用者にも他人の呼び出しを開示しない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_lead_access_audit", "test_department_audit_uses_hierarchy_at_call_time"),
                        r"""部署リーダーの本人画面、配下に限った監査一覧・出力、担当離任後の読み直しと過去の部署階層を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""監査画面では担当範囲と役割に応じて取得可能なログを制限する。""",
                (
                    Observation(
                        "Quint",
                        ("audit.auditLogTest",),
                        r"""監査画面では担当範囲と役割に応じて取得可能なログを制限する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_lead_access_audit",
                            "test_access_log_scopes",
                            "test_department_audit_uses_hierarchy_at_call_time",
                        ),
                        r"""ログの一覧・詳細・出力とリーダー解除後の読み戻しを確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_required_audit_scope.py::test_department_audit_uses_hierarchy_at_call_time`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_lead_access_audit` / `department-audit.png` / `personal-log-empty-for-leader.png` / `audit-detail-unavailable-after-handover.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_org_access.py::test_access_log_scopes`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_log_history`""",
        rejected=r"""同じプロジェクトに所属するだけで、ほかのメンバーの記録も読める方式は、担当外の呼び出しまで表示するため採用しない。

### 変更履歴

- 2026-12-29 AC-01・AC-02 規則変更なし：test_lead_access_audit で、監査履歴の期間を直接指定し、詳細条件で担当プロジェクトを選ぶ。検索後の期間と適用先も確認する。
- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：test_lead_access_audit の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-21 AC-01・AC-02 規則変更なし：test_lead_access_audit で担当の解除後に同じ条件の監査詳細とJSON Linesがともに取得できないことを確認する。

- 2026-12-21 AC-01 規則変更なし：担当リーダーが配下のバッチの成功を同じリクエストIDで監査一覧に見つけられることを、6表示の原画と赤枠で確認する。
- 2026-12-21 AC-02 規則変更なし：無人実行の結果を確認しても、担当外の記録は監査一覧に出さない。
- 2026-12-17 AC-01 規則変更なし：test_lead_access_audit で、担当リーダーが取得済みの記録を開いても従来の専用詳細だけが表示されることを確認する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 規則変更なし：本人と部署監査の画面を切り分け、対象外の呼び出しが出力に入らず、担当解除後は詳細を再表示できないことを確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。

- 2026-11-28 実際のHTTP操作で確定した行を照合する受入テストを登録した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 権限の異なる閲覧者が続けて監査ログを照会する場合を検査する。
- 2026-11-29 リーダー権限を外した後は監査詳細と一覧へのリンクを表示しないことを検証する。
- 2026-12-07 規則変更なし：test_log_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="リーダーは、担当する部署やプロジェクトの利用を制御するとき、APIの利用を停止または再開できる.md",
        identifier="REQ-004",
        title="**リーダー**は、担当する**部署**や**プロジェクト**の利用を制御するとき、**API**の利用を停止または再開できる",
        background=r"""組織やプロジェクトを単位に利用を一時停止する必要がある。""",
        purpose=r"""対象組織に属する利用をまとめて制御し、必要な時点で再開するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""担当部署・プロジェクトに対して停止・再開できるようにする。""",
                (
                    Observation(
                        "Quint",
                        ("entitlement.stopTest",),
                        r"""有効な利用権でも停止・公開範囲外・キー失効時は拒否する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_workspace_key_console",
                            "test_project_pause_and_resume_preserves_active_key",
                            "test_stop_scope_before_confirmation",
                        ),
                        r"""担当範囲の停止・再開を実際の所属と照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""新しい確認画面では、担当リーダーが対象部署・プロジェクトの停止を確定するときに、空白を除き1〜500文字の停止理由を入力する。停止していない状態から停止に変わるときにだけ、その操作と同じトランザクションで専用の記録を残す。理由なしの既存クライアントは引き続き使え、その理由は未記録とし、過去分も補わない。取消・処理失敗・再開・同じ状態の指定では新たな停止理由を残さない。理由を表示するのは、対象と停止イベントの識別子が専用記録と一致するときだけとする。直近の停止イベントに理由がなければ以前の理由を表示しない。理由を取得できるのは管理者・監査担当と現在その対象を管理するリーダーに限る。通常の監査、通知、通常ログとエクスポートには理由を出さない。従来の停止と再開の権限・効果は変えない。""",
                (
                    Observation(
                        "Quint",
                        ("stopreasons.stopReasonTest",),
                        r"""停止への遷移だけが専用記録を増やし、現在の役割と担当に応じて専用読取に限り理由を返すことを照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_limited_stop_reason",
                            "test_stop_reasons_follow_confirmed_transitions",
                            "test_stop_reason_is_never_in_standard_records",
                            "test_stop_reason_legacy_events_do_not_reuse_older_text",
                            "test_workspace_use_state",
                        ),
                        r"""停止確認の取消、理由の保存と未記録、対象別の限定取得および通常の記録への非露出を確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_stop_scope_preview.py::test_stop_scope_before_confirmation` / `org-before-stop-プロジェクト.png` / `org-before-stop-部署.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_stop_reasons.py::test_leader_stops_and_resumes_selected_project` / `project-before-stop.png` / `project-stop-confirmation.png` / `project-awaits-resume.png` / `project-resumed.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_workspace_key_console` / `stopped.png`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_entitlement_policy`
- 受入テスト `packages/backend/tests/test_required_usage_settings.py::test_project_pause_and_resume_preserves_active_key`
- 受入テスト `tests/e2e/browser/test_stop_reasons.py::test_limited_stop_reason` / `department-stop-reason.png`
- 受入テスト `packages/backend/tests/test_stop_reasons.py::test_stop_reasons_follow_confirmed_transitions`
- 受入テスト `packages/backend/tests/test_stop_reasons.py::test_stop_reason_is_never_in_standard_records`
- 受入テスト `packages/backend/tests/test_stop_reasons.py::test_stop_reason_legacy_events_do_not_reuse_older_text`
- 受入テスト `packages/backend/tests/test_quint_stop_reasons.py::test_stop_reason_history`
- 受入テスト `packages/frontend/tests/test_required_people_workspace.py::test_workspace_use_state`
- 公開操作 `portal/change_state_api_workspace_units__key__state_put` → `packages/backend/tests/test_stop_reasons.py::test_stop_reasons_follow_confirmed_transitions`
- 公開操作 `portal/stop_reason_api_audit_stop_reason_get` → `packages/backend/tests/test_stop_reasons.py::test_stop_reasons_follow_confirmed_transitions`""",
        rejected=r"""担当外の部署・プロジェクトまで変更する方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：共通の test_workspace_key_console で、部署の詳細から［メンバーを追加］を開く直前の操作も採取する。所属や権限の検証内容は従来どおり。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：「アクセス制御」で停止する範囲と理由を確認してから確定する手順を照合する。
- 2026-12-26 AC-01 規則変更なし：test_leader_stops_and_resumes_selected_project の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-23 規則変更なし：利用権のQuint再生で実モデルの環境指定なし認証情報を用い、従来の許可・拒否を同じ操作列で照合する。

- 2026-12-23 規則変更なし：対象に停止・再開を適用する際、個別の値公開設定の追加で停止理由と役割ごとの対象が変わらないことを test_stop_reasons_follow_confirmed_transitions で照合する。

- 2026-12-22 規則変更なし：共用の test_stop_scope_before_confirmation と test_limited_stop_reason を商品版の確認に追従させる。部署とプロジェクトの停止・再開の検証は変更しない。

- 2026-12-22 AC-01・02 規則変更なし：test_leader_stops_and_resumes_selected_project で担当プロジェクトの停止と理由保管を画面内で確認する。test_stop_scope_before_confirmation と test_limited_stop_reason は確認の変更に追従し、部署と商品版の範囲を維持する。

- 2026-12-22 AC-01・02 規則変更なし：test_leader_stops_and_resumes_selected_project で、担当プロジェクトの影響表示・確定停止・再開を3画面幅の明暗で照合し、別対象は変えず確定した停止にだけ理由を送ることを確認する。

- 2026-12-21 規則変更なし：既存受入テスト test_stop_scope_before_confirmation、test_workspace_key_console は停止の確定時に理由を入力し、これまでの検証対象と代表画像を維持する。

- 2026-12-21 AC-02 追加：確定した停止への遷移について理由を専用記録に保存し、現在の対象管理・監査資格に限り表示する。通常の監査と出力には理由を加えない。 停止時の入力・DB障害では例外の分類だけを診断に渡し、理由・原因オブジェクト・SQLパラメーターが通常ログへ出ないことを確認する。

- 2026-12-21 AC-01 規則変更なし：部署とプロジェクトの利用設定で停止前に呼び出しの影響範囲を示し、確認を取り消すと対象も別組織も変更しないことを確認する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-12 規則変更なし：幅390pxで保存ボタンの最小高さ48pxと左内側余白24pxを照合する条件を保ち、変異検査でどちらが失敗したかを区別するため、test_workspace_key_console の失敗メッセージに識別タグだけを追加した。

- 2026-12-07 規則変更なし：test_workspace_key_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 停止・範囲外・キー失効が重なる場合の判定を検査する。
- 2026-12-02 組織の管理者・リーダーの受入試験では発行済みの旧キーを用意し、統合した一覧で所有者と範囲を確認する。
- 2026-12-03 Quintの利用権ケースを共通の呼び出し認可境界で再生し、従来の許可・拒否を照合する。
- 2026-12-04 受入テスト「workspace_key_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「workspace_key_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_workspace_key_console の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-07 規則変更なし：test_entitlement_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="リーダーは、担当する部署を管理するとき、所属と利用状況を確認できる.md",
        identifier="REQ-005",
        title="**リーダー**は、担当する**部署**を管理するとき、**所属**と**利用状況**を確認できる",
        background=r"""担当者は部署とプロジェクトの両方を管理する場合がある。""",
        purpose=r"""管理対象のメンバーとAPIの利用状況を同じ範囲で確認するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""リーダーに、担当部署・プロジェクトの所属と利用状況を表示する。""",
                (
                    Observation(
                        "Quint",
                        ("membership.membershipTest",),
                        r"""所属付与、管理者への変更、解除後の本人の所属一覧を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_workspace_key_console",
                            "test_department_usage_preserves_assigned_roles_and_excludes_other_projects",
                        ),
                        r"""所属の一覧と利用集計値はDBと画面で確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_department_leader_switches_monitoring_scope",),
                        r"""担当の部署リーダーが部署一覧から自部署・配下部署・プロジェクトへ進み、所属と役割、呼び出し・エラー件数、内訳を明暗と狭幅・通常幅で照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""選択した担当部署と配下の階層、部署ごとの直接所属と本人の管理役割を、既存の組織情報で表示する。同じ担当範囲で得た1時間ごとの呼び出し・エラーをUTCで表示し、取得できない値は0件にしない。承認依頼は既存の対応可能なタスクに案内する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_department_leader_scope_and_utc_trend",
                            "test_department_trend_checks_complete_ordered_utc_hours",
                            "test_department_trend_distinguishes_unavailable_and_records",
                            "test_department_scope_counts_only_direct_known_members",
                            "test_department_trend_keeps_current_scope_when_read_fails",
                        ),
                        r"""表示のみ：既存の認可と実績記録は変更しない。担当リーダーの選択部署と配下を6表示で切り替え、別組織を混ぜず、直接所属とUTC実績の表示および承認依頼への導線を照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 公開操作 `portal/usage_api_workspace_units__key__usage_get` → `packages/backend/tests/test_required_directory_usage.py::test_department_usage_preserves_assigned_roles_and_excludes_other_projects`
- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_workspace_key_console` / `usage.png`
- 受入テスト `tests/e2e/browser/test_workspace_monitor_scope.py::test_department_leader_switches_monitoring_scope` / `lead-monitor-dept-before.png` / `lead-monitor-dept-membership.png` / `lead-monitor-dept-usage.png` / `lead-monitor-child-before.png` / `lead-monitor-child-membership.png` / `lead-monitor-child-usage.png` / `lead-finance-before.png` / `lead-finance-membership.png` / `lead-finance-usage.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_membership_history`
- 受入テスト `packages/backend/tests/test_required_directory_usage.py::test_department_usage_preserves_assigned_roles_and_excludes_other_projects`
- 受入テスト `packages/frontend/tests/test_department_trend.py::test_department_trend_checks_complete_ordered_utc_hours`
- 受入テスト `packages/frontend/tests/test_department_trend.py::test_department_trend_distinguishes_unavailable_and_records`
- 受入テスト `packages/frontend/tests/test_department_trend.py::test_department_scope_counts_only_direct_known_members`
- 受入テスト `packages/frontend/tests/test_department_trend.py::test_department_trend_keeps_current_scope_when_read_fails`
- 受入テスト `tests/e2e/browser/test_department_trend.py::test_department_leader_scope_and_utc_trend` / `department-scoped-utc-trend.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 公開操作 `portal/metrics_api_metrics_get` → `tests/e2e/browser/test_department_trend.py::test_department_leader_scope_and_utc_trend`""",
        rejected=r"""担当範囲を超えて全社のメンバーを管理する方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：共通の test_workspace_key_console で、部署の詳細から［メンバーを追加］を開く直前の操作も採取する。所属や権限の検証内容は従来どおり。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-02 規則変更なし：test_department_leader_scope_and_utc_trend の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-23 AC-02 条件追加：担当部署の階層と同じ範囲の時間帯別実績を並べ、直接所属・配下を含む実績・取得不可を区別する。既存の閲覧権限、集計規則、審査は変更しない。

- 2026-12-21 規則変更なし：既存受入テスト test_workspace_key_console は停止の確定時に理由を入力し、これまでの検証対象と代表画像を維持する。

- 2026-12-20 AC-01 規則変更なし：既存の部署一覧から担当部署、配下部署、プロジェクトを切り替えるリーダーの画面試験を登録し、所属・役割・実績を4表示の証跡に結び付ける。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-12 規則変更なし：幅390pxで保存ボタンの最小高さ48pxと左内側余白24pxを照合する条件を保ち、変異検査でどちらが失敗したかを区別するため、test_workspace_key_console の失敗メッセージに識別タグだけを追加した。

- 2026-12-07 規則変更なし：test_workspace_key_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-12-02 組織の管理者・リーダーの受入試験では発行済みの旧キーを用意し、統合した一覧で所有者と範囲を確認する。
- 2026-12-04 受入テスト「workspace_key_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「workspace_key_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_workspace_key_console の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-07 規則変更なし：test_membership_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-09 規則変更なし：外部名簿の接続先を共有したため、利用集計の試験は共有クライアントを差し替える。""",
    ),
    RequirementSource(
        path="利用者は、APIを一時的に呼び出すとき、短期Bearerを発行できる.md",
        identifier="REQ-006",
        title="**利用者**は、**API**を一時的に呼び出すとき、**短期Bearer**を発行できる",
        background=r"""**短期Bearer**は手動の検証にも使う。""",
        purpose=r"""利用のたびに長期間有効な資格を配布せずに済むようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""ポータルで有効期間と更新開始時刻を選ぶ。API Docsでも必要な時点で取得する。""",
                (
                    Observation(
                        "Quint",
                        ("credentials.lifetimeTest",),
                        r"""実行時点の最短の上限に達した瞬間から拒否する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_credentials_console", "test_issue_use_and_retire_credentials"),
                        r"""発行画面で指定した更新時刻を実際のトークンの応答と照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_credential_options_batch_approved_product_limits",),
                        r"""発行条件の取得で承認済み商品を増やし、商品別・全体の上限、閲覧範囲、DB照会数を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_project_with_no_approvals_can_see_empty_options",),
                        r"""未承認のプロジェクトに対し認証情報の候補と空の対象一覧を確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_required_credentials.py::test_project_with_no_approvals_can_see_empty_options`
- 公開操作 `portal/options_api_credentials_options_get` → `packages/backend/tests/test_required_credentials.py::test_project_with_no_approvals_can_see_empty_options`
- 受入テスト `packages/backend/tests/test_required_credentials.py::test_credential_options_batch_approved_product_limits`
- 受入テスト `tests/e2e/browser/test_credentials_console.py::test_credentials_console` / `credentials.png`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_operation_policy`
- 受入テスト `packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials`　必須条件 `bearer-all` `bearer-project`
- 公開操作 `portal/issue_api_credentials_post` → `packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials`""",
        rejected=r"""短期の呼び出し用に無期限のBearerを配る方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：発行前に短期Bearerの対象とトークンの時間軸を並べて確認できるようにした。

- 2026-12-23 規則変更なし：test_credentials_console は旧来の発行対象のまま、認証情報の秘密を明示操作で開閉する画面手順に合わせる。

- 2026-12-14 規則変更なし：共通の test_credentials_console で発行後の秘密を閉じ、390px幅でアプリの利用者・許可操作と有効期間を確認する。既存の発行・失効・認可の試験は維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-10 AC-01 規則変更なし：商品別と全体の有効期間上限を一括照会で算出し、承認済み商品が増えても照会回数と閲覧範囲を維持することを受入テストで確認する。

- 2026-12-09 規則変更なし：認証情報の選択肢を一括取得し、所属するプロジェクトによる絞り込みを照合する。

- 2026-12-07 規則変更なし：test_credentials_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-07 規則変更なし：共通試験test_credentials_consoleで秘密の表示が閉じたことを確認してから失効操作の画面例を取得する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 発行操作に対応する認証方式の条件別の実行結果を証跡に求める。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 シークレット更新後に旧世代による再試行が拒否されることを検査する。
- 2026-12-02 APIキーの名称に統一した発行・失効操作で、従来と同じ利用条件・トークン更新を検証する。
- 2026-12-02 試験で利用者本人の照会の成功を待ってから、認証情報の発行・更新・失効を操作する。
- 2026-12-04 受入テスト「credentials_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 認証情報の発行を専用画面から行い、中止後の再入力と発行後の一覧表示を受入テストで確認する。
- 2026-12-05 受入テスト「credentials_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-07 規則変更なし：test_operation_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-01 規則変更なし：未承認のプロジェクトに対し認証情報の候補と空の対象一覧を確認する。""",
    ),
    RequirementSource(
        path="利用者は、APIを呼び出すとき、承認済みの操作またはURLを指定して実行できる.md",
        identifier="REQ-007",
        title="**利用者**は、**API**を呼び出すとき、承認済みの操作または**URL**を指定して実行できる",
        background=r"""利用申請を承認された後、利用者は対象のプロジェクトと環境でAPIの応答を確認する。接続先の**URL**が分かる場合は直接指定できる。""",
        purpose=r"""OpenAPIの操作と本人の認証情報を使うことで、URLの組み立てやトークンの転記を省ける。""",
        conditions=(
            Policy(
                "AC-01",
                r"""「APIクライアント」で承認済みの商品を選ぶと、その時点のOpenAPIから操作と入力欄を表示する。実行時にゲートウェイが本人・環境・操作の権限を確認する。URLを直接指定する場合はブラウザーから送信し、利用者が入力したヘッダーと、継手APIの呼び出しURLに限り明示的に選んだAPIキーを使う。""",
                (
                    Observation(
                        "Quint",
                        ("grants.scopeTest",),
                        r"""商品・利用環境・利用プロジェクトが異なる場合に転送を拒否する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""利用者と認証情報で許可された操作の共通部分だけを実行できる。""",
                (
                    Observation(
                        "Quint",
                        ("credentials.operationsTest",),
                        r"""利用者と認証情報で許可された操作の共通部分だけを実行できる。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_openapi_key_console",),
                        r"""ブラウザーの直接送信時に使用するヘッダーとリダイレクトの扱いを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""URL直接指定でキーを選んでいないときはポータルの資格情報を送信せず、リダイレクトを拒否する。応答のHTTPステータスと本文を表示する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_manual_request_uses_only_entered_headers",
                            "test_manual_url_displays_http_response",
                        ),
                        r"""キー未選択で送信し、ステータスと本文の表示、ポータル認証の不送信、別URLに移らないことを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""商品のAPI仕様で承認済みの操作にパス値を入力して「この操作をAPIクライアントで試す」を選ぶと、同じ利用者・商品・仕様の更新版・操作・利用環境・プロジェクトの場合に限り、同じパス値を承認済みAPIの入力欄に一時表示する。移動だけでは実行・履歴保存せず、認証情報・クエリ・本文を渡さない。別画面への移動、再読み込みまたはセッション終了で一時入力を破棄する。実行は利用者が明示し、承認と認証の既存規則を適用する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_console_hands_off_path_without_sending",
                            "test_console_path_draft_needs_explicit_current_transfer",
                            "test_console_path_rejects_changed_subject_revision_and_scope",
                            "test_console_path_navigation_cleans_only_its_own_pending_state",
                            "test_console_path_loader_fails_closed_on_changed_navigation",
                            "test_api_docs_transfers_only_path_values_to_current_approved_context",
                        ),
                        r"""表示のみ：既存の認可・送信・履歴保存を変更しない。合成の同じ公開仕様のSKU・利用先・操作を未送信のまま一時表示し、URLと履歴に値がなく、範囲が違えば表示しないことを確認する。明示した一回だけ既存処理で送信する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_api_docs.py::test_openapi_key_console` / `console-oauth.png`
- 受入テスト `tests/e2e/browser/test_chapter07_console_path_handoff.py::test_console_hands_off_path_without_sending` / `console-path-handoff-before-send.png` / `approved-operation-before-expand.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/frontend/tests/test_console_path.py::test_console_path_draft_needs_explicit_current_transfer`
- 受入テスト `packages/frontend/tests/test_console_path.py::test_console_path_rejects_changed_subject_revision_and_scope`
- 受入テスト `packages/frontend/tests/test_console_path.py::test_console_path_does_not_carry_empty_or_unversioned_input`
- 受入テスト `packages/frontend/tests/test_console_path.py::test_console_path_navigation_cleans_only_its_own_pending_state`
- 受入テスト `packages/frontend/tests/test_console_path.py::test_console_path_loader_fails_closed_on_changed_navigation`
- 受入テスト `packages/frontend/tests/test_required_product_trial.py::test_api_docs_transfers_only_path_values_to_current_approved_context`
- 受入テスト `tests/e2e/browser/test_api_docs.py::test_openapi_key_console` / `console-url.png`
- 受入テスト `tests/e2e/browser/test_manual_http_response.py::test_manual_url_displays_http_response` / `manual-http-response.png` / `manual-http-redirect.png`
- 受入テスト `packages/frontend/tests/test_api_client.py::test_manual_request_uses_only_entered_headers`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_grant_history`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_operation_policy`
- 受入テスト `packages/frontend/tests/test_required_product_views.py::test_console_shows_approved_operations_and_manual_url`""",
        rejected=r"""入力した任意のURLにポータルのトークンを自動送信すると、利用者の認証情報が別のサービスに渡ってしまう。

### 変更履歴

- 2026-12-28 AC-04 規則変更なし：test_console_hands_off_path_without_sending で、APIクライアントへ移動するボタンと移動後の未送信の入力を同じ試験から順に示す。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：APIクライアントで承認済みの操作、URLの直接指定、実行履歴を切り替える入口をそろえた。

- 2026-12-22 規則変更なし：承認済みの商品仕様で操作を初めに閉じ、既存の画面操作試験では対象操作を明示的に展開する。実行権限・送信契約は変更しない。

- 2026-12-23 AC-04 条件追加：API仕様とクライアントで同じパス値を入れ直さないよう一時引継ぎを追加する。既存の承認・認証・送信・履歴保存は変更しない。

- 2026-12-21 AC-01 規則変更なし：既存のブラウザー受入で直接入力と明示的な再実行の画面・実応答を3画面幅の明暗で照合する。
- 2026-12-14 AC-01 規則変更なし：承認済みの操作を履歴から復元し、明示して送信した一回だけ合成の接続先で受け取ることを検証する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。

- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01 規則変更なし：承認済み商品を選ぶ操作と、ポータル呼び出しURLで明示的にキーを選ぶ操作を既存の実画面試験に結び付ける。
- 2026-12-23 AC-02 規則変更なし：URL直接入力の応答を組み立てる箇所に変異の対象を合わせる。HTTPステータスなどを残したまま本文だけを外すと、既存の受入試験で検出する。

- 2026-12-11 AC-02 規則変更なし：キーを選ばないURL直接入力を画面で操作し、応答本文とHTTPステータス、別URLへの案内を追わないことをガイドと照合する。
- 2026-12-08 操作指定の試験と同じ利用権モデルに転送前の取消競合を追加する。

- 2026-11-25 #34 の直接送信で使う資格情報の範囲を明記した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。

- 2026-11-28 URL直接指定でも本人が選択したAPIキーを利用できるようにした。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 シークレット更新後に旧世代による再試行が拒否されることを検査する。商品・プロジェクト・環境と取消履歴を独立して照合する。
- 2026-11-30 仕様から引き継いだ操作・環境と履歴からの入力復元をブラウザーで検証する。
- 2026-12-01 共通の受入テストで、API詳細から呼び出す前に本文入力例・履歴保存・実行の配置を確認するようにした。
- 2026-12-01 定義の入力例からパス・クエリ・本文を転記した認証付きの呼び出しを確認する。
- 2026-12-02 共通の受入テストで、実行履歴から戻った際のお気に入り操作と商品リンクの間隔を確認する。
- 2026-12-02 共通の実行画面を使う受入テストで、curlコピーの完了表示と業務操作履歴ボタンとの間隔を確認する。
- 2026-12-05 規則変更なし：同じ受入テストで、実際の呼び出しに進む前に模擬応答と送信・利用記録が0件であることを照合した。
- 2026-12-05 公開商品の画面からPython SDKを取得し、公開版と操作を照合する。
- 2026-12-05 承認済みAPIと直接入力の切替、送信前の宛先と失効後の拒否を確認する。
- 2026-12-05 受入テスト「test_openapi_key_console」を更新し、商品詳細の利用状態と対象を表示し、承認済みの環境とプロジェクトをAPIクライアントに引き継ぐ。
- 2026-12-07 規則変更なし：test_grant_history、test_operation_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="利用者は、APIを探すとき、商品タグで絞り込むことができる.md",
        identifier="REQ-008",
        title="**利用者**は、**API**を探すとき、**商品タグ**で絞り込むことができる",
        background=r"""**商品タグ**を使って、複数の提供元にまたがる商品を用途別に探したい。""",
        purpose=r"""例えば棚卸に使えるAPIを探すとき、商品名や操作名を覚えていなくても候補を選べるようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""提供者は登録・編集時に複数のタグを入力できる。カタログと提供一覧には、閲覧できる検索結果のタグを候補として表示する。タグを選ぶと、キーワードと提供環境の条件も満たす完全一致の商品だけを表示する。""",
                (
                    Observation(
                        "Quint",
                        ("portalaccess.providerTest",),
                        r"""提供者が登録・編集画面と保存前のプレビューを利用できる。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_catalog_tag_selection",
                            "test_publish_and_apply_from_product_page",
                            "test_catalog_demo_search_tags_comparison",
                        ),
                        r"""表示のみ：商品メタデータを保存し、選んだタグと一致する一覧・候補・件数をAPI応答と画面で確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""提供者がタグを入力しなかった商品は、最終承認時に商品名・説明・OpenAPIと分類辞書の説明を照合して複数のタグを付ける。該当がなければ空欄にする。自動タグは再公開時に再分類し、手動指定は保持する。管理者は属性一覧でタグ名と代表語を版管理し、公開済み商品の検索結果は次の公開まで維持する。""",
                (
                    Observation(
                        "Quint",
                        ("producttags.classifyTest",),
                        r"""最終承認・辞書更新・再公開・手動修正を経たタグと検索件数をAPIで照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_catalog_reclassifies_only_on_publication",),
                        r"""分類辞書を属性一覧で保存し、再公開までは旧タグ、再公開後に新しい自動タグで同じ商品を見つけられることを確認する。手入力のタグは維持し、分類に合わない商品には付けない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_classification_metadata",),
                        r"""分類辞書の更新権限と古い版による変更の拒否を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""提供者はタグ名や代表語で候補を探し、候補の選択や入力の確定でタグを追加し、個別に削除できる。管理者は新しい手動タグを辞書の語に限定できる。既定では未登録タグを許可し、設定を変更しても商品の既存タグを保持する。""",
                (
                    Observation(
                        "Quint",
                        ("producttags.restrictTest",),
                        r"""制限を有効にした後の追加拒否と既存商品のタグを照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_publish_and_apply_from_product_page",),
                        r"""表示のみ：代表語による候補とタグの個別追加・削除を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""提供者は登録・編集の途中で「入力内容からタグを自動入力」を押すと、入力済みのAPI名・用途と説明・OpenAPIから公開時と同じ辞書・規則で分類したタグを確認できる。既存のタグと入力途中の語を保持し、未選択の候補だけを上限まで追加する。提供者は保存前に不要な候補を削除でき、ボタン操作だけでは商品を保存しない。""",
                (
                    Observation(
                        "Quint",
                        ("producttags.previewTest",),
                        r"""下書きと公開済み商品で現時点の辞書を使って候補を取得しても、保存済みの版とタグを維持する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_publish_and_apply_from_product_page",),
                        r"""業務画面：提供ガイドから商品登録を開き、既存タグを残して自動候補を追加し、再実行で追加がなく、保存前に不要な候補を削除できることを確認する。保存の副作用はQuintの照合を維持する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_tag_preview",),
                        r"""登録前のタグ候補の作成権限とカタログが変わらないことを確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_catalog_demo_scenes.py::test_catalog_demo_search_tags_comparison` / `catalog-demo-compared.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_unit`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_integration`

- 受入テスト `packages/backend/tests/test_catalog_tags.py::test_tag_preview`
- 公開操作 `portal/previewTags` → `packages/backend/tests/test_catalog_tags.py::test_tag_preview`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_publish_and_apply_from_product_page` / `tag-preview.png`


- 受入テスト `packages/backend/tests/test_quint_product_tags.py::test_publication_tag_search`
- 受入テスト `tests/e2e/browser/test_catalog_reclassification.py::test_catalog_reclassifies_only_on_publication` / `classification-dictionary-saved.png` / `classification-before-republish.png` / `classification-after-republish.png`
- 受入テスト `packages/backend/tests/test_catalog_tags.py::test_classification_metadata`
- 公開操作 `portal/workspace_api_workspace_get` → `packages/backend/tests/test_catalog_tags.py::test_classification_metadata`
- 公開操作 `portal/save_asset_tags_api_workspace_product_tags_put` → `packages/backend/tests/test_catalog_tags.py::test_classification_metadata`


- 受入テスト `packages/backend/tests/test_catalog_tags.py::test_catalog_tag_selection`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_publish_and_apply_from_product_page` / `tag-filter.png`

- 受入テスト `packages/backend/tests/test_required_credentials.py::test_legacy_credential_inventory_and_independent_revocation`
- 受入テスト `packages/backend/tests/test_chat_api.py::test_async_chat_resolves_public_product_through_worker`
- 受入テスト `packages/backend/tests/test_http_contract.py::test_health_config_and_suspension`
- 公開操作 `portal/catalog` → `packages/backend/tests/test_catalog_tags.py::test_catalog_tag_selection`
- 公開操作 `portal/catalogPage` → `packages/backend/tests/test_catalog_tags.py::test_catalog_tag_selection`
- 公開操作 `portal/detail` → `packages/backend/tests/test_catalog_tags.py::test_catalog_tag_selection`
- 公開操作 `portal/edit_api_apis__key__put` → `packages/backend/tests/test_catalog_tags.py::test_catalog_tag_selection`
- 公開操作 `portal/publish` → `packages/backend/tests/test_catalog_tags.py::test_catalog_tag_selection`
- 公開操作 `portal/register` → `packages/backend/tests/test_catalog_tags.py::test_catalog_tag_selection`
- 公開操作 `portal/decide_publication_api_apis__key__publication_decisions_post` → `packages/backend/tests/test_catalog_tags.py::test_catalog_tag_selection`
- 公開操作 `portal/publication_requests_api_publication_requests_get` → `tests/e2e/browser/test_product_publication.py::test_publish_and_apply_from_product_page`
- 公開操作 `portal/key_assets_api_key_assets_get` → `packages/backend/tests/test_required_credentials.py::test_legacy_credential_inventory_and_independent_revocation`
- 公開操作 `portal/chat_result_api_chat_get` → `packages/backend/tests/test_chat_api.py::test_async_chat_resolves_public_product_through_worker`
- 公開操作 `portal/set_suspension` → `packages/backend/tests/test_http_contract.py::test_health_config_and_suspension`

### 変更履歴

- 2026-12-29 AC-01・AC-02・AC-03・AC-04 規則変更なし：test_catalog_demo_search_tags_comparison、test_catalog_reclassifies_only_on_publication、test_publish_and_apply_from_product_page で、公開後のタグと再分類を一覧のタグ欄から直接確認し、絞り込みの解除操作を確かめる。
- 2026-12-28 AC-01・AC-03・AC-04 規則変更なし：test_publish_and_apply_from_product_page で、［提供するAPI］で［APIを登録］を待ち、利用申請の例は一覧のAPI名を選ぶ前に採取する。詳細でのレスポンス表示も引き続き照合する。
- 2026-12-28 AC-01 規則変更なし：共通の認可モデルにログイン後の動画取得を追加した。portalaccess.providerTest で従来の操作権限を照合する。
- 2026-12-28 規則変更なし：商品ページから本番を申請する共通試験で、撮影時に自動承認後の対象と「利用中」の行を対応付ける。
- 2026-12-26 AC-01 規則変更なし：カタログではタグと環境の条件を並べ、タグの比較と再検索を同じ一覧で行えるようにした。

- 2026-12-21 AC-01 規則変更なし：第2編9・13秒のタグの完全一致と、絞った二件の提供環境・利用状態を同じ実画面で確認する。

- 2026-12-21 規則変更なし：共有の portalaccess に組織集計と移管・廃止の管理者専用の読み取りを登録し、この要件で扱う従来の許可範囲は変えない。

- 2026-12-21 規則変更なし：共有の portalaccess に停止理由の専用監査入口を登録し、この要件の許可範囲は維持する。

- 2026-12-20 規則変更なし：共通認可の経路一覧に本人の有効な利用権を集計する読み取りAPIを登録する。既存の許可条件は変えない。

- 2026-12-18 AC-01 規則変更なし：関連する受入テストで、タスクボードの承認前確認を経て既存の審査・保存・表示の結果を照合する。
- 2026-12-27 AC-04 規則変更なし：登録前のタグ候補の作成権限とカタログが変わらないことを確認する。
- 2026-12-27 AC-02 規則変更なし：分類辞書の更新権限と古い版による変更の拒否を照合する。
- 2026-12-27 AC-01 規則変更なし：共有する権限判定の応答コードの検査式に識別子を付け、公開審査の判定の取り違えを区別する。""",
        rejected=r"""OpenAPIの操作タグを商品分類に流用すると、提供者が商品を分類するために操作仕様を書き換える必要があるため採用しない。

### 変更履歴

- 2026-12-23 規則変更なし：提供元への明示共有問い合わせの2画面と7操作を共有認可モデル portalaccess に登録する。管理者のみ割当を行い、他の既存経路の許可範囲は変更しない。

- 2026-12-14 規則変更なし：test_publish_and_apply_from_product_page の申請前の仕様確認を第04編の撮影と共通化し、応答仕様と実行不可の検査を維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-02 規則変更なし：実画面で分類辞書の保存と再公開前後のタグ検索を照合する。
- 2026-12-10 AC-04 規則変更なし：試験が観測する範囲を明記し、既存の業務画面の追試を受入条件に結び付ける。
- 2026-12-09 規則変更なし：認証に使える商品の取得を共通化し、利用者から見える商品を照合する。

- 2026-12-07 規則変更なし：test_publish_and_apply_from_product_page でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-02 保存前の確認に合わせ、接続先・承認条件の展開と編集内容の確認を通る受入手順に更新した。

- 2026-11-28 提供者が付けた分類名から業務に合うAPIを選べるようにした。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 商品タグの取得関数名を統一し、カタログの両方の検索操作で同じ絞り込みを確認する。
- 2026-11-29 商品登録から公開・利用申請に進む受入試験で、必須を明示したAPI識別名の入力欄を指定する。
- 2026-12-01 商品を検索するチャットの受入試験で、受付時の認証セッションが検索ワーカーに引き継がれることを照合する。
- 2026-12-01 分類辞書を管理し、公開時に商品内容から複数の業務タグを付けられるようにした。
- 2026-12-01 非同期の商品検索から元の質問を集計できることを検証し、受付とワーカーの版間互換性を維持する。
- 2026-12-02 商品公開の受入テストでは、定義ファイルのタイトルが必須のAPI名欄に反映されたことを確認して公開申請する。
- 2026-12-02 分類辞書で入力候補を案内し、管理者が商品の新しい手動タグを制限できるようにした。
- 2026-12-02 商品を登録する前に分類結果を確認し、タグを調整できるようにした。
- 2026-12-03 権限判定をCedarの共通境界に移し、この要件の公開操作と受入結果を照合する。
- 2026-12-04 AC-01 認可の要件から生成した同じ判定を単体と結合で再生する。
- 2026-12-04 受入テスト「publish_and_apply_from_product_page」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 月間p95の取得を認証済み利用者の経路に追加し、共有する認可モデルの portalaccess.providerTest で権限境界を照合する。
- 2026-12-05 商品の共有送信枠の参照・設定を提供元の経路に追加し、portalaccess.providerTest の許可範囲を照合する。
- 2026-12-05 作成専用画面に対応する認可対象を追加し、既存の利用者と管理者の権限で検証する。
- 2026-12-05 受入テスト「publish_and_apply_from_product_page」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 共有する認可モデルにチャットと管理対象者の詳細を追加し、この要件の許可範囲を再確認した。
- 2026-12-05 旧版の提供終了操作を提供者の担当範囲に追加し、対象環境・終了日時・移行先の入力を形式モデルで確認する。
- 2026-12-07 規則変更なし：test_portal_permissions_integration、test_portal_permissions_unit、test_publication_tag_search が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="利用者は、API操作を試すとき、API Docsから呼び出しできる.md",
        identifier="REQ-009",
        title="**利用者**は、**API操作**を試すとき、**API Docs**から呼び出しできる",
        background=r"""**API Docs**には環境と認証情報の選択肢がある。""",
        purpose=r"""仕様と実際の応答を同じ画面で照合するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""許可された環境・キー・操作を選び、応答コード、本文、リクエストIDを確認できるようにする。承認済みの利用権があり、使える認証情報がまだない場合は、操作の実行時にその商品専用の個人認証情報を発行する。API Docsでは既存または発行した認証情報を使ってOAuthトークン交換を行い、短期トークンで呼び出す。サーバー側でも同じ利用権を検証し、利用者のログイントークンだけでの転送は拒否する。""",
                (
                    Observation(
                        "Quint",
                        ("entitlement.principalTest",),
                        r"""本人に限定した権利は別人・共有キー・システムから使えない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_trial_uses_approved_environments_and_reuses_personal_credential",),
                        r"""実際の画面・トークン交換のエラー形式・利用申請への導線を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""操作の仕様と実行欄を横に並べ、狭い画面では縦に並べる。本文の入力例、端末への履歴保存、実行ボタンは本文欄の左端にそろえて別々の行に置き、保存の説明が折り返しても間隔を保つ。OpenAPI定義をYAMLでダウンロードできる。入力例のボタンは定義に記載した値を実行欄に転記する。利用申請は専用画面で行う。入力欄には必須・任意を示し、送信中は実行中の文言を表示し、その右にボタンの文字と同じ色の砂時計を添える。実行後はURLと本文を反映したcurlコマンドをコピーできる。コピーと業務操作履歴のボタンは折り返し時も16pxの間隔を保ち、コピー成功時は完了の文言の先頭にチェックマークを表示する。認証トークンはシェル変数で参照する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_openapi_key_console", "test_wrapped_history_label_keeps_action_rows"),
                        r"""表示のみ：実行欄の各操作の座標と、狭い幅で説明が折り返したときの配置を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_busy_icon_follows_button_color", "test_api_docs_runs_and_copies_curl"),
                        r"""実際の画面・トークン交換のエラー形式・利用申請への導線を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""リクエスト本文、レスポンス、データモデルの各スキーマを整形したJSONで表示する。ライト・ダークの両テーマでキー、文字列、数値、真偽値、nullを色分けし、コピー時も元の字下げと内容を保つ。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_schema_block_preserves_json_tokens",
                            "test_schema_colors_and_native_copy",
                        ),
                        r"""表示のみ：リクエスト、レスポンス、モデルそれぞれの5種類の色と両テーマの切替を照合し、ドラッグとブラウザーのコピー後に元のJSONを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""トークン交換で未対応の方式を指定した場合はHTTP 400と `unsupported_grant_type`、トークン種別が不正な場合はHTTP 400と `invalid_request` を返す。利用者は応答の `error_description` で入力のどこを見直すか確認できる。""",
                (
                    Observation(
                        "実装検証",
                        ("test_oauth_exchange_form_accepts_only_documented_token_types",),
                        r"""実際の画面・トークン交換のエラー形式・利用申請への導線を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_api_docs_shows_exchange_error_description",),
                        r"""業務画面：短期認証で実行する通常の操作に対し、二つのHTTP 400応答を合成し、理由を表示して業務APIを呼ばず、正常に戻ると呼び出せることを確かめる。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""公開済みで閲覧できるAPIの操作では、模擬実行を開くと、ステータスとメディア形式に対応する仕様の応答例を確認できる。更新系の操作も画面内で完結し、呼び出し件数は増えない。例や本文の定義がない場合は理由を表示する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_openapi_key_console", "test_mock_responses_require_publication"),
                        r"""表示のみ：模擬応答、操作の公開条件、上流送信と実利用記録が0件であることを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-06",
                r"""閲覧できる公開商品から、公開版番号と操作を含むPython SDKを取得できる。利用者は接続先ポータル、環境、プロジェクト、短期Bearerを実行時に指定する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_generated_product_client", "test_openapi_key_console"),
                        r"""表示のみ：公開仕様のダウンロード形式を検証し、生成物も同じ利用権判定を通ることを実測する。""",
                    ),
                ),
            ),
            Policy(
                "AC-07",
                r"""承認済み操作の実行結果では、実際の送信開始から応答本文の読み取り完了までの所要時間をブラウザーで計測して表示する。認証情報の取得は計測に含めない。成功とHTTPの失敗は区別し、応答がない場合に所要時間を作らない。""",
                (
                    Observation(
                        "実装検証",
                        ("test_approved_api_measures_response_body",),
                        r"""表示のみ：許可やHTTP応答の判定は変えず、ブラウザーの時計と本文読取の遅延を含む表示を合成応答で検証し、応答がない場合は所要時間を表示しないことを照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_approved_console_denial_replaces_previous_success",),
                        r"""表示のみ：承認済みクライアントで同じ操作を再実行し、合成の拒否を直前の成功とは区別して表示し、本文とリクエストIDが今回の応答に切り替わることを照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/frontend/tests/test_required_product_views.py::test_mock_responses_require_publication`
- 受入テスト `packages/backend/tests/test_product_sdk.py::test_generated_product_client`

- 受入テスト `tests/e2e/browser/test_api_docs.py::test_wrapped_history_label_keeps_action_rows` / `console-actions-wrapped.png`

- 受入テスト `tests/e2e/browser/test_busy_icon.py::test_busy_icon_follows_button_color` / `busy-primary-dark.png`

- 受入テスト `packages/frontend/tests/test_components.py::test_schema_block_preserves_json_tokens`
- 受入テスト `tests/e2e/browser/test_api_docs.py::test_schema_colors_and_native_copy` / `schema-light.png` / `schema-dark.png`
- 受入テスト `tests/e2e/browser/test_api_docs.py::test_openapi_key_console` / `specification.png` / `console-actions-desktop.png` / `console-actions-mobile.png`

- 受入テスト `tests/e2e/browser/test_exchange_error_guidance.py::test_api_docs_shows_exchange_error_description` / `exchange-mode-warning.png` / `exchange-token-warning.png` / `exchange-retry-success.png`
- 受入テスト `packages/backend/tests/test_required_credentials.py::test_oauth_exchange_form_accepts_only_documented_token_types`

- 受入テスト `packages/frontend/tests/test_required_product_trial.py::test_api_docs_runs_and_copies_curl`
- 受入テスト `tests/e2e/browser/test_approved_first_call.py::test_first_approved_call_reads_response_and_trace` / `first-use-prompt.png` / `first-use-response.png`
- 受入テスト `tests/e2e/browser/test_approved_response_time.py::test_approved_api_measures_response_body` / `response-time-ok.png` / `response-time-upstream-error.png`
- 受入テスト `tests/e2e/browser/test_approved_console_denial.py::test_approved_console_denial_replaces_previous_success` / `approved-console-denial-before.png` / `approved-console-denial-after.png`

- 受入テスト `tests/e2e/browser/test_api_docs.py::test_openapi_key_console` / `busy-hourglass.png`
- 受入テスト `tests/e2e/browser/test_api_docs.py::test_openapi_key_console` / `response.png` / `curl-copied.png`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_entitlement_policy`
- 受入テスト `packages/frontend/tests/test_api_client.py::test_trial_uses_approved_environments_and_reuses_personal_credential`""",
        rejected=r"""画面での操作選択だけで認可を完了する方法は採用しない。

### 変更履歴

- 2026-12-28 AC-02・AC-03・AC-04・AC-05・AC-06・AC-07 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-04 規則変更なし：仕様で選んだ操作から、承認済みのAPIクライアントへ移る入口を確認する。

- 2026-12-23 規則変更なし：利用権のQuint再生で実モデルの環境指定なし認証情報を用い、従来の許可・拒否を同じ操作列で照合する。

- 2026-12-22 規則変更なし：承認済みの商品仕様で操作を初めに閉じ、既存の画面操作試験では対象操作を明示的に展開する。実行権限・送信契約は変更しない。

- 2026-12-21 AC-02 規則変更なし：既存のブラウザー受入で公開仕様の入力例の反映、実行結果・リクエストIDの表示を3画面幅の明暗で照合する。
- 2026-12-17 AC-07 規則変更なし：承認済みクライアントで直前の成功表示が同じ操作への拒否応答に置き換わることを明暗・2幅で確認する。
- 2026-12-17 AC-07 呼び出し結果の表示に、ブラウザーから送信して本文を読み取るまでの所要時間を追加する。
- 2026-12-14 AC-02 規則変更なし：API仕様から実行を引き継ぐ共通の試験に、同じ入力を履歴から復元した場合の再実行と結果の照合を追加する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。

- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-12 AC-02 規則変更なし：業務デモの明暗配色で、API実行ボタンの処理中と無効を区別し、待機アイコンは操作ラベルと同じ色にする。
- 2026-12-11 AC-04 規則変更なし：交換の400応答の理由を画面で読み、失敗時に業務APIを呼ばないことと正常な応答での再試行を照合する。

- 2026-12-11 AC-01 規則変更なし：承認済みの商品を初めて呼び出し、商品専用の発行、短期認証による実行、表示した本文と照合IDを実ブラウザーで確認する。
- 2026-12-11 AC-03 規則変更なし：本文・応答・モデルを両テーマで読み、色の違い、ドラッグによる選択、ブラウザーがコピーしたJSONを照合する。
- 2026-11-25 OAuth交換に失敗した際の入力修正に必要な応答と、操作実行の受入テストを明記した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。

- 2026-11-28 APIカタログでスキーマの項目名と値を読み分けられるようにした。
- 2026-11-28 ライト・ダーク両方の配色に合わせるため、待機中の砂時計をボタンの文字と同じ色の線画に統一した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 停止・範囲外・キー失効が重なる場合の判定を検査する。
- 2026-11-29 待機表示を検証した #74 の各配色で、実測したボタンとアイコンの色および待機中の画像を追跡する。
- 2026-11-30 仕様から引き継いだ操作・環境と履歴からの入力復元をブラウザーで検証する。
- 2026-12-01 AC-02 規則変更なし：履歴保存の説明による実行ボタンの位置ずれを画面幅ごとに検出する。
- 2026-12-01 AC-02 定義のダウンロード形式をYAMLに統一し、登録済みの例を転記して呼び出す操作を検証する。
- 2026-12-02 共通の受入テストで、実行履歴から戻った際のお気に入り操作と商品リンクの間隔を確認する。
- 2026-12-02 AC-02 規則変更なし：実行後の操作を押し分けやすくし、コピー完了を見分けられるようにした。
- 2026-12-02 AC-02 規則変更なし：入力例を使うボタンとAPIを実行するボタンに異なる配色を割り当て、待機中も各操作の色を保つことを検査する。
- 2026-12-03 Quintの利用権ケースを共通の呼び出し認可境界で再生し、従来の許可・拒否を照合する。
- 2026-12-04 操作列の折り返しを、分類配下に移したスタイルシートで確認する。
- 2026-12-05 AC-05 公開済みの応答例を実環境に送信せず確認できるようにした。
- 2026-12-05 公開商品の画面からPython SDKを取得し、公開版と操作を照合する。
- 2026-12-05 承認済みAPIと直接入力の切替、送信前の宛先と失効後の拒否を確認する。
- 2026-12-05 受入テスト「test_openapi_key_console」を更新し、商品詳細の利用状態と対象を表示し、承認済みの環境とプロジェクトをAPIクライアントに引き継ぐ。
- 2026-12-07 規則変更なし：test_entitlement_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="利用者は、URLを直接指定するとき、利用できるAPIキーを選択して呼び出すことができる.md",
        identifier="REQ-010",
        title="**利用者**は、**URL**を直接指定するとき、利用できる**APIキー**を選択して呼び出すことができる",
        background=r"""APIクライアントの「URLを直接指定」で、利用者は接続先の認証用ヘッダーを手入力していた。""",
        purpose=r"""発行済みのAPIキーを選んで呼び出せるようにし、秘密値の転記を省く。""",
        conditions=(
            Policy(
                "AC-01",
                r"""利用者は本人の有効な個人キーや利用可能な共有キーを名前とプロジェクトで選べる。従来方式では本人のログイントークンとキーIDを使い、短期Bearer・アプリ・システム認証では選択した認証情報を短期トークンに交換する。送信時の利用権と失効状態はゲートウェイが検査する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_manual_key_eligibility",
                            "test_openapi_key_console",
                            "test_chapter07_manual_production_stock_result",
                        ),
                        r"""本人が選べる候補と、キーの選択から応答・失効後の拒否までを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""キーは初期状態では未選択とする。選択中は本人が開いているポータルの呼び出しURLにだけ認証を付ける。外部URLや手入力した認証ヘッダーとの重複は送信前に知らせる。""",
                (
                    Observation(
                        "実装検証",
                        ("test_manual_key_checks_destination_before_exchange",),
                        r"""ブラウザーの送信先とヘッダーの検査を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_manual_key_warns_before_sending",),
                        r"""業務画面：初期状態を確認し、選択したキーでポータル外のURLや認証の重複を送信前に知らせ、入力を直すとポータルの応答を表示する。ローカルの合成データのみを使う。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_api_docs.py::test_chapter07_manual_production_stock_result` / `manual-stock-result.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_auth.py::test_browser_selected_legacy_key`

- 受入テスト `packages/frontend/tests/test_api_client.py::test_manual_key_eligibility`
- 受入テスト `packages/frontend/tests/test_api_client.py::test_manual_key_checks_destination_before_exchange`
- 受入テスト `packages/frontend/tests/test_api_client.py::test_manual_legacy_key_uses_id`
- 受入テスト `tests/e2e/browser/test_manual_key_choice.py::test_manual_key_warns_before_sending` / `manual-key-url-warning.png` / `manual-key-header-warning.png` / `manual-key-corrected-response.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_api_docs.py::test_openapi_key_console` / `console-url-key.png`""",
        rejected=r"""任意の外部URLへのポータル認証情報の送信。

### 変更履歴

- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：URLを直接指定する入力と応答を並べ、実行履歴からの復元でもキーの扱いを保つ。

- 2026-12-22 規則変更なし：承認済みの商品仕様で操作を初めに閉じ、既存の画面操作試験では対象操作を明示的に展開する。実行権限・送信契約は変更しない。 隔離された本番設定の応答IDとブラウザーの実測時間を表示し、失効拒否の転送なしを照合する。外部・不明のオリジンでは状態と本文だけを表示する。

- 2026-12-21 AC-01・AC-02 規則変更なし：既存のブラウザー受入で直接入力の初期未選択と発行済みキーの選択後の状態を3画面幅の明暗で照合する。
- 2026-12-17 AC-02 規則変更なし：test_manual_key_warns_before_sending で、未選択と送信前の案内、修正後の成功を幅390px・通常幅の明暗両方で照合する。

- 2026-12-14 AC-02 規則変更なし：共通のブラウザー試験で履歴から再実行した後、URL直接入力へ切り替えたときに送信せず、キーと応答を引き続き区別する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。

- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-02 規則変更なし：キーを選んだ状態の入力確認、案内と修正後の応答を同じ実画面で照合する。

- 2026-11-28 認証ヘッダーの手入力を省けるよう、URL直接指定でのキー選択を追加した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-30 仕様から引き継いだ操作・環境と履歴からの入力復元をブラウザーで検証する。
- 2026-12-01 共通の受入テストで、API詳細から呼び出す前に本文入力例・履歴保存・実行の配置を確認するようにした。
- 2026-12-01 共通の実行画面で入力例を転記して送信した場合の認証と応答を確認する。
- 2026-12-02 共通の受入テストで、実行履歴から戻った際のお気に入り操作と商品リンクの間隔を確認する。
- 2026-12-02 共通の実行画面を使う受入テストで、curlコピーの完了表示と業務操作履歴ボタンとの間隔を確認する。
- 2026-12-02 画面でキーIDを選択する場合の同一オリジンCookieと、外部利用の互換性を検証する。
- 2026-12-05 規則変更なし：同じ受入テストで、実際の呼び出しに進む前に模擬応答と送信・利用記録が0件であることを照合した。
- 2026-12-05 公開商品の画面からPython SDKを取得し、公開版と操作を照合する。
- 2026-12-05 承認済みAPIと直接入力の切替、送信前の宛先と失効後の拒否を確認する。
- 2026-12-05 受入テスト「test_openapi_key_console」を更新し、商品詳細の利用状態と対象を表示し、承認済みの環境とプロジェクトをAPIクライアントに引き継ぐ。""",
    ),
    RequirementSource(
        path="利用者は、アクセストークンを発行するとき、有効期間と更新開始時刻を指定できる.md",
        identifier="REQ-011",
        title="**利用者**は、**アクセストークン**を発行するとき、**有効期間**と更新開始時刻を指定できる",
        background=r"""**アクセストークン**は3つの認証方式に共通する。""",
        purpose=r"""更新前後に呼び出しが中断する時間を減らし、資格が使える時間を限定するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""**有効期間**は最長60分、標準の更新開始は45分経過後とする。更新開始を有効期間内で指定でき、前のトークンは自身の期限まで有効とする。""",
                (
                    Observation(
                        "Quint",
                        ("credentials.lifetimeTest",),
                        r"""実行時点の最短の上限に達した瞬間から拒否する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_credential_modes_and_validity",
                            "test_credentials_console",
                            "test_nested_token_lifetime",
                        ),
                        r"""有効時間と更新開始の実時刻を発行済みトークンで検証する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_bearer_validity_timeline", "test_bearer_demo_refresh_before_issue"),
                        r"""発行前の入力と対象APIの上限に応じて、更新開始とトークンの期限を資格自体の失効と区別して表示する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_lease_slots_are_independent",),
                        r"""利用枠を分け、更新開始の直前と境界で選択した認証情報の版と時刻を確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_operation_effects.py::test_lease_slots_are_independent`
- 受入テスト `packages/frontend/tests/test_required_people_credentials.py::test_credential_modes_and_validity`

- 受入テスト `tests/e2e/browser/test_credentials_console.py::test_credentials_console` / `application-grant.png`
- 受入テスト `tests/e2e/browser/test_credential_timeline.py::test_bearer_validity_timeline` / `token-timeline-default.png` / `token-timeline-over-cap.png` / `token-timeline-upper-limit.png`
- 受入テスト `tests/e2e/browser/test_credential_timeline.py::test_bearer_demo_refresh_before_issue` / `bearer-refresh-before-issue.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_credential_lifecycle.py::test_nested_token_lifetime`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_operation_policy`""",
        rejected=r"""更新開始時刻を過ぎた時点で一律に失効させる方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：トークンの有効期間と更新開始を同じパネルで入力し、直下に時間軸を表示する。

- 2026-12-23 規則変更なし：test_credentials_console は認証操作の結果を秘密を閉じた状態で記録し、既存の発行と失効の検査は維持する。

- 2026-12-14 規則変更なし：共通の test_credentials_console で発行後の秘密を閉じ、390px幅でアプリの利用者・許可操作と有効期間を確認する。既存の発行・失効・認可の試験は維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-22 AC-01 規則変更なし：test_bearer_demo_refresh_before_issue で、発行前に有効60分を保ち、更新開始だけ30分に変えると時間軸に反映されることを、3画面幅の明暗で照合する。撮影時も取消後も新しいAPIキーや認証情報を発行しない。
- 2026-12-12 AC-01 規則変更なし：発行前確認に入力と同期する時間軸を表示し、トークンの期限とAPIキー自体の失効を区別する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-07 規則変更なし：test_credentials_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-07 規則変更なし：共通試験test_credentials_consoleで秘密の表示が閉じたことを確認してから失効操作の画面例を取得する。

- 2026-11-25 標準の45分を画面の初期値としても検証し、発行時の設定とのずれを防ぐ。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 シークレット更新後に旧世代による再試行が拒否されることを検査する。
- 2026-12-02 APIキーの名称に統一した発行・失効操作で、従来と同じ利用条件・トークン更新を検証する。
- 2026-12-02 試験で利用者本人の照会の成功を待ってから、認証情報の発行・更新・失効を操作する。
- 2026-12-04 受入テスト「credentials_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 認証情報の発行を専用画面から行い、中止後の再入力と発行後の一覧表示を受入テストで確認する。
- 2026-12-05 受入テスト「credentials_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-07 規則変更なし：test_operation_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-01 規則変更なし：利用枠を分け、更新開始の直前と境界で選択した認証情報の版と時刻を確認する。""",
    ),
    RequirementSource(
        path="利用者は、アクセスログを調べるとき、リクエストIDを指定して問い合わせできる.md",
        identifier="REQ-012",
        title="**利用者**は、**アクセスログ**を調べるとき、リクエストIDを指定して**問い合わせ**できる",
        background=r"""同じAPIを繰り返し呼び出すと、操作名だけでは調査する呼び出しを特定できない。""",
        purpose=r"""利用者と運営担当者が同じ呼び出しを確認するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""アクセスログを20件ずつ表で表示する。行を選ぶと、その1件の開始・応答時刻、処理時間、結果、エラーコード、各識別子を確認できる。詳細表の全項目をページ全体のスクリーンショットに収められる。一覧に戻るリンクと、選んだ記録について質問・問い合わせを始めるボタンを表示する。詳細からチャットで記録について質問でき、問い合わせを送信するとリクエストIDを本文に含める。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_access_log_detail_and_support",
                            "test_access_log_detail",
                            "test_admin_pages_only_personal_logs",
                            "test_dashboard_follows_selected_failure_to_personal_log",
                            "test_chapter08_opens_empty_production_log_inquiry",
                        ),
                        r"""ページングと、選んだリクエストIDが問い合わせに引き継がれることを画面で確認する。本人ログの問い合わせでは、同じ呼び出しの要約と確定後の受付番号を一緒に確認し、取消は送信せず確定だけを一度送信する。本番設定の合成ログを選ぶ場合に、同じ記録、運営宛、空欄の入力位置と未送信を確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_personal_log_pagination.py::test_admin_pages_only_personal_logs` / `personal-log-second-page-error.png` / `personal-log-inquiry.png`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_access_log_detail_and_support` / `log-detail.png`
- 受入テスト `packages/frontend/tests/test_required_people_logs.py::test_access_log_detail`
- 受入テスト `tests/e2e/browser/test_dashboard_logs_demo_scenes.py::test_dashboard_follows_selected_failure_to_personal_log` / `log-inquiry-context.png` / `log-inquiry-receipt.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_chapter08_production_inquiry.py::test_chapter08_opens_empty_production_log_inquiry` / `log-inquiry-empty.png` / `log-inquiry-empty-highlight.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`""",
        rejected=r"""利用者が問い合わせのたびにリクエストIDを転記する方式は、取り違えが起きるため採用しない。

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：test_chapter08_opens_empty_production_log_inquiry、test_admin_pages_only_personal_logs、test_access_log_detail_and_support で、本人のログでリクエストIDと期間を直接指定し、詳細条件を取り消しても一覧に戻れることを確認する。
- 2026-12-28 AC-01 規則変更なし：test_access_log_detail_and_support で、利用者のアクセスログの2ページ目で、実際に開くリクエストIDを操作箇所として採取する。
- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：個人のログを調べるときも問い合わせとチャットへの入口を同じ位置に表示する。
- 2026-12-26 AC-01 規則変更なし：選んだ呼び出しと応答を並べ、同じリクエストIDを保って問い合わせに移れるようにした。

- 2026-12-23 AC-01 規則変更なし：本人ログから送信する前の空欄と503再送後に確定した受付番号・本文を同じログで確認する。

- 2026-12-22 AC-01 規則変更なし：本人ログの通常検索で固定したUTC期間を選ぶ。論理本番の合成502と同じID、運営宛、空欄のフォーカス、未送信を第8編17秒の幅と配色の組で照合する。

- 2026-12-22 AC-01 規則変更なし：本人ログのリクエストと問い合わせの現在地を同じIDで表示し、取得済みの商品・所属・環境を運営宛の送信前で確認する。本番設定の合成データで入力欄が空、送信が0件の状態を幅と配色の組で照合する。

- 2026-12-22 AC-01 規則変更なし：既存の本人ログから開く問い合わせで同じ呼び出しの要約・受付を合わせて表示する。同じID、取消時0件、確定時1件を幅と配色の組で照合する。

- 2026-12-18 AC-01 規則変更なし：管理者で本人アクセスログを開き、20件の次ページにあるエラーの時刻・IDを確認し、同じIDで問い合わせを開く。

- 2026-12-15 AC-01 規則変更なし：共有試験 test_access_log_detail_and_support で、詳細を開く前に390px幅で一覧を横に往復し、リクエストIDと見出しの対応や行順が変わらないことを確認する。詳細から問い合わせへのIDの引き継ぎは従来どおり検証する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 AC-01 規則変更なし：320px幅のヘッダーで操作の折返しを抑え、アクセスログの詳細・質問・問い合わせを従来どおり確認する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-12 規則変更なし：アクセスログ一覧の表示面積を70％以上とする条件を保ち、変異検査で失敗した検査式を区別するため、test_access_log_detail_and_support の失敗メッセージに識別タグだけを追加した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-12-02 AC-01 規則変更なし：同じ記録の全項目と操作を画面全体で撮影できることを検証する。
- 2026-12-05 個人メニューの追加後も、1366・390・320px幅でアクセスログ表が画面高の70%以上を占めることを照合する。""",
    ),
    RequirementSource(
        path="利用者は、アプリ認証を発行するとき、API操作を限定できる.md",
        identifier="REQ-013",
        title="**利用者**は、**アプリ認証**を発行するとき、**API操作**を限定できる",
        background=r"""同じ利用者が目的の異なる複数のアプリを使うことがある。""",
        purpose=r"""一つのアプリに業務上不要な操作を持たせないため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""発行者がアプリごとに利用者・API・操作を選ぶ。実行できるのは申請、利用者別の許可、認証情報の範囲に共通する操作に限る。""",
                (
                    Observation(
                        "Quint",
                        ("credentials.operationsTest",),
                        r"""利用者と認証情報の両方が許可した操作だけを実行する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_person_operation_console", "test_client_tokens_reach_https"),
                        r"""発行時に選べる操作と転送時の権限を照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_credential_timeline.py::test_personal_app_demo_scope_before_issue` / `personal-app-operation-selection.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_operation_console.py::test_person_operation_console` / `delegate.png` / `app-scope.png` / `app-scope-mobile.png` / `app-revoked.png`
- 受入テスト `tests/e2e/aws/test_credential_tokens.py::test_client_tokens_reach_https`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_operation_policy`""",
        rejected=r"""アプリの設定で発行者本人の利用権を広げる方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：商品の「操作権限」ページから操作ごとの認証条件を確認する。
- 2026-12-26 AC-01 規則変更なし：アプリの対象と実行できる操作を見比べ、許可する操作だけを選べるようにした。

- 2026-12-23 規則変更なし：test_personal_app_demo_scope_before_issue は承認済みの環境を選び、発行前には送信せず、発行後は秘密を閉じた結果を照合する。

- 2026-12-23 AC-01 規則変更なし：test_personal_app_demo_scope_before_issue で、同一商品の5操作から一覧と商品別照会だけを選択する発行前の状態を、3画面幅の明暗で観測する。

- 2026-12-22 規則変更なし：許可された操作のみを明示的に開いて実行する。隔離HTTPS試験に合成在庫GETの受け口を追加しても、この操作別の許可範囲と拒否は変わらない。

- 2026-12-19 AC-01 規則変更なし：本人の個別設定を解除しても、アプリ認証の対象APIと操作の設定が変わらないことを既存の画面導線で確認する。

- 2026-12-14 AC-01 規則変更なし：test_person_operation_console で、390pxの縦並びから対象APIと許可操作を横移動なしで読むことを実測する。本人とアプリの許可、転送の可否と失効の判定は維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-13 AC-01 規則変更なし：test_person_operation_console で本人とアプリの許可範囲を区別し、通常幅と390pxで設定済みの操作と失効前後の表示を確認する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-07 規則変更なし：test_person_operation_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 シークレット更新後に旧世代による再試行が拒否されることを検査する。
- 2026-12-02 画面用Cookieを持たない外部アプリがクライアント認証で商品を呼び出し、利用権取消後に拒否されることを検証する。
- 2026-12-03 ブラウザーの初期読込を待ってから、画面の表示と操作範囲を検証する。
- 2026-12-04 受入テスト「person_operation_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「person_operation_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_person_operation_console の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-07 規則変更なし：test_operation_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="利用者は、サンプル商品を探すとき、業務固有の操作と応答項目を確認できる.md",
        identifier="REQ-014",
        title="**利用者**は、サンプル**商品**を探すとき、**業務固有の操作**と応答項目を確認できる",
        background=r"""**業務固有の操作**を掲載する。同じ在庫照会仕様を複数の名前で掲載すると、カタログ検索がどの商品の業務に一致したか検証できない。""",
        purpose=r"""例えば、倉庫の在庫数を調べる問い合わせと、返品後の再販価格を調べる問い合わせで、それぞれの業務に合う商品を判断するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""検証用の各商品には実装から生成したOpenAPIを登録する。各商品は独自の業務操作を5件持ち、明細の応答項目の組み合わせも商品ごとに異なる。稼働確認は共通の `GET /health` で行える。既存商品を固有スキーマに更新した場合は構造変更として掲載を止め、既存の利用権と申請を終了する。""",
                (
                    Observation(
                        "Quint",
                        ("products.editTest",),
                        r"""商品固有のOpenAPIへの構造変更で掲載と承認済み利用権が終了することを検証する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_catalog_business_operations_are_distinct",
                            "test_generated_product_contracts",
                            "test_each_product_operation_through_lambda",
                        ),
                        r"""API契約を実装・公開仕様・Lambda応答で照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_catalog_shows_distinct_sample_business_specs",),
                        r"""倉庫在庫・返品査定を実画面で探し、それぞれの5操作、共通の稼働確認、明細の応答項目と型を照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 実装原本 `docs/examples/marketplace.json`
- 公開操作 `bundle-recipes/below_limit_compact_bundles_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `bundle-recipes/by_series_bundle_series_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `bundle-recipes/detail_bundles__bundle_code__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `bundle-recipes/list_bundles_bundles_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `bundle-recipes/piece_count_summary_bundle_sizes_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `business-calendar/by_office_offices_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `business-calendar/detail_calendar__business_date__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `business-calendar/hours_summary_opening_hours_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `business-calendar/list_calendar_calendar_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `business-calendar/next_day_calendar_next_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `count-variances/below_limit_minor_variances_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `count-variances/by_sector_count_sectors_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `count-variances/detail_variances__count_id__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `count-variances/list_variances_variances_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `count-variances/variance_units_summary_variance_spread_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `counter-holds/below_limit_expiring_holds_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `counter-holds/by_counter_pickup_counters_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `counter-holds/days_left_summary_hold_retention_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `counter-holds/detail_holds__hold_id__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `counter-holds/list_holds_holds_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `emergency-dispatch/below_limit_nearby_dispatches_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `emergency-dispatch/by_depot_dispatch_depots_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `emergency-dispatch/detail_dispatches__dispatch_id__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `emergency-dispatch/eta_minutes_summary_dispatch_times_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `emergency-dispatch/list_dispatches_dispatches_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `exchange-rates/below_limit_rates_below_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `exchange-rates/by_region_currency_regions_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `exchange-rates/detail_rates__currency__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `exchange-rates/list_rates_rates_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `exchange-rates/rate_summary_rate_range_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `library-loans/below_limit_due_soon_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `library-loans/by_branch_library_branches_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `library-loans/days_remaining_summary_loan_periods_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `library-loans/detail_loans__loan_id__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `library-loans/list_loans_loans_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `meeting-rooms/below_limit_small_rooms_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `meeting-rooms/by_building_buildings_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `meeting-rooms/capacity_summary_room_capacity_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `meeting-rooms/detail_rooms__room_id__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `meeting-rooms/list_rooms_rooms_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `museum-collection/below_limit_early_works_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `museum-collection/by_gallery_galleries_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `museum-collection/detail_exhibits__accession__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `museum-collection/list_exhibits_exhibits_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `museum-collection/year_summary_collection_period_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `packing-cartons/below_limit_light_duty_cartons_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `packing-cartons/by_material_carton_materials_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `packing-cartons/detail_cartons__carton_code__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `packing-cartons/list_cartons_cartons_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `packing-cartons/load_kg_summary_carton_loads_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `parcel-tracking/below_limit_light_parcels_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `parcel-tracking/by_status_delivery_statuses_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `parcel-tracking/detail_parcels__parcel__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `parcel-tracking/list_parcels_parcels_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `parcel-tracking/weight_grams_summary_shipment_weight_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `pick-waves/below_limit_short_waves_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `pick-waves/by_zone_pick_zones_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `pick-waves/detail_waves__wave_id__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `pick-waves/list_waves_waves_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `pick-waves/open_lines_summary_wave_workloads_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `power-meters/below_limit_low_usage_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `power-meters/by_site_meter_sites_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `power-meters/detail_meters__meter_id__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `power-meters/kwh_summary_energy_total_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `power-meters/list_meters_meters_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `presale-quotas/below_limit_limited_presales_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `presale-quotas/by_campaign_presale_campaigns_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `presale-quotas/detail_presales__presale_id__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `presale-quotas/list_presales_presales_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `presale-quotas/remaining_slots_summary_presale_capacities_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `purchase-orders/by_supplier_suppliers_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `purchase-orders/detail_orders__order_id__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `purchase-orders/list_orders_orders_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `purchase-orders/preview_order_orders_post` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `purchase-orders/units_summary_ordered_units_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `rail-services/below_limit_on_time_services_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `rail-services/by_line_rail_lines_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `rail-services/delay_minutes_summary_delay_range_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `rail-services/detail_trains__train_id__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `rail-services/list_trains_trains_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `receipt-inspections/below_limit_low_defect_lots_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `receipt-inspections/by_dock_inspection_docks_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `receipt-inspections/defect_count_summary_inspection_defects_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `receipt-inspections/detail_inspections__inspection_id__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `receipt-inspections/list_inspections_inspections_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `return-grading/below_limit_budget_resales_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `return-grading/by_grade_return_grades_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `return-grading/detail_appraisals__return_id__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `return-grading/list_appraisals_appraisals_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `return-grading/resale_yen_summary_resale_prices_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `service-intervals/below_limit_upcoming_services_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `service-intervals/by_workshop_service_workshops_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `service-intervals/detail_service_plans__plan_id__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `service-intervals/list_service_plans_service_plans_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `service-intervals/remaining_hours_summary_service_interval_range_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `shelf-replenishment/below_limit_small_refills_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `shelf-replenishment/by_aisle_refill_aisles_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `shelf-replenishment/detail_refills__refill_id__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `shelf-replenishment/list_refills_refills_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `shelf-replenishment/refill_units_summary_refill_volumes_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `store-directory/below_limit_small_stores_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `store-directory/by_city_service_areas_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `store-directory/detail_stores__store_code__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `store-directory/list_stores_stores_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `store-directory/seats_summary_seat_capacity_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `warehouse-stock/below_limit_low_stock_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `warehouse-stock/by_warehouse_warehouses_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `warehouse-stock/detail_items__sku__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `warehouse-stock/list_items_items_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `warehouse-stock/stock_summary_stock_total_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `weather-stations/below_limit_dry_stations_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `weather-stations/by_basin_river_basins_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `weather-stations/detail_observations__station_id__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `weather-stations/list_observations_observations_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `weather-stations/rain_mm_summary_rainfall_range_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `web-assortments/below_limit_expiring_listings_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `web-assortments/by_channel_listing_channels_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `web-assortments/detail_listings__listing_id__get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `web-assortments/list_listings_listings_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 公開操作 `web-assortments/visible_days_summary_listing_periods_get` → `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`

- 受入テスト `tests/e2e/browser/test_portal.py::test_large_catalog` / `stock-schema.png`
- 受入テスト `tests/e2e/browser/test_sample_business_specs.py::test_catalog_shows_distinct_sample_business_specs` / `warehouse-stock-detail-schema.png` / `return-grading-detail-schema.png`

- 受入テスト `packages/backend/tests/test_quint_grants.py::test_product_history`
- 受入テスト `packages/sample_api/tests/test_products.py::test_catalog_business_operations_are_distinct`
- 受入テスト `packages/sample_api/tests/test_products.py::test_generated_product_contracts`
- 受入テスト `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`""",
        rejected=r"""商品名だけを変更して同じ業務操作とレスポンスを掲載する方式は、商品を識別する検証に使えないため採用しない。

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：test_large_catalog で、480件の例から直接タグで絞り込む。提供環境とタグを常に表示したときの一覧の表示面積を確認する。
- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：サンプル商品も商品・用途と提供元・提供環境を同じ行で確認できるようにした。

- 2026-12-23 規則変更なし：480件の回帰試験で再読込時の同一絞り込みのHTTP応答を待ち、件数・入力保持を確認してから、業務固有の仕様を従来どおり確認する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-14 規則変更なし：480件の回帰試験で、検索結果に戻ったあとの再表示と再読込を別々に確認する。全件照合と商品固有の仕様確認は変えない。

- 2026-12-12 規則変更なし：480件の受入試験で狭幅の各列へ表内を横移動する。商品の詳細と業務固有のスキーマの確認は変えない。

- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 規則変更なし：カタログから二つの用途の商品を開き、固有の業務操作と明細の応答項目を操作ガイドと照合する。

- 2026-12-09 規則変更なし：商品SQLの取得列を明記し、既存のLambda受入試験で一覧・詳細・絞り込みの応答を照合する。

- 2026-12-05 480件の検索結果で、ページ番号の選択とブラウザー履歴による復帰を検証する。

- 2026-11-28 商品ごとの検索性能を確認できるように、業務操作と明細の応答項目を区別する条件を追加した。
- 2026-11-28 公開した倉庫在庫の商品詳細で固有の操作と応答項目を撮影するため。
- 2026-11-29 全商品のSQLite検索結果を宣言したモデルで検証するため、変更対象の公開操作と既存の全商品受入テストを照合した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 申請中の改名で審査を閉じ、再申請後に公開できることを検査する。
- 2026-11-29 商品台帳を変えた場合は、商品固有の操作と環境別検証の両方を照合する。
- 2026-11-29 検索条件とページのURL復元、キーボード操作、狭幅での主要列の表示を確認する。
- 2026-12-05 規則変更なし：商品詳細から検索条件を保ったカタログに戻る操作を受入テストで確認する。
- 2026-12-05 規則変更なし：商品一覧の狭幅テストで、左メニューを展開してカタログに戻れることも確認する。
- 2026-12-05 カタログのキーワード常時表示、Enter検索、件数切替とスマートフォンの比較表示を検証する。
- 2026-12-07 規則変更なし：test_product_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="利用者は、チャットで回答を待つとき、処理中であることを確認できる.md",
        identifier="REQ-015",
        title="**利用者**は、**チャット**で回答を待つとき、**処理中**であることを確認できる",
        background=r"""<!-- 形式モデル recovery/jobdeadline.qnt -->

**処理中**には、Lambdaの起動や回答の作成に時間がかかると、画面が止まったように見える。""",
        purpose=r"""利用者が、質問を送り直す必要があるか迷わず回答を待てるようにする。""",
        conditions=(
            Policy(
                "AC-01",
                r"""質問を送信すると、回答欄に「回答を準備しています…」と文字色に合わせた回転リングを表示する。端末で動きを減らす設定が有効なときは文言だけを表示する。回答またはエラーが届いたら待機表示を終了する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_home_chat_and_inquiry",
                            "test_waiting_for_a_chat_answer_prevents_a_second_submission",
                        ),
                        r"""表示のみ：ブラウザーで待機中の回転と動きを減らす設定、回答後の表示を確認し、単体テストで結果待ちの表示を観測する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_portal.py::test_home_chat_and_inquiry` / `pending.png`
- 受入テスト `tests/e2e/browser/test_portal.py::test_chapter03_chat_candidates_and_local_receipt` / `chat-local-waiting.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/frontend/tests/test_required_guide_home.py::test_waiting_for_a_chat_answer_prevents_a_second_submission`

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：一つのチャットから商品の候補をたどり、問い合わせへ進む手順を照合する。
- 2026-12-26 AC-01 規則変更なし：チャットの履歴と会話欄を広幅で左右、狭幅で上下に並べ、回答を待つ間の処理中表示を確認する。

- 2026-12-22 AC-01 規則変更なし：test_chapter03_chat_candidates_and_local_receipt で、同じ相談IDの受付前の待機と応答後の終了を3画面幅の明暗で照合する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-11 規則変更なし：共通の画面試験で候補と原本の確認を追加し、回答待ちの確認は維持する。

- 2026-11-30 計算中に期限切れを確認した後で成功に戻ることを防ぎ、閲覧が遅れた場合も期限を守る。

- 2026-11-28 回答を待つ間も処理が続いていることを示すため、回転リングを追加した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 回答待ちでも次の質問を入力でき、二重送信を防ぐことを確認する。
- 2026-12-05 規則変更なし：共通の受入テストで、空白入力の訂正からキーボードでの質問選択、処理中の表示、問い合わせ送信まで確認する。
- 2026-12-05 受入テスト「test_home_chat_and_inquiry」を更新し、役割別ホームから独立したチャットへ移動し、質問・問い合わせの経路を検証する。""",
    ),
    RequirementSource(
        path="利用者は、チャットで質問に合う候補がないとき、元の質問を問い合わせとして送信できる.md",
        identifier="REQ-016",
        title="**利用者**は、**チャット**で質問に合う候補がないとき、元の質問を**問い合わせ**として送信できる",
        background=r"""商品や操作ガイドの説明と質問の言い回しが似ていても、求める業務や操作を扱っているとは限らない。""",
        purpose=r"""利用者が無関係な候補を調べたり、質問を書き直したりする手間を省くため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""ホームでは、質問に対応する商品や手順を確認できないときや案内範囲外のとき、その質問の回答欄に「この質問を運営に送信」を表示する。アクセスログの記録で回答できない質問でも同じ操作を提供する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_chat_does_not_promote_unrelated_sources",
                            "test_home_chat_and_inquiry",
                            "test_detail_timestamps_and_answers",
                        ),
                        r"""資料が質問と合わない場合の検索結果と送信ボタンを実装で観測する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""利用者がボタンを押すと、その質問を問い合わせとして送信し、回答欄に受付番号を表示する。アクセスログから送る場合はリクエストIDを添える。""",
                (
                    Observation(
                        "Quint",
                        ("inquiries.inquiryTest",),
                        r"""同じ受付番号での再送と問い合わせ履歴の閲覧範囲を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_unanswered_turn_sends_its_own_question_once",
                            "test_home_chat_and_inquiry",
                        ),
                        r"""送信前後の件数と送信した質問を確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_portal.py::test_home_chat_and_inquiry` / `unmatched.png`
- 受入テスト `packages/backend/tests/test_chat_search.py::test_chat_does_not_promote_unrelated_sources`
- 受入テスト `packages/frontend/tests/test_required_guide_home.py::test_unanswered_turn_sends_its_own_question_once`
- 受入テスト `packages/frontend/tests/test_access_log_detail.py::test_detail_timestamps_and_answers`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_private_inquiry_history`""",
        rejected=r"""検索結果の上位を必ず返す方法や、利用者の送信操作を待たずに質問を運営へ転送する方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：商品の質問と操作の質問を同じ入力欄から送り、回答に対応する参照先を確かめる。
- 2026-12-26 AC-01・AC-02 規則変更なし：会話から問い合わせへ移る手順で、質問の入力と候補が見つからない場合の元の文面を保持することを確認する。

- 2026-12-23 規則変更なし：inquiries の既存の本人送信・管理者回答を保持し、件名と管理者一覧でのみ見える名前を形式再生で照合する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-11 規則変更なし：候補なしの会話だけに絞り、該当なし・候補0件・送信前の問い合わせ0件を照合する。

- 2026-12-01 問い合わせの回答後に本人の確認を記録するため、既存の受付・回答・再送と併せて形式仕様で検証する。

- 2026-12-01 問い合わせの同時回答を形式仕様で再現し、初回の確定と同時に受付番号だけを判断の対象として監査に残す。

- 2026-12-01 再送の前後で本人が読み戻した回答本文とボードの列を照合する。

- 2026-11-28 検索資料の取得をバックエンドに移したため、実資料を照合する受入テストの参照先を更新した。

- 2026-11-28 裏付けのない提案を避け、解決しなかった質問をその場で運営に届けられるようにした。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 業務判定からHTTP応答への対応を実装再生で照合する。
- 2026-11-29 問い合わせの判断材料になるログの端末時刻に、推定の根拠となるUTC時刻も表示する。
- 2026-12-05 規則変更なし：共通の受入テストで、空白入力の訂正からキーボードでの質問選択、処理中の表示、問い合わせ送信まで確認する。
- 2026-12-05 受入テスト「test_home_chat_and_inquiry」を更新し、役割別ホームから独立したチャットへ移動し、質問・問い合わせの経路を検証する。
- 2026-12-07 規則変更なし：test_private_inquiry_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="利用者は、チャットの案内で解決しないとき、問い合わせを送信できる.md",
        identifier="REQ-017",
        title="**利用者**は、**チャット**の案内で解決しないとき、**問い合わせ**を送信できる",
        background=r"""**問い合わせ**には個別の事情が含まれる。""",
        purpose=r"""必要なときに人へ相談し、回答を同じポータルで確認するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""利用者が明示的に送信し、管理者が一覧で回答する。依頼者は自分の問い合わせの回答を確認できる。""",
                (
                    Observation(
                        "Quint",
                        ("inquiries.inquiryTest",),
                        r"""受付番号の再送で重複せず、管理者の回答を送信者に表示する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_home_chat_and_inquiry",
                            "test_retry_inquiry_submission",
                            "test_inquiry_requires_explicit_submission_and_private_reply",
                        ),
                        r"""チャットから送信されるまでの導線を画面で確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_inquiry_retry.py::test_retry_inquiry_submission` / `submission-kept.png` / `submission-retried.png`　必須条件 `desktop-dark` `mobile-light`
- 受入テスト `tests/e2e/browser/test_portal.py::test_home_chat_and_inquiry` / `inquiry.png`
- 受入テスト `tests/e2e/browser/test_portal.py::test_chapter03_chat_candidates_and_local_receipt` / `chat-local-receipt.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_chat_api.py::test_inquiry_requires_explicit_submission_and_private_reply`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_private_inquiry_history`""",
        rejected=r"""モデルの判断による問い合わせの自動送信は採用しない。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：共通のチャットから問い合わせへ引き継ぐ内容と、送信をやり直す手順を照合する。
- 2026-12-26 AC-01 規則変更なし：チャットの履歴と会話を並べ、相談から問い合わせへ進む操作を保つ。

- 2026-12-23 規則変更なし：inquiries の既存の本人送信・管理者回答を保持し、件名と管理者一覧でのみ見える名前を形式再生で照合する。

- 2026-12-22 AC-01 規則変更なし：test_chapter03_chat_candidates_and_local_receipt で、未送信時0件、明示操作後の同一受付番号と本人の履歴を3画面幅の明暗で照合する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-13 AC-01 規則変更なし：チャットから運営に送信後、応答が失われても質問を保持し、同じ番号で再送して履歴が一件になることを確認する。

- 2026-12-11 規則変更なし：操作ガイドの原本を開いて戻った後も、候補なしの質問を明示操作で問い合わせに送れることを照合する。

- 2026-12-01 問い合わせの回答後に本人の確認を記録するため、既存の受付・回答・再送と併せて形式仕様で検証する。

- 2026-12-01 問い合わせの同時回答を形式仕様で再現し、初回の確定と同時に受付番号だけを判断の対象として監査に残す。

- 2026-12-01 再送の前後で本人が読み戻した回答本文とボードの列を照合する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 業務判定からHTTP応答への対応を実装再生で照合する。
- 2026-12-05 規則変更なし：共通の受入テストで、空白入力の訂正からキーボードでの質問選択、処理中の表示、問い合わせ送信まで確認する。
- 2026-12-05 受入テスト「test_home_chat_and_inquiry」を更新し、役割別ホームから独立したチャットへ移動し、質問・問い合わせの経路を検証する。
- 2026-12-07 規則変更なし：test_private_inquiry_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="利用者は、プロジェクトで認証情報を使い分けるとき、APIキーを発行できる.md",
        identifier="REQ-018",
        title="**利用者**は、**プロジェクト**で認証情報を使い分けるとき、**APIキー**を発行できる",
        background=r"""**APIキー**には**共有キー**と**本人限定キー**がある。""",
        purpose=r"""同じプロジェクトでも用途や利用者ごとに呼び出せる範囲を分けるため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""プロジェクトごとに複数発行できる。対象は承認済みAPI全体または指定APIとし、本人の利用権は本人限定キーで使う。従来キーの有効期間も最長60分とする。""",
                (
                    Observation(
                        "Quint",
                        ("entitlement.principalTest",),
                        r"""本人に限定した権利は別人・共有キー・システムから使えない。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_workspace_key_console",
                            "test_scoped_keys_reach_https",
                            "test_legacy_credential_inventory_and_independent_revocation",
                        ),
                        r"""旧キーの利用範囲や独立した失効を発行・呼び出しで確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_key_and_mailbox_read_sets",),
                        r"""本人限定キーと同じプロジェクトの共有キーを混ぜ、別部署を含む四者の一覧の行と秘密値を含まない公開列を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""ポータルの「APIキーを作成」では短期Bearer・アプリと、発行権限がある場合はシステムの各方式を切り替えられるようにし、キー自体を失効させるまで期限付きアクセストークンを取得できることを表示する。発行済みの固定キーも同じ一覧で識別・失効できる。アプリ認証は対象APIごとの許可操作と有効・失効の状態を示し、実行には利用者本人の許可も必要と案内する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_key_directory_explains_each_method",
                            "test_revoke_selected_key",
                            "test_credentials_console",
                        ),
                        r"""表示のみ：発行窓口、方式別の行、失効操作と期限の案内を確認する。390pxでも発行したアプリの利用者・許可操作と期限を、秘密を表示せずに確認できる。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""認証情報が複数プロジェクトにある場合、取得済みの一覧をプロジェクトで絞り、表示件数と全件数を確認できる。絞り込みと解除で追加取得や更新は行わず、再表示時の選択は同じ利用者に限る。狭い画面では認証情報を縦に並べ、横方向に移動せずに状態と対象APIを確認できる。明暗どちらでも失効表示の文字コントラストを4.5対1以上にする。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_filter_credentials_by_project",
                            "test_filter_credentials_by_project_desktop_light",
                            "test_filter_credentials_by_project_mobile_light",
                            "test_filter_credentials_by_project_desktop_dark",
                            "test_key_directory_restores_only_the_current_users_filter",
                        ),
                        r"""表示のみ：選択したプロジェクトと件数を2幅・2テーマで確認する。既知の取得済み一覧に対する絞り込みと解除だけで通信しないことと、再描画時に別人の選択を適用しないことを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""環境指定に対応した発行画面は、商品と環境を一つ選ぶ状態から始める。複数商品や承認済みの全商品を指定する方法も選べる。環境を明示して認証情報を発行するときは、選んだ商品ごとに承認済みの環境を一つ指定する。本人用は本人または共有の利用権、プロジェクト共有は共有の利用権を使う。環境を明示した認証情報は同じ商品の別環境で使えない。ゲートウェイと転送直前で同じ制約を確認する。環境を指定しない既存の認証情報は従来の利用範囲を保つ。旧版が環境指定を判定できない場合、その認証情報ではどの商品も利用できない。発行前は選んだ承認済み環境の実効上限の最小値を表示し、対象を切り替えた際は再計算する。環境や上限が不明の場合は値を推定せず、その選択では発行しない。新形式の発行は互換版の段階配備を確認できるまでは書き込まない。発行と更新では最新の上限で判定する。発行結果は指定した環境・操作と有効期間を表示し、秘密値は利用者が選ぶまで表示しない。""",
                (
                    Observation(
                        "Quint",
                        ("credentialenvironments.environmentScopeTest",),
                        r"""両環境に承認済みの同じ商品で、旧来の認証情報は両方、明示指定の認証情報は指定した環境だけを許可する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_issued_credential_only_calls_chosen_environment",
                            "test_environment_scoped_credentials_mint_with_shortest_selected_limit",
                            "test_scoped_issue_uses_current_environment_limit",
                            "test_selected_environment_updates_credential_limit",
                            "test_personal_app_demo_scope_before_issue",
                            "test_leader_prepares_approved_system_credential_without_issuing",
                            "test_manage_issued_credential",
                        ),
                        r"""本人Bearer、アプリ認証とリーダーのシステム認証で対象環境のみを許可し、既存の環境指定なしの認証情報は以前と同じ二環境を使えることを確認する。選択環境の実効上限は対象変更で再計算し、発行と更新が同じ最新上限に従うことを確認する。発行画面と結果は秘密を表示しない状態で照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_read_sets.py::test_key_and_mailbox_read_sets`
- 受入テスト `packages/frontend/tests/test_required_people_credentials.py::test_single_target_respects_owner_and_operation`
- 受入テスト `tests/e2e/browser/test_system_credential_lifecycle.py::test_leader_prepares_approved_system_credential_without_issuing` / `scoped-system-receipt.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_credential_timeline.py::test_personal_app_demo_scope_before_issue` / `scoped-bearer-before-issue.png` / `scoped-bearer-receipt.png` / `scoped-app-receipt.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_quint_credential_environments.py::test_replay_credential_environment_scope`
- 受入テスト `packages/backend/tests/test_credential_lifecycle.py::test_issued_credential_only_calls_chosen_environment`　必須条件 `bearer` `app` `system`
- 公開操作 `portal/list_keys_api_keys_get` → `packages/backend/tests/test_credential_lifecycle.py::test_issued_credential_only_calls_chosen_environment`
- 受入テスト `packages/backend/tests/test_credential_lifecycle.py::test_environment_scoped_credentials_mint_with_shortest_selected_limit`
- 受入テスト `packages/backend/tests/test_credential_lifecycle.py::test_scoped_credential_release_does_not_block_legacy_issue`
- 受入テスト `packages/frontend/tests/test_required_people_credentials.py::test_scoped_issue_uses_current_environment_limit`
- 受入テスト `packages/frontend/tests/test_required_people_credentials.py::test_manage_issued_credential`
- 受入テスト `tests/e2e/browser/test_credential_timeline.py::test_selected_environment_updates_credential_limit` / `credential-selected-environment-limit.png`
- 受入テスト `packages/frontend/tests/test_required_people_credentials.py::test_key_directory_explains_each_method`
- 受入テスト `packages/frontend/tests/test_required_people_credentials.py::test_revoke_selected_key`
- 受入テスト `tests/e2e/browser/test_credentials_console.py::test_credentials_console` / `credentials.png` / `issued-app-mobile.png`
- 受入テスト `tests/e2e/browser/test_credentials_console.py::test_filter_credentials_by_project` / `credentials-project-selected-390-dark.png`
- 受入テスト `tests/e2e/browser/test_credentials_console.py::test_filter_credentials_by_project_desktop_light` / `credentials-project-selected-1440-light.png`
- 受入テスト `tests/e2e/browser/test_credentials_console.py::test_filter_credentials_by_project_mobile_light` / `credentials-project-selected-390-light.png`
- 受入テスト `tests/e2e/browser/test_credentials_console.py::test_filter_credentials_by_project_desktop_dark` / `credentials-project-selected-1440-dark.png`
- 受入テスト `packages/frontend/tests/test_required_people_credentials.py::test_key_directory_restores_only_the_current_users_filter`


- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_workspace_key_console` / `keys.png`
- 受入テスト `tests/e2e/aws/test_scoped_keys.py::test_scoped_keys_reach_https`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_entitlement_policy`
- 受入テスト `packages/backend/tests/test_required_credentials.py::test_legacy_credential_inventory_and_independent_revocation`""",
        rejected=r"""本人への承認を共有キーでプロジェクト全体に広げる方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：共通の test_workspace_key_console で、部署の詳細から［メンバーを追加］を開く直前の操作も採取する。所属や権限の検証内容は従来どおり。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-04 規則変更なし：商品と環境を一つ選ぶ入口を先頭に置き、共有用と本人用の候補と実効上限を区別する。

- 2026-12-26 AC-02 規則変更なし：認証方式のタブと発行先に応じた表示条件を明記する。

- 2026-12-23 規則変更なし：利用権のQuint再生で実モデルの環境指定なし認証情報を用い、従来の許可・拒否を同じ操作列で照合する。

- 2026-12-23 AC-04：環境を明示した認証情報で同じ商品の別環境を拒否する。環境指定なしの認証情報、利用権による制約、秘密値の保管方法は変えない。判定が異なる版の混在時も、旧版が新形式の利用を拒否する。本人の承認済み環境だけに実効上限を提示し、発行・更新を同じ対象の最小値で制限する。

- 2026-12-21 規則変更なし：既存受入テスト test_workspace_key_console は停止の確定時に理由を入力し、これまでの検証対象と代表画像を維持する。

- 2026-12-14 AC-02 規則変更なし：test_credentials_console で発行処理の完了後に秘密を閉じ、390pxの一覧でアプリの利用者・操作・期限を確認する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-14 AC-03：表示済みの認証情報の絞り込み・表示件数と狭幅・明暗の表示を独立した受入条件として追加した。認可・有効期限・操作権限は変えない。
- 2026-12-13 AC-02 規則変更なし：test_key_directory_explains_each_method で認証情報の状態と利用範囲を分け、全API対象でも個別の操作制限を見落とさないようにする。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-12 規則変更なし：幅390pxで保存ボタンの最小高さ48pxと左内側余白24pxを照合する条件を保ち、変異検査でどちらが失敗したかを区別するため、test_workspace_key_console の失敗メッセージに識別タグだけを追加した。

- 2026-12-07 規則変更なし：test_credentials_console、test_workspace_key_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-07 規則変更なし：共通試験test_credentials_consoleで秘密の表示が閉じたことを確認してから失効操作の画面例を取得する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 停止・範囲外・キー失効が重なる場合の判定を検査する。
- 2026-12-02 AC-02 旧方式の発行フォームを廃止し、キーの一覧と発行窓口を一本化した。
- 2026-12-02 AC-02 失効の確定・取消条件を要件証跡の観測結果として記録する。
- 2026-12-02 Cognitoの更新資格で開いた画面セッションを使い、既存の利用権と業務操作を検証する。
- 2026-12-02 試験で利用者本人の照会の成功を待ってから、認証情報の発行・更新・失効を操作する。
- 2026-12-03 Quintの利用権ケースを共通の呼び出し認可境界で再生し、従来の許可・拒否を照合する。
- 2026-12-04 受入テスト「credentials_console」、「workspace_key_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 認証情報の発行を専用画面から行い、中止後の再入力と発行後の一覧表示を受入テストで確認する。
- 2026-12-05 受入テスト「credentials_console・workspace_key_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_workspace_key_console の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-07 規則変更なし：test_entitlement_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-01 規則変更なし：本人限定キーと同じプロジェクトの共有キーを混ぜ、別部署を含む四者の一覧の行と秘密値を含まない公開列を照合する。""",
    ),
    RequirementSource(
        path="利用者は、プロジェクトの一覧を開いたとき、自分が所属するプロジェクトを確認できる.md",
        identifier="REQ-019",
        title="**利用者**は、**プロジェクト**の一覧を開いたとき、自分が**所属**する**プロジェクト**を確認できる",
        background=r"""プロジェクト一覧には所属先の名称、識別子、利用状態が表示される。""",
        purpose=r"""プロジェクトの存在や状態を、各項目で設定した範囲の利用者に公開するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""既定では、APIは現在有効な所属と管理権限をもとに一覧と詳細に使うプロジェクトを返す。兼務先も表示し、管理権限のない利用者が最後の所属を外れると一覧は0件になる。管理者は全件を参照できる。公開条件を変更した場合は、全利用者、または指定した項目のリーダーにも許可されたプロジェクトを表示する。""",
                (
                    Observation(
                        "Quint",
                        ("metadataview.supervisorTest",),
                        r"""リーダーと担当メンバーの現在の所属から追加で開示するプロジェクトを照合する。""",
                    ),
                    Observation(
                        "Quint",
                        ("membership.membershipTest",),
                        r"""所属付与、管理者への変更、解除後の本人の所属一覧を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_consumer_project_directory", "test_workspace_project_visibility"),
                        r"""一覧に返るプロジェクト名と所属情報を照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_quint_metadataview.py::test_metadata_supervisor_visibility`
- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_consumer_project_directory` / `own-projects.png`
- 受入テスト `packages/backend/tests/test_org_access.py::test_workspace_project_visibility`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_membership_history`""",
        rejected=r"""全件をブラウザーに送って画面側で隠す方法では、未所属のプロジェクトをAPIの応答から取得できてしまう。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：ワークスペースからプロジェクト一覧を開き、選択した所属の詳細へ進む操作を照合する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-11-28 項目の公開条件で所属者以外にもプロジェクトを表示できるようにした。
- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-12-05 test_consumer_project_directory の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-07 規則変更なし：test_membership_history、test_metadata_supervisor_visibility が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="利用者は、プロフィールを開いたとき、氏名と表示名を変更できる.md",
        identifier="REQ-020",
        title="**利用者**は、**プロフィール**を開いたとき、**氏名**と**表示名**を変更できる",
        background=r"""部署やプロジェクトの所属一覧で、ログイン名とメールアドレスだけでは人を探しづらい。""",
        purpose=r"""**プロフィール**に **氏名**と **表示名**を持たせ、所属先で利用者を識別できるようにする。""",
        conditions=(
            Policy(
                "AC-01",
                r"""招待ではユーザー名となるメールアドレスと氏名の入力を必須とする。本人と管理者は氏名・表示名を更新できる。氏名の空欄保存は拒否し、表示名はクリアできる。部署とプロジェクトの所属一覧では、現在の閲覧範囲でメールアドレスと氏名・表示名を確認できる。氏名が未登録の既存利用者はログインとAPI利用を続けられ、次回のプロフィール保存時に氏名を登録する。氏名・表示名の変更は実行者と対象者の識別子を使って業務監査に記録する。""",
                (
                    Observation(
                        "Quint",
                        ("profiles.requiredFullNameTest",),
                        r"""未登録の利用者の氏名登録と空欄保存の拒否を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_invitation_requires_login_and_full_name",),
                        r"""ユーザー名と氏名の欠落・空欄では招待を作成しない。""",
                    ),
                    Observation(
                        "Quint",
                        ("profiles.profileTest",),
                        r"""本人・管理者の変更を許可し第三者や古い版の更新を拒否する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_profile_edits_filter_directory_and_audit",),
                        r"""表示名と監査の対象者IDを所属詳細の応答で確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_member_profile_management", "test_invite_email_and_profile_edits"),
                        r"""ブラウザーで招待時の必須入力、所属一覧の氏名と表示名、本人と管理者の更新・表示名の解除、再読込後の値を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""ユーザー管理、所属詳細、モニタリングのメンバー表には、ユーザー名と氏名を別々の列に表示する。氏名が未登録の行も識別でき、表示名を設定してもユーザー名と氏名を確認できる。所属追加・認証情報・操作権限の利用者候補でもユーザー名と氏名を確認できる。""",
                (
                    Observation(
                        "実装検証",
                        ("test_member_profile_management",),
                        r"""管理者が登録した利用者のユーザー名・氏名をユーザー管理と兼務先で確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_project_monitor_shows_members_as_a_table",),
                        r"""モニタリングで氏名の有無が異なる利用者の行を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_load_more_candidates_for_membership",),
                        r"""所属候補のログイン名・氏名・表示名・メールアドレスを照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""プロフィールでは氏名と表示名の入力内容を保存前にプレビューできる。通常幅では入力欄の横、狭い幅では下に表示する。氏名が空欄のときはその欄の近くに理由を示し、表示名を保って氏名を修正できる。表示モードの切替や保存結果を閉じる操作で編集内容を失わない。""",
                (
                    Observation(
                        "実装検証",
                        ("test_profile_preview_keeps_edits", "test_profile_preview_and_invalid_name"),
                        r"""表示のみ：通常幅と390pxの明暗両方で入力とプレビューの配置・内容を照合し、エラー時のフォーカスと表示名、保存後の編集内容を確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/frontend/tests/test_profile_screen.py::test_header_shows_only_saved_name_for_current_account`
- 受入テスト `packages/backend/tests/test_member_profiles.py::test_invitation_requires_login_and_full_name`

- 受入テスト `packages/frontend/tests/test_workspace_screens.py::test_project_monitor_shows_members_as_a_table`
- 受入テスト `packages/frontend/tests/test_required_people_workspace.py::test_load_more_candidates_for_membership`

- 受入テスト `tests/e2e/browser/test_member_profile_console.py::test_member_profile_management` / `directory-names.png`
- 受入テスト `tests/e2e/browser/test_member_profile_console.py::test_admin_invites_member_from_directory` / `directory-invite-entry.png` / `directory-invite-fields.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_member_profile_console.py::test_invite_email_and_profile_edits` / `profile-edits.png`
- 受入テスト `packages/frontend/tests/test_profile_screen.py::test_profile_preview_and_invalid_name`
- 受入テスト `tests/e2e/browser/test_member_profile_console.py::test_profile_preview_keeps_edits` / `profile-preview.png` / `profile-name-error.png`
- 受入テスト `tests/e2e/browser/test_member_profile_console.py::test_consumer_profile_display_and_completion_scenes` / `profile-display-complete.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/aws/test_portal.py::test_cognito_member_lifecycle`
- 受入テスト `packages/backend/tests/test_member_profiles.py::test_profile_edits_filter_directory_and_audit`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_profile_history`""",
        rejected=r"""ログイン名から氏名を推測すると、通称やメールアドレス以外のログイン名を正確に扱えない。

### 変更履歴

- 2026-12-29 AC-01・AC-02 規則変更なし：test_member_profile_management で、プロフィール保存の通知を確認した後、業務操作履歴のリクエストIDと操作を直接指定して変更を照合する。
- 2026-12-28 AC-01・AC-02・AC-03 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：管理者がホームからユーザーを招待した後、再読込した名簿でユーザー名と管理者権限の「なし」を照合する。
- 2026-12-26 AC-03 規則変更なし：基本情報・所属・セキュリティの切り替えで編集を保ち、保存済みの本人名だけを個人メニューに反映する。

- 2026-12-22 AC-03 規則変更なし：test_consumer_profile_display_and_completion_scenes で、本人の表示名入力・配色切替・保存通知を閉じる・保存後再読込を3画面幅の明暗で照合する。

- 2026-12-22 AC-01 規則変更なし：test_admin_invites_member_from_directory で、管理者が追加画面へ進み、連絡先・氏名・所属を指定した招待が同じ一名として一覧に反映されることを3画面幅の明暗で照合する。
- 2026-12-18 AC-01 規則変更なし：本人が表示名を解除した前後で管理者が名簿を再読み込みし、同じ利用者の行が表示名と氏名の表示から氏名だけに切り替わることを照合する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-13 AC-03 規則変更なし：保存前に氏名と表示名を見比べ、入力をやり直さずに氏名の誤りを修正できるようにする。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01 規則変更なし：メール未入力の招待と氏名の空欄保存が確定されず、本人の更新・表示名の解除と管理者の更新を実画面で読み戻せることを追試する。

- 2026-11-25 #48 の画面証跡を受入テスト欄にまとめた。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。

- 2026-11-28 利用者を識別できるよう、ユーザー一覧と選択候補にユーザー名と氏名を併記する。
- 2026-11-28 招待時のユーザー名・氏名と、プロフィール保存時の氏名を必須にした。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 業務判定からHTTP応答への対応を実装再生で照合する。
- 2026-11-29 所属編集で利用者候補を追加表示する受入テストの呼び出しを共通英語名に合わせた。
- 2026-12-02 Cognitoの更新資格で開いた画面セッションを使い、既存の利用権と業務操作を検証する。
- 2026-12-05 プロフィール管理に使うユーザーの招待を専用画面から開始するよう受入手順を更新した。
- 2026-12-07 規則変更なし：test_profile_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="利用者は、ポータルで一覧を開いたとき、アクセスログの結果表をすぐに確認できる.md",
        identifier="REQ-021",
        title="**利用者**は、**ポータル**で一覧を開いたとき、**アクセスログ**の結果表をすぐに確認できる",
        background=r"""期間やリクエストIDが隠れていると、絞り込みを始めるにも現在の対象を確かめるにも余分な操作が必要になる。""",
        purpose=r"""利用者が結果を読みながら、よく使う条件をすぐに確認して変更できるようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""アクセスログと監査履歴では、リクエストIDと期間を最初から表示する。メトリクスでは期間、集計間隔、表示指標を並べる。操作ボタンに下向き三角を付けない。表が画面下端を超える件数なら、結果表に使う画面高の割合は、幅320×高さ640pxで52%以上、390×844pxで62%以上、1366×572pxで65%以上、通常のPC画面で70%以上とする。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_role_screen_layout",
                            "test_access_log_detail_and_support",
                            "test_access_log_table_and_search",
                        ),
                        r"""表示のみ：検索欄と記録を同時に読めること、表の高さと操作ボタンの位置を実画面で確かめる。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""対象API、利用プロジェクト、環境、HTTPステータスと、権限に応じて選べる部署・プロジェクトだけを「詳細条件」にまとめる。対象APIと利用プロジェクトは、候補も適用中の値もないときは表示しない。適用した条件はダイアログを閉じた後も一覧の上で確認できる。キャンセルやEscでは編集中の値を破棄し、検索しない。詳細条件をクリアして適用しても期間などの主な条件は保つ。申請、通知、問い合わせ、部署・プロジェクト、APIキーの一覧は結果を表で示す。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_access_log_detail_and_support",
                            "test_access_log_table_and_search",
                            "test_activity_filters_commit_only_on_apply",
                            "test_log_search_separates_primary_and_optional_filters",
                        ),
                        r"""表示のみ：IDと期間の入力欄、追加条件を取り消した後のフォーカス、適用前後の通信回数と検索対象を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""アクセスログと監査履歴では詳細条件を開閉してもダウンロード操作は同じ行の右端に保つ。期間は相対期間と日時指定を切り替えられる。日時指定では開始と終了をカレンダーで選び、その下で日付とUTC時刻を直接編集できる。適用後は両方の日時を表示し、月間カレンダーは必要なときだけ再表示できる。終了は開始より後で、指定できる期間は31日以内とする。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_access_log_detail_and_support",
                            "test_access_log_calendar_period",
                            "test_personal_log_rejects_more_than_31_days",
                        ),
                        r"""4種類の画面寸法で保存ボタンの座標を比較し、カレンダーで選んだ期間が検索に使われ、本人ログの31日境界では幅390pxと通常幅の明暗で、超過した場合は検索せず、訂正後は本人範囲で一度だけ検索することを確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_portal_controls.py::test_activity_filters_commit_only_on_apply` / `extra-filter-dialog.png` / `extra-filter-applied.png`　必須条件 `logs-wide` `metrics-small`
- 受入テスト `packages/frontend/tests/test_components.py::test_log_search_separates_primary_and_optional_filters`
- 受入テスト `tests/e2e/browser/test_layout.py::test_role_screen_layout` / `log-buttons.png`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_access_log_calendar_period` / `log-period.png` / `log-period-applied.png`
- 受入テスト `tests/e2e/browser/test_personal_log_pagination.py::test_personal_log_rejects_more_than_31_days` / `personal-log-over-31-days.png` / `personal-log-31-day-boundary.png`　必須条件 `390-light` `390-dark` `1440-light` `1440-dark`

- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_access_log_detail_and_support` / `log-list.png` / `log-request-column.png`
- 受入テスト `packages/frontend/tests/test_required_people_logs.py::test_access_log_table_and_search`""",
        rejected=r"""少ない件数を空の行で水増しして表の高さを確保する方式は、実際の件数を分かりにくくするため採用しない。

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：検索欄の開閉をなくしたため、test_access_log_table_initial_disclosure を test_access_log_table_and_search に置き換えた。IDと期間、結果表と詳細へのリンクを一緒に確認し、画面ごとに表の見える高さを検証する。
- 2026-12-29 AC-02 規則変更なし：test_log_search_starts_collapsed_and_shows_active_conditions を test_log_search_separates_primary_and_optional_filters に置き換えた。主な条件を常に表示し、候補も適用値もない追加条件を省く。test_activity_filters_commit_only_on_apply で確定前の取消と適用後の表示を照合する。
- 2026-12-29 AC-03 規則変更なし：詳細条件を開閉しても保存操作が動かないことと、日時指定後にカレンダーを閉じて期間を読み直せることを確かめる。日時の計算と指定可能期間は維持する。
- 2026-12-28 AC-01・AC-02・AC-03 規則変更なし：test_access_log_detail_and_support で、利用者のアクセスログの2ページ目で、実際に開くリクエストIDを操作箇所として採取する。
- 2026-12-28 AC-01 規則変更なし：ガイドの目次で、動画を見るボタンと業務画面を開くボタン、業務を展開する見出しと動画ボタンに間隔を設け、test_role_screen_layout で狭幅・広幅の既存の基準を検査する。
- 2026-12-28 AC-03 規則変更なし：test_access_log_calendar_period で、利用者が期間を選び［条件を適用］を押す自分のアクセスログから手順2の画面例と動画を採取する。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：記録の詳細から問い合わせを開く操作と、元の記録の参照先を確認する。
- 2026-12-26 AC-02 規則変更なし：一覧と詳細の切り替えを追加した画面で、結果表と操作欄の面積・間隔を測定する。

- 2026-12-23 AC-01 規則変更なし：test_access_log_table_initial_disclosure は本人ログの現在の画面を設定したうえで検索条件の初期状態と表の表示を照合する。

- 2026-12-23 AC-02 規則変更なし：同じ一覧検証で本人ログの画面識別子を指定する。監査画面・一覧の要件は維持する。

- 2026-12-19 AC-03 規則変更なし：本人ログの31日境界と訂正後の検索を幅390px・通常幅の明暗で照合する。

- 2026-12-18 AC-03 規則変更なし：本人ログの実ブラウザーで31日1分は送らず、31日ちょうどに直すと本人範囲で一度だけ検索することを確認する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-15 AC-01 規則変更なし：390px幅の個人アクセスログで表内のみを横に移動し、往復しても見出しと各行の列位置、リクエストIDの対応が変わらないことを確認する。
- 2026-12-12 AC-01 規則変更なし：320px幅でヘッダーの操作を残したまま表を70％以上表示し、高さの限られる1366×572でも同じ割合と検索条件の開閉を確認する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-12 規則変更なし：アクセスログ一覧の表示面積を70％以上とする条件を保ち、変異検査で失敗した検査式を区別するため、test_access_log_detail_and_support の失敗メッセージに識別タグだけを追加した。

- 2026-12-07 規則変更なし：test_access_log_calendar_period でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-25 #52 の一覧表示の対象を補った。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。

- 2026-11-28 ボタンに付いた三角が別のメニューを示すように見えるため、一覧の共通部品から取り除いた。
- 2026-11-28 検索フォームの展開で保存操作が移動する問題と、UTC日時の手入力の負担を解消した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 ナビゲーションのリンクから各画面に進み、読み込み後の余白と見出しを端末幅ごとに検証する。
- 2026-11-30 画面への入口を目的別に変更したため、共通ナビゲーションから対象機能へ移動して検証する。
- 2026-12-01 一覧の操作が接していないことを、共通の受入テストで検索条件の展開前後と3つの画面幅で確認する。
- 2026-12-02 一覧から開いた詳細を3つの画面幅で撮影できることを同じブラウザーテストで確認する。
- 2026-12-02 一覧の実寸検査に表の外枠を含め、開閉操作と接触した場合を検出する。
- 2026-12-03 ブラウザーの初期読込を待ってから、画面の表示と操作範囲を検証する。
- 2026-12-04 受入テスト「access_log_calendar_period」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 規則変更なし：役割別画面を巡回する際、分類直下のリンクがヘッダーの表示順と一致することも照合する。
- 2026-12-05 AC-04 作成を中止しても元の一覧をすぐ確認できるよう入力欄を分離した。
- 2026-12-05 受入テスト「credentials_console・access_log_calendar_period」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_role_screen_layout の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-05 個人メニューの追加後も、1366・390・320px幅でアクセスログ表が画面高の70%以上を占めることを照合する。
- 2026-12-06 AC-04 は共通の作成中止要件 [REQ-098 AC-01](REQ-098.md) に移設し、アクセスログの確認目的と分けた。""",
    ),
    RequirementSource(
        path="利用者は、ポータルのヘッダーに検索語を入力したとき、商品と使い方ガイドの候補を開くことができる.md",
        identifier="REQ-093",
        title="**利用者**は、**ポータル**のヘッダーに検索語を入力したとき、**商品**と**使い方ガイド**の候補を開くことができる",
        background=r"""利用者が探すものには、業務で呼び出す商品とポータルの操作手順がある。""",
        purpose=r"""商品名や手順の正式な題名を覚えていなくても、今の画面から必要な情報を探せるようにする。""",
        conditions=(
            Policy(
                "AC-01",
                r"""Ctrl+Kでもヘッダーの検索欄へ移動できる。2文字以上入力すると、閲覧可能な商品とガイド記事をそれぞれハイブリッド検索し、種類と題名を各4件まで表示する。ガイドは商品検索の応答を待たずに表示する。後から商品を画面とガイドの間に加えるときも選択中のガイドにフォーカスを残す。クリックまたは上下キーとEnterで詳細を開ける。入力欄でEnterを押すとカタログで商品と関連する記事を確認できる。後から届いた古い検索結果は表示しない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_header_search_suggestions",
                            "test_catalog_demo_search_tags_comparison",
                            "test_superseded_suggestions",
                            "test_header_keeps_latest_suggestions",
                            "test_header_guide_does_not_wait_for_catalog",
                        ),
                        r"""表示のみ：ブラウザー上の候補と遷移先、遅い商品検索によらないガイドの選択とフォーカス、入力変更後の旧応答を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_catalog_keyboard_repeat_keeps_focus",),
                        r"""表示のみ：検索候補からEscapeで検索欄に戻り、候補を開かず検索語とフォーカスを維持する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""2文字以上入力すると、現在のメニューに表示される画面の正式名・メニュー名を部分一致で探し、完全一致、前方一致の順に優先して最大4件を商品候補より先に表示する。画面候補は商品検索の応答を待たずに選んで移動できる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_header_search_suggestions",
                            "test_screen_shortcuts",
                            "test_header_keeps_latest_suggestions",
                        ),
                        r"""表示のみ：閲覧者のメニューに表示される画面候補とキーボードでの遷移を確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_catalog_demo_scenes.py::test_catalog_demo_search_tags_comparison` / `catalog-demo-header.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_portal.py::test_header_search_suggestions` / `suggestions.png`
- 受入テスト `tests/e2e/browser/test_catalog_keyboard_return.py::test_catalog_keyboard_repeat_keeps_focus` / `candidate-closed.png`　必須条件 `mobile-light` `desktop-dark`
- 受入テスト `packages/frontend/tests/test_header_search.py::test_superseded_suggestions`
- 受入テスト `tests/e2e/browser/test_header_guide_independent.py::test_header_guide_does_not_wait_for_catalog` / `guide-before.png` / `guide-after.png`　必須条件 `mobile-dark` `desktop-light` `desktop-unavailable`
- 受入テスト `tests/e2e/browser/test_header_search_race.py::test_header_keeps_latest_suggestions` / `header-local.png` / `header-new.png`　必須条件 `mobile-dark` `desktop-light`
- 受入テスト `tests/e2e/browser/test_portal.py::test_header_search_suggestions` / `screen-shortcut.png`
- 受入テスト `packages/frontend/tests/test_header_search.py::test_screen_shortcuts`""",
        rejected=r"""入力のたびにカタログ画面へ移ると、今の作業を続けながら候補を確認できない。

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：test_catalog_demo_search_tags_comparison、test_catalog_keyboard_repeat_keeps_focus で、ヘッダー検索から進むカタログでタグを直接指定し、詳細と一覧をキーボードで往復して再取得の時点とフォーカスを確認する。
- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：ヘッダーに十分な幅がないときは案内を「検索」に短縮し、Ctrl+Kからも候補を選べるようにした。

- 2026-12-21 AC-01 規則変更なし：検索候補からEscapeで検索欄に戻り、候補を開かず検索語とフォーカスを維持する。
- 2026-12-21 AC-01 規則変更なし：第2編0秒の横断検索で、同じ入力に実商品の候補とガイドを並べて表示する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-13 AC-01 規則変更なし：遅れて届いた応答の検証でも、現在の候補に旧結果が入らないことを確かめる。商品候補の挿入先は応答時の候補一覧から取得する。
- 2026-12-13 AC-01 規則変更なし：ローカルのガイドは商品検索を待たずに表示し、合流時にフォーカスを維持する。権限と検索結果の上限は変えない。
- 2026-12-13 AC-01 規則変更なし：二つの検索への応答を逆順に返し、新しい候補だけが残ることを狭幅と通常幅の実画面で照合する。
- 2026-12-13 AC-02 規則変更なし：商品応答の到着前に、画面候補を表示することを確認する。

- 2026-12-02 メニューをスクロールせず、ヘッダーから画面名で移動できるようにした。

- 2026-11-28 APIとマニュアルをヘッダーから横断して探せるようにした。
- 2026-12-03 サーバーが返す許可画面を使用し、ヘッダーの画面検索で権限外の候補を除くことを確認する。""",
    ),
    RequirementSource(
        path="利用者は、ポータルの操作に迷ったとき、使い方ガイドを検索できる.md",
        identifier="REQ-022",
        title="**利用者**は、**ポータル**の操作に迷ったとき、**使い方ガイド**を検索できる",
        background=r"""**ポータル**では、同じ目的でも役割により操作の入口が異なる。""",
        purpose=r"""操作名が分からなくても、自分の業務と役割から手順を見つけられるようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""**使い方ガイド**を画面に組み込む。利用者・提供者・管理者が語句と意味で探し、該当画面に移動できるようにする。画面例には架空のデータを使い、入力やボタン操作を無効にする。操作箇所の抜粋と別タブの全体画面は、開いた時点のポータルの表示モードに従う。端末設定を選んだときは端末の明暗に従う。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_every_guide_has_an_inert_example_and_ordered_steps",
                            "test_publish_and_apply_from_product_page",
                            "test_monthly_latency_view",
                            "test_usage_guide",
                            "test_catalog_guide_entry_shows_tag",
                            "test_guide_whole_view_modes",
                        ),
                        r"""表示のみ：ガイドの検索語と業務の種類を最初から表示し、記事から戻っても条件とフォーカスを保つ。役割別ガイドの内容と入力不可の部品を実際に描画する。端末とポータルの明暗が同じ場合と異なる場合に、抜粋と別タブへ反映することを確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_guide_entry_roundtrip",),
                        r"""表示のみ：横断検索のマニュアル候補をキーボードで選ぶと、目次と同じAPIキーのガイド記事を開ける。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""役割別のクイックスタートでは、利用者・提供者・管理者を切り替え、目次から選んだ手順の画面例と記事を確認できる。本人に許可された操作先だけを案内する。目的別の一覧からも各記事を開ける。番号付きの各手順の直下で、操作箇所を確認できる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_usage_guide",
                            "test_catalog_guide_entry_shows_tag",
                            "test_guide_indexes_authorized_screens",
                        ),
                        r"""表示のみ：役割と目次をキーボードで切り替え、選んだ手順の閲覧専用の例、記事と次の手順を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_guide_entry_roundtrip",),
                        r"""表示のみ：目的別の一覧から記事を実際に選び、記事と生成された操作条件を往復できることを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""各手順の直下に、実画面のHTML部品から操作箇所を抜粋し、赤枠付きで表示する。画面全体を確認したいときは、同じ手順を架空データで再現した閲覧専用のHTMLを別タブで開ける。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_every_guide_has_an_inert_example_and_ordered_steps",
                            "test_usage_guide",
                            "test_guide_catalog_search_spacing",
                            "test_catalog_guide_entry_shows_tag",
                            "test_guide_whole_view_modes",
                            "test_guide_walkthrough",
                            "test_guide_example_requires_the_operated_screen",
                        ),
                        r"""表示のみ：各手順の赤枠とリンクを確認する。明暗の抜粋と別タブで赤枠の色・線・寸法が一致し、狭幅の検索手順では入力欄と操作が重ならない。全体表示の実物が揃った版では、各手順のリンクを一度ずつ開き、同じ配信元、指定の操作箇所、閲覧専用の形式を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""使い方ガイドの画面別索引に、本人が閲覧できる全画面の業務目的と操作の入口を掲載する。対象を選ぶ必要がある画面は一覧か登録済みの選択肢から開き、画面例を使う記事には索引から移動できる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_guide_indexes_authorized_screens",
                            "test_usage_guide",
                            "test_catalog_guide_entry_shows_tag",
                            "test_guide_entry_roundtrip",
                        ),
                        r"""表示のみ：一覧の表示と本人照会の許可画面を権限ごとに照合し、実在する入口への遷移を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""ログイン中の本人は利用者の操作動画を閲覧できる。提供先のある提供者、リーダー、監査担当、管理者の業務は該当する役割に限る。映像に登場する役割のすべてを満たすことを索引と映像の分割取得ごとに確認する。提供者が管理者を兼ねないときは、公開審査から管理者の場面を外した版と再計算した時刻だけを返す。全20編の通し版は全役割を持つ本人に限る。""",
                (
                    Observation(
                        "Quint",
                        ("guidevideos.permittedEditionsTest",),
                        r"""兼務の付与と解除に応じ、役割をまたぐ映像や管理者の場面を含む版を区別する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_guide_video_roles_and_ranges",
                            "test_guide_video_rejects_stale_or_missing_media",
                            "test_guide_edition_roles_and_offsets",
                            "test_guide_video_playback",
                        ),
                        r"""認証済みのAPIで、索引の絞り込み、権限外の直接取得拒否、未発行・世代交代後の取得拒否を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-06",
                r"""業務画面またはガイドの手順から対応する動画を、開始位置で停止して開く。複数の業務が同じ画面を使うときは業務を選べる。日本語字幕、手順と再生速度の選択、シーク、キーボード操作と狭幅表示を提供し、閉じると入力を残して起点へフォーカスを戻す。配備版と一致しない、未生成、取得・検証失敗の場合も文章と画面例で操作を続けられる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_guide_video_entries_and_position",
                            "test_guide_video_download_requires_each_part_and_digest",
                            "test_guide_video_focus_caption_and_cleanup",
                            "test_guide_video_discard_delayed_or_failed_requests",
                            "test_guide_video_playback",
                        ),
                        r"""表示のみ：役割ごとの操作位置を索引と照合し、再生前後の入力、フォーカス、字幕、手順移動、失敗時の案内をブラウザーで確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/frontend/tests/test_guide_video_menu.py::test_guide_video_entries_and_position`
- 受入テスト `packages/frontend/tests/test_guide_video_player.py::test_guide_video_download_requires_each_part_and_digest`
- 受入テスト `packages/frontend/tests/test_guide_video_player.py::test_guide_video_focus_caption_and_cleanup`
- 受入テスト `packages/frontend/tests/test_guide_video_player.py::test_guide_video_discard_delayed_or_failed_requests`
- 受入テスト `tests/e2e/browser/test_guide_video_playback.py::test_guide_video_playback` / `video-fallback.png`
- 配備後テスト `tests/e2e/deployed/test_portal.py::test_deployed_guide_video`
- 受入テスト `packages/backend/tests/test_quint_guide_videos.py::test_permitted_guide_editions`
- 受入テスト `packages/backend/tests/test_guide_videos.py::test_guide_video_roles_and_ranges`
- 受入テスト `packages/backend/tests/test_guide_videos.py::test_guide_video_rejects_stale_or_missing_media`
- 受入テスト `tests/architecture/frontend/test_video_release.py::test_guide_edition_roles_and_offsets`
- 公開操作 `portal/guideVideos` → `packages/backend/tests/test_guide_videos.py::test_guide_video_roles_and_ranges`
- 公開操作 `portal/guideVideoPart` → `packages/backend/tests/test_guide_videos.py::test_guide_video_roles_and_ranges`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_publish_and_apply_from_product_page` / `review-progress.png`
- 受入テスト `tests/e2e/browser/test_monthly_latency.py::test_monthly_latency_view` / `monthly-latency.png`
- 受入テスト `packages/frontend/tests/test_components.py::test_guide_indexes_authorized_screens`
- 受入テスト `packages/frontend/tests/test_required_guide.py::test_every_guide_has_an_inert_example_and_ordered_steps`

- 受入テスト `tests/e2e/browser/test_usage_guide.py::test_usage_guide` / `credential.png`
- 受入テスト `tests/e2e/browser/test_catalog_guide_entry.py::test_catalog_guide_entry_shows_tag` / `catalog-guide-tag.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_catalog_guide_layout.py::test_guide_catalog_search_spacing` / `catalog-preview-320.png` / `catalog-preview-390.png`
- 受入テスト `tests/e2e/browser/test_usage_guide.py::test_guide_walkthrough` / `walkthrough.png`
- 受入テスト `tests/architecture/frontend/test_guide_coverage.py::test_guide_example_requires_the_operated_screen`
- 受入テスト `tests/e2e/browser/test_guide_entry_roundtrip.py::test_guide_entry_roundtrip` / `article-from-index.png` / `article-operation-condition.png` / `article-back-from-reference.png` / `actual-key-screen.png` / `article-search-choice.png`
- 受入テスト `tests/e2e/browser/test_usage_guide.py::test_guide_whole_view_modes` / `light-dark.png` / `dark-light.png`

- 配備後テスト `tests/e2e/deployed/test_origin_boundary.py::test_deployed_guide_pages`

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：検索欄の開閉を省き、test_usage_guide で初期表示と記事から戻ったときの検索条件、フォーカスを確認する。
- 2026-12-28 AC-01・AC-02・AC-03・AC-06 規則変更なし：申請・変更・公開・アクセスログの見本は各業務の操作直前を示す。ユーザー管理と部署・プロジェクトの見出しを揃える。test_guide_example_requires_the_operated_screen で記事内の見本や監査担当者の別画面を拒む。test_usage_guide と test_guide_walkthrough で各対象を囲む赤枠を直接検査し、全手順で太さと間隔、別タブでは折り返したリクエストID全体を囲む一つの枠も確認する。
- 2026-12-28 AC-01・AC-02・AC-06 規則変更なし：届いた申請の確認手順では利用目的を強調し、表の左右への移動を案内する。test_guide_walkthrough で幅320pxの別タブでも「利用目的」「承認」「権限を取り消す」の赤枠を表の内側に表示できることを確認する。
- 2026-12-28 AC-01・AC-02・AC-03・AC-04・AC-06 規則変更なし：利用者のアクセスログから画面例を採取する。認証方式と申請対象のタブと選択欄を実画面と同じ幅で切り替え、test_guide_walkthrough で記事・画面例と字幕の名称を照合する。
- 2026-12-28 AC-05・AC-06 本人の役割と配備版に合う動画をガイド・業務画面から開き、利用できない場合も文章と画面例で続けられるようにする。
- 2026-12-28 AC-01・AC-02・AC-04 規則変更なし：別ページの操作条件から記事へ戻るときにポータルの再起動を待つ。記事と実画面を往復しても動画・索引を先読みしないことを確認する。
- 2026-12-28 AC-01・AC-02・AC-03・AC-04 規則変更なし：刷新後のホーム、タブと一覧に合わせ、業務ごとの手順と記事を結ぶ。初見の模擬試験で迷った申請条件、承認範囲、招待結果の照合箇所を明記する。

- 2026-12-27 AC-03 規則変更なし：ガイドの操作名と手順を、チャットの質問例と商品ごとの各ページに合わせる。
- 2026-12-26 AC-01・AC-02 規則変更なし：登録の段階や認証方式と同じ入力欄を操作例に示す。役割別の目次から操作例を選び、本人に許可された操作先や手順の記事に移れるようにする。

- 2026-12-24 AC-03 規則変更なし：現行ガイドから参照されない旧検索結果コンテナのCSSだけを取り除く。現役の一覧と空表示の非表示条件、操作箇所の抜粋と閲覧専用画面の表示規則は維持する。

- 2026-12-23 AC-03・AC-04 規則変更なし：既存記事の追加操作説明を画面ラベルと業務試験に結び付け、同じ受入条件のアンカー、手順と結果を生成した操作条件でも照合する。

- 2026-12-21 AC-03 規則変更なし：集約した画面例の全手順を記事から一度ずつ別タブで開き、同じ配信元、操作箇所、閲覧専用の形式を確認する。明暗の全組合せは従来の代表画面で確認する。

- 2026-12-18 AC-01 規則変更なし：関連する受入テストで、タスクボードの承認前確認を経て既存の審査・保存・表示の結果を照合する。""",
        rejected=r"""外部のマニュアルを別途探す運用は採用しない。

### 変更履歴

- 2026-12-22 AC-01・AC-02・AC-04 規則変更なし：test_guide_entry_roundtrip で、目次と横断検索から同じ記事へ進み、生成した操作条件の戻りリンクと実画面から元の記事に戻る。業務APIに書き込まず案内をたどれることを確認する。

- 2026-12-14 規則変更なし：test_publish_and_apply_from_product_page の申請前の仕様確認を第04編の撮影と共通化し、応答仕様と実行不可の検査を維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-23 AC-01 規則変更なし：test_catalog_guide_entry_shows_tag でタグ入力を含む操作例を3幅明暗で描画し、入力不可と権限内のカタログへの遷移を照合する。

- 2026-12-23 AC-03 規則変更なし：同じ操作例のタグの赤枠を確認する。

- 2026-12-23 AC-04 規則変更なし：同じ利用者に許可されたカタログへ遷移する。

- 2026-12-14 AC-03 規則変更なし：使い方ガイドの赤枠を共通の色・太さ・余白で描き、抜粋と別タブの両方を明暗の組合せで照合する。

- 2026-12-13 AC-03 規則変更なし：320pxと390pxで検索手順の入力欄とボタンが重ならないことを検証する。

- 2026-12-13 AC-01 規則変更なし：記事からブラウザーの戻る操作を行うと、検索条件の開閉、検索語、業務の種類、元の記事へのフォーカスを復元することを検査する。

- 2026-12-12 AC-01 規則変更なし：赤枠付きの別タブ見本にもポータルの明暗を反映する。架空データと操作・API通信の無効化は従来どおりとする。

- 2026-12-12 規則変更なし：左ナビの「APIを探す」からガイドを開き、権限別の記事・検索・業務に到達することを照合する。
- 2026-12-11 AC-04 規則変更なし：組織の所属を追加するとき名簿にある人を選ぶ方法と、編集中に退会した人の扱いを操作ガイドに記載する。

- 2026-12-11 AC-04 規則変更なし：重複所属で組織の移管が止まった場合に、移管先で解除して再試行する手順を操作ガイドに記載する。

- 2026-12-11 AC-04 規則変更なし：未使用の部署とプロジェクトの削除手順と、削除できない場合に表示される理由を操作ガイドに記載する。

- 2026-12-11 AC-04 規則変更なし：環境別の自動承認の条件と、終了した公開申請を最初の段階から再申請する手順を操作ガイドに記載する。

- 2026-12-11 AC-04 規則変更なし：所属先の公開範囲、名簿の列、プロジェクトモニタリングの操作と結果を操作ガイドに記載する。

- 2026-12-11 AC-04 規則変更なし：委任接続先の選択と、掲載を取り下げて新規受付だけを止める手順を操作ガイドに記載する。

- 2026-12-11 AC-04 規則変更なし：リクエストIDから呼び出しの実行者・提供元・対象を確認し、判断操作のIDで理由を読む手順を操作ガイドに記載する。

- 2026-12-11 AC-04 規則変更なし：共同・個人・所属先がない場合に選ぶ申請対象と、申請者が承認・却下の理由を確認する手順を操作ガイドに記載する。

- 2026-12-11 AC-04 規則変更なし：OpenAPIの入力例を修正し、保存後にYAMLで確認する手順を操作ガイドに記載する。

- 2026-12-11 AC-04 規則変更なし：審査担当を解除する手順と、問い合わせた本人が回答を確認して完了する手順を操作ガイドに記載する。

- 2026-12-11 AC-04 規則変更なし：商品利用状況の集計範囲と履歴を読む手順を操作ガイドに記載する。

- 2026-12-11 AC-04 規則変更なし：未保存の承認経路の試行を操作ガイドに記載する。

- 2026-12-11 AC-04 規則変更なし：メトリクスの同値と記録がない場合の表示を操作ガイドに記載する。

- 2026-12-11 AC-04 規則変更なし：利用状況でグラフだけが取得できない場合の表示と再読み込みの手順を操作ガイドに記載する。

- 2026-12-11 AC-04 規則変更なし：招待とプロフィール更新の必須入力、表示名の解除を操作ガイドに記載する。

- 2026-12-11 AC-04 規則変更なし：宛先の登録名・識別子と、提供者が商品・環境を確認する手順を操作ガイドに記載する。

- 2026-12-11 AC-04 規則変更なし：API仕様のスキーマとデータモデルの見方、JSONのコピー操作をガイドに記載する。
- 2026-12-11 AC-04 規則変更なし：公開審査の進捗と、取り下げ・却下の後の次回の承認順を確認する手順をガイドに記載する。
- 2026-12-11 AC-04 規則変更なし：共通の操作結果を閉じるボタンと、入力を保ったまま続ける手順を操作ガイドに掲載する。
- 2026-12-11 AC-04 規則変更なし：商品を更新する提供者に、保存前の環境別の件数とOpenAPIの差分の見方を案内し、実画面と照合する。
- 2026-12-10 AC-04 規則変更なし：名簿障害後の再試行と旧セッションの再ログインについて、ガイドの案内と役割別の実画面試験を対応付ける。
- 2026-12-09 test_guide_walkthrough で、機能別の対象者・手順・操作結果を掲載した記事を確認する。

- 2026-12-07 記事を起点にして商品公開・利用申請・月間応答の実業務結果を照合し、各手順と業務E2Eの対応を画面仕様書に表示する。

- 2026-11-25 閲覧専用の画面例と手順の順序を単体テストでも確認できるようにした。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 ガイドへの案内リンクから移動し、狭幅でも検索条件から外れた項目が隠れることを確認する。
- 2026-12-02 役割別の読む順番と、各手順の直下で操作箇所を確認できる画面例を追加した。
- 2026-12-02 全記事の手順・赤枠・操作先を個別に追試し、役割別の順路と実操作の成功を照合する。
- 2026-12-03 AC-01・AC-02 規則変更なし：理由欄、保存結果、時刻の基準を業務画面と照合し、既存の受入証跡を継続する。
- 2026-12-04 AC-03 規則変更なし：実際の配置と操作箇所を見比べられるよう、業務画面の写真と赤枠の抜粋を手順ごとに確認する。
- 2026-12-05 規則変更なし：記事先頭の「使い方ガイドへ戻る」リンクから一覧に戻る手順に更新した。
- 2026-12-05 AC-03 規則変更なし：JPEGを廃止し、HTMLの抜粋と閲覧専用の全体画面で操作箇所を示す。
- 2026-12-07 AC-04 画面別の操作先を画面登録から生成し、本人に許可された画面と一覧の一致、目的、関連記事、対象を選ぶ入口を検証する。""",
    ),
    RequirementSource(
        path="利用者は、ポータルの配色を選ぶとき、表示モードを変更できる.md",
        identifier="REQ-023",
        title="**利用者**は、**ポータル**の配色を選ぶとき、**表示モード**を変更できる",
        background=r"""**表示モード**は画面上部で選択できる。""",
        purpose=r"""周囲の明るさに合わせ、入力を続けながら画面を読みやすくするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""初期表示は端末設定に従う。切替後も入力値を保持し、再読み込み後も選択を引き継ぐ。カタログの本文や操作ラベルは両モードでコントラスト比4.5対1以上とする。表示モードのアイコンは通知のベルと中心の高さを揃える。メニューは操作位置の下に収め、端末設定、ライト、ダークを末尾まで表示する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_console_visual_modes",
                            "test_theme_is_applied_and_remembered",
                            "test_header_controls_align_and_show_complete_options",
                        ),
                        r"""表示のみ：配色とコントラスト、幅320〜1440pxでのアイコンの中心、メニューの位置と文字の表示範囲、再読み込み後の選択値をブラウザーで測定する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""その画面の主操作は青紫の塗りつぶしとし、画面移動や入力例の反映などの補助操作は作業面と同系色の背景と枠線を使う。削除・失効などの危険操作には赤系の文字と二重枠を使い、確定前に対象と影響を示して確認する。取り消した場合は更新を送信しない。明色と暗色のどちらでも操作の役割を保ち、処理中は操作ラベルと同じ色のアイコンを表示する。単に無効な操作には処理中のアイコンを表示しない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_publication_button_intents",
                            "test_console_visual_modes",
                            "test_provider_changes_traffic_limits",
                            "test_busy_icon_follows_button_color",
                            "test_portal_palette_separates_operation_states_light",
                            "test_portal_palette_separates_operation_states_dark",
                            "test_close_result_banner_keeps_draft",
                        ),
                        r"""表示のみ：操作の役割、明暗の配色、待機中と無効の区別を実装で観測する。共有送信枠の解除では商品名と環境、全プロジェクトへの影響を示し、取消時の入力保持と未送信、確定後の一度だけの送信を照合する。認証前後の成功・エラーの案内と閉じるボタンも明暗で観測する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""ヘッダーの継手マークは、輪郭のある二つの輪とマイナス35度の傾きを保つ。明色と暗色で従来の輪の色を使い、単色の背景タイルに置き換えない。""",
                (
                    Observation(
                        "実装検証",
                        ("test_console_visual_modes",),
                        r"""表示のみ：明暗の実画面で背景、二つの輪の輪郭色と傾きを測定する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_portal_controls.py::test_header_controls_align_and_show_complete_options` / `mode-picker-wide.png` / `mode-picker-narrow.png`
- 受入テスト `tests/e2e/browser/test_portal.py::test_console_visual_modes` / `dark.png`
- 受入テスト `packages/frontend/tests/test_required_guide_navigation.py::test_theme_is_applied_and_remembered`

- 受入テスト `packages/frontend/tests/test_components.py::test_publication_button_intents`
- 受入テスト `tests/e2e/browser/test_traffic_limits.py::test_provider_changes_traffic_limits` / `shared-traffic-limit.png`
- 受入テスト `tests/e2e/browser/test_busy_icon.py::test_busy_icon_follows_button_color` / `busy-primary-dark.png`
- 受入テスト `tests/e2e/browser/test_theme_contract.py::test_portal_palette_separates_operation_states_light` / `theme-contract-light.png`
- 受入テスト `tests/e2e/browser/test_theme_contract.py::test_portal_palette_separates_operation_states_dark` / `theme-contract-dark.png`

- 受入テスト `tests/e2e/browser/test_portal.py::test_close_result_banner_keeps_draft` / `notice-light-status.png` / `notice-light-alert.png` / `notice-dark-status.png` / `notice-dark-alert.png`

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：表示モードの位置と選択肢の表示領域を確認し、画面幅に応じた文言の欠けを防ぐ。
- 2026-12-28 AC-01・AC-02・AC-03 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01、AC-02、AC-03 規則変更なし：再読み込みでポータルの見出しが表示された後に、保存した配色と端末設定を確認する。
- 2026-12-26 AC-02 規則変更なし：カタログの検索を主操作とし、個人メニューを開いてログアウトの通常時の色も両配色で検証する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-14 AC-02 規則変更なし：危険操作の確認漏れを防ぐため、共有送信枠の解除を例に対象と影響の確認、取消時の未送信を検証する。権限と解除の効果は変えない。
- 2026-12-14 AC-02 規則変更なし：認証前後の成功・エラーの案内と閉じるボタンについて、明暗別の文字コントラストと役割を実画面で照合する。

- 2026-12-12 AC-01 規則変更なし：記事を再描画せずに開く見本の表示版も切り替わることを確認する。

- 2026-11-25 d3ab6ab で検証している配色の保存と操作中の切替を受入条件にした。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 テーマを変えた後も未保存の商品名を保ち、離脱確認を承諾すると検索へ進むことを確認する。
- 2026-11-29 表示設定を切り替えたあとの共通検索で、新しい検索欄の名前と未保存入力を保護する確認操作を照合する。
- 2026-12-02 表示モード切替後の離脱確認を、新しい「画面・API・マニュアルを検索」欄からの遷移で検証する。
- 2026-12-02 確定操作と画面内の変更を押す前に見分けられるよう、ボタンの配色を統一した。


- 2026-12-02 受入試験で必須表示を含むAPI名のラベルから編集中の商品を操作する。
- 2026-12-05 運用操作の対象・影響・理由を確定前に確認し、取消時は更新しないことを検証する。
- 2026-12-12 AC-02 規則変更なし：現行の継手マーク版の業務デモに合わせ、明暗共通で主操作・補助・危険操作を区別する。確定前の確認や操作の権限は変更しない。
- 2026-12-12 AC-03 規則変更なし：元の継手マークの輪郭と角度を明暗テーマの描画で保証する。
- 2026-12-12 AC-02 規則変更なし：明色と暗色を同じ表示契約の独立した受入テストに分け、各ケースで撮影した1枚をそのケースの証跡として照合する。

- 2026-12-18 AC-02 規則変更なし：関連する受入テストで、タスクボードの承認前確認を経て既存の審査・保存・表示の結果を照合する。""",
    ),
    RequirementSource(
        path="利用者は、ポータルを狭い画面で開いたとき、カタログを閲覧できる.md",
        identifier="REQ-024",
        title="**利用者**は、**ポータル**を狭い画面で開いたとき、**カタログ**を閲覧できる",
        background=r"""<!-- 形式モデル compositions/inputlabels.qnt -->

商品一覧には長い識別子や応答が含まれる。""",
        purpose=r"""小さな画面やキーボードでも検索条件と結果を見失わず操作するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""カタログではキーワード・提供環境・タグ・表示件数を初めから表示する。広幅で横に並べ、狭幅では検索語と操作を上段に、環境・タグ・表示件数を下段にまとめる。十分な行数があるときは1440×960pxで画面高の70%以上、390×844pxで65%以上、320×640pxで55%以上に結果表を表示する。320pxと390px幅の公開カタログでは、フォーカスできる表の中だけを横にスクロールする。先頭のAPI名と利用状態を固定して列を見比べられるようにし、ヘッダーのメニューを開閉できるようにする。入力ラベル・フォーカス枠・状態名を表示する。商品一覧は1ページ12件とし、検索し直したら先頭に戻す。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_large_catalog",
                            "test_search_resets_page_and_submits_filters",
                            "test_mobile_catalog_comparison",
                            "test_catalog_search_width_after_filter",
                        ),
                        r"""表示のみ：狭幅での表寸法とページ送り、キーボードでの表内スクロール、API名を固定して各列を見る動きと、ページ全体がはみ出さないことをブラウザーで確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""部署・プロジェクトの表でも狭幅では表内を横にスクロールできる。メトリクスの各時間帯には幅24px以上の操作領域を設ける。""",
                (
                    Observation(
                        "実装検証",
                        ("test_large_catalog", "test_search_resets_page_and_submits_filters"),
                        r"""狭幅での表寸法、ページング、スクロールをブラウザーで確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""ログイン後の各画面では、APIクライアントと同じ見出し部品に画面名を表示する。本文の上端から最初の要素までの余白は通常24px、画面幅780px以下では16pxとする。関連ページのタブは見出しの直下に、監査履歴と業務操作履歴では見出しの横に同じ順序で並べ、選択中のページを示す。タブを切り替えても同じ位置からキーボードで操作できるようにする。操作結果の通知は見出しとタブの後に表示する。

明色・暗色の1440px幅と390px幅で文字の大きさを2倍にしても、公開詳細の長いAPI名、空白のないAPIのパス、等幅の入力例を折り返し、末尾まで読めるようにする。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_role_screen_layout",
                            "test_task_pages_keep_navigation",
                            "test_directory_pages_keep_navigation",
                        ),
                        r"""表示のみ：各画面の主見出しの数と上余白をブラウザーで確認する。タスクと問い合わせ、通知、ユーザー管理、組織を往復し、タブの順序・位置・現在地とキーボードのフォーカスを照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_long_product_labels_with_enlarged_text",),
                        r"""表示のみ：合成商品の文字を2倍にし、長いAPI名、パス、入力例の描画が画面内に収まることを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""左ナビに権限別の近道を置く。「すべてのメニュー」には目的別メニューを一つだけ置き、APIを探す・使う・提供する、タスク、組織・管理のうち閲覧できる分類を並べる。ヘッダーでは開閉ボタンと現在地を同じ行に置く。狭幅で画面名が長い場合も親へのリンクを残し、ページ全体を横にスクロールさせない。画面幅1440pxでは左ナビ幅212px、ヘッダーの高さ68px、本文の左右余白36pxを基準とする。""",
                (
                    Observation(
                        "実装検証",
                        ("test_role_screen_layout", "test_project_header_scroll"),
                        r"""表示のみ：現在地と開閉ボタンが一行に収まり、広幅の寸法、左ナビの末尾へのキーボード移動、320px幅で長いガイド記事名と親リンクを表示してもページ全体が横にあふれないことを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""全画面で必須入力のラベル先頭に赤いアスタリスクを表示し、任意入力には表示しない。末尾の「必須」「任意」は併記できる。OpenAPIのパス・必須指定、提供者が設定した申請項目、画面操作により変化する条件にも同じ規則を適用する。入力項目の仕様から照合ケースを生成し、項目の登録漏れ、ラベルの欠落、テストの未実行を検出する。登録時・編集時ともAPI名とOpenAPI定義を必須とし、接続先は1環境以上を選ぶグループの見出しに必須記号を付ける。既存データで開いた各編集画面でも、保存に必要な項目とラベルを照合する。

提供者が設定した必須項目は、文字を2倍にしても長いラベルの末尾と必須記号を読めるようにする。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_model_input_label",
                            "test_editor_required_labels",
                            "test_required_label_colors",
                            "test_save_public_destination",
                        ),
                        r"""表示のみ：形式モデルの全項目の必須属性と、ライト・ダーク配色でラベル先頭の記号を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_long_product_labels_with_enlarged_text",),
                        r"""表示のみ：提供者が設定した必須項目の文字を2倍にし、ラベルの末尾と必須記号を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-06",
                r"""「自分の申請」の「APIを開く」と「APIクライアントで開く」を含め、共通ボタン同士は横並びでも折り返しても16px以上離す。各画面のボタン、リンク、入力欄、ラベル、開閉操作の独立したクリック領域は4px以上離す。カレンダー内の日付は2px以上離し、連続する時間帯を表すグラフの棒は接しても重ならないようにする。本文内の表の外枠と表外の操作は8px以上離し、開閉前後に確認する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_role_screen_layout", "test_table_action_clearance"),
                        r"""表示のみ：承認済みの申請を用意し、各権限のメニューと詳細で操作領域の間隔をブラウザーで実測する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_editor_keeps_input_on_error_and_session_expiry",),
                        r"""表示のみ：提供者の商品登録で識別名と接続先の項目別エラーを開き、390px幅で既存の共通測定を使って表示中の操作の間隔を確認する。公開HTTPSを選んだときのURL欄のエラーも同じ測定に含める。狭幅と通常幅で説明欄とプレビューの配置を比べ、無効入力を送信しないことを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-07",
                r"""詳細画面では本文の左上に、対応する一覧名と「へ戻る」を示す下線付きリンクを置く。共有URLから開いた場合も同じ位置から一覧に移動できる。""",
                (
                    Observation(
                        "実装検証",
                        ("test_detail_list_return", "test_role_screen_layout"),
                        r"""表示のみ：詳細の先頭にあるリンクの名前、戻り先、下線とキーボード操作を検証する。""",
                    ),
                ),
            ),
            Policy(
                "AC-08",
                r"""一覧では先頭と最終ページ、現在地の前後の連番、遠方の十・百などの節目を選べる。外部名簿のように次のカーソルだけが得られる一覧では、取得済みと次に開けるページ番号を表示する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_large_catalog", "test_graded_page_numbers"),
                        r"""表示のみ：近傍・桁ごとの節目と最終番号から該当商品へ移動できることを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-09",
                r"""左ナビで分類を選ぶと先頭画面を開き、閲覧できる子項目を画面定義の順に表示する。展開中の分類を再度選ぶと子項目を閉じる。狭幅では子項目を選ぶとナビを閉じて移動先の主見出しにフォーカスを移す。Escでは移動せず開閉ボタンに戻る。ブラウザーで戻ったときは履歴先の現在地を表示し、狭幅ではナビを閉じる。""",
                (
                    Observation(
                        "実装検証",
                        ("test_role_screen_layout", "test_large_catalog", "test_project_header_scroll"),
                        r"""表示のみ：各役割で左ナビから業務画面に到達し、390px幅で展開・折りたたみ、子項目の選択、Esc、履歴移動を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-10",
                r"""役割別の主要業務では、主操作、判断前の対象、取消、元の一覧への復帰をキーボードでも確認する。権限と画面幅別の全画面写真には役割・画面・コミットを添え、ホームの初回表示と再表示は同じ端末条件で別々に測る。""",
                (
                    Observation(
                        "実装検証",
                        ("test_role_screen_layout", "test_publish_and_apply_from_product_page"),
                        r"""表示のみ：全メニューの写真、初回・再表示の時間、審査直前の内容と戻り先を記録する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_logged_in_route_baseline",
                            "test_login_route_baseline",
                        ),
                        r"""表示のみ：登録画面と試験の抜けを照合し、実ブラウザーで役割と画面幅ごとの写真、ホームの初回と再表示、代表操作の回数を記録する。認証情報は撮影時に伏せる。""",
                    ),
                ),
            ),
            Policy(
                "AC-11",
                r"""部署・プロジェクト・属性値は階層名で並べ替え、一覧から開いた詳細では広幅で同じページの一覧を左に、選択対象を右に表示する。390pxでは専用の詳細に切り替え、一覧は表内で横に移動する。申請の入力と確認、掲載内容の編集とプレビューは狭幅で縦に並べる。詳細から戻ると、同じ一覧の検索条件、並び順、ページと、再取得できた対象の位置とフォーカスを復元する。元の行を再取得できないときは、条件を保った同じ一覧の見出しに戻り、別の行を選ばない。認証情報は復帰用に保存しない。ユーザー管理では名簿の未登録、該当なし、権限喪失、競合、一時障害を区別し、競合は先頭から、一時障害は同じ条件とカーソルで読み直せる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_directory_resume",
                            "test_project_directory_resume",
                            "test_attribute_directory_resume",
                            "test_cursor_resume",
                            "test_member_cursor_retries_return_without_losing_row",
                            "test_member_list_states",
                            "test_audit_list_retries_return",
                            "test_application_resume",
                            "test_missing_catalog_row_returns_to_heading",
                            "test_missing_attribute_returns_to_heading",
                        ),
                        r"""表示のみ：番号式とカーソル式の復帰、再取得時の権限と失敗表示、表の寸法を確認する。名簿の競合時は先頭から読み直し、同じ条件と初回ページを表示し、元の行を選ばない。一覧に元の行がない場合は、戻りリンクでもブラウザーの履歴でも条件を保ち、別の行を選ばず見出しに戻る。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_long_product_labels.py::test_long_product_labels_with_enlarged_text` / `enlarged-product-name.png` / `enlarged-operation-path.png` / `enlarged-spec-example.png` / `enlarged-required-label.png`
- 受入テスト `tests/e2e/browser/test_catalog_search_width.py::test_catalog_search_width_after_filter` / `catalog-search-width-320.png` / `catalog-search-width-390.png` / `catalog-environment-only.png`

- 受入テスト `tests/e2e/browser/test_product_publication.py::test_publish_and_apply_from_product_page` / `terms.png`

- 受入テスト `tests/e2e/browser/test_ui_baseline.py::test_logged_in_route_baseline` / `route-home-1440.png` / `route-home-390.png` / `route-provider-inquiries-390.png` / `route-provider-inquiries-create-detail-390.png`
- 受入テスト `tests/e2e/browser/test_ui_baseline.py::test_login_route_baseline` / `auth-setup-1440.png` / `auth-setup-390.png`

- 受入テスト `tests/e2e/browser/test_list_resume.py::test_directory_resume` / `directory-pair.png` / `directory-resize-return.png` / `directory-return.png`
- 受入テスト `tests/e2e/browser/test_list_resume.py::test_attribute_directory_resume` / `attribute-detail-1440-light.png` / `attribute-return-1440-light.png` / `attribute-detail-1440-dark.png` / `attribute-return-1440-dark.png` / `attribute-detail-390-light.png` / `attribute-return-390-light.png` / `attribute-detail-390-dark.png` / `attribute-return-390-dark.png`
- 受入テスト `tests/e2e/browser/test_list_resume.py::test_project_directory_resume` / `project-detail-1440-light.png` / `project-return-1440-light.png` / `project-detail-1440-dark.png` / `project-return-1440-dark.png` / `project-detail-390-light.png` / `project-return-390-light.png` / `project-detail-390-dark.png` / `project-return-390-dark.png`
- 受入テスト `tests/e2e/browser/test_member_cursor_return.py::test_member_cursor_retries_return_without_losing_row` / `member-retry-error.png` / `member-retry-returned.png` / `member-restart-conflict.png` / `member-restarted-first.png`　必須条件 `mobile-dark` `desktop-light`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_audit_list_retries_return` / `audit-list-retry-error.png` / `audit-list-retry-returned.png`　必須条件 `mobile-dark` `wide-light`
- 受入テスト `tests/e2e/browser/test_list_resume.py::test_cursor_resume` / `cursor-return.png`
- 受入テスト `tests/e2e/browser/test_list_resume.py::test_application_resume` / `application-return.png`
- 受入テスト `tests/e2e/browser/test_missing_attribute_return.py::test_missing_attribute_returns_to_heading` / `attribute-selected-1440.png` / `attribute-missing-1440.png` / `attribute-selected-390.png` / `attribute-missing-390.png`
- 受入テスト `tests/e2e/browser/test_missing_catalog_return.py::test_missing_catalog_row_returns_to_heading` / `catalog-return-missing.png`　必須条件 `back-link` `browser-back`
- 受入テスト `packages/frontend/tests/test_list_return.py::test_member_list_states`

- 受入テスト `packages/frontend/tests/test_list_return.py::test_detail_list_return`

- 受入テスト `packages/frontend/tests/test_portal_usability.py::test_graded_page_numbers`

- 受入テスト `tests/e2e/browser/test_layout.py::test_project_header_scroll` / `project-header-scroll.png` / `project-header-desktop.png`

- 受入テスト `tests/e2e/browser/test_layout.py::test_table_action_clearance` / `table-clearance.png`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_editor_keeps_input_on_error_and_session_expiry` / `register-errors-390.png` / `register-public-url-error-390.png`

- 受入テスト `tests/e2e/browser/test_section_navigation.py::test_task_pages_keep_navigation` / `task-inquiries-tabs.png`　必須条件 `mobile-user` `desktop-admin`
- 受入テスト `tests/e2e/browser/test_section_navigation.py::test_directory_pages_keep_navigation` / `member-tabs-narrow.png`
- 受入テスト `tests/e2e/browser/test_layout.py::test_role_screen_layout` / `api-key-table-320.png`

- 受入テスト `packages/frontend/tests/test_input_labels.py::test_editor_required_labels`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_save_public_destination` / `edit-required-name.png`
- 受入テスト `packages/frontend/tests/test_input_labels.py::test_model_input_label`
- 受入テスト `tests/e2e/browser/test_rendered_input_labels.py::test_required_label_colors` / `required-input-labels.png`

- 受入テスト `tests/e2e/browser/test_layout.py::test_role_screen_layout` / `request-actions-320.png`

- 受入テスト `tests/e2e/browser/test_catalog_comparison.py::test_mobile_catalog_comparison` / `catalog-compare-320-light.png` / `catalog-compare-320-dark.png` / `catalog-compare-390-light.png` / `catalog-compare-390-dark.png` / `catalog-compare-1440-light.png` / `catalog-compare-1440-dark.png`
- 受入テスト `tests/e2e/browser/test_portal.py::test_large_catalog` / `phone.png`
- 受入テスト `tests/e2e/browser/test_portal.py::test_large_catalog` / `expanded-rail.png`
- 受入テスト `packages/frontend/tests/test_required_product_actions.py::test_search_resets_page_and_submits_filters`

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：検索欄を常に表示するため、スマートフォンでは入力欄と結果表を実測し、先頭2列を最後まで表示する。幅481〜1024pxでも右端の列見出しが欠けないこと、環境だけを選んだときも検索の案内文が収まることを確かめる。
- 2026-12-29 AC-03 規則変更なし：操作履歴のタブは見出しの横に揃えて、検索欄を常に操作できる高さを確保する。
- 2026-12-28 AC-10 規則変更なし：test_publish_and_apply_from_product_page で、［提供するAPI］で［APIを登録］を待ち、利用申請の例は一覧のAPI名を選ぶ前に採取する。詳細でのレスポンス表示も引き続き照合する。
- 2026-12-28 AC-05 規則変更なし：動画を開いた後の業務・手順・再生速度の三つは任意選択なので、必須記号を付けない入力としてモデルに加える。
- 2026-12-28 規則変更なし：商品ページから本番を申請する共通試験で、撮影時に自動承認後の対象と「利用中」の行を対応付ける。
- 2026-12-27 AC-03 規則変更なし：関連ページのタブを見出しとともに表示し、読み込み中も位置と順序を保ち、最後に選んだタブにフォーカスを戻す。
- 2026-12-26 AC-04 規則変更なし：権限別の近道と全メニューを左ナビにまとめ、個人メニューは開いた状態でも独立した操作間隔を保つ。

- 2026-12-26 AC-01 規則変更なし：test_mobile_catalog_comparison で表内のスクロールと固定列を確認し、画面幅に応じた絞り込み欄の配置を明記する。

- 2026-12-24 AC-01 規則変更なし：同じ780px以下の条件で重複したカタログ検索ラベルの宣言を後出しの1件に整理し、操作領域と画面の表示規則を維持する。
- 2026-12-24 AC-09 規則変更なし：現行の左ナビの部品から参照されない旧ナビゲーショングループのCSSを除き、利用中の分類・子項目・表示順の規則は維持する。
- 2026-12-24 AC-10 規則変更なし：旧カード、監査、チャット、ガイドなどの未参照10クラスに限ってCSSの不要な選択肢を整理する。現役の宣言・セレクター枝と適用順の一致を照合し、役割別画面と業務導線の同一版試験を維持する。

- 2026-12-23 規則変更なし：480件の狭幅カタログで画面の再起動と絞り込んだ結果表示を分けて確認する。既存の表幅、キーボードとページ送りの判定は維持する。
- 2026-12-24 AC-06 規則変更なし：商品詳細・タスクボード・提供元問い合わせ一覧の操作を既存の間隔グループに整理し、3幅と役割別にクリック領域の距離を確認する。
- 2026-12-24 AC-06 規則変更なし：提供者の商品詳細で利用者ごとの操作権限の開閉と範囲選択、対象利用者の独立した操作領域の間隔を維持する。

- 2026-12-23 AC-10 規則変更なし：提供元への問い合わせ一覧と明示共有の作成画面を役割と画面幅ごとの基準測定に追加し、登録58画面を全件照合する。

- 2026-12-23 規則変更なし：提供元への問い合わせに必要な件名、本文、明示共有、回答のラベルを入力項目の形式ケースに追加する。

- 2026-12-23 規則変更なし：本文と別の問い合わせ件名を inputlabels の任意項目に追加し、既存の本文必須を維持する。

- 2026-12-18 AC-10 規則変更なし：関連する受入テストで、タスクボードの承認前確認を経て既存の審査・保存・表示の結果を照合する。""",
        rejected=r"""状態を色だけで区別する表示と、ページ全体の横スクロールを前提にする配置は採用しない。

### 変更履歴

- 2026-12-23 規則変更なし：test_mobile_catalog_comparison は390px明暗で検索欄と実一覧を同時に確認し、一覧内だけが横にスクロールしてAPI名を維持する。1280pxと1440pxは横溢れがないことを確認し、320pxの従来検証も維持する。

- 2026-12-17 AC-11 規則変更なし：名簿の二ページ目へ戻る際の競合を一時障害や該当なしと区別し、先頭から読み直すと同じ条件を使って初回ページが表示され、以前の行を選ばないことを狭幅・広幅で確認する。

- 2026-12-17 AC-11 規則変更なし：test_audit_list_retries_return で、監査一覧の復帰時に一時障害と成功した検索0件を区別する。再試行では同じページと行へ戻る。

- 2026-12-17 AC-06 規則変更なし：test_editor_keeps_input_on_error_and_session_expiry に、公開HTTPSの選択で表示したURL欄を390px幅で検証する条件を加える。欄ごとの理由、フォーカス、入力保持、未送信と操作間隔を確認する。

- 2026-12-17 AC-06 規則変更なし：test_editor_keeps_input_on_error_and_session_expiry に、狭幅での操作間隔の違反だけをJUnitから識別できる観測点を付ける。間隔の基準、入力値と再ログインの確認は変えない。

- 2026-12-16 AC-06 規則変更なし：test_editor_keeps_input_on_error_and_session_expiry に、商品登録で識別名と接続先のエラーを表示した際の390px幅の共通間隔測定と画面証跡を加える。

- 2026-12-16 AC-11 規則変更なし：一時障害と該当なしを分け、同じカーソルで名簿を再試行した場合だけ選択行を復元することを確認する。

- 2026-12-15 AC-11 規則変更なし：詳細を表示している間に対象の属性値が削除された場合も、戻るリンクと履歴操作で並び順とページを保ち、別の値を選ばず一覧見出しへフォーカスを戻すことを確認する。

- 2026-12-15 AC-01 規則変更なし：狭幅で表を横に移しても、複数商品のタグと更新日時が元の行に対応することをブラウザーで確認する。

- 2026-12-15 AC-11 規則変更なし：属性値の一覧でも明暗両方で降順の2ページ目から詳細へ進み、表示面積・幅に応じた配置・選択行と表内の位置の復帰を確認する。
- 2026-12-15 AC-11 規則変更なし：部署に加えてプロジェクトでも、明暗両方で降順の2ページ目から詳細を開き、画面幅に応じた配置と結果表の表示面積、元の行への復帰を確認する。
- 2026-12-15 AC-11 規則変更なし：test_cursor_resume で詳細を開いた後に画面を狭めても、検索条件とページを保ち、一覧の中で選択したリンクが見える位置に復帰することを確認する。

- 2026-12-14 規則変更なし：test_publish_and_apply_from_product_page の申請前の仕様確認を第04編の撮影と共通化し、応答仕様と実行不可の検査を維持する。

- 2026-12-23 規則変更なし：形式モデル compositions/inputlabels.qnt に環境ごとの自動承認部署と、自身の所属で上限を確認するプロジェクトの任意欄を登録する。

- 2026-12-23 規則変更なし：個別属性の対象値と名称の公開条件、共有利用の操作範囲を既存入力モデルに登録する。規定の選択がある選択欄を必須の未入力項目として表示しない。

- 2026-12-22 規則変更なし：形式モデル compositions/inputlabels.qnt に公開版の比較先を選ぶ任意欄を登録し、既存の必須条件を維持する。

- 2026-12-21 規則変更なし：形式モデル compositions/inputlabels.qnt に停止確認時の必須理由を登録する。

- 2026-12-20 規則変更なし：形式モデル compositions/inputlabels.qnt に利用状況の所属プロジェクト絞り込みを任意入力として登録し、すべての条件で必須にならないことを照合する。

- 2026-12-14 規則変更なし：形式モデル compositions/inputlabels.qnt に認証情報一覧のプロジェクト絞り込みを任意入力として登録し、すべての条件で必須にならないことを照合する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-14 AC-01 規則変更なし：test_catalog_search_width_after_filter で320pxと390pxの検索入力・検索ボタン・条件を開く操作が各44px以上であり、表の表示面積も保つことを確認する。

- 2026-12-14 AC-11 規則変更なし：詳細表示中に選択行が消えた場合も、戻りリンクとブラウザーの履歴で検索条件を残し、一覧の見出しに移る。

- 2026-12-14 規則変更なし：480件の狭幅試験では、戻った一覧の描画結果・検索語・件数を確認し終えてから再読込する。表の表示高と操作領域の検査は変えない。

- 2026-12-14 AC-10 規則変更なし：test_login_route_baseline で認証の現在地と画面内の確認欄を照合し、既存の認証情報マスクを維持する。

- 2026-12-13 AC-01 規則変更なし：検索の単体試験で実行元の公開カタログを指定し、別画面へ移った後に元の一覧の操作を実行しない。
- 2026-12-13 AC-02 規則変更なし：検索とページ送りの確認を、同じ一覧にとどまる入力で実行する。配置と操作領域は変えない。
- 2026-12-13 AC-01 規則変更なし：提供一覧の390px幅にも表の最低表示高を適用するため共通の測定を更新し、公開側の320pxと390pxの基準は維持する。
- 2026-12-13 AC-01 規則変更なし：320pxと390pxで検索語・操作・結果を同時に確認し、条件を閉じた場合の結果表の高さを検証する。
- 2026-12-13 AC-03 規則変更なし：公開詳細を読む条件を文字拡大にも広げ、公開範囲とAPI契約は変えない。
- 2026-12-13 AC-05 規則変更なし：拡大時にもラベルの末尾と必須記号を表示し、必須条件は変えない。
- 2026-12-13 AC-04 規則変更なし：狭幅でも再読込後の現在地と本人の操作を見失わないよう、ホームの重複表示、個人メニューからのログアウト、Esc後のフォーカスと検索中の欄の幅を検証する。
- 2026-12-13 AC-11 規則変更なし：一覧の選択位置を見失わずに詳細の確認を続けられるようにする。閲覧権限と業務操作の条件は変えない。

- 2026-12-12 AC-01 規則変更なし：公開カタログだけを狭幅の比較表にし、横に移動しても商品名と利用状態を追えることを明暗の実ブラウザーで検証する。

- 2026-12-12 AC-06 規則変更なし：320px幅のヘッダーで独立した操作の間隔を4pxに保ち、個人メニューが独立した行に折り返さないようにする。
- 2026-12-12 AC-04 規則変更なし：320px幅で長いガイド記事名がページ全体を横に広げないことを確認する。親へのリンクは残す。
- 2026-12-12 AC-04 規則変更なし：目的別リンクを左ナビの一か所に統合し、ヘッダーの現在地を独立させる。画面の閲覧判定は変更しない。
- 2026-12-12 AC-09 規則変更なし：狭幅のEsc、移動後のフォーカス、履歴上の現在地を実ブラウザーで確認する。業務操作の判定は変更しない。
- 2026-12-12 AC-10 規則変更なし：登録画面と試験が過不足なく対応することを照合し、合成データの実画面で初回・再表示と操作回数の比較基準を採取する。

- 2026-12-07 規則変更なし：test_publish_and_apply_from_product_page でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-05 AC-05・AC-08：一覧の移動を番号選択に統一し、不要になったページ番号の必須入力を廃止する。

- 2026-12-02 保存前の確認に合わせ、接続先・承認条件の展開と編集内容の確認を通る受入手順に更新した。

- 2026-12-01 タスクボードの担当選択と審査の絞り込みは任意項目としてモデルに登録し、判断理由と回答の必須表示を検証する。

- 2026-11-28 一覧画面の見出しがパンくずに近すぎたため、画面名の配置と余白を共通化した。

- 2026-11-25 #50 の狭幅表示と時間帯の選択条件を反映した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 ナビゲーションのリンクから各画面に進み、読み込み後の余白と見出しを端末幅ごとに検証する。検索条件とページのURL復元、キーボード操作、狭幅での主要列の表示を確認する。カタログの検索条件をURLに反映し、検索し直した一覧で利用状態を確認する。
- 2026-11-30 機能が増えても左の入口を探しやすくする。
- 2026-12-01 AC-05 全画面で必須入力を識別できるよう、入力仕様とラベル表示の照合を追加した。
- 2026-12-01 商品利用状況の所属・期間と閲覧権限を選ぶ項目を入力モデルに追加した。
- 2026-12-01 AC-06を追加。承認済みの申請で操作ボタンが接したため、画面を横断して余白を検証する。
- 2026-12-01 AC-05 商品の提供プロジェクトと、公開URLを選んだ環境のベースURLを必須入力の検証対象に加えた。
- 2026-12-02 AC-04 表示のみ。プロジェクト詳細の現在地と目的別リンクが折り返されるため、ヘッダー内を一段で移動できるようにした。
- 2026-12-02 AC-05・AC-06 旧キー発行専用の入力を廃止し、操作同士の検証で見逃した表境界の余白を検証に加えた。
- 2026-12-02 AC-05 API名の誤分類を共通部品の検査で見逃したため、保存仕様と既存データを開いた編集画面を独立に照合する。
- 2026-12-02 入力仕様にAPI名の必須表示と未登録タグの管理設定を反映する。
- 2026-12-03 ブラウザーの初期読込を待ってから、画面の表示と操作範囲を検証する。
- 2026-12-04 ヘッダーのスクロール検証で、探索画面に移したガイドのスタイルを読み込む。
- 2026-12-05 月間p95の対象月と提供環境を必須項目として入力モデルに登録した。
- 2026-12-05 ユーザー招待の専用画面で必須・任意の入力表示を確認する。
- 2026-12-05 AC-03・AC-07 詳細を開いた利用者が迷わず一覧へ戻れるよう、リンクの位置と表示を統一した。規則変更なし：表示と画面遷移のみ。
- 2026-12-05 AC-09 初めて使う人が左側だけで目的の画面を選べるよう、分類の直下にも移動先を表示する。
- 2026-12-05 カタログのキーワード常時表示、Enter検索、件数切替とスマートフォンの比較表示を検証する。
- 2026-12-05 AC-10 主要業務の全画面記録とホーム表示時間の実測を加え、名簿の任意の検索条件を形式入力仕様に反映した。
- 2026-12-05 旧版の提供終了操作を提供者の担当範囲に追加し、対象環境・終了日時・移行先の入力を形式モデルで確認する。
- 2026-12-06 AC-05 入力の必須条件をPythonから直接取得し、Quintの全評価結果と実画面で照合する。規則変更なし：検証入力の移行のみ。
- 2026-12-15 AC-11 組織の詳細を狭幅に切り替えるとき、隠れる一覧のフォーカスを戻りリンクに引き継ぎ、同じ行へ復帰できることを実画面で確かめる。規則変更なし：表示とフォーカスのみ。""",
    ),
    RequirementSource(
        path="利用者は、ポータルを開いたとき、ポータルにログインできる.md",
        identifier="REQ-025",
        title="**利用者**は、**ポータル**にログインできる",
        background=r"""管理者から招待された利用者は、社内アカウントと認証アプリを使って継手APIを開く。""",
        purpose=r"""初めて利用する人も、どのサービスへのログインかを確認しながら、パスワードと認証アプリを設定できるようにする。""",
        conditions=(
            Policy(
                "AC-01",
                r"""ポータルの日本語フォームで通常ログイン、初回パスワード変更、認証アプリの登録と確認、パスワード再設定を提供する。パスワードと確認コードはブラウザーからユーザープールの認証APIに直接送信する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_portal_login_on_mobile",
                            "test_invitation_and_totp_setup",
                            "test_login_forms_explain_the_current_step",
                        ),
                        r"""本人確認・初回パスワード変更はCognitoとブラウザーの応答で確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""ログイン済みのポータルを同じブラウザーの別タブで開くと、同じ利用者として指定した画面を表示する。いずれかのタブでログアウトすると他のタブにも反映する。タブ間で引き継ぐのは認証済みのセッションだけとする。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_portal_login_on_mobile",
                            "test_late_unauthorized_response_preserves_new_login",
                        ),
                        r"""表示のみ：既存の認証結果を使い、別タブが表示する画面、ログアウト後の画面と、古い通信の影響を観測する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""ログイン後はサーバーの認可結果に従ってメニューと画面を表示する。権限のない画面に直接移動した場合は、その画面のデータを取得せず、権限が必要であることを示す。""",
                (
                    Observation(
                        "Quint",
                        ("portalaccess.memberTest",),
                        r"""認証済み利用者に共通のホーム・チャットを含むAPIと画面を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_new_screen_is_packaged_loaded_and_rendered",
                            "test_portal_policy_boundary",
                            "test_distributed_portal_matches_requirement",
                            "test_stale_provider_token_uses_current_membership",
                            "test_reload_uses_current_provider_navigation",
                            "test_old_profile_uses_projection_only_for_missing_field",
                        ),
                        r"""表示のみ：利用者に許可された画面と直接遷移の結果を照合し、ログイン中に所属が変わった後のメニュー、画面と通信を確かめる。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""初回設定、認証アプリの設定、パスワード再設定では、実際に開いている手続きの段階を示す。広幅では段階を左、入力を右に置く。狭幅では入力より先に段階を表示する。通常ログインと単独の本人確認には不要な段階を表示しない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_login_route_baseline",
                            "test_login_progress_marks_current_step",
                            "test_chapter01_signin_and_initial_password",
                        ),
                        r"""表示のみ：1440px幅と390px幅の七つの認証画面で現在の段階と配置を照合し、認証情報をマスクする。ログインと初回設定の空欄は合成認証で6表示を照合する。認証結果の判定は変えない。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_cedar_authorization.py::test_routes_outside_cedar_have_dedicated_boundaries`

- 受入テスト `packages/backend/tests/test_quint_invocation_equivalence.py::test_distributed_portal_matches_requirement`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_unit`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_integration`
- 受入テスト `packages/tools/tests/test_required_delivery_packaging.py::test_projected_screen_permissions`
- 受入テスト `packages/frontend/tests/test_quint_screen_access.py::test_quint_screen_navigation`

- 受入テスト `packages/frontend/tests/test_screen_registry.py::test_old_profile_uses_projection_only_for_missing_field`

- 受入テスト `packages/frontend/tests/test_screen_registry.py::test_new_screen_is_packaged_loaded_and_rendered`
- 受入テスト `packages/backend/tests/test_cedar_authorization.py::test_portal_policy_boundary`
- 受入テスト `packages/backend/tests/test_cedar_authorization.py::test_stale_provider_token_uses_current_membership`
- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_reload_uses_current_provider_navigation` / `provider-before-membership-removal.png` / `provider-after-membership-removal.png`

- 受入テスト `tests/e2e/browser/test_portal.py::test_portal_login_on_mobile` / `signed-in.png`
- 受入テスト `tests/e2e/browser/test_portal.py::test_portal_login_on_mobile` / `signed-in-new-tab.png`
- 受入テスト `tests/e2e/browser/test_portal.py::test_portal_login_on_mobile` / `signed-out-peer.png`
- 受入テスト `packages/frontend/tests/test_required_guide_client.py::test_late_unauthorized_response_preserves_new_login`
- 受入テスト `packages/frontend/tests/test_portal_login.py::test_invitation_and_totp_setup`
- 受入テスト `packages/frontend/tests/test_required_guide_home.py::test_login_forms_explain_the_current_step`
- 受入テスト `tests/e2e/browser/test_ui_baseline.py::test_chapter01_signin_and_initial_password` / `signin-empty.png` / `initial-password-empty.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_ui_baseline.py::test_login_progress_marks_current_step` / `auth-progress-mobile.png`
- 受入テスト `tests/e2e/browser/test_ui_baseline.py::test_login_route_baseline` / `auth-signin-1440.png` / `auth-new_password-1440.png` / `auth-setup-1440.png` / `auth-finish_setup-1440.png` / `auth-mfa-1440.png` / `auth-forgot-1440.png` / `auth-confirm_reset-1440.png` / `auth-signin-390.png` / `auth-new_password-390.png` / `auth-setup-390.png` / `auth-finish_setup-390.png` / `auth-mfa-390.png` / `auth-forgot-390.png` / `auth-confirm_reset-390.png`""",
        rejected=r"""外部の汎用ログイン画面への転送は、ログイン中に表示や操作の言語が変わるため採用しない。

### 変更履歴

- 2026-12-28 AC-03 認証済み利用者に共通の操作動画の索引・分割取得を portalaccess.memberTest に加え、映像ごとの確認はREQ-022 AC-05で行う。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：認証の進行状況と入力欄を広い画面では左右に、狭い画面では上下に表示する。

- 2026-12-23 規則変更なし：提供元への明示共有問い合わせの2画面と7操作を共有認可モデル portalaccess に登録する。管理者のみ割当を行い、他の既存経路の許可範囲は変更しない。

- 2026-12-21 規則変更なし：共有の portalaccess に組織集計と移管・廃止の管理者専用の読み取りを登録し、この要件で扱う従来の許可範囲は変えない。

- 2026-12-21 規則変更なし：共有の portalaccess に停止理由の専用監査入口を登録し、この要件の許可範囲は維持する。

- 2026-12-20 規則変更なし：共通認可の経路一覧に本人の有効な利用権を集計する読み取りAPIを登録する。既存の許可条件は変えない。

- 2026-12-22 AC-04 規則変更なし：第1編0秒・3秒のログインと初回変更フォームを6表示で確認する。空欄だけを撮影し、初回パスワード変更の要求のみ合成認証で照合する。招待配信、実認証、保存、認証アプリは対象外。

- 2026-12-14 AC-04 規則変更なし：認証処理に触れず、test_login_route_baseline で初回設定と再設定の段階を画面幅に合わせて確認する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-03 規則変更なし：既存のログインで所属解除後に画面を再読み込みし、メニュー、表示、提供一覧の通信を確認する。

- 2026-12-08 規則変更なし：配布Cedarと独立Python規則が不一致になる入力を、request・entities・期待値・実値として保存し、同じ配布物へ再生する。

- 2026-12-07 AC-03 所属解除前のトークンに残る提供者属性を採用せず、現在のDB所属からCedar主体・画面・API許可を再計算する。規則変更なし：鮮度の適合性検証を追加した。

- 2026-12-07 規則変更なし：ポータル9操作と7真偽属性の1,152判定を独立Python規則で生成し、配布Cedarの過剰許可・不足許可と参照規則ハッシュを照合する。

- 2026-12-07 ポータル認可の全操作で配布規則が観測できる属性を検査し、要件と異なる判定の入力を記録する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 AC-02 別タブで同じ利用者に再ログインを求めず、ログアウトを全タブに反映する。
- 2026-11-29 過去の通信で401が返った場合の再ログイン案内を確認し、新しいセッションが維持されることを検証する。
- 2026-11-29 別タブでログインを引き継いだとき、共通メニューにAPI・マニュアル検索が表示されることとログアウトの反映を照合する。
- 2026-12-02 別タブでログインを引き継いだ画面に、新しい「画面・API・マニュアルを検索」欄が表示されることを検証する。
- 2026-12-02 MFA後に発行されたブラウザーCookieを含めて正規の本人照会を検証する。
- 2026-12-03 AC-03 画面の直接遷移とAPIをサーバーで決定した権限に照合する。
- 2026-12-03 AC-03 旧APIとの混在中は配布時に同じCedarから生成した画面一覧を使い、現行APIが明示した拒否を優先する。
- 2026-12-04 新しい画面ファイルの配布、ナビへの登録と権限による表示を分類配下で検証する。
- 2026-12-04 AC-03 認可の要件から生成した同じ判定を単体と結合で再生する。
- 2026-12-04 専用経路の匿名応答とデモ限定の登録を通常のHTTP試験で照合し、形式ケースの再生と区別する。
- 2026-12-05 月間p95の取得を認証済み利用者の経路に追加し、共有する認可モデルの portalaccess.memberTest で権限境界を照合する。
- 2026-12-05 商品の共有送信枠の参照・設定を提供元の経路に追加し、portalaccess.memberTest の許可範囲を照合する。
- 2026-12-05 作成専用画面に対応する認可対象を追加し、既存の利用者と管理者の権限で検証する。
- 2026-12-05 portalaccess.memberTest に役割別ホームから開くチャットを追加した。
- 2026-12-05 旧版の提供終了操作を提供者の担当範囲に追加し、対象環境・終了日時・移行先の入力を形式モデルで確認する。
- 2026-12-07 規則変更なし：test_portal_permissions_integration、test_portal_permissions_unit が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-03 規則変更なし：共有する権限判定の応答コードの検査式に識別子を付け、公開審査の判定の取り違えを区別する。""",
    ),
    RequirementSource(
        path="利用者は、初回ログインのとき、QRコードで認証アプリを登録できる.md",
        identifier="REQ-026",
        title="**利用者**は、**初回ログイン**のとき、QRコードで**認証アプリ**を登録できる",
        background=r"""**初回ログイン**では、**認証アプリ**を登録して本人確認を行う。""",
        purpose=r"""長い設定コードの転記ミスを減らし、スマートフォンだけで操作している場合も手入力で登録できるようにする。""",
        conditions=(
            Policy(
                "AC-01",
                r"""認証アプリ登録画面を開くと、ポータルはブラウザー内で生成した登録用QRコードを表示する。設定コードとコピーボタンは閉じた状態とし、「設定コードを表示」を選ぶと確認・コピーできる。コピー完了時は文言の先頭にチェックマークを表示する。開閉しても入力中の6桁の確認コードを保持する。390×844pxの初期表示でQRコードと6桁の確認欄の両方を見られる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_mfa_registration_codes",
                            "test_registration_qr_matches_manual_code",
                            "test_login_route_baseline",
                        ),
                        r"""表示のみ：既存のMFA登録手順に対し、QRの登録内容、画面での開閉・コピーと入力値の保持、狭幅でQRと確認欄が同時に見えることを観測し、撮影時はQR・登録情報を伏せる。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_portal.py::test_mfa_registration_codes` / `mfa-qr.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_ui_baseline.py::test_login_route_baseline` / `auth-setup-1440.png` / `auth-setup-390.png`
- 受入テスト `packages/frontend/tests/test_required_guide_home.py::test_registration_qr_matches_manual_code`""",
        rejected=r"""設定コードを最初から文字列で表示する方式。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-23 AC-01 規則変更なし：test_mfa_registration_codes で、同じ合成認証の登録手順を3画面幅の明暗で照合する。QR・設定コード・入力値は証跡に含めない。実AWSや実機の試験ではない。
- 2026-12-14 AC-01 規則変更なし：test_login_route_baseline で狭幅の同時表示を、test_mfa_registration_codes で撮影の登録情報マスクを明記し、QR・コピーの動作を保つ。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-11-28 QRコードでの初回登録と、同じ端末でも操作できる手動登録方法を追加した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-12-02 AC-01 規則変更なし：設定コードをコピーできたことをチェックマークでも確認する。
- 2026-12-02 MFA後に発行されたブラウザーCookieを含めて正規の本人照会を検証する。""",
    ),
    RequirementSource(
        path="利用者は、利用権が有効なとき、APIを呼び出すことができる.md",
        identifier="REQ-027",
        title="**利用者**は、**利用権**が有効なとき、**API**を呼び出すことができる",
        background=r"""<!-- ADR DataZoneの公開・購読に対応するAPI商品と利用権 -->

<!-- 形式モデル recovery/interleavings.qnt -->

DataZoneの提供プロジェクト、公開カタログ、購読に対応させ、API商品を公開する組織と利用を承認された組織を別々に管理する。

ポータルは人と外部システムの両方から呼び出される。""",
        purpose=r"""公開したAPIを、許可したプロジェクト・本人・環境に限って提供するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""呼び出し元を識別し、商品・環境・プロジェクト・操作と公開範囲を照合する。権限取消、別環境、別プロジェクトの場合は転送しない。受信完了後の最終確認までに利用権の取消が確定した要求を拒否し、上流へ送信済みの処理は取り消さない。""",
                (
                    Observation(
                        "実装検証",
                        ("test_approved_scope_choices_follow_person_and_operation",),
                        r"""業務画面：通常の承認範囲で応答を確認し、利用権の取消後に一覧から対象が消えることを照合する。サーバーの転送直前の取消はQuintと実装検証で別に確認する。""",
                    ),
                    Observation(
                        "Quint",
                        ("invocationaccess.invocationTest",),
                        r"""承認済みで公開条件を満たし、停止していない所属先または本人専用プロジェクトで、GET・POST・PUT・PATCH・DELETEの各操作を転送できる。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_distributed_invocation_matches_requirement",),
                        r"""配布するCedarが参照する5つの真偽値の全32通りで、過剰許可・不足許可・評価エラーがないことを確認する。""",
                    ),
                    Observation(
                        "Quint",
                        ("grants.lifecycleTest",),
                        r"""掲載停止後も既存の利用権を使え、取消以降の転送が止まることを観測する。""",
                    ),
                    Observation(
                        "Quint",
                        ("grants.handoffTest",),
                        r"""最初の認可後、転送前に取消を確定し、HTTP 403と上流呼び出しがないことを照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_business_examples",),
                        r"""転送前の取消で権限が失効し転送がないことと、承認時に一回だけ送ることを独立した業務例と比較する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_adjacent_transitions",),
                        r"""承認の再送、上流の障害、取消との競合を含む連続二操作を生成し、最後の一操作まで応答と確定行を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_permission_influences",),
                        r"""呼出条件を一つだけ変えた組で許可と拒否を分け、実際の認可判定を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_revoke_cannot_be_misattributed",),
                        r"""開発工程：受信中の別取引による取消の確定行は、該当する再生の転送拒否にだけ対応させる。""",
                    ),
                ),
            ),
            Policy(
                "AC-11",
                r"""利用権の商品、環境、プロジェクトのいずれかが異なる呼び出しを拒否する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_approved_scope_choices_follow_person_and_operation",),
                        r"""業務画面：利用申請が承認された商品、プロジェクト、環境だけを実行欄の選択肢として表示することを確認する。異なる引数での拒否はQuintで確認する。""",
                    ),
                    Observation(
                        "Quint",
                        ("grants.scopeTest",),
                        r"""呼び出し対象を一つずつ変更し、転送回数を比較する。""",
                    ),
                ),
            ),
            Policy(
                "AC-12",
                r"""個人の利用権で呼び出せる主体を、その利用権の本人に限る。""",
                (
                    Observation(
                        "実装検証",
                        ("test_approved_scope_choices_follow_person_and_operation",),
                        r"""業務画面：本人は個人として承認された商品を呼び出せ、別セッションの利用者には承認済み商品が出ない。主体の境界はQuintで確認する。""",
                    ),
                    Observation(
                        "Quint",
                        ("entitlement.principalTest",),
                        r"""本人、別人、共有キー、無人実行を個別に確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-13",
                r"""利用者と認証情報の双方で許可された操作だけを実行できる。""",
                (
                    Observation(
                        "実装検証",
                        ("test_approved_scope_choices_follow_person_and_operation",),
                        r"""業務画面：同じ商品の照会と集計を切り替えると、許可した操作に応じた個人キーだけが選べる。許可の積集合はQuintでも確認する。""",
                    ),
                    Observation(
                        "Quint",
                        ("credentials.operationsTest",),
                        r"""片方または両方で許可がない場合の拒否を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-14",
                r"""所属と商品に適用した公開条件が合う場合に閲覧できる。""",
                (
                    Observation(
                        "Quint",
                        ("audience.visibilityTest",),
                        r"""条件の追加と解除、属性の親だけを指定した場合の可否を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_user_flow", "test_approved_calls_reach_upstream"),
                        r"""実行経路を通した実際の転送と拒否を検査する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/architecture/core/test_decision_witness.py::test_revoke_cannot_be_misattributed`
- 受入テスト `packages/backend/tests/test_decision_replay.py::test_permission_influences`
- 受入テスト `packages/backend/tests/test_decision_replay.py::test_adjacent_transitions`
- 受入テスト `packages/backend/tests/test_decision_replay.py::test_business_examples`
- 受入テスト `tests/e2e/browser/test_approved_scope_choices.py::test_approved_scope_choices_follow_person_and_operation` / `approved-scope-menu.png` / `approved-scope-response.png` / `approved-scope-other.png` / `approved-scope-revoked.png`
- 受入テスト `packages/backend/tests/test_auth.py::test_browser_selected_legacy_key`
- 公開操作 `portal/issue_api_keys_post` → `packages/backend/tests/test_auth.py::test_browser_selected_legacy_key`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_unit`
- 受入テスト `packages/backend/tests/test_quint_invocation_equivalence.py::test_distributed_invocation_matches_requirement`
- 受入テスト `packages/tools/tests/test_requirement_formalization.py::test_invocation_reference_rule_covers_boundaries_and_isolates_environments`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_integration`
- 公開操作 `portal/GET /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_integration`
- 公開操作 `portal/POST /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_integration`
- 公開操作 `portal/PUT /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_integration`
- 公開操作 `portal/PATCH /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_integration`
- 公開操作 `portal/DELETE /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_integration`

- 受入テスト `tests/e2e/browser/test_portal.py::test_user_flow` / `06-invoked.png`
- 受入テスト `tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_grant_history`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_audience_policy`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_entitlement_policy`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_operation_policy`""",
        rejected=r"""認証に成功しただけで対象環境へ転送する方法は採用しない。

### 変更履歴

- 2026-12-29 AC-14 規則変更なし：test_user_flow の共通手順では、カタログを開いた直後の検索欄から対象商品を探す。
- 2026-12-28 AC-01・AC-11・AC-12・AC-13・AC-14 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：test_approved_scope_choices_follow_person_and_operation の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-23 規則変更なし：利用権のQuint再生で実モデルの環境指定なし認証情報を用い、従来の許可・拒否を同じ操作列で照合する。

- 2026-12-23 規則変更なし：test_browser_selected_legacy_key で従来の発行呼び出しと使用範囲を維持し、新しい環境指定の応答を旧形式の要求へ加えない。

- 2026-12-23 AC-14 規則変更なし：共通の利用フローで、再度開いた商品仕様から同じ在庫操作と認証情報を選び、HTTP 応答と実行 ID を照合する。

- 2026-12-20 AC-01 規則変更なし：既存5操作の転送前に判明した件数制限の種別を呼び出し記録に残す。許可・拒否およびHTTPの本文とヘッダーは変えない。

- 2026-12-20 AC-01 規則変更なし：利用権集計と転送前で共通の判定を使う。GET・POST・PUT・PATCH・DELETEの許可・拒否と上流への転送回数は従来の結合試験で照合する。

- 2026-12-19 規則変更なし：共通の操作試験では、届いた利用申請で対象・段階・理由を確認してから承認する。要件の既存の判定と保存結果は変更しない。

- 2026-12-18 規則変更なし：利用申請までの共通導線で、公開審査の確認を経てから利用申請できることを照合する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01・AC-11・AC-12・AC-13 規則変更なし：承認範囲と操作に対応したキー、本人と別アカウント、取消後の一覧を実画面で確認する。

- 2026-12-09 規則変更なし：権限照会と組織名簿を一括取得するため、従来キーで呼び出せる範囲を照合する。

- 2026-12-08 AC-01 最初の認可に成功した後でも、転送前の最終確認までに確定した利用権取消を反映する。
- 2026-12-08 規則変更なし：商品呼出Cedarの過剰許可・不足許可をrequest・期待値・実値で保存し、同じ配布物へ再生する。未登録操作と未分類式は全称照合前に拒否する。

- 2026-12-07 規則変更なし：test_user_flow でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-07 商品の配布規則と独立した32条件の照合で、ポータルと同じ構文検査を使い、未定義の操作を検出する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 複数の公開条件を追加・解除した後の閲覧可否を検査する。シークレット更新後に旧世代による再試行が拒否されることを検査する。停止・範囲外・キー失効が重なる場合の判定を検査する。商品・プロジェクト・環境と取消履歴を独立して照合する。
- 2026-12-01 利用権の拒否・許可を同一ログインのトレースIDで照合し、商品・環境・プロジェクトと、接続先のパラメータまたは例外情報を検査する。
- 2026-12-02 Cognitoの更新資格で開いた画面セッションを使い、既存の利用権と業務操作を検証する。
- 2026-12-03 Quintの利用権ケースを共通の呼び出し認可境界で再生し、従来の許可・拒否を照合する。
- 2026-12-04 AC-01 認可の要件から生成した同じ判定を単体と結合で再生する。
- 2026-12-04 呼び出し認可の単体試験で、OpenAPIから生成して配備するCedarを読み、既存のQuintの期待値と照合するようにした。
- 2026-12-04 商品呼び出しの全HTTPメソッドで形式行列の可否と上流への転送回数を照合する。
- 2026-12-05 AC-01 呼び出し対象メソッドをQuintに明示し、実装から操作が欠けても検証対象が同時に減らないようにした。
- 2026-12-05 運用操作の対象・影響・理由を確定前に確認し、取消時は更新しないことを検証する。
- 2026-12-06 商品呼び出しの認可で、配布規則が主体・商品IDを区別しないことと、全32条件の双方向一致を照合する。規則変更なし：検証範囲と反例の明示。
- 2026-12-07 規則変更なし：test_audience_policy、test_entitlement_policy、test_grant_history、test_invocation_permissions_integration、test_invocation_permissions_unit、test_operation_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-07 規則変更なし：REQ-027の独立参照規則をPython正本へ移し、sandbox・productionと他環境の承認有無を含む128決定で環境間非干渉を検査する。
- 2026-12-27 AC-01 規則変更なし：転送前の取消で権限が失効し転送がないことと、承認時に一回だけ送ることを独立した業務例と比較する。
- 2026-12-27 AC-01 規則変更なし：承認の再送、上流の障害、取消との競合を含む連続二操作を生成し、最後の一操作まで応答と確定行を照合する。
- 2026-12-27 AC-01 規則変更なし：呼出条件を一つだけ変えた組で許可と拒否を分け、実際の認可判定を確認する。
- 2026-12-27 AC-01 規則変更なし：開発工程：受信中の別取引による取消の確定行は、該当する再生の転送拒否にだけ対応させる。
- 2026-12-27 AC-01 規則変更なし：転送前後の取消と予約競合後の再認可、上限到達、呼出履歴を別接続と上流の代役で観測する。""",
    ),
    RequirementSource(
        path="利用者は、利用状況を把握するとき、プロジェクト別の実績を確認できる.md",
        identifier="REQ-028",
        title="**利用者**は、**利用状況**を把握するとき、**プロジェクト**別の実績を確認できる",
        background=r"""**利用状況**は役割によって閲覧範囲が異なる。""",
        purpose=r"""利用者・提供者・管理者が各自の責任範囲で利用の偏りや異常を見つけるため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""利用者は所属プロジェクト、提供者は提供APIと自身の利用プロジェクト、管理者と監査担当は全体を確認する。UTCの期間・間隔、API、環境、プロジェクト、応答コードで集計し、対象時間帯のログへ移動できる。""",
                (
                    Observation(
                        "実装検証",
                        ("test_governance_console",),
                        r"""DBの集計期間と画面のエラー時の表示を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""「利用状況」には直近24時間の呼び出し・エラー、申請・契約件数、本人の最近の呼び出しを表示する。通常の画面ではメトリクスだけの取得に失敗しても件数・ログを表示し、再読み込みできる。利用者が現在の本人所属からプロジェクトを選ぶと、同じUTCの24時間でプロジェクトの1時間ごとの集計と本人の呼び出しを区別する。利用申請は選んだプロジェクトで見られる本人の個人申請と所属先全員向けの共有申請の審査状態を集計し、承認待ちと承認済みの件数を表示する。この件数を現在の呼び出し可否とは扱わない。プロジェクトの集計に失敗した場合も、利用申請と本人の呼び出しは表示し、集計が不明な件数を0として表示しない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_dashboard_recovers_from_metrics_failure",
                            "test_dashboard_recovers_after_metrics_only_failure",
                            "test_dashboard_recent_opens_same_request",
                            "test_dashboard_project_scope",
                            "test_project_dashboard_ignores_older_person_and_project",
                            "test_project_dashboard_summary_and_recommendation",
                            "test_project_dashboard_distinguishes_absence_from_failure",
                            "test_project_dashboard_recovers_independent_sources",
                        ),
                        r"""表示のみ：メトリクスだけの取得を一度失敗させ、件数と直近の呼び出しが残り、画面から再読み込みするとグラフが表示されることを確認する。直近の呼び出しを選び、同じIDの本人ログ詳細と問い合わせへ移動できることを確認する。二つの所属で別々のUTC時間帯・件数を表示する。承認済みの利用申請と呼び出し可否を区別し、集計失敗でも選択先の利用申請と本人ログを保つ。選んだ時間帯とプロジェクトを本人ログへ引き継ぎ、以前の選択や利用者の後着応答は表示しない。UTC集計と本人ログを別に描画し、取得失敗・正常な0件・候補なしを見分け、所属・申請・本人ログを再取得できることを単体でも照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""商品利用状況は管理者が全体、プロジェクトリーダーが提供商品の明細を閲覧できる。部署・任意属性の値ごとに管理者が非公開・リーダー・所属者全員を選ぶ。登録人数と期間中のポータル利用人数、申請の有無にかかわらず商品を閲覧した人数・回数・本人・当時の所属プロジェクト、商品を結果に含むチャット検索回数と質問を確認できる。""",
                (
                    Observation(
                        "Quint",
                        ("portalaccess.interestTest",),
                        r"""管理者または閲覧を許された範囲のある利用者が商品利用状況を開ける。""",
                    ),
                    Observation(
                        "Quint",
                        ("interest.departmentTest",),
                        r"""部署の設定変更・権限変更の直後に閲覧可否が切り替わる。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_product_interest",),
                        r"""同じ商品を複数回閲覧したときの集計と明細の閲覧権限を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""メトリクスを見た利用者・提供者・管理者が、対象期間の呼び出し・エラー・拒否件数と最大応答時間を見て調べる時間帯を決める。エラー件数が最多の時間帯を示し、エラーがなければ最大応答時間を使う。同値なら直近の呼び出しのある枠を示す。選択期間内の閲覧可能なログへ進める。呼び出しがなければ条件変更を案内する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_metrics_investigation",
                            "test_zero_error_window_is_not_idle",
                            "test_metrics_open_latest_matching_log_window",
                            "test_metrics_bucket_keyboard_keeps_hit_area",
                        ),
                        r"""表示のみ：件数と最大値、エラーまたは最大応答時間が同値の場合の直近の枠、照合する期間、記録がない場合の案内、呼び出しなしとエラー0件の区別を確認する。幅390pxと通常幅の明暗で、グラフの全時間帯の操作領域が幅24px以上あり、キーボードで選んだ時間帯のUTC範囲をログへ引き継ぐことを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""利用者が「利用状況」で所属プロジェクトを選んだときも、AC-04と同じ順序で調査する時間帯を選び、グラフと詳細で同じ時間帯を示す。案内の集計値はプロジェクト全体、移動先は同じプロジェクトの同じUTC区間に含まれる本人ログに限る。正常に集計できた呼び出しゼロと集計失敗を区別し、どちらにも調査先を表示しない。""",
                (
                    Observation(
                        "実装検証",
                        ("test_dashboard_project_investigation",),
                        r"""表示のみ：最多呼び出し・最多エラー・最長応答を別の時間帯に置き、エラーがあれば最多エラー、なければ最長応答、同値なら直近を選ぶことを実画面で確認する。移動先の同じプロジェクト・UTC区間と本人ログのIDを照合し、正常な呼び出しゼロと合成した集計失敗を区別する。本人ログから選んだ同じIDを問い合わせ本文へ引き継ぎ、受付番号で同じ記録を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_dashboard_follows_selected_failure_to_personal_log",
                            "test_chapter08_opens_empty_production_log_inquiry",
                        ),
                        r"""表示のみ：第8編のプロジェクト集計から同じUTC時間帯の本人ログを開き、同じ502の記録を選んで応答時間・時刻・エラーコードを3画面幅の明暗で照合する。本人の問い合わせ中と受付後にも同じログを表示する。本番設定の合成ログで商品・所属・環境と同じID、運営宛の空欄、未送信の状態を別途照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-06",
                r"""利用者が現在の本人所属から選んだプロジェクトについて、現在有効な利用権を承認済みの利用申請とは別に表示する。本人に付与された権利と所属先全員向けの共有権利を含め、同じAPIの版と提供環境は一件にまとめる。他人の個人付与、他の所属先、個人専用の利用先は集計しない。既存の公開範囲、商品の一時停止、所属の停止、環境ごとの提供終了、本人の許可操作と、対応する提供環境の設定に従い、申請の取消や削除済み商品を含めない。掲載を取り下げただけでは既存の権利を失効させない。サーバーのUTC確認時刻と件数だけを返し、取得失敗は0件にしない。個別の認証情報の期限や一時的な送信制限で、実行の成否は変わる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_active_entitlements_follow_current_project_and_person",
                            "test_active_entitlements_follow_effective_lifecycle",
                            "test_active_entitlements_ignores_unsupported_legacy_environment",
                            "test_active_entitlements_intersects_scoped_operations_without_mixing_environments",
                            "test_dashboard_active_entitlements",
                        ),
                        r"""表示のみ：既存の実行認可と利用権の状態を変えず、選んだ本人所属についてAPI版・環境の件数を追加表示する。合成の本人付与と共有付与の重複、他人・他所属・所属解除、環境別の終了境界、商品と非公開の親部署の停止、取消、操作制限、公開範囲、掲載取り下げ、未対応環境が残った過去データの除外を照合する。4表示条件で申請数との区別と確認時刻、正常な0件と取得失敗、他の情報を保った再読み込みを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-07",
                r"""利用者は現在の本人所属のプロジェクト一覧と選択した利用状況で、現在有効な利用権を持つAPI商品数を版・環境の件数および承認済み申請数と別に確認できる。同じ商品ファミリーの複数版・環境を1商品として数え、所属外は集計せず、取得失敗や未取得を0件にしない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_active_entitlements_follow_effective_lifecycle",
                            "test_project_product_counts_only_for_current_membership",
                            "test_chapter08_my_projects_and_product_totals",
                        ),
                        r"""表示のみ：現在所属する2プロジェクトの値と導線、旧版・環境の同一商品重複、未所属拒否、取得失敗を照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/frontend/tests/test_workspace_lifecycle_handlers.py::test_workspace_treats_project_count_failure_as_unknown_and_propagates_expired_session`
- 受入テスト `packages/frontend/tests/test_workspace_lifecycle_handlers.py::test_project_dashboard_ignores_late_workspace_and_honors_auth_expiry`
- 受入テスト `packages/frontend/tests/test_workspace_preview.py::test_project_product_counts_only_for_current_membership`
- 受入テスト `tests/e2e/browser/test_dashboard_active_entitlements.py::test_chapter08_my_projects_and_product_totals` / `chapter08-project-product-counts.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_dashboard_logs_demo_scenes.py::test_dashboard_follows_selected_failure_to_personal_log` / `selected-failure-detail.png` / `log-inquiry-context.png` / `log-inquiry-receipt.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_chapter08_production_inquiry.py::test_chapter08_opens_empty_production_log_inquiry` / `log-inquiry-empty.png` / `log-inquiry-empty-highlight.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/frontend/tests/test_required_guide_metrics.py::test_metrics_investigation`
- 受入テスト `packages/frontend/tests/test_required_guide_metrics.py::test_zero_error_window_is_not_idle`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_metrics_open_latest_matching_log_window` / `metrics-idle-and-zero.png` / `metrics-errors-window.png` / `metrics-latency-window.png` / `metrics-empty-window.png`
- 受入テスト `tests/e2e/browser/test_metric_bucket_keyboard.py::test_metrics_bucket_keyboard_keeps_hit_area` / `metrics-keyboard-bucket.png` / `metrics-keyboard-logs.png`
- 受入テスト `tests/e2e/browser/test_dashboard_project_scope.py::test_dashboard_project_investigation` / `dashboard-project-investigation.png` / `dashboard-project-investigation-logs.png` / `dashboard-project-investigation-detail.png` / `dashboard-project-investigation-receipt.png`　必須条件 `mobile-dark` `wide-light`

- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_unit`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_integration`

- 受入テスト `tests/e2e/browser/test_portal.py::test_catalog_interest_screen` / `catalog-interest.png` / `catalog-interest-provider.png` / `interest-department-policy.png` / `interest-audit-separation.png` / `interest-member-members-390-dark.png` / `interest-member-leaders-390-dark.png` / `interest-member-off-390-dark.png`

- 受入テスト `packages/backend/tests/test_quint_interest.py::test_department_interest_history`
- 受入テスト `packages/backend/tests/test_quint_interest.py::test_product_interest`
- 公開操作 `portal/catalog_interest_api_catalog_interest_get` → `packages/backend/tests/test_quint_interest.py::test_product_interest`

- 受入テスト `tests/e2e/browser/test_portal.py::test_governance_console` / `metrics.png`
- 受入テスト `packages/frontend/tests/test_dashboard.py::test_dashboard_recovers_from_metrics_failure`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_dashboard_recovers_after_metrics_only_failure` / `dashboard-metrics-unavailable.png` / `dashboard-metrics-recovered.png`
- 受入テスト `tests/e2e/browser/test_dashboard_recent_request.py::test_dashboard_recent_opens_same_request` / `dashboard-recent-request.png` / `dashboard-recent-inquiry.png`
- 受入テスト `tests/e2e/browser/test_dashboard_project_scope.py::test_dashboard_project_scope` / `dashboard-project-finance.png` / `dashboard-project-metrics-failure.png` / `dashboard-project-recovered.png` / `dashboard-project-own-window.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `packages/frontend/tests/test_dashboard_project_state.py::test_project_dashboard_ignores_older_person_and_project`
- 受入テスト `packages/frontend/tests/test_dashboard_project_view.py::test_project_dashboard_summary_and_recommendation`
- 受入テスト `packages/frontend/tests/test_dashboard_project_view.py::test_project_dashboard_distinguishes_absence_from_failure`
- 受入テスト `packages/frontend/tests/test_dashboard_project_view.py::test_project_dashboard_recovers_independent_sources`
- 受入テスト `packages/backend/tests/test_active_entitlements.py::test_active_entitlements_follow_current_project_and_person`
- 受入テスト `packages/backend/tests/test_active_entitlements.py::test_active_entitlements_follow_effective_lifecycle`
- 受入テスト `packages/backend/tests/test_active_entitlements.py::test_active_entitlements_ignores_unsupported_legacy_environment`
- 受入テスト `tests/e2e/browser/test_dashboard_active_entitlements.py::test_dashboard_active_entitlements` / `dashboard-effective-zero.png` / `dashboard-effective-independent.png` / `dashboard-effective-unavailable.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 公開操作 `portal/dashboardActiveEntitlements` → `packages/backend/tests/test_active_entitlements.py::test_active_entitlements_follow_current_project_and_person`
- 受入テスト `packages/backend/tests/test_active_entitlements.py::test_active_entitlements_intersects_scoped_operations_without_mixing_environments`
- 公開操作 `portal/dashboardActiveEntitlements` → `packages/backend/tests/test_active_entitlements.py::test_active_entitlements_intersects_scoped_operations_without_mixing_environments`

- 公開操作 `portal/detail` → `packages/backend/tests/test_quint_interest.py::test_product_interest`
- 公開操作 `portal/me` → `packages/backend/tests/test_quint_interest.py::test_product_interest`
- 公開操作 `portal/start_chat_api_chat_post` → `packages/backend/tests/test_quint_interest.py::test_product_interest`
- 公開操作 `portal/chat_result_api_chat_get` → `packages/backend/tests/test_quint_interest.py::test_product_interest`
- 公開操作 `portal/unit_api_workspace_units__key__put` → `packages/backend/tests/test_quint_interest.py::test_department_interest_history`
- 公開操作 `portal/workspace_api_workspace_get` → `packages/backend/tests/test_quint_interest.py::test_department_interest_history`
- 公開操作 `portal/change_state_api_workspace_units__key__state_put` → `packages/backend/tests/test_quint_interest.py::test_department_interest_history`""",
        rejected=r"""すべての利用者に全プロジェクトの実績を表示する方法は採用しない。

### 変更履歴

- 2026-12-29 AC-01・AC-04・AC-05 規則変更なし：test_chapter08_opens_empty_production_log_inquiry、test_governance_console、test_metrics_open_latest_matching_log_window で、期間と表示指標を直接変更し、呼び出しがない時間帯では期間と詳細条件への案内を確かめる。
- 2026-12-28 AC-03 規則変更なし：共通の認可モデルにログイン後の動画取得を追加した。portalaccess.interestTest で従来の操作権限を照合する。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：利用状況も確認する共通テストで、通知作成を取り消した後に受信一覧へ戻ることを確認する。
- 2026-12-27 AC-02 規則変更なし：所属の選択や集計失敗にかかわらず、利用状況のタブを同じ位置に表示する。
- 2026-12-26 AC-05 規則変更なし：グラフの強調表示と詳細から開く本人ログを同一のUTC区間にそろえ、件数の多い時間帯との混同を防ぐ。

- 2026-12-24 AC-06 規則変更なし：本人が選んだ所属の商品数と版・環境数は同じ取得結果に基づく。一時失敗では古い件数・確認時刻もゼロも表示せず、他の集計を保持する。再試行後に同じ所属の実応答と両方の件数を照合する。

- 2026-12-23 規則変更なし：所属の取得失敗をゼロとせず、古い応答・認証切れを区別する。

- 2026-12-23 AC-06：同じ商品の対象環境だけで本人の許可操作がなくなると有効利用権から外し、もう一方の環境とAPI商品数を維持する。個別設定を除くと元の件数を確認できる。

- 2026-12-23 規則変更なし：提供元への明示共有問い合わせの2画面と7操作を共有認可モデル portalaccess に登録する。管理者のみ割当を行い、他の既存経路の許可範囲は変更しない。

- 2026-12-23 AC-07 規則変更なし：第8編0秒の赤枠で、一覧の本人所属「B 出荷」のAPI商品数を示す。2つの所属の件数と同じ所属への移動は従来どおり照合する。

- 2026-12-23 AC-07 追加：本人所属のAPI商品数を既存の有効利用権件数と分け、一覧と利用状況で照合する。

- 2026-12-23 AC-06：本人所属のプロジェクト一覧と利用状況に、版や環境で重複しないAPI商品数を追加する。既存の版・環境件数と申請数は保持し、未取得はゼロ扱いしない。 2つの所属の商品数と各利用状況への移動を3画面幅・明暗で確認する。

- 2026-12-23 AC-05 規則変更なし：本人ログ前の空欄と再送時の受付番号・本文を実ブラウザーで確認する。

- 2026-12-22 AC-05 規則変更なし：本人ログの通常検索で固定したUTC期間を選ぶ。論理本番の合成502と同じID、運営宛、空欄のフォーカス、未送信を第8編17秒の幅と配色の組で照合する。

- 2026-12-22 AC-05 規則変更なし：本人ログのリクエストと問い合わせの現在地を同じIDで表示し、取得済みの商品・所属・環境を運営宛の送信前で確認する。本番設定の合成データで入力欄が空、送信が0件の状態を幅と配色の組で照合する。

- 2026-12-22 AC-05 規則変更なし：同じ調査先の本人ログの要約と既存の問い合わせ・受付番号を同じ画面で検証する。集計・権限・送信先は変更しない。

- 2026-12-21 AC-05 規則変更なし：調査枠から同じ時間帯の本人ログへ進み、記録した502・応答時刻・処理時間・エラーコードを3画面幅の明暗で照合する。

- 2026-12-21 AC-06 規則変更なし：test_dashboard_active_entitlements は所属の選択前から送信を観測し、表示の確定によって選んだ所属だけを取得することと、失敗後の再試行を照合する。

- 2026-12-21 規則変更なし：共有の portalaccess に組織集計と移管・廃止の管理者専用の読み取りを登録し、この要件で扱う従来の許可範囲は変えない。

- 2026-12-21 規則変更なし：共有の portalaccess に停止理由の専用監査入口を登録し、この要件の許可範囲は維持する。

- 2026-12-20 規則変更なし：共通の test_governance_console で、同じ429の履歴がプロジェクト別の期間上限と表示されることを確認する。メトリクスから同じ時間帯の履歴へ進む手順は変えない。

- 2026-12-20 規則変更なし：共通認可の経路一覧に本人の有効な利用権を集計する読み取りAPIを登録する。既存の許可条件は変えない。

- 2026-12-20 AC-06 追加：利用状況に選んだ本人所属の有効なAPI版・環境の件数とUTC確認時刻を表示する。既存の利用権・停止・終了・操作の判断を読み取るだけで、付与条件と実行認可、他の役割の画面、承認済み申請数は変更しない。
- 2026-12-20 AC-02 規則変更なし：集計の再試行と本人・所属の後着応答を検証するとき、別取得する有効件数の隔離と正常な0件も照合する。本人ログの通信はブラウザーの転送時点で記録し、既存と同じ件数・UTC範囲を照合する。

- 2026-12-20 AC-02 規則変更なし：本人の所属先で集計・申請・ログを分けて表示し、候補なしと一時障害を区別して再取得できることを単体で照合する。

- 2026-12-20 AC-02 規則変更なし：利用状況で有効な本人所属に切り替え、同じUTC期間の集計と本人の直近ログを区別する。集計だけ失敗しても選んだ所属の申請・契約と本人ログを表示する。既存の認可・集計規則は変えない。

- 2026-12-20 AC-02 規則変更なし：所属先で絞った件数を審査状態として表示し、承認済みの利用申請を現時点の利用可否と区別する。通常の利用状況、利用権の状態・認可条件は変更しない。 並列取得の到着順ではなく、所属先とUTC範囲の組・件数で一致を照合し、時間帯選択時のログ通信を別に確認する。

- 2026-12-20 AC-02 規則変更なし：所属の絞り込みを任意とし、入力名と必須属性が付かないことを実画面で確認する。通常の利用状況に業務メニューを誤って表示した場合も、既存の再読み込み試験で検出する。

- 2026-12-20 AC-05 規則変更なし：test_dashboard_project_investigation で、調べる時間帯から本人ログに進み、同じリクエストIDで送信して受付番号まで追えることを照合する。

- 2026-12-20 AC-03 規則変更なし：test_catalog_interest_screen で、別商品の質問を明細から除き、別の呼び出し監査と質問が相互に混在しないことを実画面で照合する。 部署の所属者全員・リーダーのみと属性値の非公開を切り替え、選択できる範囲、実際に記録した商品閲覧、集計前の所属による質問の除外を明暗と2つの幅で確認する。

- 2026-12-19 AC-03 規則変更なし：商品別の集計と選択後の明細を分け、管理者と提供リーダーの画面で、幅390px・通常幅の明暗と本人ログへの移動を照合する。

- 2026-12-17 AC-02 規則変更なし：メトリクス取得に失敗しても直近の本人呼び出しから同じIDで詳細と問い合わせを開ける導線を整える。

- 2026-12-20 AC-05 追加：所属プロジェクトで絞った利用状況に調査時間帯を案内し、集計と同じUTC区間の本人ログを開けるようにする。正常な呼び出しゼロと集計失敗を区別する。AC-04の優先順位と既存の閲覧権限は変更しない。

- 2026-12-17 AC-04 規則変更なし：時間帯ボタンの幅とキーボードでの絞り込みを画面で検証する。

- 2026-12-15 AC-04 規則変更なし：調査先と集計値は変えず、同じ期間に混在する呼び出しなしとエラー0件を棒・読み上げ・表で区別する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-03 規則変更なし：商品利用状況の閲覧者設定と、管理者・提供リーダーの集計、当時の所属と検索履歴を画面で追試する。

- 2026-12-11 AC-04 規則変更なし：エラー件数・最大応答時間が同値なら直近の枠を選び、検索期間と重なるUTC範囲でログを開くことを実画面で追試する。

- 2026-12-11 AC-02 規則変更なし：集計だけが取得できないときの件数・ログと、再読み込みでグラフが戻ることを実画面で確認する。

- 2026-12-09 規則変更なし：名簿照会を共通化し、利用統計の閲覧範囲を既存ケースで照合する。

- 2026-12-07 規則変更なし：test_governance_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-05 利用状況の番号選択に使う商品数と履歴件数を、閲覧範囲ごとの結果と照合する。

- 2026-11-25 #18・#44 の集計エラーからの再読み込みと画面の用途を反映した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 管理・通知・掲載終了をたどる受入試験で、HTTPステータスの結果区分と絞り込み後のログ保存を確認する。メトリクス取得中も他の操作を可能にし、失敗後に再読み込みできることを検証する。
- 2026-11-30 画面への入口を目的別に変更したため、共通ナビゲーションから対象機能へ移動して検証する。
- 2026-12-01 申請前の関心を把握できるよう、所属ごとの集計と検索明細を追加した。
- 2026-12-02 受入試験で必須表示を含むAPI名のラベルから編集中の商品を操作する。
- 2026-12-03 規則変更なし：共通の受入シナリオで、集計から開いたログの時刻を東京の端末表示と照合する。
- 2026-12-03 権限判定をCedarの共通境界に移し、この要件の公開操作と受入結果を照合する。
- 2026-12-04 閲覧集計とチャットを各分類へ移し、受入試験の参照先を更新した。
- 2026-12-04 AC-03 認可の要件から生成した同じ判定を単体と結合で再生する。
- 2026-12-04 受入テスト「governance_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 月間p95の取得を認証済み利用者の経路に追加し、共有する認可モデルの portalaccess.interestTest で権限境界を照合する。
- 2026-12-05 商品の共有送信枠の参照・設定を提供元の経路に追加し、portalaccess.interestTest の許可範囲を照合する。
- 2026-12-05 AC-04 調査する時間帯とその根拠を示し、該当期間のログを直接開けるようにした。
- 2026-12-05 作成専用画面に対応する認可対象を追加し、既存の利用者と管理者の権限で検証する。
- 2026-12-05 受入テスト「governance_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 共有する認可モデルにチャットと管理対象者の詳細を追加し、この要件の許可範囲を再確認した。
- 2026-12-05 旧版の提供終了操作を提供者の担当範囲に追加し、対象環境・終了日時・移行先の入力を形式モデルで確認する。
- 2026-12-07 規則変更なし：test_department_interest_history、test_portal_permissions_integration、test_portal_permissions_unit が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-03 規則変更なし：同じ商品を複数回閲覧したときの集計と明細の閲覧権限を照合する。
- 2026-12-27 AC-03 規則変更なし：共有する権限判定の応答コードの検査式に識別子を付け、公開審査の判定の取り違えを区別する。""",
    ),
    RequirementSource(
        path="利用者は、利用申請が承認待ちのとき、利用申請を取り下げることができる.md",
        identifier="REQ-029",
        title="**利用者**は、**利用申請**が**承認**待ちのとき、**利用申請**を取り下げることができる",
        background=r"""判断前に利用予定がなくなることがある。""",
        purpose=r"""不要になった利用権の付与を防ぐため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""申請者が自分の申請を取り下げる。取り下げまたは却下の後は再申請できる。""",
                (
                    Observation(
                        "Quint",
                        ("grants.reapplyTest",),
                        r"""却下・取下げ後は再申請でき、重複した判断を拒否する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_withdraw_pending", "test_reapply", "test_request_demo_scenes"),
                        r"""申請者の取下げと再申請を実際の申請APIで確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""本人は却下行から前回の商品、プロジェクト、申請対象、環境と利用目的を復元し、却下理由を見ながら3操作で再申請できる。現在の所属・公開状態・申請条件を使い、規約には再度同意する。入力と申請内容を左右に並べる幅では却下理由を入力欄の右に、狭い幅では入力欄の前に表示する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_reapply_shortcut",
                            "test_project_reapplication_requires_fresh_consent",
                            "test_request_demo_scenes",
                        ),
                        r"""表示のみ：PC幅とスマートフォン幅で個人申請の3操作と重複拒否を確認する。明暗両方で右側または入力前の却下理由が、利用目的の入力中にも読めることを確認する。プロジェクト申請は390pxと通常幅の明暗で未同意なら送信なし、再同意後は一度だけ送信し、同じ申請に新しい規約の版・本文・同意を保存したことを読み直して照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_stale_reapplication_after_another_session",),
                        r"""表示のみ：別のブラウザーセッションで同じ本人が先に再申請した場合、古い却下行のリンクは再開不可と表示し、入力も送信もできない。最新一覧では同じ申請だけが承認待ちとなり、別申請は変わらない。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""取り下げを確定する前に、選んだ申請の商品、プロジェクト、日本語名の提供環境、個人申請かプロジェクト申請か、審査が終わることを示す。中止した場合は理由を保持し、確定した場合は対象の申請だけを更新する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_withdraw_confirmation_distinguishes_target",),
                        r"""表示のみ：商品・プロジェクト・環境が同じ二つの申請で確認文、取消後の理由の保持、選んだ一行だけの更新を実画面と実際の申請APIで照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_request_demo_scenes.py::test_request_demo_scenes` / `request-demo-resubmitted.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_withdraw_request_target.py::test_withdraw_confirmation_distinguishes_target` / `withdraw-target-before.png` / `withdraw-target-after.png`　必須条件 `mobile-personal` `desktop-project` `desktop-project-dark` `mobile-project-light` `mobile-project-dark`
- 受入テスト `tests/e2e/browser/test_reapply_shortcut.py::test_reapply_shortcut` / `reapply-review.png` / `reapply-input-light.png` / `reapply-input-dark.png`　必須条件 `desktop` `mobile`
- 受入テスト `tests/e2e/browser/test_reapply_shortcut.py::test_project_reapplication_requires_fresh_consent` / `reapply-consent.png` / `reapply-accepted.png`　必須条件 `desktop-light` `desktop-dark` `mobile-light` `mobile-dark`
- 受入テスト `tests/e2e/browser/test_reapply_shortcut.py::test_stale_reapplication_after_another_session` / `reapply-stale-before.png` / `reapply-stale-blocked.png` / `reapply-stale-current.png`　必須条件 `desktop-light` `desktop-dark` `mobile-light` `mobile-dark`

- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_withdraw_pending` / `withdrawn.png`
- 受入テスト `packages/backend/tests/test_catalog.py::test_reapply`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_grant_history`""",
        rejected=r"""取り下げ前の申請に対する古い判断を受け付ける方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01・AC-02・AC-03 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：取り下げの前に商品ごとの承認の進み具合と現在の担当を読めるようにした。

- 2026-12-23 規則変更なし：inquiries の返信・本人確認の形式状態に、既存の件名と送信者名の投影有無を加える。

- 2026-12-22 AC-01・03 規則変更なし：test_request_demo_scenes、test_withdraw_pending、test_withdraw_confirmation_distinguishes_target で、本人の取下げ確認を画面内に示し、理由を保持する取消と選んだ申請への一回限りの確定を照合する。

- 2026-12-21 AC-01・02 規則変更なし：第5編の本人による取下げと別の個人申請の入力復元・規約再同意・再提出後の状態を実画面で照合する。

- 2026-12-17 AC-02 規則変更なし：別セッションで同じ申請が先に再提出されたとき、古い却下行からの再開不可を表示し、送信せずに同じ行の最新状態を確かめる。

- 2026-12-16 AC-02 規則変更なし：個人の3操作は維持し、共有の再同意を通常幅・390pxの明暗に分ける。未同意では送信せず、同意後は一度だけ送信し、同じ申請に最新版への同意を保存したことを読み直して確認する。

- 2026-12-15 AC-03 規則変更なし：プロジェクト申請の取り下げ確認を中止しても同じ行と理由が残り、送信しないことを390pxと通常幅の明暗で確かめる。

- 2026-12-17 AC-02 再申請の却下理由を通常幅ではフォームの右、狭幅ではフォームの前に表示する。再申請の操作数、入力復元、最新項目と規約再同意の規則は変更しない。

- 2026-12-15 AC-02 規則変更なし：再申請で利用目的の入力欄に戻ったとき、前回の却下理由を明暗両方で読めることと、狭幅で横にはみ出さないことを確認する。

- 2026-12-15 AC-02 規則変更なし：却下後の規約改訂で旧版への同意が引き継がれないことを確認するため、両画面幅で再同意前と受付後の証跡を必須にする。

- 2026-12-14 AC-03 規則変更なし：誤って別の申請を終了しないよう、確認文に環境と申請対象を示す。取り下げの認可規則とAPIは変えない。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-08 申請の操作列と同じ利用権モデルに、承認後の転送前取消を追加する。

- 2026-12-07 規則変更なし：test_withdraw_pending でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 商品・プロジェクト・環境と取消履歴を独立して照合する。
- 2026-11-29 理由が空なら該当欄を示し、取下げを取り消した場合は入力した理由と承認待ち状態を保つ。
- 2026-12-04 受入テスト「withdraw_pending」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 AC-02 規則変更なし：本人の却下理由から現行の申請フォームへ進めるようにした。
- 2026-12-05 受入テスト「withdraw_pending」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 運用操作の対象・影響・理由を確定前に確認し、取消時は更新しないことを検証する。
- 2026-12-07 規則変更なし：test_grant_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="利用者は、利用申請を提出したとき、承認の進捗を確認できる.md",
        identifier="REQ-030",
        title="**利用者**は、**利用申請**を提出したとき、**承認の進捗**を確認できる",
        background=r"""利用申請には、提供者のみが判断するもの、部署やプロジェクトの担当が順番に判断するもの、自動で承認されるものがある。

関連するもう一方の業務は[承認の進捗](../index.md#req-049)を参照する。""",
        purpose=r"""申請者が次に誰の判断を待つのかを自分で確認し、問い合わせずに利用開始の見通しを立てるため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""「自分の申請」に申請ごとのステータスを表示する。先頭の申請は初めから、続く申請は「承認経路」を開くと、申請・審査・利用開始または終了までの進捗を確認できる。段階が指定された申請は、申請時の順番と判断履歴から現在の段階番号と担当を示す。「承認経路」を開くと、各段階の担当・状態・判断者・理由を表で読める。終了した申請には承認待ちを表示しない。順番に審査中の申請が提供条件の変更で終了したときは、判断を待っていた段階を「終了」、後続を「未到達」と表示する。自動承認、商品共通の承認ルール、経路の記録がない旧申請はそれぞれ区別する。承認待ちで、本人が申請した行だけに取り下げ操作を表示する。同じ所属先の別の利用者が提出した申請は状況だけ確認できる。取り下げより前に別の判断が確定していたら、取り下げを再送せず本人の申請を取得し直し、最新状態と判断理由を示す。狭幅でも一覧を開いた位置で、商品名、プロジェクト・環境、ステータスと現在の担当を読める。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_applicant_sees_request_progress",
                            "test_applicant_distinguishes_route_history",
                        ),
                        r"""表示のみ：同じ担当を含む経路の現在地と終了後の各段階を確認する。同じ申請者の利用中の行で、自動承認、商品共通のルール、経路記録のない旧申請の表示を区別する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_applicant_tracks_review",),
                        r"""業務画面：申請者が「自分の申請」を開き、中間承認によって変わった現在の担当と全段階の状態・判断理由を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_applicant_identifies_parallel_review_stages",),
                        r"""表示のみ：同じ担当が並列に審査する場合も、現在の段階番号と担当、未到達と完了の違いを広幅・390pxの実画面で照合する。既存の中間承認と完了の確認で、認証済み判断者の識別子と理由が同じ段階の欄に載り、未到達の段階には載らないことを照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_catalog_application_preserves_selection",),
                        r"""業務画面：カタログで指定した商品を申請し、送信後の一覧で同じ申請の状態と最初の担当を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_only_applicant_sees_withdrawal",),
                        r"""表示のみ：本人の個人・プロジェクト申請で取り下げ理由と操作が見え、別の申請者の行では承認状況だけを読める。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_withdraw_conflict_reloads_latest_request",
                            "test_withdraw_conflict_displays_rejection",
                        ),
                        r"""表示のみ：取り下げの競合後に申請一覧を読み直し、先に確定した承認または却下と理由を表示する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_personal_request_keeps_title_and_status_readable",),
                        r"""表示のみ：320px・390pxでは、横移動せずに商品名・対象環境・審査担当を読み、取下げ理由からTabで同じ申請の操作に進める。広幅では見出しが一行で隣の列と重ならない。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/frontend/tests/test_required_product_views.py::test_applicant_sees_request_progress`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_applicant_tracks_review` / `applicant-progress.png` / `applicant-ended-1440-light.png` / `applicant-ended-1440-dark.png` / `applicant-ended-390-light.png` / `applicant-ended-390-dark.png`
- 受入テスト `tests/e2e/browser/test_request_route_history.py::test_applicant_distinguishes_route_history` / `route-closed-1440-light.png` / `route-history-1440-light.png` / `route-closed-1440-dark.png` / `route-history-1440-dark.png` / `route-closed-390-light.png` / `route-history-390-light.png` / `route-closed-390-dark.png` / `route-history-390-dark.png`
- 受入テスト `tests/e2e/browser/test_parallel_request_progress.py::test_applicant_identifies_parallel_review_stages` / `parallel-progress-1440-light.png` / `parallel-progress-390-light.png` / `parallel-progress-390-dark.png` / `parallel-progress-completed.png`
- 受入テスト `tests/e2e/browser/test_catalog_application.py::test_catalog_application_preserves_selection` / `after-submit.png`　必須条件 `desktop-light` `desktop-dark` `mobile-light` `mobile-dark`
- 受入テスト `tests/e2e/browser/test_request_withdraw_owner.py::test_only_applicant_sees_withdrawal` / `withdraw-own-only.png`
- 受入テスト `tests/e2e/browser/test_withdraw_conflict.py::test_withdraw_conflict_displays_rejection` / `withdraw-cancelled-1440-light.png` / `withdraw-rejected-1440-light.png` / `withdraw-cancelled-1440-dark.png` / `withdraw-rejected-1440-dark.png` / `withdraw-cancelled-390-light.png` / `withdraw-rejected-390-light.png` / `withdraw-cancelled-390-dark.png` / `withdraw-rejected-390-dark.png` / `withdraw-rejected-project-1440-light.png` / `withdraw-rejected-project-1440-dark.png` / `withdraw-rejected-project-390-light.png` / `withdraw-rejected-project-390-dark.png`
- 受入テスト `tests/e2e/browser/test_withdraw_conflict.py::test_withdraw_conflict_reloads_latest_request` / `withdraw-before-conflict.png` / `withdraw-after-conflict.png`
- 受入テスト `tests/e2e/browser/test_personal_request_layout.py::test_personal_request_keeps_title_and_status_readable` / `request-status.png`　必須条件 `320-dark` `390-light`""",
        rejected=r"""現在の商品設定から過去の申請経路を組み立てると、実際の審査順と異なることがあるため採用しない。

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：test_catalog_application_preserves_selection で、申請前に商品を開くと、ほかの検索結果を併記せずに選択した商品の操作を確認できることを検査する。
- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：進捗を時間順に示し、2件目以降は「承認経路」で開く。狭幅では商品と審査状況を並べ、同じ申請の操作を下に配置した。

- 2026-12-22 AC-01 規則変更なし：test_withdraw_conflict_reloads_latest_request と test_withdraw_conflict_displays_rejection を画面内の確認に追従させ、競合時は再送せず同じ申請の最新状態を取得する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-15 AC-01 規則変更なし：本人の申請で承認経路を展開し、自動承認や商品共通のルールと、経路記録がない旧申請の表示を区別する。旧申請は一覧応答の記録だけを空にして再現する。
- 2026-12-15 AC-01 規則変更なし：申請時の経路で、判断を待っていた段階の終了と後続の未到達を区別する。
- 2026-12-13 AC-01 規則変更なし：本人が申請した承認待ちの行だけに取り下げ操作を出し、同じ所属先の別の申請者には審査状況を表示する。業務の権限規則は変更しない。
- 2026-12-14 AC-01 規則変更なし：狭幅でも申請表の見出しを列の中の一行に収め、隣の列と重ならないことを実画面で確認する。
- 2026-12-13 AC-01 規則変更なし：狭幅で商品名・対象環境と現在の担当を一覧の左に残し、操作は横に移動して開く。
- 2026-12-16 AC-01 規則変更なし：プロジェクト申請でも広幅・狭幅の明暗で、競合後の同一行・兄弟行・保存結果を照合する。
- 2026-12-15 AC-01 規則変更なし：本人が取り下げ確認を中止すると理由を保持して送信せず、提供者が先に却下した場合は取り下げを再送せず、最新の判断理由と再申請の入口を表示することを確認する。
- 2026-12-13 AC-01 規則変更なし：競合後に既存の申請一覧を再取得し、先に確定した判断を表示する。決定と排他の規則は変えない。
- 2026-12-16 AC-01 規則変更なし：本番と検証に同じ商品・申請者の行が並んでも、同一の申請IDに含まれる担当と段階を表示することを確認する。
- 2026-12-13 AC-01 規則変更なし：カタログ起点で選んだ商品の送信後に現在の担当を確かめる試験を追加する。
- 2026-12-15 AC-01 規則変更なし：カタログから申請して現在の担当を確認した同じ申請で、最初の担当が承認しても最終承認までは呼び出せないことを確かめる。
- 2026-12-17 AC-01 規則変更なし：並列審査の中間承認と完了の既存試験で、段階の判断者を実際の判断者と同じ識別子で確認し、各理由の取り違えと未到達の誤記を検査する。

- 2026-12-12 AC-01 規則変更なし：同じ承認担当が並列に審査するときも、現在地の段階番号を表示し、未到達と完了を実画面で照合する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-10 AC-01 規則変更なし：試験が観測する範囲を明記し、既存の業務画面の追試を受入条件に結び付ける。
- 2026-12-07 規則変更なし：test_applicant_tracks_review でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-28 利用申請の一覧で、現在の担当と申請時の経路を確認できるようにした。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-12-04 受入テスト「applicant_tracks_review」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「applicant_tracks_review」を更新し、画面例は閲覧用HTMLとして確認する。""",
    ),
    RequirementSource(
        path="利用者は、商品の仕様を調べるとき、API操作を一覧で確認できる.md",
        identifier="REQ-031",
        title="**利用者**は、**商品**の仕様を調べるとき、**API操作**を一覧で確認できる",
        background=r"""**API操作**には、操作ごとに異なる入力と応答がある。""",
        purpose=r"""操作数が多い商品でも必要な呼び出し方法をすぐに確認するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""商品画面に操作の一覧を表示する。操作名を選ぶと、その行で入力と応答の仕様を確認できる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_publish_and_apply_from_product_page",
                            "test_docs_match_openapi_operations",
                        ),
                        r"""OpenAPIの項目を正しく表示できるかは実際の画面で確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_public_docs_parameter_examples_before_approval",
                            "test_parameter_examples_do_not_widen_public_spec",
                        ),
                        r"""公開仕様で取得できるパスとクエリの入力例を、未承認でも型とともに確認できる。下書きや操作対象外の例をこの表示に加えず、ダウンロードした仕様と一致する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_catalog_sku_spec_matches_direct_current_version",),
                        r"""用途検索と共有URLの双方から公開中の同じ商品版を開き、操作行で現行版のSKU入力例と応答スキーマを読む。利用条件や版履歴を開閉しても表示する仕様の版が変わらないことを、幅390px・1440pxの明暗で確かめる。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_product_publication.py::test_publish_and_apply_from_product_page` / `operations.png`
- 受入テスト `packages/frontend/tests/test_required_product_views.py::test_docs_match_openapi_operations`
- 受入テスト `tests/e2e/browser/test_public_docs_parameter_examples.py::test_public_docs_parameter_examples_before_approval` / `warehouse-stock-public-path-example.png` / `warehouse-stock-public-limit-example.png` / `return-grading-public-path-example.png` / `return-grading-public-limit-example.png`
- 受入テスト `packages/frontend/tests/test_required_product_views.py::test_parameter_examples_do_not_widen_public_spec`
- 受入テスト `tests/e2e/browser/test_catalog_sku_version.py::test_catalog_sku_spec_matches_direct_current_version` / `sku-catalog.png` / `sku-direct.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：test_publish_and_apply_from_product_page で、商品公開後は一覧の条件を直接指定し、対象商品の操作とレスポンスを詳細画面で確認する。
- 2026-12-28 AC-01 規則変更なし：test_publish_and_apply_from_product_page で、［提供するAPI］で［APIを登録］を待ち、利用申請の例は一覧のAPI名を選ぶ前に採取する。詳細でのレスポンス表示も引き続き照合する。
- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：商品ページから本番を申請する共通試験で、撮影時に自動承認後の対象と「利用中」の行を対応付ける。
- 2026-12-27 AC-01 規則変更なし：商品ごとのページを切り替えても、現在の仕様と利用条件が同じ商品を指すことを確認する。
- 2026-12-26 AC-01 規則変更なし：test_catalog_sku_spec_matches_direct_current_version の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-18 AC-01 規則変更なし：関連する受入テストで、タスクボードの承認前確認を経て既存の審査・保存・表示の結果を照合する。""",
        rejected=r"""商品を代表する1操作だけを表示する方法は採用しない。

### 変更履歴

- 2026-12-17 AC-01 規則変更なし：用途検索と共有URLで同じ商品の公開中の版を開き、現行のSKU入力例と応答スキーマを読めることを実画面で確認する。
- 2026-12-14 規則変更なし：test_publish_and_apply_from_product_page の申請前の仕様確認を第04編の撮影と共通化し、応答仕様と実行不可の検査を維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 AC-01 規則変更なし：公開仕様にあるパスとクエリの入力例を、操作の仕様欄に表示する。取得範囲と呼び出しの権限は変更しない。

- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-07 規則変更なし：test_publish_and_apply_from_product_page でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-02 保存前の確認に合わせ、接続先・承認条件の展開と編集内容の確認を通る受入手順に更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 商品登録から公開・利用申請に進む受入試験で、必須を明示したAPI識別名の入力欄を指定する。
- 2026-12-02 商品公開の受入テストでは、定義ファイルのタイトルが必須のAPI名欄に反映されたことを確認して公開申請する。
- 2026-12-02 商品登録から公開・利用申請までの試験で、必須のAPI名を入力し候補から商品タグを選ぶ。
- 2026-12-02 商品登録時にタグの自動入力と取り消しを行っても、公開から利用申請まで進めることを受入テストで確認する。
- 2026-12-04 受入テスト「publish_and_apply_from_product_page」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「publish_and_apply_from_product_page」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_publish_and_apply_from_product_page の開始画面・操作先を更新し、従来の業務結果も照合する。""",
    ),
    RequirementSource(
        path="利用者は、商品の版が変わったとき、公開版の変更履歴を確認できる.md",
        identifier="REQ-032",
        title="**利用者**は、**商品**の版が変わったとき、**公開版の変更履歴**を確認できる",
        background=r"""
**公開版の変更履歴**は、既存の連携への影響を判断する材料になる。""",
        purpose=r"""追加・変更された操作やモデルを利用者が追跡できるようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""商品の「変更履歴」ページでは、公開日、API版、OpenAPI仕様版、操作・モデルの差分と提供者の説明を版ごとの表で確認できる。AWSでは正規化した仕様をバージョニング有効の非公開S3に保存し、表示と実行にはDBの検証済み定義を使う。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_release_history",
                            "test_catalog_release_history_keeps_current_conditions",
                            "test_openapi_archive_versions",
                            "test_publication_history_and_archive_failures",
                        ),
                        r"""公開仕様の版保存、差分表示と失敗時の状態をストレージおよび画面で確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_edit_retains_unrecorded_legacy_release",),
                        r"""履歴が未登録の公開商品を編集するとき直前の版を保存する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""提供者は同じ商品の新版を独立して公開し、環境ごとに旧版の終了日時と移行先を予約できる。旧版の利用者に移行先を通知し、従来URLは期限まで旧版を呼び出す。新版の利用には新版への承認を必要とし、監査記録には実際に利用した版を残す。対象版・環境の利用権がない呼び出しは提供期限にかかわらず403で拒否する。利用権がある利用者には旧版の終了を410で示し、どちらも転送しない。""",
                (
                    Observation(
                        "Quint",
                        ("portalaccess.assetOwnerTest",),
                        r"""提供終了を予約するAPIの担当権限を照合する。""",
                    ),
                    Observation(
                        "Quint",
                        ("versionmigration.migrateTest",),
                        r"""終了予定の通知、版別承認、期限前・同時・期限後のHTTP応答、転送と永続状態を操作ごとに照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_version_migration_preserves_isolation",
                            "test_migrate_to_new_version",
                            "test_migrate_to_new_version_desktop_dark",
                            "test_migrate_to_new_version_mobile_dark",
                            "test_migrate_to_new_version_desktop_light",
                        ),
                        r"""390px・通常幅の明暗で、既存利用を保つ説明編集、独立した新版の登録と公開承認、旧版の環境・終了日時・移行先の指定を確認する。掲載取り下げで新規申請だけが止まることを確認し、通知から新版を別途利用申請する。旧版終了と利用可能な新版の応答・版別の呼び出し記録・試用先を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_chapter13_compares_published_successor_before_retirement",),
                        r"""比較画面では、同一提供元・同一商品・同一環境の新旧公開版を、公開日、OpenAPI仕様版、操作とモデルの差分、提供者の変更理由で照合する。比較から既存の旧版終了予約を開くまで書き込まず、既存の利用権が新版に引き継がれないことを確かめる。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_deadline_and_grant",),
                        r"""終了日時の前後一マイクロ秒と一致時に、対象環境の利用権によって応答と転送有無を区別する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""提供者は自身の商品の各版・環境について承認済み利用権レコード数、現在有効な利用権レコード数、版の新規受付可否、提供終了の到達、指定された後継の同一環境での公開・提供状態を区別できる。版停止・終了・接続先・所属停止や廃止・個人の削除や確認済み所属喪失を適用する。共有は1レコード、個人の外部所属など確定できない状態が含まれる場合は未確認とし、0と区別する。全員の移行、個人の実行可否、通知の受領を推測しない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_provider_version_status_read_model",
                            "test_provider_version_status_distinguishes_unknown_from_zero",
                            "test_provider_edits_description_and_schedules_successor",
                        ),
                        r"""表示のみ：同じ提供版･環境の件数を、受付終了と提供終了、旧版呼出410、新版の承認済み呼出200と区別する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_decision_replay.py::test_deadline_and_grant`
- 受入テスト `packages/backend/tests/test_operation_effects.py::test_edit_retains_unrecorded_legacy_release`
- 受入テスト `packages/frontend/tests/test_workspace_lifecycle_handlers.py::test_deleted_version_rechecks_successor_with_same_offer`
- 受入テスト `packages/backend/tests/test_quint_versions.py::test_provider_version_status_distinguishes_unknown_from_zero`
- 受入テスト `packages/backend/tests/test_quint_versions.py::test_provider_version_status_read_model`
- 実装原本 `packages/backend/src/app/core/version_lifecycle.py`

- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_unit`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_integration`

- 受入テスト `packages/backend/tests/test_quint_versions.py::test_version_trace`
- 受入テスト `packages/backend/tests/test_quint_versions.py::test_version_migration_preserves_isolation`
- 受入テスト `tests/e2e/browser/test_version_migration.py::test_migrate_to_new_version` / `migration-request.png` / `migration-approved.png` / `successor-publication-pending.png` / `successor-publication-approved.png` / `legacy-intake-closed.png`
- 受入テスト `tests/e2e/browser/test_version_migration.py::test_migrate_to_new_version_desktop_dark` / `migration-request-desktop-dark.png` / `migration-approved-desktop-dark.png` / `successor-publication-pending-desktop-dark.png` / `successor-publication-approved-desktop-dark.png` / `legacy-intake-closed-desktop-dark.png`
- 受入テスト `tests/e2e/browser/test_version_migration.py::test_migrate_to_new_version_mobile_dark` / `migration-request-mobile-dark.png` / `migration-approved-mobile-dark.png` / `successor-publication-pending-mobile-dark.png` / `successor-publication-approved-mobile-dark.png` / `legacy-intake-closed-mobile-dark.png`
- 受入テスト `tests/e2e/browser/test_version_migration.py::test_migrate_to_new_version_desktop_light` / `migration-request-desktop-light.png` / `migration-approved-desktop-light.png` / `successor-publication-pending-desktop-light.png` / `successor-publication-approved-desktop-light.png` / `legacy-intake-closed-desktop-light.png`
- 受入テスト `tests/e2e/browser/test_version_migration.py::test_provider_edits_description_and_schedules_successor` / `provider-edits-description.png` / `provider-schedules-successor.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_chapter13_published_version_comparison.py::test_chapter13_compares_published_successor_before_retirement` / `published-version-comparison.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 公開操作 `portal/inbox_api_notifications_get` → `tests/e2e/browser/test_version_migration.py::test_migrate_to_new_version`
- 公開操作 `portal/schedule_retirement_api_apis__key__version_retirement__environment__put` → `packages/backend/tests/test_quint_versions.py::test_version_migration_preserves_isolation`


- 受入テスト `tests/e2e/browser/test_catalog_release_history_layout.py::test_catalog_release_history_keeps_current_conditions` / `release-history-1440-light.png` / `release-history-1440-dark.png` / `release-history-390-light.png` / `release-history-390-dark.png`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_release_history` / `versions.png`
- 受入テスト `tests/e2e/aws/test_resources.py::test_openapi_archive_versions`
- 受入テスト `packages/backend/tests/test_product_offers.py::test_publication_history_and_archive_failures`""",
        rejected=r"""最新の仕様だけを上書き保存する方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：test_release_history で、OpenAPI定義を変更した後、保存前の［変更の影響を確認］を画面例と動画に示す。
- 2026-12-28 AC-02・AC-03 規則変更なし：提供者は旧版の詳細から別の識別名で新版を登録できる。旧版の掲載を取り下げる操作と、取り下げ後も既存の利用権が有効な結果を test_provider_edits_description_and_schedules_successor から別々に採取する。
- 2026-12-28 AC-02 規則変更なし：共通の認可モデルにログイン後の動画取得を追加した。portalaccess.assetOwnerTest で従来の操作権限を照合する。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：変更履歴を専用のURLで開き、利用条件との往復や再読み込み後も選んだ内容を確認できるようにする。
- 2026-12-27 AC-01 規則変更なし：横長の変更履歴でHome・Endを押すと表の先頭・末尾を表示し、利用条件などへの移動時は選択先の見出しを画面内に収める。

- 2026-12-26 AC-01 規則変更なし：商品詳細の利用条件・変更履歴・API操作へキーボードで移動し、選んだ版やURLが変わらず現在の条件を保つことを確認する。

- 2026-12-24 AC-02・03 規則変更なし：新旧の公開版を比較する前後に、版・環境別投影の業務状態がすべて同じであることを確認する。読み取りごとのUTC確認時刻は各リクエスト内で、同一版の環境間で一致し、時間が逆行しないことを別に確認する。

- 2026-12-23 AC-02 規則変更なし：旧版の削除後に実際に指定後継版へ復帰し監査が残る画面を、全6条件で同じ名称の受入証跡に追加する。

- 2026-12-23 規則変更なし：旧版の削除後は同一商品の後継指定を再取得し、別商品を推定しないことを照合する。

- 2026-12-23 規則変更なし：提供元への明示共有問い合わせの2画面と7操作を共有認可モデル portalaccess に登録する。管理者のみ割当を行い、他の既存経路の許可範囲は変更しない。

- 2026-12-23 AC-03 規則変更なし：提供者の旧版を再表示する試験では、同じ商品を再取得して描画の準備を終えてから、既存の時間内に提供終了と指定後継版を確認する。新旧版の呼び出しと監査の照合は維持する。

- 2026-12-23 AC-03 追加：提供者限定の版・環境別の現在の利用権と終了状態を表示する。

- 2026-12-23 AC-02：提供者限定の版・環境別投影でレコード件数、個人の実行可否、全員移行を区別する。

- 2026-12-22 AC-02 規則変更なし：提供一覧から選んだ同じ商品の新旧公開版を読み取りだけで比較し、既存の環境別の旧版終了予約へ進む。別商品の比較は許可せず、旧版の利用権で新版を呼び出せない条件を維持する。

- 2026-12-21 規則変更なし：共有の portalaccess に組織集計と移管・廃止の管理者専用の読み取りを登録し、この要件で扱う従来の許可範囲は変えない。

- 2026-12-21 規則変更なし：共有の portalaccess に停止理由の専用監査入口を登録し、この要件の許可範囲は維持する。

- 2026-12-20 規則変更なし：共通認可の経路一覧に本人の有効な利用権を集計する読み取りAPIを登録する。既存の許可条件は変えない。

- 2026-12-21 AC-02 規則変更なし：test_provider_edits_description_and_schedules_successor で、提供者による説明だけの変更と、環境・移行先・終了日時を指定した提供終了予約を3画面幅の明暗で照合する。

- 2026-12-19 AC-02 規則変更なし：版移行のブラウザー試験で新版を事前公開せず、提供者による登録と管理者の公開承認を区別する。説明編集後と新規受付停止後に既存呼び出しを維持することも照合する。

- 2026-12-19 AC-02 規則変更なし：test_migrate_to_new_version_mobile_dark と test_migrate_to_new_version_desktop_light を追加し、通知から新版の承認・旧版の終了までを390pxと通常幅の明暗すべてで確かめる。

- 2026-12-18 規則変更なし：公開審査の確認を経た後、版の履歴が更新されることを既存の試験で照合する。
- 2026-12-15 AC-01 規則変更なし：同一商品の新旧公開版を通常幅と狭幅の明暗で確認し、履歴の開閉や表内の横移動で現在の利用条件と商品が変わらないことを検証する。

- 2026-12-14 AC-02 規則変更なし：390pxでは新版の承認前・審査中の拒否、期限を迎えた旧版の終了、承認後も利用できる新版と版別の呼び出し記録を照合する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01 規則変更なし：版履歴を確認するブラウザー試験では、再公開後の商品詳細の再読込を待ってから既存の検証を続ける。

- 2026-12-09 規則変更なし：test_version_migration_preserves_isolation で新版SDKと版指定HTTPの共通送信枠、未承認環境と期限後の拒否、実転送回数を確認する。

- 2026-12-07 規則変更なし：版移行の操作列を sandbox と production に分け、環境別の終了日時・利用権・通知・転送が相互に波及しないことをHTTP再生と変異で確認する。

- 2026-12-07 AC-02 対象環境の利用権を求めるREQ-027と旧版終了を組み合わせ、未承認時の拒否を優先する。Quintの生成履歴で期限後に未承認プロジェクトへ410を返す期待値の誤りを検出し、認可済みの終了応答と分けた。

- 2026-12-07 規則変更なし：test_release_history でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-02 保存前の確認に合わせ、接続先・承認条件の展開と編集内容の確認を通る受入手順に更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-12-01 各公開版の定義をYAMLとしてS3に保管し、再試行しても同じ版を重複させないことを検査する。
- 2026-12-02 仕様変更の保存から再公開までを提供者・承認者の画面から操作して追試する。
- 2026-12-03 規則変更なし：仕様変更後の下書き保存と、再公開後に説明だけを変更した場合の保存メッセージを照合する。
- 2026-12-04 受入テスト「release_history」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 AC-01 規則変更なし：将来の版別提供での利用権・通知・転送の設計を形式モデルで検証した。現行の公開履歴と実行経路は維持する。
- 2026-12-05 AC-01 規則変更なし：公開履歴の受入テストで保存前の成功応答削除の警告も照合する。
- 2026-12-05 受入テスト「release_history」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 AC-02 環境別の旧版終了、版別の利用承認と移行通知を追加した。
- 2026-12-06 AC-02 期限判定の共通実装は公開操作の関数本体の差分だけでは検知できないため、実装原本として追跡する。
- 2026-12-07 AC-02 規則変更なし：版移行の操作列をHTTP経由で再生し、各段階の通知・版別の承認と呼び出し記録を照合する。
- 2026-12-27 AC-01 規則変更なし：履歴が未登録の公開商品を編集するとき直前の版を保存する。
- 2026-12-27 AC-02 規則変更なし：終了日時の前後一マイクロ秒と一致時に、対象環境の利用権によって応答と転送有無を区別する。
- 2026-12-27 AC-02 規則変更なし：共有する権限判定の応答コードの検査式に識別子を付け、公開審査の判定の取り違えを区別する。""",
    ),
    RequirementSource(
        path="利用者は、商品を日本語で探すとき、チャットで候補を確認できる.md",
        identifier="REQ-033",
        title="**利用者**は、**商品**を日本語で探すとき、**チャット**で候補を確認できる",
        background=r"""**チャット**は、利用者の目的を検索条件に変換する。""",
        purpose=r"""商品名を知らない利用者にも、関連する候補と元の情報を示すため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""元の質問と生成した検索語でハイブリッド検索し、公開範囲内の商品と役割に合う手順を返す。軽量の日本語対応OSSモデルをバックエンドとは別のLambdaで動かし、検索先・操作・出力形式を限定する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_async_chat_resolves_public_product_through_worker",
                            "test_chat_finds_business_days",
                        ),
                        r"""質問の受付からワーカーによる公開商品の検索までを確認する。営業日を尋ねる表現では、営業所だけを扱う商品を候補から除く。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_chat_shows_guidance_for_current_role",),
                        r"""業務画面：同じ招待の質問を別々のセッションで送り、利用者には管理者用手順を出さず、管理者は手順と原本を読めることを確認する。検索・推論モデルや配備構成は別の検査で確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_model_resolves_paraphrase_with_hybrid_retrieval",),
                        r"""固定応答で元の質問・言い換えが商品候補になる経路を確認する。実際の判定モデルはCIで複数商品の順位と該当なしを個別に観測する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_agent_generation_budget",),
                        r"""合成応答で検索計画と回答生成への割当を照合し、予算がないときは生成を要求せず、残りの範囲で回答を生成することを確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_worker_dispatch_failure_persists_retry_result",),
                        r"""検索前のワーカー起動に失敗したとき、同じ受付番号への失敗の保存と受付側への例外、HTTP 503と結果照会を合成した接続で確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""意味の類似度だけで候補を追加せず、元の質問や言い換えに対応する登録情報を確認する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_chat_does_not_promote_unrelated_sources", "test_home_chat_and_inquiry"),
                        r"""無関係な商品とガイド、資料のない質問での候補件数を確認し、実画面で候補や原本への参照が出ないことを照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""ポータルの入口からログインすると、役割に応じたホームを表示し、許可された作業と独立したチャットへ移れる。商品探しと操作方法の質問を同じ入力欄から送れる。質問の送信を主操作にし、両方の質問例をキーボードでも選べるボタンで一緒に表示する。空白を除いて2文字に満たない質問は送信できない。""",
                (
                    Observation(
                        "実装検証",
                        ("test_home_chat_and_inquiry",),
                        r"""表示のみ：ログイン直後のホームと、そこから開くチャットの質問欄をブラウザーで確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""チャットは最大3件の商品を提示し、回答取得時にも公開範囲を確認する。操作の質問には閲覧できるガイドの手順と参照先を返す。""",
                (
                    Observation(
                        "Quint",
                        ("audience.visibilityTest",),
                        r"""提供元・所属・属性を区別してカタログの公開判定を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_chat_only_returns_currently_visible_products",
                            "test_chat_cites_authored_guide_steps",
                            "test_home_chat_and_inquiry",
                        ),
                        r"""非公開商品を除外し、引用したガイドID・手順本文を利用者が閲覧できる原本と照合する。実画面で未公開の商品を除いた最大3件の表示と、発行手順の原本への遷移を確かめる。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""質問の種類を問わず、一つの相談履歴から現在の会話の質問を読み直せる。質問を選んでも再送せず、回答が届いた場合は読み直している位置と編集中の入力を保つ。""",
                (
                    Observation(
                        "実装検証",
                        ("test_chat_conversation_index",),
                        r"""表示のみ：広幅の左と狭幅の上から同じ会話へ戻り、別の質問に回答が届いてもスクロール、フォーカス、未送信の入力を保つ。履歴選択だけでは送信しない。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_chat_api.py::test_async_chat_resolves_public_product_through_worker`
- 公開操作 `portal/start_chat_api_chat_post` → `packages/backend/tests/test_chat_api.py::test_async_chat_resolves_public_product_through_worker`
- 受入テスト `packages/backend/tests/test_chat_search.py::test_chat_finds_business_days`
- 受入テスト `packages/backend/tests/test_chat_search.py::test_chat_does_not_promote_unrelated_sources`

- 受入テスト `tests/e2e/browser/test_portal.py::test_home_chat_and_inquiry` / `recommendation.png` / `credential-reference.png` / `unmatched.png`
- 受入テスト `tests/e2e/browser/test_portal.py::test_chapter03_chat_candidates_and_local_receipt` / `chat-local-candidates.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_chat_role_guidance.py::test_chat_shows_guidance_for_current_role` / `chat-role-consumer.png` / `chat-role-admin.png`
- 受入テスト `tests/e2e/browser/test_chat_conversation_index.py::test_chat_conversation_index` / `chat-conversation-desktop.png` / `chat-conversation-mobile.png`
- 受入テスト `packages/backend/tests/test_chat_search.py::test_model_resolves_paraphrase_with_hybrid_retrieval`
- 受入テスト `tests/architecture/model/test_development_rules.py::test_agent_generation_budget`　必須条件 `zero` `exhausted` `residual` `role-limit`
- 受入テスト `packages/backend/tests/test_chat_api.py::test_chat_only_returns_currently_visible_products`
- 受入テスト `packages/backend/tests/test_chat_api.py::test_chat_cites_authored_guide_steps`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_audience_policy`
- 受入テスト `packages/backend/tests/test_chat_jobs.py::test_worker_dispatch_failure_persists_retry_result`　必須条件 `submit` `http`""",
        rejected=r"""AgentCore・Bedrockを使う構成や、モデルに業務操作の実行を一任する構成は採用しない。

### 変更履歴

- 2026-12-28 AC-01・AC-02・AC-03・AC-04・AC-05 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-03 規則変更なし：商品の質問と操作の質問を一緒に表示し、一つの入力欄と相談履歴から利用できるようにする。
- 2026-12-26 AC-01 規則変更なし：商品と操作の質問例を切り替え、以前の相談と現在の会話を区別できるようにした。

- 2026-12-22 AC-02・AC-04 規則変更なし：test_chapter03_chat_candidates_and_local_receipt で、同じ相談への公開2候補と未公開除外、未該当の別の相談までを3画面幅の明暗で照合する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-14 AC-05 規則変更なし：幅の切り替え直後でも、相談履歴と本文の配置を同じ描画時点の座標で検証する。
- 2026-12-14 AC-05 規則変更なし：チャットの履歴から表示中の質問へ戻り、後続回答を受け取っても操作位置と未送信の入力を保つ。

- 2026-12-12 AC-01 規則変更なし：「いつ営業しているか」が案内範囲外になる不具合を防ぐため、営業日の言い換えと公開商品の絞り込みを検証する。

- 2026-12-11 AC-01 規則変更なし：同じ招待の質問への案内を別々の役割の実画面で確認する。

- 2026-12-11 AC-02・AC-04 規則変更なし：関連商品の上限と非公開の除外、該当なし、ガイド原本への遷移を操作手順に沿って照合する。

- 2026-12-11 AC-01 規則変更なし：DEV-030のワーカー起動失敗について、保存結果と呼び出し側への例外・HTTP応答を別の観測点で照合する。

- 2026-12-11 AC-01 規則変更なし：合成応答で検索計画と回答生成の共有予算を検証する。予算ゼロと検索計画後の残額を個別に観測する。
- 2026-11-28 検索資料の取得をバックエンドに移したため、実資料を照合する受入テストの参照先を更新した。

- 2026-11-25 #9 の候補件数と回答取得時の権限確認を明記した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 類似した表現だけに引かれて無関係な候補を返さない条件を追加した。
- 2026-11-28 初期画面の用途が伝わるよう、画面名を「チャット」に統一した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 複数の公開条件を追加・解除した後の閲覧可否を検査する。
- 2026-12-05 AC-03 規則変更なし：質問欄と見出しをそろえ、短すぎる入力を送信前に案内する。
- 2026-12-05 AC-03 ログイン後の入口を役割別ホームに変更し、チャットを独立した画面にした。
- 2026-12-06 AC-01・AC-04 固定応答の経路検証、配備用判定モデルの順位、公開範囲と原本に対する引用の検証を区別した。規則変更なし：検証方法の明確化。
- 2026-12-07 規則変更なし：test_audience_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="利用者は、商品を業務で使うとき、利用申請を提出できる.md",
        identifier="REQ-034",
        title="**利用者**は、**商品**を業務で使うとき、**利用申請**を提出できる",
        background=r"""**利用申請**では、共同利用と個人利用を区別する。""",
        purpose=r"""誰にどの環境で利用を許すかを、提供者が目的と照らして判断するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""**プロジェクト**と**環境**を指定する。対象はプロジェクト全員または本人。所属チームがない場合は個人ワークスペースから本人として申請する。""",
                (
                    Observation(
                        "Quint",
                        ("entitlement.principalTest",),
                        r"""個人の利用権は別人・共有キー・無人実行に引き継がれない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_submit_selected_application_target",),
                        r"""共同・所属先の本人・所属先がない本人の3通りで、選んだ環境と対象が保存され、自分の申請にも表示されることを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""商品・利用環境・利用プロジェクトが異なる場合に転送を拒否する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_approved_scope_choices_follow_person_and_operation",),
                        r"""業務画面：承認後の商品・プロジェクト・環境が実行欄で照合できる。申請の保存は別の業務画面試験、転送の拒否はQuintで確認する。""",
                    ),
                    Observation(
                        "Quint",
                        ("grants.scopeTest",),
                        r"""商品・利用環境・利用プロジェクトが異なる場合に転送を拒否する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_personal_workspace_solicits_and_uses_a_single_api",),
                        r"""個人ワークスペースと申請画面での入力を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""商品詳細の「利用申請へ進む」から専用画面に進み、利用目的と環境別の必須項目を入力する。同じ商品・プロジェクト・申請対象・環境が承認待ちまたは利用中なら、申請ボタンを隠して状態を表示する。別の対象は引き続き選べる。送信後は「自分の申請」で状態を確認する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_application_blocks_only_matching_approved_personal_target",),
                        r"""業務画面：利用中の所属内本人と個人ワークスペースは同じ組だけ送信せず、別の環境・対象を選べる。プロジェクト全員で送信した一件だけを追加し、既存二件は変えない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_application_consent_is_isolated_by_environment",),
                        r"""業務画面：二つの提供環境を切り替え、選択中の環境の同意・回答・条件版だけで一件登録する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_user_flow", "test_application_status_by_target"),
                        r"""個人ワークスペースと申請画面での入力を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_catalog_application_preserves_selection",
                            "test_manual_request_links_submission_review_and_invocation",
                        ),
                        r"""業務画面：カタログで比較した商品に対して、選んだ申請対象・環境だけを連打でも一件保存する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""送信前に商品・プロジェクト・対象・環境・公開された承認経路を確認できる。幅に余裕があればフォームの右、390pxではフォームと送信操作の間に示す。選択を直ちに反映し、実際の担当が事前に確定しない場合は推測しない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_application_summary_tracks_choices",
                            "test_application_summary_distinguishes_projects",
                            "test_application_summary_does_not_infer_a_reviewer",
                        ),
                        r"""表示のみ：通常幅と390pxの明暗で要約、重複の状態、キーボードでの取消と非送信を照合する。公開されていない実際の担当を断定しないことも確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_request_workflow_link.py::test_manual_request_links_submission_review_and_invocation` / `linked-submission.png` / `linked-approval.png` / `linked-invocation.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_approved_scope_choices.py::test_approved_scope_choices_follow_person_and_operation` / `approved-scope-menu.png`
- 受入テスト `tests/e2e/browser/test_reapply_shortcut.py::test_submit_selected_application_target` / `application-target.png` / `saved-application-target.png`
- 受入テスト `tests/e2e/browser/test_reapply_shortcut.py::test_application_status_by_target` / `application-pending.png`
- 受入テスト `tests/e2e/browser/test_application_summary.py::test_application_consent_is_isolated_by_environment` / `environment-consent-blocked.png` / `environment-consent-saved.png`　必須条件 `mobile-light` `mobile-dark` `desktop-light` `desktop-dark`
- 受入テスト `tests/e2e/browser/test_application_summary.py::test_application_summary_distinguishes_projects` / `project-review-1440-light.png` / `project-review-1440-dark.png` / `project-review-390-light.png` / `project-review-390-dark.png` / `project-submitted.png`
- 受入テスト `tests/e2e/browser/test_application_summary.py::test_application_blocks_only_matching_approved_personal_target` / `approved-personal-on-team.png` / `approved-personal-workspace.png` / `nonmatching-shared-target.png` / `nonmatching-shared-saved.png`　必須条件 `mobile-light` `mobile-dark` `desktop-light` `desktop-dark`
- 受入テスト `tests/e2e/browser/test_application_summary.py::test_application_summary_tracks_choices` / `review-1440-light.png` / `review-390-dark.png`
- 受入テスト `packages/frontend/tests/test_application_summary_labels.py::test_application_summary_does_not_infer_a_reviewer`

- 受入テスト `tests/e2e/browser/test_portal.py::test_user_flow` / `03-pending.png`
- 受入テスト `tests/e2e/browser/test_catalog_application.py::test_catalog_application_preserves_selection` / `before-submit.png` / `after-submit.png`　必須条件 `desktop-light` `desktop-dark` `mobile-light` `mobile-dark`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_grant_history`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_entitlement_policy`
- 受入テスト `packages/backend/tests/test_required_products.py::test_personal_workspace_solicits_and_uses_a_single_api`

### 変更履歴

- 2026-12-29 AC-02 規則変更なし：test_catalog_application_preserves_selection、test_user_flow で、カタログの検索欄に直接入力し、選択した商品だけを表示する詳細から利用申請へ進む。
- 2026-12-28 AC-04 規則変更なし：操作ガイドから旧表示の分岐を取り除き、申請画面と同じタブと選択欄で申請対象を示す。申請内容の確認は test_application_summary_tracks_choices で従来どおり照合する。
- 2026-12-28 規則変更なし：同じ申請を利用者と提供者が引き継ぎ、承認前の拒否、承認後の実行、範囲外の拒否を続けて検査する。
- 2026-12-26 AC-04 規則変更なし：本人とプロジェクトの選択を送信前の確認欄に反映し、狭幅では同じ選択をプルダウンで行う。

- 2026-12-23 AC-02 規則変更なし：共通試験で既存の利用申請・再申請を維持し、承認後に開き直した商品仕様の操作を選び直して実際に呼び出す。

- 2026-12-21 AC-02 規則変更なし：業務デモ第4編に対応し、合成商品を検索して選び、申請対象と目的を指定して送信し、同じ申請と提供者審査を3画面幅の明暗で照合する。
- 2026-12-18 AC-02 規則変更なし：関連する受入テストで、タスクボードの承認前確認を経て既存の審査・保存・表示の結果を照合する。""",
        rejected=r"""承認待ちの段階で呼び出しを許可する方法は採用しない。

### 変更履歴

- 2026-12-23 規則変更なし：利用権のQuint再生で実モデルの環境指定なし認証情報を用い、従来の許可・拒否を同じ操作列で照合する。

- 2026-12-19 規則変更なし：共通の操作試験では、届いた利用申請で対象・段階・理由を確認してから承認する。要件の既存の判定と保存結果は変更しない。

- 2026-12-17 AC-02 規則変更なし：利用中の個人の申請と商品・所属先・対象・環境が同じときだけ再送信を防ぎ、別の組に申請しても元の申請を変えないことを確認する。

- 2026-12-16 AC-02 規則変更なし：新規申請で、選んだ環境の規約に同意するまでは送信せず、選択中の環境と回答だけで一件保存することを確認する。

- 2026-12-15 AC-02 規則変更なし：合成画面の申請と提供者タスクを同じ申請ID・版・対象で照合し、その承認だけが利用者の対象環境の呼び出しを有効にすることを検証する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-16 AC-02 規則変更なし：同じ商品の別環境に先の申請があるときも、連打で選んだ環境だけに一件を追加し、前の申請は変更しないことを確認する。
- 2026-12-13 AC-02 規則変更なし：カタログから選んだ商品・対象・環境が連打でも一件だけ保存されることを実画面で確かめる。
- 2026-12-15 AC-02 規則変更なし：連打後の本人の申請を最後まで審査し、同じ認証情報で最終承認後だけ申請した環境を呼び出せ、別の環境では拒否されることを確認する。
- 2026-12-15 AC-04 規則変更なし：同じ商品の申請で所属先と環境を切り替え、重複する組だけを送信不可にし、未所属の候補を表示せず、確認欄で選んだ申請先だけに保存することを確かめる。
- 2026-12-12 AC-04 規則変更なし：商品・対象・環境と既存設定による承認経路を送信前に確認できるようにする。送信や審査の規則は従来どおりとする。

- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-03 規則変更なし：承認範囲と操作に対応したキー、本人と別アカウント、取消後の一覧を実画面で確認する。

- 2026-12-11 AC-01 規則変更なし：共同・個人・所属先がない場合の申請で、画面で選んだ対象と環境が保存されることを照合する。

- 2026-12-08 申請の操作列と同じ利用権モデルに、承認後の転送前取消を追加する。

- 2026-12-07 規則変更なし：test_user_flow でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-25 #33 により申請画面が独立したため導線を更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 停止・範囲外・キー失効が重なる場合の判定を検査する。商品・プロジェクト・環境と取消履歴を独立して照合する。
- 2026-12-03 Quintの利用権ケースを共通の呼び出し認可境界で再生し、従来の許可・拒否を照合する。
- 2026-12-05 AC-02 規則変更なし：詳細と申請画面で、既存の重複防止規則に合わせて申請状態を表示する。
- 2026-12-05 運用操作の対象・影響・理由を確定前に確認し、取消時は更新しないことを検証する。
- 2026-12-07 規則変更なし：test_entitlement_policy、test_grant_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="利用者は、商品情報を修正するとき、入力欄のエラーを確認して編集を再開できる.md",
        identifier="REQ-092",
        title="**利用者**は、**掲載内容**を修正するとき、**入力欄**のエラーを確認して編集を再開できる",
        background=r"""提供者はポータルの入力欄で商品名や接続先を編集し、利用者は申請理由を入力する。""",
        purpose=r"""入力した情報を保ち、修正箇所を特定して操作を続けるため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""商品登録で入力エラーが生じたら原因の欄に理由を表示し、同じ利用者が再ログインした場合も編集を続けられる。""",
                (
                    Observation(
                        "実装検証",
                        ("test_editor_keeps_input_on_error_and_session_expiry",),
                        r"""表示のみ：識別名のエラー、フォーカス、再ログイン後の商品名をブラウザーで確認する。390px幅で公開HTTPSを選んだときは、URL欄の直下の理由とフォーカス、他の入力が残り無効値の作成要求を送らないことも確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""申請を取り下げる前に理由を入力し、確認を取り消した場合は入力を保持する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_withdraw_pending",),
                        r"""表示のみ：キーボードで空欄を特定し、確認を取り消した後の理由を観測する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""提供者は仕様変更で終了する利用権と承認待ち申請の件数を確認してから保存する。編集と確認は、十分な幅では横、狭い幅では縦に並べる。保存を取り消した場合は、入力・プレビューを維持し、保存の操作へフォーカスを戻す。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_owner_sees_counts_for_edit",
                            "test_provider_reviews_impact_before_saving",
                        ),
                        r"""表示のみ：提供者の商品詳細の件数を確認する。広い画面と狭い画面で保存を取り消し、配置、入力、プレビュー、フォーカス、公開版と申請を照合する。保存に失敗しても入力とフォーカスを保ち、再送の応答待ちは再操作できず、更新が一度だけ確定することを確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_editor_keeps_input_on_error_and_session_expiry` / `resumed-editor.png` / `register-public-url-error-390.png`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_withdraw_pending` / `withdrawn.png`

- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_provider_reviews_impact_before_saving` / `environment-impact.png` / `editor-keep-1440.png` / `editor-keep-390.png` / `editor-save-retry.png` / `editor-save-busy.png`
- 受入テスト `packages/backend/tests/test_catalog_tags.py::test_owner_sees_counts_for_edit`
- 公開操作 `portal/detail` → `packages/backend/tests/test_catalog_tags.py::test_owner_sees_counts_for_edit`""",
        rejected=r"""却下の記録なし。

### 変更履歴

- 2026-12-28 AC-01・AC-02・AC-03 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-02 規則変更なし：段階をまたぐ入力エラーでは該当欄を開いて訂正できるようにし、セッション復旧時も入力を保持する。

- 2026-12-22 規則変更なし：test_withdraw_pending の必須理由と取消・確定は画面内で検証し、ガイドでは承認待ちの申請と理由の操作箇所を引き続き示す。

- 2026-12-19 AC-03 規則変更なし：test_provider_reviews_impact_before_saving で参照先の応答モデルの項目と型の変更が保存前の確認に残ることを確かめる。

- 2026-12-17 AC-01 規則変更なし：test_editor_keeps_input_on_error_and_session_expiry に、公開HTTPSの選択で表示したURL欄を390px幅で検証する条件を加える。欄ごとの理由、フォーカス、入力保持、未送信と操作間隔を確認する。

- 2026-12-17 AC-01 規則変更なし：test_editor_keeps_input_on_error_and_session_expiry に、狭幅での操作間隔の違反だけをJUnitから識別できる観測点を付ける。間隔の基準、入力値と再ログインの確認は変えない。

- 2026-12-16 AC-01 規則変更なし：test_editor_keeps_input_on_error_and_session_expiry で同じ識別名エラー、入力の保持、接続先への移動を維持し、390px幅の表示時だけ操作の間隔を追試する。

- 2026-12-14 AC-03 規則変更なし：仕様変更の保存を一度失敗させ、入力保持・明示的な再試行と応答待ちの連打防止により、更新が一度だけ確定することを確認する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 AC-03 規則変更なし：編集中の説明と保存前の確認は、画面幅に応じてナビの表示が切り替わった後に同じ描画状態で配置を測る。
- 2026-12-12 AC-03 表示のみ：編集欄と説明プレビュー、影響の確認操作と結果を広い画面では横、狭い画面では縦に並べる。取消時に入力とフォーカスを保持する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-03 規則変更なし：終了する環境別の件数と、保存を取り消した場合の入力・公開版・申請の維持を実画面で確認する。
- 2026-12-07 規則変更なし：test_withdraw_pending でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-05 カタログに載せる利用権状態が表示ページと本人の閲覧範囲に限定されることを確認する。

- 2026-12-02 保存前の確認に合わせ、接続先・承認条件の展開と編集内容の確認を通る受入手順に更新した。

- 2026-11-29 入力エラーとセッション切れから編集を再開する操作を追加した。
- 2026-11-29 入力画面で編集する商品情報を共通用語の掲載内容に統一した。
- 2026-12-01 公開URLを指定した商品登録中に認証が切れても、再ログイン後に同じ環境と入力済みURLで編集を再開できることを確認する。
- 2026-12-04 受入テスト「withdraw_pending」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「withdraw_pending」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 運用操作の対象・影響・理由を確定前に確認し、取消時は更新しないことを検証する。""",
    ),
    RequirementSource(
        path="利用者は、問い合わせ画面を開いたとき、問い合わせを送信できる.md",
        identifier="REQ-035",
        title="**利用者**は、**問い合わせ**画面を開いたとき、**問い合わせ**を送信できる",
        background=r"""運営へ個別に相談したい利用者は、ナビゲーションから問い合わせ画面を開く。""",
        purpose=r"""チャットを経由せず、その場で相談を送り、同じ画面で回答を確認できるようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""「自分の問い合わせ」に本文を入力して送信できるフォームを設ける。受付後は受付番号と最新の履歴を表示する。応答を受け取れなかった場合は本文を保持し、同じ内容を再送しても重複登録しない。""",
                (
                    Observation(
                        "Quint",
                        ("inquiries.inquiryTest",),
                        r"""受付番号の再送で重複せず、管理者の回答を送信者に表示する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_submit_from_inquiries",
                            "test_retry_reuses_pending_inquiry_id",
                            "test_retry_inquiry_submission",
                        ),
                        r"""応答喪失時の入力保持と同じ受付番号の再送を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_inquiry_demo_receipt_and_answer",),
                        r"""新規問い合わせの送信後、本人にだけ同じ新受付と以前の受付を表示し、新受付を一覧内で選んで確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""利用者は本文に加え120文字以内の任意件名を入力し、改行・制御文字を拒否する。件名と本文を独立に保持して新しい受付を開き、同じ受付IDの再送に内容の差があれば拒否する。旧入力と件名未設定の履歴を保持し、他人の件名・本文を開示しない。""",
                (
                    Observation(
                        "Quint",
                        ("inquirytitle.optionalTitleTest",),
                        r"""旧入力と空件名を保持し、同じIDによる再送・異なる件名の拒否・回答後の不変・他人からの非表示を検証する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_inquiry_titles_and_admin_only_sender_names",
                            "test_inquiry_demo_receipt_and_answer",
                        ),
                        r"""本文と件名を別々に保存し、同じ受付IDの再送、旧入力、自分だけの詳細、6表示条件を照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_inquiry_retry.py::test_retry_inquiry_submission` / `submission-kept.png` / `submission-retried.png`　必須条件 `desktop-light` `mobile-dark`
- 受入テスト `tests/e2e/browser/test_portal.py::test_submit_from_inquiries` / `submitted.png`
- 受入テスト `packages/frontend/tests/test_inquiry_form.py::test_retry_reuses_pending_inquiry_id`
- 受入テスト `packages/backend/tests/test_chat_api.py::test_inquiry_titles_and_admin_only_sender_names`
- 受入テスト `packages/backend/tests/test_quint_inquiry_title.py::test_optional_inquiry_title_history`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_private_inquiry_history`

- 受入テスト `tests/e2e/browser/test_inquiry_demo_receipt.py::test_inquiry_demo_receipt_and_answer` / `inquiry-demo-selected.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`

### 変更履歴

- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：タスクのタブがある問い合わせ画面で送信失敗後の再試行を確認する。
- 2026-12-26 AC-02 規則変更なし：件名を詳細の見出しに使い、件名のない受付も元の番号と本文で識別できるようにした。

- 2026-12-23 規則変更なし：初期状態の代入と次状態の操作を分離し、QuintからTLA+への変換に対応する。同じ操作列・期待状態・不変条件を維持する。

- 2026-12-23 規則変更なし：問い合わせの既存ケースに件名と管理者だけに表示される名前を加え、返信と再送の状態を実APIで再生する。

- 2026-12-23 AC-02 任意件名専用の形式ケースを追加し、旧入力、同一性、回答後の件名不変と非公開を実APIで追跡する。

- 2026-12-23 AC-01・AC-02 規則変更なし：本文と件名の両方が同じときに受付番号を振り直す負例を、現在の再送条件に合わせて照合する。既存の再送試験と観測点は維持する。

- 2026-12-23 AC-02 追加：独立した任意件名と受付の同一性を追加する。

- 2026-12-23 AC-01 本文と別の任意件名を保存し、同じ受付への再送、旧入力、本人の新規受付選択と未設定の表示を照合する。

- 2026-12-23 AC-01 規則変更なし：新規問い合わせの送信後、本人にだけ同じ新受付と以前の受付を表示し、新受付を一覧内で選んで確認する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-13 AC-01 規則変更なし：新規問い合わせの応答で受付番号が欠けた場合や別の番号が返った場合も、本文と送信時の番号を維持して重複を防ぐ。

- 2026-12-01 問い合わせの回答後に本人の確認を記録するため、既存の受付・回答・再送と併せて形式仕様で検証する。

- 2026-12-01 問い合わせの同時回答を形式仕様で再現し、初回の確定と同時に受付番号だけを判断の対象として監査に残す。

- 2026-12-01 再送の前後で本人が読み戻した回答本文とボードの列を照合する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 業務判定からHTTP応答への対応を実装再生で照合する。
- 2026-12-05 新しい問い合わせをキャンセルして開き直すと本文が空になり、送信後は一覧で受付番号を確認できる。
- 2026-12-07 規則変更なし：test_private_inquiry_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="利用者は、操作結果バナーを確認したとき、操作結果バナーを閉じることができる.md",
        identifier="REQ-036",
        title="**利用者**は、**操作結果バナー**を閉じることができる",
        background=r"""ポータルは、保存や更新の後に**操作結果バナー**を出す。""",
        purpose=r"""結果を読んだ利用者が、入力を中断せずに次の作業へ進めるようにする。""",
        conditions=(
            Policy(
                "AC-01",
                r"""ログイン前後の共通バナーは成功とエラーのどちらにも右端に「×」を表示する。利用者がクリックまたはキーボードで閉じると、その結果だけが消える。閉じるボタンにフォーカスがある場合は現在の主見出しに移す。入力中の値は保たれ、次の操作結果は再び表示される。""",
                (
                    Observation(
                        "実装検証",
                        ("test_dismiss_current_notice", "test_close_result_banner_keeps_draft"),
                        r"""表示のみ：認証の前後で成功・エラーを閉じ、フォーカスの移動、入力保持と次の実操作の結果を確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/frontend/tests/test_required_guide_navigation.py::test_dismiss_current_notice`
- 受入テスト `tests/e2e/browser/test_member_profile_console.py::test_member_profile_management` / `dismissible-notice.png`
- 受入テスト `tests/e2e/browser/test_portal.py::test_close_result_banner_keeps_draft` / `close-current-result.png`

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：test_member_profile_management で、プロフィール保存の通知を確認した後、業務操作履歴のリクエストIDと操作を直接指定して変更を照合する。
- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：個人メニューからプロフィールを開き、保存結果を閉じても編集が続けられることを照合する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-14 AC-01 規則変更なし：成功とエラーを実画面の明暗両テーマで確認し、閉じたときの入力保持と次の操作を照合する。

- 2026-12-12 AC-01 規則変更なし：共通バナーをキーボードで閉じた直後、入力済みの値を保持して主見出しにフォーカスを移すことを確認する。
- 2026-12-11 AC-01 規則変更なし：認証前の入力とプロフィールの入力を使い、クリック・キーボードで結果だけを閉じて次の操作を続けられることを実画面で確認する。

- 2026-11-28 確認済みの操作結果を利用者が任意に閉じられるようにした。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-12-05 プロフィール管理に使うユーザーの招待を専用画面から開始するよう受入手順を更新した。

- 2026-12-18 AC-01 規則変更なし：関連する受入テストで、タスクボードの承認前確認を経て既存の審査・保存・表示の結果を照合する。""",
    ),
    RequirementSource(
        path="利用者は、本人の利用権でアプリを動かすとき、アプリ認証を発行できる.md",
        identifier="REQ-037",
        title="**利用者**は、本人の**利用権**でアプリを動かすとき、**アプリ認証**を発行できる",
        background=r"""**アプリ認証**では人とアプリを識別する。""",
        purpose=r"""利用者に許された範囲でアプリが操作し、実行した本人をたどれるようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""クライアントID・シークレットと利用者のCognitoアクセストークンで短期トークンを取得する。""",
                (
                    Observation(
                        "Quint",
                        ("exchange.exchangeTest",),
                        r"""利用者資格の有無とシークレット更新後の交換を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_credentials_console",
                            "test_client_tokens_reach_https",
                            "test_issue_use_and_retire_credentials",
                        ),
                        r"""アプリが取得した資格情報で上流を呼べることを確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_credential_timeline.py::test_personal_app_demo_scope_before_issue` / `personal-app-before-issue.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_credentials_console.py::test_credentials_console` / `credentials.png`
- 受入テスト `tests/e2e/aws/test_credential_tokens.py::test_client_tokens_reach_https`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_exchange_contract`
- 受入テスト `packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials`　必須条件 `app-personal` `app-for-members`
- 公開操作 `portal/issue_api_credentials_post` → `packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials`""",
        rejected=r"""アプリの資格だけで利用者本人として実行する方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：アプリ認証の選択で、同じ商品の対象環境と許可操作を発行前に確認できるようにした。

- 2026-12-23 規則変更なし：test_personal_app_demo_scope_before_issue と test_credentials_console は明示した対象と実際の発行結果を照合し、秘密は表示操作までは見せない。

- 2026-12-23 AC-01 規則変更なし：test_personal_app_demo_scope_before_issue で、本人と商品を選んだアプリ認証の発行前の状態だけを、3画面幅の明暗で観測する。資格情報を発行せず、キーの環境指定ではない。

- 2026-12-14 規則変更なし：共通の test_credentials_console で発行後の秘密を閉じ、390px幅でアプリの利用者・許可操作と有効期間を確認する。既存の発行・失効・認可の試験は維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-07 規則変更なし：test_credentials_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-07 規則変更なし：共通試験test_credentials_consoleで秘密の表示が閉じたことを確認してから失効操作の画面例を取得する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 発行操作に対応する認証方式の条件別の実行結果を証跡に求める。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 交換に使った旧シークレットを同じ認証方式で再試行する場合を検査する。
- 2026-12-02 APIキーの名称に統一した発行・失効操作で、従来と同じ利用条件・トークン更新を検証する。
- 2026-12-02 画面用Cookieを持たない外部アプリがクライアント認証で商品を呼び出し、利用権取消後に拒否されることを検証する。
- 2026-12-02 試験で利用者本人の照会の成功を待ってから、認証情報の発行・更新・失効を操作する。
- 2026-12-04 受入テスト「credentials_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 認証情報の発行を専用画面から行い、中止後の再入力と発行後の一覧表示を受入テストで確認する。
- 2026-12-05 受入テスト「credentials_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-07 規則変更なし：test_exchange_contract が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="利用者は、用途に合う商品を探すとき、カタログを検索できる.md",
        identifier="REQ-038",
        title="**利用者**は、用途に合う**商品**を探すとき、**カタログ**を検索できる",
        background=r"""**利用者**が使う名称と提供者が付けた商品名は異なる場合がある。""",
        purpose=r"""「両替」と入力した人も、為替を扱うAPIを見つけられるようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""**カタログ**では**ハイブリッド検索**を使う。環境で絞り込み、用途・提供元・仕様を確認できる。""",
                (
                    Observation(
                        "Quint",
                        ("audience.visibilityTest",),
                        r"""提供元・所属・属性を区別してカタログの公開判定を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_large_catalog", "test_catalog_displays_matching_product"),
                        r"""検索順位・環境による絞り込み・ページ表示を実データで確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""キーワード・提供環境・タグ・表示件数を常時表示し、Enterで検索する。条件をまとめて解除できる。商品を選んで元の一覧を離れた場合、実行待ちの検索は移動先のURLを変更しない。同じ行で商品名と用途・タグ・提供元・環境・利用状態・更新日を比較できる。1ページは12件を初期値とし、24件、48件も選べる。公開カタログと提供一覧で表示件数を変えると、入力中のキーワード・提供環境・タグで先頭ページを表示する。公開カタログから商品を選ぶと、すべての画面幅で本文の横幅を使って選んだ商品の詳細だけを表示する。直接URLの場合も同じ配置とする。商品や変更履歴を開く時は検索結果を取得せず、一覧に戻った時に最新の掲載状態を取得する。カタログや提供一覧の行から商品詳細を開いて元の一覧へ戻ると、検索条件とページを維持する。対象の行がまだ表示される場合は、その行の位置とフォーカス、比較表の横スクロール位置を復元する。共有URLで詳細を直接開いた場合や別の一覧へ移った場合は元の位置とフォーカスを当てはめない。復元用の情報は、開いているページのメモリにだけ保持する。提供一覧に0件を表示するとき、未登録と検索結果に該当がない場合を区別する。カタログと提供一覧の一時的な読込失敗では直前の行・件数を隠し、URLと検索条件を保って再取得できるようにする。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_large_catalog",
                            "test_catalog_page_transfer",
                            "test_catalog_selects_48_and_resets_page",
                        ),
                        r"""表示のみ：検索操作、ページの行数、表示対象に限定した取得を確認する。詳細から戻って絞り込み結果の再表示を確かめ、再読込後も同じURL・入力・件数が残ることを照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_queued_search_does_not_retarget_detail",),
                        r"""表示のみ：同じ操作順で検索と行選択を重ね、詳細のIDと戻り先を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_catalog_detail_restores_list_position", "test_mobile_catalog_comparison"),
                        r"""表示のみ：キーボードで商品詳細を開き、一覧リンクとブラウザーの戻る操作で復帰する。共有URLを直接開いた場合と別の一覧には復元しない。狭幅比較の横位置も、同じ行とフォーカスに戻るときに照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_catalog_detail_uses_full_width",),
                        r"""表示のみ：390pxと1440pxで一覧と共有URLから開いた詳細に検索結果がなく、本文の横幅を使えることを確認する。一覧に戻った時は掲載停止した商品を含めない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_resize_keeps_keyboard_position",),
                        r"""表示のみ：詳細を開いたまま幅を変えても、操作の展開状態とフォーカスを保つことを確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_catalog_detail_does_not_wait_for_results",),
                        r"""表示のみ：商品や変更履歴を開いた時の再検索がなく、一覧に戻る時に限り一度検索し、認証切れを案内することを確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_catalog_keyboard_repeat_keeps_focus",),
                        r"""表示のみ：同じ検索語で検索・詳細・一覧復帰をキーボードで二巡し、再入力・書込みがなく、一覧検索と商品詳細をそれぞれ必要な時に一度だけ取得することを確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_provider_inventory_states",
                            "test_catalog_retries_read_with_the_same_filters",
                        ),
                        r"""表示のみ：未登録、該当なし、取得失敗を区別する。一時障害後に以前の行も件数も表示せず、カタログと提供一覧の両方で再取得時に条件を表示したまま値を保つ。公開カタログでは狭幅でも入力済みキーワードを読める幅を保つ。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_catalog_search_width_after_filter",
                            "test_inventory_search_width_after_filter",
                            "test_inventory_table_visible_in_short_desktop",
                            "test_catalog_exact_tag_with_keyword_and_environment",
                        ),
                        r"""表示のみ：狭幅のカタログと提供一覧で、絞り込み前後に入力した検索語と操作を確認する。中間幅では表の右端で列見出しが途切れず、環境だけで絞り込んだときもキーワード欄の案内文を末尾まで読めることを確認する。提供一覧では通常は見出し、件数、登録を同じ行に並べ、320×640のような小さく低い画面では登録を現在地の横に置く。検索欄の幅を狭幅時の画面幅の半分以上に保ち、検索前後の結果表に320×640pxで画面高の55%以上、390×844pxで62%以上を使う。高さ572px、幅1250px以上の提供一覧ではラベル・登録・検索条件を一行に並べ、結果表に70%以上を使う。完全一致タグ・環境・検索語を組み合わせると、条件を保って先頭ページの該当商品を表示する。該当商品がある状態で条件を一括解除し、入力欄とURLに条件が残らず全商品の先頭ページに戻ることを確認する。表示件数を変えたときも入力中の3条件とURL、結果の件数と商品を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""公開カタログでは、その利用者が確認できる商品ごとの利用状態を表示する。承認待ちと利用中は分け、どちらもないと確認した商品には「申請なし」と表示する。一覧の取得に失敗した場合は未申請とみなさない。提供一覧の商品にはこの表示を出さない。""",
                (
                    Observation(
                        "実装検証",
                        ("test_catalog_distinguishes_current_use", "test_catalog_status_is_not_guessed"),
                        r"""表示のみ：隔離環境で商品を申請し、承認待ちと承認後の利用中を確認する。別商品は申請なしを保ち、取得失敗ではどちらの状態も表示しない。通常幅の明色と390pxの暗色で確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""公開中で個別の条件が設定されている商品の「利用条件」ページでは、提供される環境ごとの利用条件を申請前に読める。環境名、承認方法、提供者の案内、利用規約、申請時に入力する項目の必須・任意を区別する。詳細で読んだだけでは規約に同意したことにせず、申請画面で同意する。提供されない環境や入力値の候補はここに表示しない。""",
                (
                    Observation(
                        "実装検証",
                        ("test_catalog_offer_preview_keeps_comparison",),
                        r"""表示のみ：合成した公開商品を比較一覧から開き、環境ごとに異なる条件をキーボードで確認する。ページの見出しと最初の環境の見出しの間に余白があること、元の検索へ復帰できること、申請に進んだ時点で規約に未同意であることを確認する。幅390pxの暗色と通常幅の明色で実行する。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""商品詳細では最初に「API操作」を開く。「API操作一覧」の下と各操作名から内容までに16px以上の間隔を取り、操作の開閉欄は高さ44px以上を確保する。商品の状態と閲覧権限に応じて「利用条件」「変更履歴」「公開範囲」「操作権限」「アクセス制御」の各ページに移れる。各ページは別のURLで開き、選んだ本文だけを表示する。URLを直接開いたときも、ブラウザーで戻る・進む操作や再読み込みをしたときも、現在のURLに一致するタブを選ぶ。閲覧できないページを指定した場合は「API操作」を表示する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_catalog_release_history_keeps_current_conditions",
                            "test_catalog_offer_preview_keeps_comparison",
                            "test_product_detail_links_to_application",
                            "test_listing_loads_appropriate_details",
                            "test_resize_keeps_keyboard_position",
                        ),
                        r"""表示のみ：操作一覧と説明の間隔を実測する。明暗の広幅と狭幅で変更履歴と利用条件を往復し、選択中のタブ、URL、本文を照合する。権限外のURLを指定した場合に管理用の設定を表示せず、各ページに必要な情報だけを読み込むことを確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_catalog_release_history_layout.py::test_catalog_release_history_keeps_current_conditions` / `release-history-1440-light.png` / `release-history-1440-dark.png` / `release-history-390-light.png` / `release-history-390-dark.png`
- 受入テスト `packages/frontend/tests/test_required_product_views.py::test_product_detail_links_to_application`
- 受入テスト `packages/frontend/tests/test_required_product_actions.py::test_listing_loads_appropriate_details`　必須条件 `consumer` `provider`
- 受入テスト `tests/e2e/browser/test_catalog_offer_preview.py::test_catalog_offer_preview_keeps_comparison` / `catalog-offer-preview.png` / `catalog-offer-consent.png` / `catalog-direct-light.png` / `catalog-direct-dark.png`　必須条件 `mobile-dark` `desktop-light`
- 受入テスト `tests/e2e/browser/test_catalog_use_status.py::test_catalog_distinguishes_current_use` / `catalog-use-none.png` / `catalog-use-mixed.png`　必須条件 `mobile-dark` `desktop-light`
- 受入テスト `packages/frontend/tests/test_required_product_views.py::test_catalog_status_is_not_guessed`
- 受入テスト `tests/e2e/browser/test_catalog_search_width.py::test_catalog_search_width_after_filter` / `catalog-search-width-320.png` / `catalog-search-width-390.png` / `catalog-environment-only.png`
- 受入テスト `tests/e2e/browser/test_catalog_search_width.py::test_inventory_search_width_after_filter` / `inventory-search-width-320.png` / `inventory-search-width-390.png` / `inventory-environment-only.png`
- 受入テスト `tests/e2e/browser/test_inventory_short_desktop.py::test_inventory_table_visible_in_short_desktop` / `inventory-short-desktop.png`　必須条件 `minimum-wide` `short-desktop`
- 受入テスト `packages/backend/tests/test_catalog_tags.py::test_catalog_page_transfer`
- 受入テスト `tests/e2e/browser/test_catalog_filter_combination.py::test_catalog_exact_tag_with_keyword_and_environment` / `combined-filters.png` / `combined-result.png` / `combined-clear.png` / `resized-filters.png`　必須条件 `mobile-dark` `desktop-light`

- 受入テスト `tests/e2e/browser/test_catalog_comparison.py::test_mobile_catalog_comparison` / `catalog-compare-390-dark.png`
- 受入テスト `tests/e2e/browser/test_portal.py::test_large_catalog` / `filtered.png`
- 受入テスト `tests/e2e/browser/test_catalog_page_sizes.py::test_catalog_selects_48_and_resets_page` / `catalog-size-before.png` / `catalog-size-after.png`　必須条件 `mobile-dark` `desktop-light`
- 受入テスト `tests/e2e/browser/test_catalog_search_navigation.py::test_queued_search_does_not_retarget_detail` / `catalog-search-race-detail.png`
- 受入テスト `tests/e2e/browser/test_catalog_return.py::test_catalog_detail_restores_list_position` / `catalog-return-1440.png` / `catalog-return-390.png` / `inventory-return-390.png`
- 受入テスト `tests/e2e/browser/test_catalog_detail_side.py::test_catalog_detail_uses_full_width` / `catalog-detail-desktop.png` / `catalog-detail-mobile.png`
- 受入テスト `tests/e2e/browser/test_catalog_detail_width_focus.py::test_resize_keeps_keyboard_position` / `catalog-focus-wide.png` / `catalog-focus-narrow.png`
- 受入テスト `tests/e2e/browser/test_catalog_detail_delay.py::test_catalog_detail_does_not_wait_for_results` / `detail-before-results.png` / `detail-outcome.png`　必須条件 `mobile-leave` `desktop-leave` `desktop-show` `desktop-expire`
- 受入テスト `tests/e2e/browser/test_catalog_keyboard_return.py::test_catalog_keyboard_repeat_keeps_focus` / `second-return.png`　必須条件 `mobile-light` `desktop-dark`
- 受入テスト `tests/e2e/browser/test_provider_inventory_states.py::test_provider_inventory_states` / `inventory-first-registration.png` / `inventory-read-failed.png` / `inventory-retry-matched-none.png`
- 受入テスト `tests/e2e/browser/test_catalog_read_states.py::test_catalog_retries_read_with_the_same_filters` / `catalog-read-failed.png` / `catalog-read-recovered.png`　必須条件 `desktop-light` `mobile-dark`
- 公開操作 `portal/catalogPage` → `tests/e2e/browser/test_portal.py::test_large_catalog`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_audience_policy`
- 受入テスト `packages/frontend/tests/test_required_product_views.py::test_catalog_displays_matching_product`""",
        rejected=r"""公開範囲外の商品を含めて件数や順位を計算する方法は採用しない。

### 変更履歴

- 2026-12-29 AC-02 規則変更なし：詳細の横に一覧を置く検査 test_catalog_detail_keeps_current_results を test_catalog_detail_uses_full_width に置き換えた。商品と変更履歴を読んでいる間は再検索せず、一覧に戻った時にだけ検索し、条件、最新の掲載状態と選択位置を確認する。
- 2026-12-29 AC-02 規則変更なし：カタログと提供一覧で環境だけを選び、件数と検索欄を横に並べる幅でも検索の案内文が収まることを測る。
- 2026-12-29 AC-05 規則変更なし：API操作一覧の見出しと操作内容の間隔を測定する。操作と申請の仕様は維持する。
- 2026-12-28 AC-01・AC-02・AC-03・AC-04・AC-05 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-05 商品のタブごとにURLと本文を分け、共有したページを直接開き、履歴から同じ内容に戻れるようにする。
- 2026-12-27 AC-02 規則変更なし：比較一覧の読み込み中も本文の位置と元の検索条件を保つ。
- 2026-12-26 AC-02 規則変更なし：提供元と環境を一覧に表示し、行を展開せず用途や利用状態と比較できるようにした。

- 2026-12-23 AC-02 規則変更なし：480件の回帰試験で再起動後の実HTTP応答が同一の検索語と提供環境の6件であることを確認し、その後に従来5秒以内の結果表示・URL・入力保持を確認する。

- 2026-12-23 規則変更なし：test_mobile_catalog_comparison は390px明暗で検索欄と実一覧を同時に確認し、一覧内だけが横にスクロールしてAPI名を維持する。1280pxと1440pxは横溢れがないことを確認し、320pxの従来検証も維持する。

- 2026-12-21 AC-02 規則変更なし：同じ検索語で検索・詳細・一覧復帰をキーボードで二巡し、再入力・書込みがなく、商品詳細と比較用の検索を分けて件数を確認する。
- 2026-12-15 AC-04 規則変更なし：一覧由来の商品詳細URLを検索履歴のない画面で開き、同じ商品に対応する公開中の環境別利用条件と一覧への戻り先を明暗両方で確認する。

- 2026-12-15 AC-02 規則変更なし：二商品の行でタグと更新日時を公開カタログのAPI応答と照合し、狭幅で横に移した後も対応を保つことを確認する。

- 2026-12-15 AC-02 規則変更なし：公開カタログの表示件数を変えるときに入力中の条件を失わないよう、検索欄とURL、該当件数を照合する。検索の一致規則と閲覧範囲は変えない。

- 2026-12-15 AC-02 規則変更なし：検索結果がある場合も条件を個別に戻さずに済むよう、既存の一括解除を詳細な検索条件に表示し、解除後の入力欄・URL・先頭ページを照合する。

- 2026-12-14 AC-04 規則変更なし：商品を比較する段階で環境ごとの利用条件を読めるようにする。同意と申請、認可や公開範囲は変えない。

- 2026-12-14 AC-03 規則変更なし：既存の利用状態をカタログの各商品に明示し、取得前・失敗・提供一覧を未申請と混同しない。認可と検索対象は変えない。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-14 AC-02 規則変更なし：320×640では登録を現在地の横に置き、検索と条件の間隔、横あふれ、70%以上の結果表を照合する。

- 2026-12-14 AC-02 規則変更なし：高さ572pxの広幅では見出し・登録と検索を一行に並べる。検索ラベルと入力、検索条件の開閉を保ち、表が画面高の70%以上であることを確かめる。

- 2026-12-14 AC-02 規則変更なし：480件のブラウザー試験は詳細から戻ったあとの検索結果を確認してから再読込し、両方の状態を別に検査する。待ち時間・件数・絞り込み条件は変えない。

- 2026-12-13 AC-02 規則変更なし：幅の変更で比較一覧が隠れるときだけ戻るリンクにフォーカスを移し、商品と操作位置を保つ。

- 2026-12-13 AC-02 規則変更なし：初期12件、24件、48件の表示と、途中のページで件数を変えた際に先頭へ戻ることを実ブラウザーで測る。

- 2026-12-13 AC-02 規則変更なし：比較用一覧の読み込みと詳細の表示を分け、先に詳細と復帰操作を使えるようにする。閲覧条件とセッション失効時の判定は変えない。

- 2026-12-13 AC-02 規則変更なし：先に行選択で離れたら実行待ちの検索を破棄する。検索条件を商品IDに混ぜない。

- 2026-12-13 AC-02 規則変更なし：提供一覧の登録を見出しと同じ行に残し、390px幅で一覧が画面高の70%以上を占めることを実測する。

- 2026-12-13 AC-02 規則変更なし：近い別タグと別環境の商品を同時に用意し、条件欄を閉じたあとも三条件の完全一致と先頭ページを実画面で検証する。

- 2026-12-13 AC-02 規則変更なし：広幅の詳細に現在も表示できる検索結果を並べ、選択した行へ復帰する。公開・閲覧の判定は既存のAPIと同じ。

- 2026-12-13 AC-02 規則変更なし：用途・環境を絞り込んだ後も、320pxと390pxのキーワード欄を読み直せることを検証する。

- 2026-12-13 AC-02 規則変更なし：公開カタログの一時障害で以前の行と件数を隠し、条件とURLを保って再取得できることを確認する。閲覧権限と検索条件の判断は変更しない。

- 2026-12-13 AC-02 規則変更なし：狭いカタログでは表が横にあふれるだけでなく、表の中で実際に横スクロールできることを検査する。

- 2026-12-12 AC-02 規則変更なし：提供一覧が未登録なのか検索に該当しないのかを区別し、一時的な読込失敗は条件を保ったまま同じ一覧を再取得する。

- 2026-12-12 AC-02 規則変更なし：公開カタログの狭幅比較で、詳細から戻ると同じ商品名と表の横位置で再開できることを検証する。

- 2026-12-12 規則変更なし：公開カタログの390px幅で現在の分類を開閉し、カタログの表示・検索条件とページの復元は従来どおり確認する。
- 2026-12-12 AC-02：商品詳細を閉じた後、条件を入力し直したり行を探し直したりせず元の一覧の位置から再開できるようにする。

- 2026-12-10 AC-02 規則変更なし：更新日の集計対象が表示商品と一致することと、表示品数によらずDB照会回数が一定であることを、変異時の異なる観測点で確認する。

- 2026-12-05 サンプル商品の末尾ページを番号で選択し、最後の商品まで到達できることを検証する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 複数の公開条件を追加・解除した後の閲覧可否を検査する。
- 2026-11-29 検索条件とページのURL復元、キーボード操作、狭幅での主要列の表示を確認する。
- 2026-12-05 規則変更なし：検索結果から商品詳細を開き、一覧リンクで同じ検索条件に戻ることを検証する。
- 2026-12-05 規則変更なし：カタログの表示確認に、390px幅で左の分類をキーボードで開閉する操作を加えた。
- 2026-12-05 カタログのキーワード常時表示、Enter検索、件数切替とスマートフォンの比較表示を検証する。
- 2026-12-07 規則変更なし：test_audience_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="利用者は、自分のAPI呼び出しを調べるとき、本人のアクセスログを確認できる.md",
        identifier="REQ-039",
        title="**利用者**は、自分の**API**呼び出しを調べるとき、本人の**アクセスログ**を確認できる",
        background=r"""同じプロジェクトの複数の人が同じ商品を呼び出す。""",
        purpose=r"""本人が失敗した呼び出しを特定できるようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""「アクセスログ」の一覧・詳細・ダウンロードはログインした本人の呼び出しに限定する。管理者がこの画面を開いた場合も本人の範囲を適用する。""",
                (
                    Observation(
                        "Quint",
                        ("audit.personalLogTest",),
                        r"""本人画面は管理権限があっても本人の記録だけを返す。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_access_log_scopes",
                            "test_access_log_detail_and_support",
                            "test_admin_pages_only_personal_logs",
                        ),
                        r"""本人スコープが一覧・詳細・ダウンロードすべてに効くことを確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/frontend/tests/test_access_log_detail.py::test_direct_personal_log_detail_uses_approved_labels`
- 受入テスト `tests/e2e/browser/test_personal_log_pagination.py::test_admin_pages_only_personal_logs` / `personal-log-first-page.png`
- 受入テスト `packages/backend/tests/test_org_access.py::test_access_log_scopes`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_access_log_detail_and_support` / `log-list.png`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_log_history`

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：test_admin_pages_only_personal_logs、test_access_log_detail_and_support で、本人のログでリクエストIDと期間を直接指定し、詳細条件を取り消しても一覧に戻れることを確認する。
- 2026-12-28 AC-01 規則変更なし：test_access_log_detail_and_support で、利用者のアクセスログの2ページ目で、実際に開くリクエストIDを操作箇所として採取する。
- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：個人のアクセスログと問い合わせを行き来しても記録の参照先を保つことを確認する。
- 2026-12-26 AC-01 規則変更なし：本人のログ詳細を直接開く場合も、許可された同じ所属と商品の表示名だけを使用する。

- 2026-12-18 AC-01 規則変更なし：管理者で本人アクセスログを開き、20件の次ページにあるエラーの時刻・IDを確認し、同じIDで問い合わせを開く。

- 2026-12-15 AC-01 規則変更なし：共有試験 test_access_log_detail_and_support で、本人のアクセスログを390px幅で横に移動しても、ページ全体は横に動かず、各列と本人のリクエストIDが対応することを確認する。閲覧範囲やダウンロードの条件は変更しない。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 AC-01 規則変更なし：本人用アクセスログの検索条件・一覧の表示を狭い端末と背の低いウィンドウで確認する。閲覧範囲の判定は変更しない。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-12 規則変更なし：アクセスログ一覧の表示面積を70％以上とする条件を保ち、変異検査で失敗した検査式を区別するため、test_access_log_detail_and_support の失敗メッセージに識別タグだけを追加した。

- 2026-11-25 #39・#46 で分かれた本人用と監査用の閲覧範囲を利用者側からも追跡できるようにした。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 権限の異なる閲覧者が続けて監査ログを照会する場合を検査する。
- 2026-12-02 本人のログ詳細の全項目と相談の操作を狭い画面でも確認する。
- 2026-12-05 個人メニューの追加後も、1366・390・320px幅でアクセスログ表が画面高の70%以上を占めることを照合する。
- 2026-12-07 規則変更なし：test_log_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="利用者は、通知から対応を始めるとき、承認依頼と問い合わせを同じボードで処理できる.md",
        identifier="REQ-094",
        title="**利用者**は、通知から対応を始めるとき、承認依頼と**問い合わせ**を同じボードで処理できる",
        background=r"""<!-- 形式モデル recovery/boarddelivery.qnt -->
<!-- 形式モデル recovery/inquiryrace.qnt -->

承認依頼と問い合わせは別々の画面に届くため、自分の判断が必要なものを探すのに複数の画面を開いていた。""",
        purpose=r"""通知から一度で対応事項を見渡し、その場で現在の段階を処理できるようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""通知から開くボードで利用承認依頼、公開承認依頼、問い合わせを見分けられる。利用審査の詳細では、申請の利用目的と、承認した場合に利用できる対象（申請者本人のみ、または申請元プロジェクト全員）を判断前に同時に確認できる。選んだタスクの詳細で判断理由・回答を入力し、「この段階を確定」へのドラッグまたは詳細内のボタンで現在の審査段階の承認・回答を送信する。承認の前には対象と判断理由を確認し、取り消した場合は入力を保って送信しない。保存後に列を再取得する。本人が送った未回答の問い合わせは一般利用者には回答待ちと表示する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_notification_task_board",),
                        r"""表示のみ：キーボードで開いた承認確認を取り消すと理由とフォーカスを維持し、送信しない。ドラッグで同じ確認を開いて承認し、回答操作とともに保存結果を再読込した列と画面画像で確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_task_review_shows_requested_scope",),
                        r"""表示のみ：同じ商品・環境の個人申請とプロジェクト申請で、判断前に目的と対象を読み分ける。届いた申請とタスクボードで同じ申請の識別子、環境、状態に対応する操作を照合する。幅と明暗の4条件で、同じ詳細からドラッグで確認を開いて個人申請だけを確定し、もう一方が承認待ちのまま残ることを照合する。届いた申請の承認確認を取り消すと、判断理由を保持して送信しない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_provider_review_reason_and_confirmation",),
                        r"""表示のみ：提供者が同じ受付の目的・承認対象を読み、判断理由を記入してからEnterで一件を承認する。確定前に送信せず、別申請は要対応のまま維持されることを3画面幅の明暗で確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""完了列には本人が手動で最終承認または却下した申請を表示する。途中の段階承認は判断履歴に表示する。他の人の判断、システムの自動承認、審査以外の操作は表示対象から除く。同じ版からの承認は一度だけ確定する。監査を保存できなければ判断も取り消す。""",
                (
                    Observation(
                        "Quint",
                        (
                            "task_reviews.personalReviewsTest",
                            "task_reviews.concurrentTabsTest",
                            "task_reviews.intermediateTest",
                        ),
                        r"""二人の操作を交互に記録・閲覧し、本人の手動審査だけが完了履歴に残ることを照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_personal_review_board", "test_stale_review_refreshes_the_task_board"),
                        r"""自分の途中承認を判断履歴に、最終承認と却下を理由付きで完了列に表示する。他の担当者の判断・自動承認・審査外の公開操作を完了列に表示しない。却下確認を中止しただけでは完了とせず、同じ詳細で判断理由と操作のフォーカスを保持し、送信しないことを幅390pxの暗色と通常幅の明色で確認する。 別画面で確定済みの同じ受付では競合を案内し、先の判断だけを完了列に表示する。幅390pxの暗色で確定応答を待っている間、操作は無効になり、続けてEnterを押しても最初の判断だけを送信する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_provider_review_reason_and_confirmation",),
                        r"""判断を確定した受付だけを本人の完了履歴と照合する。広い画面では同じ完了詳細と閲覧できる残件を同時に表示し、幅390pxでは完了カードを選ぶと詳細だけを表示する。本人の担当権限が変わった場合は履歴の欄を読み直し、閲覧できなくなった残件を表示しない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_three_reviews_by_keyboard",),
                        r"""同じ提供者が検証環境の別受付3件をキーボードで順に処理する。確認取消時は理由とフォーカスを保って送信せず、応答待ちの重ねEnterでも受付・版・理由ごとに一度だけ確定する。保存後は列の通常の再取得だけがあり、別の完了カードを再び開いて戻るときは一覧のフォーカスを復元し、再送しない。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""タスクの入口に要対応の件数を示す。対応待ち、自分の申請、自分の判断履歴、完了したタスク、問い合わせ、提供元への問い合わせのうち閲覧できる項目を、どのページでも同じタブから選べる。判断履歴では本人の途中判断と最終判断を確認できる。通知ベルと通知一覧では未読と本人が処理できるタスクの件数を別々に表示する。要対応のリンクは同じ担当条件をボードに引き継ぐ。""",
                (
                    Observation(
                        "実装検証",
                        ("test_notification_task_board", "test_task_pages_keep_navigation"),
                        r"""表示のみ：利用者と管理者が問い合わせや作成画面に移ってもタブからタスクに戻れることを確認する。通知から処理できるタスクを開くと絞り込みと通知への戻り先を表示する。左ナビの「タスク」内で「自分の申請」を開き、「自分の対応待ち」からボードへ移ると通知への戻り先は表示しない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_inquiry_badge_independent_of_read_state",),
                        r"""回答と本人確認ごとの要対応件数を通知の既読から分離して照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""同じ受付番号への回答は一度だけ確定する。同時回答で古い版を更新した管理者には競合を返す。確定後に同じ回答を再送しても回答日時と版を維持し、異なる回答は拒否する。ボードは未回答と回答済みの各ページを同じ時点で取得する。回答と監査を同時に確定し、競合応答を受けた画面はカードを取り直す。通信失敗時は入力を保持して再試行できる。""",
                (
                    Observation(
                        "Quint",
                        ("inquiries.retryTest",),
                        r"""再送時の回答と応答、および受付番号が表示される列をAPIで照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_retry_inquiry_answer", "test_inquiry_conflict_refreshes_task"),
                        r"""送信前・保存後の通信断で入力を保持し、同じ受付番号への再送で監査を一度だけ記録する。競合後は最新の列と先に確定した回答を表示する。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""プロジェクト宛ての利用・公開審査では、現在の段階を審査できる所属者の中から担当者を設定・変更・解除できる。未割当、自分の担当、他の所属者の担当、個人宛てを区別する。担当を設定した段階はその人だけが判断できる。""",
                (
                    Observation(
                        "Quint",
                        ("taskassignment.handoffTest",),
                        r"""所属外・申請者・古い版を拒否し、担当変更後の承認者と未割当への復帰を両方の申請で照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_assign_review_from_board",
                            "test_review_handoff_refreshes_stale_detail",
                            "test_inbox_review_controls_match_current_assignee",
                            "test_review_role_change_reloads_old_detail",
                        ),
                        r"""利用審査の割当先を変更し、本人以外の画面に承認を表示せず、担当の解除から同じ審査を引き継げることを確認する。幅390pxと通常幅の明暗で、別画面で担当を変更すると前の版は確定せず、最新の担当と審査待ちを表示し、変更前の担当にはボードと届いた申請の双方で判断操作を表示しない。担当資格の解除では旧画面からの判断が拒否され、同じ申請の版と審査段階を保ち、自分の要対応としては表示しない。同じ利用者の権限を読み直し、同じ一覧への復帰時だけ再取得の通知を示す。""",
                    ),
                ),
            ),
            Policy(
                "AC-06",
                r"""問い合わせへの新しい回答は利用者確認待ちに移す。問い合わせた本人だけが回答を確認して完了できる。確認済みの再送は同じ結果を返す。導入前の回答済みの問い合わせは完了として扱う。""",
                (
                    Observation(
                        "Quint",
                        ("inquiries.confirmationTest",),
                        r"""未回答・第三者の確認を拒否し、本人の確認と再送で完了を維持する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_notification_task_board", "test_confirmation_pages"),
                        r"""管理者には確認操作がなく、本人の画面で完了へ移り、確認を再送しても同じ応答になる。旧形式の回答済みは一覧の完了列で確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-07",
                r"""各列のカードは種別と概要を表示し、クリックまたはキーボードで選ぶと一件の詳細を開く。詳細では担当者や判断履歴を確認できる。一覧には申請者・受付からの経過を表示し、受付番号は詳細で確認する。空の列は件数付きの状態ボタンから開ける。利用申請には商品名より先に申請元と環境を表示する。詳細画面やブラウザーの「戻る」で、元の絞り込み・各列のページ・カードの画面内位置とフォーカスを復元する。「担当者を変更」は幅390pxと1280pxのどちらでも画面内に一行で表示する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_compact_task_board", "test_assign_review_from_board"),
                        r"""表示のみ：担当者変更の位置と文字の折り返し、詳細画面で引き継いだ後の表示をブラウザーで照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-08",
                r"""確認待ちの総件数を表示する。未回答、確認待ち、完了の各列を独立してページ送りし、完了履歴が増えても確認待ちは初期表示に残る。""",
                (
                    Observation(
                        "実装検証",
                        ("test_confirmation_page_boundary",),
                        r"""表示のみ：完了履歴の次ページへの移動と本人の回答確認後に、件数と受付番号を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-09",
                r"""タスク詳細のURLはタスクキーで一件を指定する。キー・件名・絶対URLをまとめてコピーできる。受信者が直接開くと、自分の閲覧範囲にあるタスクの詳細を表示する。審査段階のキーは担当変更と判断後も維持し、再申請は区別する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_notification_task_board",),
                        r"""表示のみ：共有した問い合わせを別の利用者がログイン後に直接開き、コピーした件名・キーとURLを照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_inbox_and_board_show_same_publication_review",),
                        r"""表示のみ：管理者が届いた申請とボードから同じ公開申請を開き、申請IDとタスクキー、現在の段階と操作が一致することを照合する。商品内のタブとブラウザーの履歴を移動した後も、元のタスク詳細と選択した行へ戻れることを確かめる。別の申請を開かず、承認や却下は送信しない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_task_review_link_roundtrip",),
                        r"""表示のみ：提供者が利用審査のキー・件名・URLをコピーし、別タブで同じ審査を直接開く。元のタブではブラウザーの戻る操作で列・フォーカス・カードの画面内の位置を復元する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_shared_task_visibility",),
                        r"""共有先の本人と担当者の閲覧、第三者への非開示を同じキーで確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-10",
                r"""状態ごとに現在のページに表示できる件数を示し、状態を一つ選んでその列に絞れる。審査では宛先と組み合わせて絞り込み、カードから段階と担当を確認できる。列のページ送り、詳細からの復帰、回答確認後も選んだ状態を維持する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_assigned_review_scope", "test_confirmation_page_boundary"),
                        r"""表示のみ：同僚と自分の審査を区別し、スマートフォンで完了の2ページ目から詳細を往復して件数・状態・フォーカスを照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-11",
                r"""タスクボードから利用承認依頼を開くと、十分に広い画面では絞り込んだ一覧を左に、選択した詳細を右に並べる。左で別のカードを選ぶと、選択表示、右の詳細、詳細URLを同じタスクへ切り替える。幅390pxでは一覧を並べず詳細だけを表示する。名前付きの一覧への戻るリンクで元の絞り込みと状態を保ち、最後に選んだカードにフォーカスを戻す。共有URLを直接開く場合は既存の閲覧範囲でそのタスクの詳細だけを表示する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_task_detail_keeps_paired_board",),
                        r"""表示のみ：提供チームで390px・1440pxの明暗を照合する。1440pxでは左の別カードを選ぶと右の申請IDと既存URLが切り替わる。390pxでは詳細だけを表示する。戻る・進むと共有URLの直接表示を通して、元の絞り込み、選択、表示する申請を確認し、審査は確定しない。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_provider_inquiry_scene.py::test_provider_reads_only_assigned_opt_in_inquiry` / `provider-inquiry-assigned.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_task_review_demo_scenes.py::test_provider_review_reason_and_confirmation` / `approved-same-receipt.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_task_review_demo_scenes.py::test_provider_reads_intended_use_before_decision` / `selected-request-purpose.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_compact_task_board` / `compact-mobile.png`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_task_detail_keeps_paired_board` / `task-pair.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 公開操作 `portal/badge_api_notifications_count_get` → `packages/backend/tests/test_governance.py::test_inquiry_badge_independent_of_read_state`
- 受入テスト `packages/backend/tests/test_governance.py::test_inquiry_badge_independent_of_read_state`

- 受入テスト `packages/frontend/tests/test_task_board.py::test_assigned_review_scope`

- 受入テスト `packages/backend/tests/test_task_links.py::test_shared_task_visibility`
- 公開操作 `portal/taskDetail` → `packages/backend/tests/test_task_links.py::test_shared_task_visibility`
- 受入テスト `packages/backend/tests/test_task_links.py::test_shared_review_lifecycle`
- 公開操作 `portal/apply` → `packages/backend/tests/test_task_links.py::test_shared_review_lifecycle`
- 公開操作 `portal/decide` → `packages/backend/tests/test_task_links.py::test_shared_review_lifecycle`
- 公開操作 `portal/decidePersonal` → `packages/backend/tests/test_task_links.py::test_shared_review_lifecycle`
- 公開操作 `portal/decide_publication_api_apis__key__publication_decisions_post` → `packages/backend/tests/test_task_links.py::test_shared_review_lifecycle`
- 公開操作 `portal/detail` → `packages/backend/tests/test_task_links.py::test_shared_review_lifecycle`
- 公開操作 `portal/publication_requests_api_publication_requests_get` → `packages/backend/tests/test_task_links.py::test_shared_review_lifecycle`
- 公開操作 `portal/publish` → `packages/backend/tests/test_task_links.py::test_shared_review_lifecycle`
- 公開操作 `portal/requests` → `packages/backend/tests/test_task_links.py::test_shared_review_lifecycle`


- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_confirmation_page_boundary` / `independent-inquiry-pages.png` / `mobile-task-filter.png`
- 受入テスト `packages/backend/tests/test_required_messages.py::test_confirmation_pages`
- 受入テスト `packages/frontend/tests/test_task_board.py::test_same_name_request_cards`
- 受入テスト `packages/frontend/tests/test_task_board.py::test_task_detail_history`


- 受入テスト `packages/backend/tests/test_quint_task_assignment.py::test_project_task_assignment`
- 公開操作 `portal/taskCandidates` → `packages/backend/tests/test_quint_task_assignment.py::test_project_task_assignment`
- 公開操作 `portal/setTaskAssignee` → `packages/backend/tests/test_quint_task_assignment.py::test_project_task_assignment`
- 公開操作 `portal/confirmInquiry` → `packages/backend/tests/test_quint_governance.py::test_private_inquiry_history`

- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_assign_review_from_board` / `assigned-review.png` / `mobile-task-detail.png` / `review-unassigned.png`
- 受入テスト `packages/frontend/tests/test_task_board.py::test_inbox_review_controls_match_current_assignee`
- 受入テスト `tests/e2e/browser/test_personal_review_board.py::test_review_handoff_refreshes_stale_detail` / `review-handoff-before.png` / `review-handoff-assignee.png` / `review-handoff-after.png` / `review-handoff-inbox.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_personal_review_board.py::test_review_role_change_reloads_old_detail` / `review-role-before.png` / `review-role-after.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `packages/frontend/tests/test_task_board.py::test_role_change_discards_board_but_keeps_same_return_conflict_notice`

- 配備後テスト `tests/e2e/deployed/test_portal.py::test_consumer_inquiry_board`

- 受入テスト `packages/backend/tests/test_quint_governance.py::test_private_inquiry_history`
- 公開操作 `portal/submit_inquiry_api_inquiries_post` → `packages/backend/tests/test_quint_governance.py::test_private_inquiry_history`
- 公開操作 `portal/inquiryBoard` → `packages/backend/tests/test_quint_governance.py::test_private_inquiry_history`

- 受入テスト `tests/e2e/browser/test_section_navigation.py::test_task_pages_keep_navigation` / `task-inquiries-tabs.png`　必須条件 `mobile-user` `desktop-admin`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_notification_task_board` / `pending-tasks.png` / `completed-tasks.png` / `own-inquiry-confirmation.png`
- 受入テスト `tests/e2e/browser/test_task_review_scope.py::test_task_review_shows_requested_scope` / `task-scope-inbox.png` / `task-scope-inbox-cancelled.png` / `task-scope-list.png` / `task-scope-personal.png` / `task-scope-project.png` / `task-scope-drag-before.png` / `task-scope-drag-after.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_task_review_link.py::test_task_review_link_roundtrip` / `review-link-before.png` / `review-link-copied.png` / `review-link-direct.png` / `review-link-return.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_inbox_board_identity.py::test_inbox_and_board_show_same_publication_review` / `inbox-publication.png` / `board-publication.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_inquiry_retry.py::test_retry_inquiry_answer` / `answer-kept.png` / `answer-retried.png`
- 受入テスト `tests/e2e/browser/test_inquiry_retry.py::test_inquiry_conflict_refreshes_task` / `answer-conflict.png`
- 公開操作 `portal/get_inquiries_api_inquiries_get` → `tests/e2e/browser/test_requirement_flows.py::test_notification_task_board`
- 受入テスト `packages/backend/tests/test_quint_task_reviews.py::test_personal_review_history`
- 受入テスト `tests/e2e/browser/test_personal_review_board.py::test_personal_review_board` / `intermediate-review.png` / `personal-final-reviews.png` / `automatic-review-not-personal.png` / `review-reject-cancel-390.png` / `review-reject-cancel-1440.png` / `keyboard-review-confirm.png` / `keyboard-review-complete.png`
- 受入テスト `tests/e2e/browser/test_personal_review_board.py::test_stale_review_refreshes_the_task_board` / `stale-approval-before.png` / `stale-approval-refreshed.png`
- 受入テスト `packages/frontend/tests/test_task_board.py::test_conflict_notice_on_return`
- 受入テスト `tests/e2e/browser/test_three_keyboard_reviews.py::test_three_reviews_by_keyboard` / `three-keyboard-reviews.png` / `three-keyboard-reviews-return.png`
- 公開操作 `portal/taskReviews` → `packages/backend/tests/test_quint_task_reviews.py::test_personal_review_history`

### 変更履歴

- 2026-12-28 AC-01・AC-02・AC-03・AC-04・AC-05・AC-06・AC-07・AC-08・AC-09・AC-10・AC-11 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-03 規則変更なし：タスクから二つの問い合わせ先へ移っても共通のタブを残し、連続操作では最後に選んだ一覧を取得する。
- 2026-12-26 AC-03 規則変更なし：タスクの要対応件数と切り替えを表示し、判断履歴は取得済みの本人の途中判断と最終判断をまとめて選べるようにした。

- 2026-12-23 AC-04 規則変更なし：提供元宛ての受付の担当者が回答した後、元の利用者本人だけが同じ受付を完了する手順を画面で確認する。

- 2026-12-23 規則変更なし：現在の本人担当に含まれる提供元宛ての受付の選択・表示を追加の受入試験で確認する。

- 2026-12-22 AC-01・AC-02・AC-11 規則変更なし：手動で最終承認した同じ受付の結果と、更新後も残る別受付を幅と明暗の6条件で照合する。広幅の選択詳細に本人の結果を引き継ぎ、狭幅は一覧から本人の完了詳細だけを開く。権限外の問い合わせ・判断や、受付の異なる後着応答は表示しない。同じ提供者の担当権限を取り消した後は履歴から以前の残件を表示しない。第9編17.5秒の照合画像を追加する。

- 2026-12-22 AC-01・AC-02 規則変更なし：test_provider_reads_intended_use_before_decision で、同じ受付の目的・承認範囲と他者担当時の操作非表示を3画面幅の明暗で照合する。

- 2026-12-22 AC-02 規則変更なし：提供者が別受付3件を連続でキーボード審査し、理由の取り違え、取消と応答待ちの重複送信、通常の一覧再取得、別の完了カードからのフォーカス復元を照合する。

- 2026-12-21 AC-01 規則変更なし：第9編の判断理由入力と承認直前の操作を、同じ受付の目的と対象を確かめた3画面幅の明暗で撮影する。
- 2026-12-21 AC-02 規則変更なし：提供者が確定した同じ受付を完了列から開き、保存した判断理由を照合する。

- 2026-12-20 AC-01・AC-05・AC-11 規則変更なし：委任された利用審査の詳細で既存応答の申請者、利用目的、現在と後続の担当段階を照合する。狭幅では横移動を承認経路の表の内側に限り、キーボードでも読める。担当変更後の再表示と審査の判定は維持する。

- 2026-12-19 AC-01・05 規則変更なし：承認前の確認だけを共有し、利用審査は利用申請の送信経路と既存の担当候補を維持する。

- 2026-12-19 AC-02・09 規則変更なし：第2段階の担当者がTabキーで対象を開き、理由の入力と確認を経て1回承認し、完了履歴と戻り先のフォーカスを照合する。

- 2026-12-18 AC-02 規則変更なし：同じ申請を2画面で開き、先に確定した後の承認が競合になること、最新の完了列に先の判断だけが表示されることを確認する。

- 2026-12-19 AC-02 規則変更なし：審査の応答を待つ間に続けて確定キーを押しても、同じ判断を一度だけ送信することを照合する。

- 2026-12-23 AC-02・AC-05 規則変更なし：同じ権限で競合から元の一覧へ戻る通知と、担当資格変更後に旧一覧を破棄するときの通知を別々の変異で照合する。どちらも対応する場面でだけ一度案内する。

- 2026-12-23 AC-05 規則変更なし：担当資格を失った本人が古い画面から判断すると、拒否後に権限を再取得して旧一覧を破棄する。同じ復帰中の案内だけを一度表示し、別の画面・利用者や失効後の再ログインへは引き継がない。審査の状態や権限は変更しない。

- 2026-12-19 AC-05 規則変更なし：担当資格が解除されてから古い画面で判断すると、申請を変更せず最新のボードに戻ることを幅と配色別に照合する。

- 2026-12-19 AC-05 規則変更なし：別の画面で担当を引き継いだ後、変更前の版を拒否し、最新の担当と審査待ちへ戻ることを幅・配色別に照合する。

- 2026-12-18 AC-02 規則変更なし：幅390pxの暗色で、第2段階の担当と同じ受付番号を開き、キーボードから確認して最終承認すると、完了一件と残る要対応一件が即時に表示されることを照合する。

- 2026-12-19 AC-01 規則変更なし：届いた申請とタスクボードの利用審査を、幅390pxと通常幅の明暗で同じ申請に結び付ける。同じ詳細からドラッグし、対象の段階だけが一度確定することを確認する。

- 2026-12-17 AC-01 規則変更なし：判断前に利用目的と承認した場合の対象を区別して表示する。審査・認可・確定の規則は変えない。

- 2026-12-18 AC-09 規則変更なし：利用審査のコピー、別タブでの直接表示、元のボードへの復帰を確認する。共有URLの閲覧範囲や審査の規則は変更しない。

- 2026-12-19 AC-01・05 規則変更なし：届いた申請もボードと同じ担当段階だけを操作対象とする。承認前に対象と理由を確認し、取消では入力を保って送信しない。

- 2026-12-18 AC-01 規則変更なし：操作前に承認対象と理由を確認し、取り消した場合は送信しない。審査・認可・確定の規則と回答操作は変えない。

- 2026-12-17 AC-09 規則変更なし：届いた申請とタスクボードの公開審査が同じ段階・対象・操作の詳細を開くことを確認する。

- 2026-12-19 規則変更なし：公開審査カードに既存応答の提供元と設定環境を示す。利用審査カードの種別、申請元、環境、経過、担当と、担当変更欄の狭幅表示を確認する。
- 2026-12-16 AC-11 規則変更なし：test_task_detail_keeps_paired_board の幅と明暗の4条件すべてについて、条件別の保存先で同じ画像名を使う。別条件の画像で代用せず、各条件の画像と観測結果を個別に照合する。

- 2026-12-17 AC-02 規則変更なし：却下確認を中止すると同じタスクの判断理由とフォーカスが残り、送信せず審査中のままであることを確認する。その後の確定操作も既存どおり検査する。

- 2026-12-16 AC-02 規則変更なし：test_personal_review_board は、審査の応答だけでなくタスクボードへ戻り詳細が閉じたことを確認する。次に開いた詳細の件名を照合してから理由を入力し、左の補助一覧と前の詳細を次の審査対象に取り違えない。中間承認、最終承認・却下と他者・自動承認の判定は変更しない。

- 2026-12-16 AC-07 規則変更なし：詳細とカードが並ぶときだけ左カードの画面内の識別子を分ける。通常のタスクボードでは従来の識別子を維持し、応答消失からの再試行で同じ受付番号への回答が一度だけ確定することを既存試験で照合する。

- 2026-12-16 AC-11 追加：広い画面では、絞り込んだ一覧を見ながら別の利用承認依頼の詳細へ移れるようにする。狭幅の専用詳細と名前付きの戻るリンクを保ち、既存のURL、直接表示の閲覧範囲や審査の確定条件は変更しない。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 AC-03 規則変更なし：通知以外から開き直すときは左ナビの「自分の申請」と「自分の対応待ち」を順に使い、通知への戻り先の有無を照合する。本人だけが回答を確認できる条件は維持する。

- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-02 規則変更なし：途中の判断と自分の最終承認・却下が別の欄に出て、自動承認や他の担当者の判断は載らないことを追試する。

- 2026-12-11 AC-04 規則変更なし：応答が途切れた回答を再送できること、他の回答が先に確定したら最新のカードを表示することを追試する。

- 2026-12-11 AC-05・AC-06 規則変更なし：担当解除後に未割当に戻ること、本人だけが回答を確認し完了でき、再送でも同じ結果を返すことを追試する。

- 2026-12-09 規則変更なし：所属と担当候補の照会を一括化し、操作できるタスクの範囲を維持する。

- 2026-12-05 問い合わせの各列を直接選べるよう、空ページでも未回答・確認待ち・完了の総件数を検証する。

- 2026-12-05 AC-10 規則変更なし：狭い画面でも対応すべき列に直接移り、判断に必要な担当と段階を一覧で確認できるようにした。

- 2026-12-03 AC-07 規則変更なし：問い合わせが先に応答し判断履歴が遅れる条件でも、三列の描画後に配備時と同じ件数・順序を照合する。

- 2026-12-02 AC-09 規則変更なし：既存の閲覧範囲を使い、別の利用者に特定のタスクを共有できるようにした。

- 2026-12-02 AC-07・AC-08 規則変更なし：スマホで申請元と環境を先に表示し、2ページ目からの詳細往復で実際のスクロール位置を確認する。

- 2026-12-02 AC-04・AC-06・AC-07・AC-08 規則変更なし：完了履歴で確認待ちが隠れる問題と、同名申請を識別して戻る操作を修正した。

- 2026-12-02 AC-01・AC-07 規則変更なし：狭い列で担当者変更が読みにくいため、入力と操作をチケット詳細へ移した。

- 2026-12-01 プロジェクト宛ての段階ごとの担当変更を導入し、回答後の利用者確認と申請全体の最終判断を完了の条件にした。

- 2026-12-01 問い合わせの同時回答を形式仕様で再現し、初回の確定と同時に受付番号だけを判断の対象として監査に残す。

- 2026-12-01 APIだけを旧版に戻した場合も、受付順の一ページを両列で共有して、処理後のボードを再表示する。

- 2026-12-01 同時回答と応答消失後の再送から初回の回答を守り、取得中に列を移った問い合わせの重複・欠落を防ぐ。

- 2026-11-30 確定応答を失った利用者の再送と再読込で承認が二重記録されないことを確認する。

- 2026-11-29 通知から承認依頼と問い合わせに対応し、保存済みの結果を確認する導線を追加した。
- 2026-11-30 承認を待つ側と判断する側を同じ入口から区別できるようにした。
- 2026-12-05 規則変更なし：タスク詳細先頭のリンクで、元の絞り込み・ページ・カードのフォーカスに戻ることを検証する。
- 2026-12-05 AC-07 規則変更なし：カードの情報量と空の列を減らし、通知起点の戻り先と詳細の受付番号を検証する。
- 2026-12-05 通知ベル・通知一覧の要対応件数と、担当・処理状態を引き継いだボードを検証する。
- 2026-12-05 受入テスト「test_task_detail_history」を更新し、公開審査の参照画面から戻った後も、選択したタスクと起点を復元する。
- 2026-12-07 規則変更なし：test_personal_review_history、test_private_inquiry_history、test_project_task_assignment が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-03 規則変更なし：回答と本人確認ごとの要対応件数を通知の既読から分離して照合する。
- 2026-12-27 AC-09 規則変更なし：共有先の本人と担当者の閲覧、第三者への非開示を同じキーで確認する。
- 2026-12-27 AC-04 規則変更なし：異なる回答を再送すると競合になる検査式を識別し、回答の上書きを許す変異の判定に用いる。""",
    ),
    RequirementSource(
        path="提供者は、APIを出品するとき、下書きを登録できる.md",
        identifier="REQ-040",
        title="**提供者**は、**API**を出品するとき、**下書き**を登録できる",
        background=r"""**提供者**は、接続先と仕様を用意する。""",
        purpose=r"""接続情報と操作仕様を確認してから社内に公開するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""新しい**API**を基本情報、商品説明、接続先と仕様の順に入力し、各段階を行き来して登録できる。**下書き**には環境別の接続先と**OpenAPI**を保存する。登録先の提供プロジェクトに権限を持つ場合だけ登録できる。""",
                (
                    Observation(
                        "Quint",
                        ("portalaccess.registerTest",),
                        r"""登録先の提供プロジェクトに権限を持つ場合だけ登録できる。""",
                    ),
                    Observation(
                        "Quint",
                        ("products.editTest",),
                        r"""文言変更と構造変更の後の公開状態・付与済みの権利を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_user_flow", "test_chapter10_validated_definition"),
                        r"""接続先の委任、保存されたOpenAPI、LambdaとHTTPSの転送内容を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""提供チームは委任された環境別の接続先を選ぶ。Lambdaには呼び出し情報を渡し、HTTPSでは必要に応じてSecrets Managerの接続先用Bearerを使う。""",
                (
                    Observation(
                        "実装検証",
                        ("test_draft_keeps_settings_by_environment",),
                        r"""検証と本番の接続先だけを選び、準本番を未設定にした下書きの再編集で区別を保つ。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_save_public_destination", "test_lambda_adapter", "test_https_adapter"),
                        r"""提供者の画面で環境別の接続先を選び、保存後に選択を再表示する。Lambdaの呼び出し情報とHTTPS接続先のBearerは転送処理の単体試験で確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""提供チームは環境ごとに委任された接続先名を選ぶか、外部APIの公開HTTPSベースURLを指定する。公開URLは登録時に保存し、公開承認時と呼び出し時に公開IPだけに接続する。外部APIにポータルの資格情報と所属情報は送らない。""",
                (
                    Observation(
                        "Quint",
                        ("publictargets.destinationTest",),
                        r"""公開URLの保存、公開確認、指定先への転送と内部IP解決時の拒否を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_save_public_destination",),
                        r"""入力した環境別URLを再編集画面で確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""提供者は登録画面でAPI名を入力する。未入力または空白だけで保存や公開申請を選ぶと、API名の欄に入力を促す。""",
                (
                    Observation(
                        "実装検証",
                        ("test_save_public_destination", "test_create_requires_product_identifier"),
                        r"""表示のみ：必須の表示、入力欄へのフォーカス、保存前のエラーを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""提供者が提供一覧から新規登録を始めて入力を破棄する場合は、登録を送信せず、開始した一覧の検索条件、ページ、登録ボタンのフォーカスを復元する。破棄を拒否した場合は入力を保持する。直接開いた登録画面は通常の提供一覧に戻る。""",
                (
                    Observation(
                        "実装検証",
                        ("test_product_identifier_retry",),
                        r"""表示のみ：提供一覧の登録操作から既存の登録画面へ移り、入力の確認・訂正では登録を送らない。第10編の登録開始を390・1280・1440pxの明暗で照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_product_registration_cancel_restores_inventory",),
                        r"""表示のみ：390・1280・1440px幅の明暗両方と320px幅の暗色で、入力保持と中止を確認する。更新要求がなく、同じ検索条件とページ、結果の行、登録ボタンのフォーカスに戻る。低い画面で登録ボタンの配置が切り替わってもフォーカスを保つ。""",
                    ),
                ),
            ),
            Policy(
                "AC-06",
                r"""提供者が提供するAPIの結果から既存商品を開くと、十分に広い画面では取得済みの同じ提供一覧のページを左に、その商品詳細を右に表示する。別の商品を選ぶと、選択表示と既存の詳細URLを同じ商品へ切り替える。幅390pxと共有URLの直接表示は商品詳細だけを表示する。戻るリンクは提供一覧の検索条件とページを保ち、選んだ行にフォーカスを戻す。同じ利用者と提供範囲で取得した一覧だけを使い、詳細を開くための一覧の再取得は行わない。""",
                (
                    Observation(
                        "実装検証",
                        ("test_inventory_detail_keeps_selected_results",),
                        r"""表示のみ：架空の提供者が二商品に絞った結果から1440px幅で別の行へ切り替え、既存の詳細IDを照合する。390pxと直接URLでは専用詳細を表示する。名前付きの戻りリンクで条件とフォーカスを戻し、詳細側で一覧を再取得しないことを確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_provider_edit_returns_to_selected_inventory_row",),
                        r"""表示のみ：390pxと1440pxの明暗で、提供一覧のタグ、更新日、提供元、環境、公開状態を比較する。二ページ目の商品を開いて保存せずに戻り、検索語、提供環境、ページ、行のフォーカスを復元する。更新要求がないことを確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_inventory_pair_requires_current_page_and_scope",),
                        r"""表示のみ：取得が遅れた応答、別一覧の応答、選んでいない商品や異なる詳細IDを使わず、主体と提供範囲が変わった一覧も表示しない。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_chapter10_definition.py::test_chapter10_validated_definition` / `validated-openapi-preview.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_draft_keeps_settings_by_environment` / `environment-connections-before-save.png` / `environment-connections-reopened.png`　必須条件 `mobile-dark` `mobile-light` `wide-dark` `wide-light`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_unit`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_integration`

- 受入テスト `packages/frontend/tests/test_required_product_actions.py::test_create_requires_product_identifier`

- 受入テスト `packages/backend/tests/test_quint_public_targets.py::test_public_destination`
- 公開操作 `portal/register` → `packages/backend/tests/test_quint_public_targets.py::test_public_destination`
- 公開操作 `portal/decide_publication_api_apis__key__publication_decisions_post` → `packages/backend/tests/test_quint_public_targets.py::test_public_destination`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_save_public_destination` / `public-url.png`

- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_inventory_detail_keeps_selected_results` / `inventory-detail-wide.png` / `inventory-detail-mobile.png`
- 受入テスト `packages/frontend/tests/test_inventory_selection.py::test_inventory_pair_requires_current_page_and_scope`
- 受入テスト `tests/e2e/browser/test_provider_edit_return.py::test_provider_edit_returns_to_selected_inventory_row` / `edit-return-compare.png` / `edit-return-before.png` / `edit-return-after.png`　必須条件 `mobile-dark` `mobile-light` `wide-dark` `wide-light`

- 受入テスト `tests/e2e/browser/test_product_identifier_retry.py::test_product_identifier_retry` / `identifier-format.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_product_registration_cancel.py::test_product_registration_cancel_restores_inventory` / `registration-cancel-320.png` / `registration-cancel-390.png` / `registration-cancel-1440.png` / `registration-cancel-390-light.png` / `registration-cancel-1440-dark.png` / `registration-cancel-1280.png` / `registration-cancel-1280-dark.png`
- 受入テスト `tests/e2e/browser/test_portal.py::test_user_flow` / `draft.png`
- 受入テスト `packages/backend/tests/test_integrations.py::test_lambda_adapter`
- 受入テスト `packages/backend/tests/test_integrations.py::test_https_adapter`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_product_history`""",
        rejected=r"""入力途中の商品をカタログに掲載する方法は採用しない。

### 変更履歴

- 2026-12-29 AC-01・AC-05・AC-06 規則変更なし：test_user_flow、test_product_registration_cancel_restores_inventory、test_provider_edit_returns_to_selected_inventory_row で、提供一覧の検索欄を常に表示し、登録の中止や編集後に検索条件と選択行へ戻る手順を更新する。
- 2026-12-28 AC-01 規則変更なし：共通の認可モデルにログイン後の動画取得を追加した。portalaccess.registerTest で従来の操作権限を照合する。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-02 規則変更なし：再び開いた下書きで、公開範囲の委任先と編集画面の環境別設定を区別して確かめる。
- 2026-12-26 AC-01 規則変更なし：基本情報・商品説明・接続先と仕様の順に入力を分け、保存前に表示例を確認でき、定義の検証が始まっても保存ボタンが動かないようにした。

- 2026-12-23 AC-01 規則変更なし：下書き保存を含む共通試験で、保存・公開後に開き直した同じ商品の仕様内から在庫操作を選んで呼び出す。

- 2026-12-22 AC-01 規則変更なし：検証用接続先と同一レスポンスの版・変換済みYAML・実操作・明示入力例を6表示で照合する。旧定義を保持し、未申請の新しい下書きだけを保存する。

- 2026-12-23 AC-05 規則変更なし：提供一覧から登録を開始する第10編の場面を三つの幅の明暗で照合する。登録画面と既存の保存先を変えず、入力の確認と訂正では作成を送信しない。

- 2026-12-21 規則変更なし：共有の portalaccess に組織集計と移管・廃止の管理者専用の読み取りを登録し、この要件で扱う従来の許可範囲は変えない。

- 2026-12-21 規則変更なし：共有の portalaccess に停止理由の専用監査入口を登録し、この要件の許可範囲は維持する。

- 2026-12-20 規則変更なし：共通認可の経路一覧に本人の有効な利用権を集計する読み取りAPIを登録する。既存の許可条件は変えない。

- 2026-12-19 規則変更なし：共通の操作試験では、届いた利用申請で対象・段階・理由を確認してから承認する。要件の既存の判定と保存結果は変更しない。

- 2026-12-21 AC-05 規則変更なし：第10編の登録キャンセルと一覧復帰に1280pxの明暗を追加し、入力保持・無送信・同じ一覧位置を同じ場面で確認する。
- 2026-12-20 AC-05 規則変更なし：新規登録のキャンセルと一覧復帰を390・1440pxの明暗で撮影し、第10編の個別場面に割り当てる。
- 2026-12-19 AC-05 規則変更なし：test_product_registration_cancel_restores_inventory で幅390・1440pxの明暗ごとに入力の保持、無送信、一覧条件・フォーカスの復元を照合する。
- 2026-12-19 規則変更なし：商品全体の委任先と環境別の接続先を同じ下書きで区別して読み戻す。
- 2026-12-19 AC-02 規則変更なし：test_draft_keeps_settings_by_environment で環境別の下書きと再編集の設定を照合する。
- 2026-12-18 規則変更なし：商品を登録する共通導線の公開審査で、確定前の確認を試験の操作に加える。
- 2026-12-19 AC-06 規則変更なし：test_provider_edit_returns_to_selected_inventory_row で公開済みと下書きのタグ・更新日・提供元・環境・公開状態を同じ提供一覧で比較する。
- 2026-12-18 AC-06 規則変更なし：test_provider_edit_returns_to_selected_inventory_row で、提供商品の編集から保存せずに戻ると同じ検索条件、ページ、選択行のフォーカスを復元することを確認する。
- 2026-12-17 AC-06 提供者が既存商品の詳細を行き来する際に、同じ検索条件で取得した提供一覧から選び直せるようにする。狭幅、直接URLと既存の閲覧範囲は変えず、一覧への復帰位置を検証する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-14 AC-05 規則変更なし：320×640で登録を中止し、検索条件とページ、フォーカスを復元する。画面の高さを変えても同じ操作に留まる。

- 2026-12-13 AC-05 登録の中止後に検索条件と作業位置を失わず、入力破棄の確認と未送信を実画面で検証する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-02 規則変更なし：提供者が環境ごとに委任接続先を選び、保存後に確認する操作ガイドを既存の画面検査に対応付ける。

- 2026-12-07 規則変更なし：test_user_flow でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-02 保存前の確認に合わせ、接続先・承認条件の展開と編集内容の確認を通る受入手順に更新した。

- 2026-11-25 53cf6ef で検証している環境別接続先の受入条件を追加した。

### 変更履歴

- 2026-12-23 規則変更なし：提供元への明示共有問い合わせの2画面と7操作を共有認可モデル portalaccess に登録する。管理者のみ割当を行い、他の既存経路の許可範囲は変更しない。

- 2026-12-02 保存前の確認に合わせ、接続先・承認条件の展開と編集内容の確認を通る受入手順に更新した。

- 2026-11-25 53cf6ef の接続先別の転送条件を補った。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 公開申請の導入に合わせ、確認者と掲載条件を更新した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 申請中の改名で審査を閉じ、再申請後に公開できることを検査する。
- 2026-12-01 AC-03 一般公開APIを出品できるよう、環境別のURL入力と転送時の接続条件を追加した。
- 2026-12-02 出品・再編集の受入テストで、保存済みAPI名の必須表示と空白の保存エラーを確認する。
- 2026-12-02 登録画面でAPI名を必須にし、保存前に入力漏れを確認できるようにした。
- 2026-12-04 AC-01 認可の要件から生成した同じ判定を単体と結合で再生する。
- 2026-12-05 月間p95の取得を認証済み利用者の経路に追加し、共有する認可モデルの portalaccess.registerTest で権限境界を照合する。
- 2026-12-05 商品の共有送信枠の参照・設定を提供元の経路に追加し、portalaccess.registerTest の許可範囲を照合する。
- 2026-12-05 作成専用画面に対応する認可対象を追加し、既存の利用者と管理者の権限で検証する。
- 2026-12-05 運用操作の対象・影響・理由を確定前に確認し、取消時は更新しないことを検証する。
- 2026-12-05 共有する認可モデルにチャットと管理対象者の詳細を追加し、この要件の許可範囲を再確認した。
- 2026-12-05 旧版の提供終了操作を提供者の担当範囲に追加し、対象環境・終了日時・移行先の入力を形式モデルで確認する。
- 2026-12-07 規則変更なし：test_portal_permissions_integration、test_portal_permissions_unit、test_product_history、test_public_destination が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-01 規則変更なし：共有する権限判定の応答コードの検査式に識別子を付け、公開審査の判定の取り違えを区別する。""",
    ),
    RequirementSource(
        path="提供者は、アクセストークンの期限を制限するとき、有効期間を短縮できる.md",
        identifier="REQ-041",
        title="**提供者**は、**アクセストークン**の期限を制限するとき、**有効期間**を短縮できる",
        background=r"""提供者、上位部署、所属部署、プロジェクトが異なる上限を定める場合がある。""",
        purpose=r"""複数の管理主体が設けた制限を同時に守るため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""提供者はAPI単位、リーダーは担当部署・プロジェクト単位で上限を設定する。兼務・複数APIを含めて最短値を使い、短縮後は発行済みトークンにも次回呼び出しから適用する。本人のログイン資格の残り時間も超えない。""",
                (
                    Observation(
                        "Quint",
                        ("credentials.lifetimeTest",),
                        r"""実行時点の最短の上限に達した瞬間から拒否する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_provider_shortens_token_lifetime", "test_nested_token_lifetime"),
                        r"""部署階層とログイン期限を実際のトークンに反映し、発行後に短縮した上限を次の呼び出しで適用する。APIと所属先のうち短い値を発行条件に表示すること、商品設定を再読込して保存した上限と、短縮時の発行済みトークンへの説明を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""提供者は商品内の環境ごとにトークンの有効期間上限を保存し、対象環境の呼び出しには商品共通・所属先・対象環境に定めた最も短い上限を適用する。環境を指定しない従来の発行は従来どおりとし、別環境と承認済みの利用権は変えない。すべての呼び出し経路と切戻し先が環境別上限に対応するまでは、新規保存や変更を有効にしない。""",
                (
                    Observation(
                        "Quint",
                        ("environmentoffers.environmentOfferTest",),
                        r"""対象環境以外の上限を含めず、商品共通・所属先・対象環境のいずれかの期限に達すると呼び出しを許可しない。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_environment_token_cap_isolated_and_legacy_setting_preserved",
                            "test_token_rollout_blocks_new_caps_and_freezes_existing_writes",
                            "test_provider_saves_independent_environment_policy",
                        ),
                        r"""検証側の上限を保存・再取得し、本番側を変えない。発行済みの従来トークンは検証の短縮秒境界から拒否され、本番では許可される。旧形式の省略と新形式の明示解除を区別する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_provider_shortens_token_lifetime` / `api-limit.png` / `api-limit-reopened.png` / `effective-token-cap-4.png` / `effective-token-cap-3.png`
- 受入テスト `packages/backend/tests/test_credential_lifecycle.py::test_nested_token_lifetime`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_operation_policy`
- 受入テスト `packages/backend/tests/test_environment_offer_policy.py::test_environment_token_cap_isolated_and_legacy_setting_preserved`
- 受入テスト `packages/backend/tests/test_environment_offer_policy.py::test_token_rollout_blocks_new_caps_and_freezes_existing_writes`
- 受入テスト `packages/backend/tests/test_quint_environment_offers.py::test_environment_offer_formal_policy`
- 受入テスト `tests/e2e/browser/test_chapter11_environment_policy.py::test_provider_saves_independent_environment_policy` / `environment-department-rule.png` / `environment-token-rule.png` / `environment-policy-saved.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 受入テスト `packages/backend/tests/test_credential_lifecycle.py::test_persistent_system_and_legacy_expiry`
- 受入テスト `packages/backend/tests/test_required_credentials.py::test_oauth_exchange_keeps_original_token_valid`
- 公開操作 `portal/GET /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 公開操作 `portal/POST /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 公開操作 `portal/PUT /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 公開操作 `portal/PATCH /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 公開操作 `portal/DELETE /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 公開操作 `portal/exchange_api_auth_token_post` → `packages/backend/tests/test_credential_lifecycle.py::test_persistent_system_and_legacy_expiry`
- 公開操作 `portal/issue_api_credentials_post` → `packages/backend/tests/test_credential_lifecycle.py::test_nested_token_lifetime`
- 公開操作 `portal/oauth_exchange_api_credentials__key_id__token_exchange_post` → `packages/backend/tests/test_required_credentials.py::test_oauth_exchange_keeps_original_token_valid`
- 公開操作 `portal/previewListingChange` → `packages/backend/tests/test_environment_offer_policy.py::test_token_rollout_blocks_new_caps_and_freezes_existing_writes`
- 公開操作 `portal/portal_token_api_credentials__key_id__token_post` → `packages/backend/tests/test_credential_lifecycle.py::test_nested_token_lifetime`""",
        rejected=r"""後から設定した長い上限で短い上限を上書きする方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：商品の「操作権限」でトークン上限を保存し、再読み込み後の現在地と短縮した期限を照合する。
- 2026-12-27 AC-02 規則変更なし：環境の設定を保存した後に「公開範囲」を開き、保存したトークンの期限を検証・本番の両方で確認する。
- 2026-12-26 AC-02 規則変更なし：環境別の上限設定は接続先と仕様の入力段階で確認する。

- 2026-12-23 規則変更なし：対象環境の上限30分と所属先の実効上限60分を同じ画面で照合し、別環境に適用しないことを確認する。

- 2026-12-23 AC-02 環境別の上限を既存設定に保存し、environmentoffers.environmentOfferTest と同じ対象環境での呼び出し検査、既存期限の最小値、別環境の不変を照合する。

- 2026-12-19 AC-01 規則変更なし：test_provider_shortens_token_lifetime で、商品と所属先の短い上限の表示、再読込後の設定、発行済みトークンに短縮後の上限を適用する説明を確認する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 シークレット更新後に旧世代による再試行が拒否されることを検査する。
- 2026-12-07 規則変更なし：test_operation_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="提供者は、下書きの接続を確認したとき、商品を公開できる.md",
        identifier="REQ-042",
        title="**提供者**は、**下書き**の接続を確認したとき、**商品**を公開できる",
        background=r"""**商品**には複数の操作がある。""",
        purpose=r"""利用者が接続可能なAPIを選び、申請前に用途と仕様を判断できるようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""管理者が定めた全段階の承認と接続確認の成功後にカタログへ掲載する。正規化したOpenAPI定義は内部参照のみ、500 KB以内とし、名称・説明・全操作を取り込む。""",
                (
                    Observation(
                        "Quint",
                        ("products.editTest",),
                        r"""文言変更と構造変更の後の公開状態・付与済みの権利を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_user_flow",
                            "test_failed_probe_keeps_draft",
                            "test_publication_transaction_can_retry_after_failure",
                            "test_cognito_browser",
                            "test_registration_validation",
                        ),
                        r"""接続確認の失敗とOpenAPI形式・サイズを検証し、公開中の書込みに失敗したときの全表の復元と再試行の成功を別々に確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""商品編集画面でOpenAPI 3.0・3.1・3.2のYAMLまたはJSONを選ぶと検証結果を表示する。正常なJSONは編集可能なYAMLに変換する。構文違反は行・列、スキーマ違反や未定義参照は該当箇所と理由を表示し、修正するまで保存できない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_check_definition_before_publication",
                            "test_chapter10_validated_definition",
                            "test_definition_preview",
                            "test_definition_invalid_upload_and_paste",
                        ),
                        r"""表示のみ：390・1440px幅の明暗両方で、ファイル選択から検証結果と変換済み本文を確認し、同じスキーマで公開操作に進む。ファイル選択の不備はアップロード欄、貼り付けの不備は貼り付け欄に表示し、YAML行列・未解決参照とサイズ超過を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""商品の登録・更新では、各操作のパス・クエリの入力と本文の各メディアタイプに、スキーマに適合する明示的な入力例を必要とする。入力がない操作はそのまま登録できる。例の不足や不適合を選択時と保存時に示し、既存の定義を保持する。入力形式にかかわらず保存先と再編集用の定義はYAMLに統一する。""",
                (
                    Observation(
                        "Quint",
                        ("definition.saveTest",),
                        r"""JSONとYAMLの登録・更新で入力例の検証結果と保存済み定義を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_request_body_examples", "test_definition_examples_keep_saved_yaml"),
                        r"""各版で本文の参照・名前付き入力例とスキーマ制約を照合する。提供者の画面は390・1280・1440px幅の明暗両方で、パスの例の不足・クエリと本文の型不適合を示し、保存が拒否された後も元の定義が残ること、JSONを修正して保存した後も公開申請されず、下書きのYAMLを再編集できることを確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_chapter10_definition.py::test_chapter10_validated_definition` / `validated-openapi-preview.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_product_offers.py::test_publication_transaction_can_retry_after_failure`　必須条件 `publication.approve` `release` `publish`
- 受入テスト `packages/backend/tests/test_quint_definition.py::test_definition_save`
- 公開操作 `portal/detail` → `packages/backend/tests/test_quint_definition.py::test_definition_save`
- 受入テスト `packages/backend/tests/test_definition_preview.py::test_request_body_examples`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_definition_invalid_upload_and_paste` / `invalid-definition-upload.png`　必須条件 `narrow-light` `narrow-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_definition_examples_keep_saved_yaml` / `invalid-request-example.png` / `saved-example-yaml.png`　必須条件 `narrow-light` `narrow-dark` `wide-light` `wide-dark` `standard-light` `standard-dark`
- 受入テスト `packages/backend/tests/test_definition_preview.py::test_detail_reads_both_storage_formats`
- 公開操作 `portal/detail` → `packages/backend/tests/test_definition_preview.py::test_detail_reads_both_storage_formats`

- 受入テスト `tests/e2e/browser/test_product_publication.py::test_check_definition_before_publication` / `definition-error.png`　必須条件 `narrow-light` `narrow-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_definition_preview.py::test_definition_preview`
- 公開操作 `portal/previewDefinition` → `packages/backend/tests/test_definition_preview.py::test_definition_preview`

- 受入テスト `tests/e2e/browser/test_portal.py::test_user_flow` / `01-published.png`
- 受入テスト `packages/backend/tests/test_integrations.py::test_failed_probe_keeps_draft`
- 受入テスト `tests/e2e/aws/test_portal.py::test_cognito_browser` / `01-published.png`
- 受入テスト `packages/backend/tests/test_catalog.py::test_registration_validation`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_product_history`""",
        rejected=r"""接続を確認せずに公開する方法は採用しない。

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：test_cognito_browser、test_user_flow で、公開後の商品を探す際に初期表示のカタログ検索欄に直接入力する。
- 2026-12-28 AC-01・AC-02・AC-03 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：登録の各段階から下書きまでの操作手順を更新し、公開前の検証を引き続き確認する。

- 2026-12-23 AC-01 規則変更なし：共通 UI 試験と Cognito の実ブラウザー試験で既存の公開判断を維持し、同じ商品仕様の操作を選び直して呼び出し結果を照合する。

- 2026-12-22 AC-02・AC-03 規則変更なし：検証用接続先と同一レスポンスの版・変換済みYAML・実操作・明示入力例を6表示で照合する。旧定義を保持し、未申請の新しい下書きだけを保存する。 操作の表示上限を超えた場合は全件数と表示範囲を示し、概要の表示失敗で正規の検証結果・保存仕様を変更しない。

- 2026-12-19 規則変更なし：共通の操作試験では、届いた利用申請で対象・段階・理由を確認してから承認する。要件の既存の判定と保存結果は変更しない。

- 2026-12-19 AC-02・AC-03 規則変更なし：明暗と幅ごとに保存先を分け、全条件で同じ必須画像名の証跡を照合する。

- 2026-12-21 AC-03 規則変更なし：第10編の下書き保存に1280pxの明暗を追加し、公開申請していない保存状態と再編集時の定義を確認する。
- 2026-12-20 AC-03 規則変更なし：test_definition_examples_keep_saved_yaml で公開済みではない保存応答と画面の成功表示を照合し、第10編の下書き保存を390・1440pxの明暗で記録する。
- 2026-12-19 AC-02 規則変更なし：test_check_definition_before_publication と test_definition_invalid_upload_and_paste で390・1440px幅の明暗ごとに定義の変換結果とエラー箇所を照合する。
- 2026-12-19 AC-03 規則変更なし：test_definition_examples_keep_saved_yaml で390・1440px幅の明暗ごとに例の不備、旧定義の保持、未申請の下書きの再編集を照合する。
- 2026-12-18 AC-02 規則変更なし：定義のエラーはファイル選択と貼り付けを区別し、上限超過・YAML行列・未定義参照を実ブラウザーで確認する。

- 2026-12-18 AC-03 規則変更なし：仕様を初回保存したときと入力例を修正して再保存したときに、どちらも公開申請されず下書きに留まることを画面で照合する。
- 2026-12-18 規則変更なし：通常とCognitoの共通公開導線で、確認を経た承認の後に公開・申請できることを照合する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-03 規則変更なし：登録済み定義が入力例の不備で失われず、修正・保存後はYAMLにそろうことを操作ガイドと画面で確認する。
- 2026-12-11 AC-01 規則変更なし：公開承認途中の部分確定と、同じ申請を再送しても掲載されない場合を別々の観測点で検出する。
- 2026-12-07 公開承認の審査・仕様版・掲載の各書込み後に障害を注入し、全表の変更が戻り、同じ承認を再送して一度だけ公開できることを検証する。

- 2026-12-02 保存前の確認に合わせ、接続先・承認条件の展開と編集内容の確認を通る受入手順に更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 公開申請の導入に合わせ、確認者と掲載条件を更新した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 申請中の改名で審査を閉じ、再申請後に公開できることを検査する。
- 2026-12-01 AC-01 規則変更なし：登録時の内部参照・サイズ制限を明記し、ファイル形式と画面での検証をAC-02に記載した。
- 2026-12-01 AC-03 実行欄で再利用できる入力例を必須にし、保存形式をYAMLに統一した。
- 2026-12-01 YAML保存への切り替えに先立ち、商品詳細が新旧形式の定義を読み出し、編集用YAMLを返せることを検査する。
- 2026-12-02 Cognitoの更新資格で開いた画面セッションを使い、既存の利用権と業務操作を検証する。
- 2026-12-02 定義の検証エラーから公開申請に進む試験で、必須のAPI名を指定する。
- 2026-12-03 権限判定をCedarの共通境界に移し、この要件の公開操作と受入結果を照合する。
- 2026-12-04 接続試験に失敗した下書きの検証先を提供者向けAPIに合わせた。
- 2026-12-05 AC-01 規則変更なし：サンプルAPIの環境直下で接続確認が成功し、307を受けた審査を復旧後に再試行できることを検証する。
- 2026-12-05 運用操作の対象・影響・理由を確定前に確認し、取消時は更新しないことを検証する。
- 2026-12-05 AC-01 規則変更なし：再公開時の署名付きHEADで307を受けたとき、同じ申請と旧版を保ち、復旧後に利用者が更新済みのスキーマを取得できることを検証する。
- 2026-12-07 規則変更なし：test_definition_save、test_product_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="提供者は、利用上限に達したとき、通知または利用停止を適用できる.md",
        identifier="REQ-043",
        title="**提供者**は、**利用上限**に達したとき、**通知**または利用停止を適用できる",
        background=r"""**利用上限**はAPI・プロジェクト・環境の組み合わせごとに設定する。""",
        purpose=r"""過剰な利用を知らせ、必要な場合だけ次の期間まで利用を抑えるため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""管理者と提供者が通知のみ、または通知と停止を選ぶ。UTCの固定区間で転送前に計数し、到達時に1回通知する。停止時は次の呼び出しから429を返し、期間変更時に再開する。設定変更時は件数をリセットする。""",
                (
                    Observation(
                        "Quint",
                        ("quota.notifyTest",),
                        r"""通知のみでは3件目も通り、停止への再設定後に件数をリセットする。""",
                    ),
                    Observation(
                        "Quint",
                        ("quota.thresholdTest",),
                        r"""上限到達時の一度の通知と、次期間の再開を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_alert_threshold_recovery",
                            "test_invalid_alert_threshold_does_not_call_api",
                        ),
                        r"""業務画面：しきい値の不足・非整数・範囲外は該当欄に示し、対象と期間を保持する。範囲内に直すと選んだ設定だけを保存する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_governance_console", "test_alert_window_and_access_logs"),
                        r"""並行呼び出し時の計数と通知のみの設定をDBで確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_method_quota_and_notice",),
                        r"""転送の5メソッドで利用枠・一回だけの通知・超過時の拒否を個別に観測する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""提供者は商品・環境単位で持続レートとバーストを設定できる。上流に届く前に全プロジェクトの予約を合算し、枠が尽きると429と再試行可能秒数を返す。プロジェクト別件数制限とも併用できる。""",
                (
                    Observation(
                        "Quint",
                        ("upstreamquota.sharedTest",),
                        r"""異なるプロジェクトがバーストを共有し、拒否後に時間が進むと再び予約できる。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""上限一覧は対象API・利用プロジェクト・環境と、サーバーが同じ時点で評価したUTC固定集計期間を表示する。通知と停止が有効でしきい値に達した個別上限にだけ、その上限が解除される予定時刻を示す。他の停止や共有枠が解除されるとは扱わない。本人の呼び出し履歴の詳細では、サーバーで原因を判別できた429についてプロジェクト別の期間上限と商品・環境の共有送信枠を区別する。監査スコープの詳細と既存のNDJSON出力では従来のコードを維持する。過去の429、上流からの429と予約競合をどちらかと推定しない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_alert_windows_share_server_observation",
                            "test_project_and_shared_limits_reserve_together",
                            "test_reservation_retry_preserves_limits",
                            "test_alert_period_and_history_reason",
                            "test_log_limit_kind_only_on_personal_429",
                            "test_alert_period_release_requires_an_enabled_reached_stop",
                        ),
                        r"""表示のみ：既存の許可、停止、HTTP応答を変えず、同じサーバー時点のUTC境界と点検時の件数、個別/共有の理由と未記録の区別を、合成の正規操作・狭幅と通常幅の明暗で照合する。同じ要求IDを使って、本人詳細だけに種別が出ることも確認する。狭幅で対象・件数・期間を横移動せず読める。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""同じ設定世代・UTC期間の通知到達と終端の実応答、対象ルール自身の429だけを所有者と管理者へ表示する。時刻境界と再設定で前の観測を持ち越さず、関連しない拒否と混同しない。""",
                (
                    Observation(
                        "Quint",
                        ("quotaobservations.quotaObservationTest",),
                        r"""業務上の許可と観測を固定例の操作列で確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_project_quota_observation_formal_replay",
                            "test_project_period_observation_follows_terminal_response_and_generation",
                            "test_provider_sees_real_quota_terminal_observations",
                            "test_alert_period_and_history_reason",
                        ),
                        r"""指定した操作と既存の挙動を同じ合成データの正規APIで照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_operation_effects.py::test_method_quota_and_notice`
- 受入テスト `packages/backend/tests/test_quint_quota_observations.py::test_project_quota_observation_formal_replay`
- 受入テスト `tests/e2e/browser/test_project_quota_observation.py::test_provider_sees_real_quota_terminal_observations` / `project-quota-observed.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_governance.py::test_project_period_observation_follows_terminal_response_and_generation`
- 受入テスト `packages/backend/tests/test_governance.py::test_alert_windows_share_server_observation`
- 公開操作 `portal/rules_api_alerts_get` → `packages/backend/tests/test_governance.py::test_alert_windows_share_server_observation`
- 公開操作 `portal/save_rule_api_alerts_put` → `packages/backend/tests/test_governance.py::test_alert_windows_share_server_observation`
- 受入テスト `packages/frontend/tests/test_required_people_governance.py::test_alert_period_release_requires_an_enabled_reached_stop`
- 受入テスト `packages/frontend/tests/test_access_log_detail.py::test_log_limit_kind_only_on_personal_429`
- 受入テスト `tests/e2e/browser/test_traffic_limits.py::test_alert_period_and_history_reason` / `alert-utc-stop.png` / `alert-utc-notify.png` / `alert-history-project-limit.png` / `alert-history-shared-limit.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_quint_upstream_quota.py::test_shared_traffic_history`
- 公開操作 `portal/configureTrafficLimit` → `packages/backend/tests/test_quint_upstream_quota.py::test_shared_traffic_history`
- 公開操作 `portal/trafficLimits` → `packages/backend/tests/test_quint_upstream_quota.py::test_shared_traffic_history`
- 受入テスト `packages/backend/tests/test_quint_upstream_quota.py::test_atomic_traffic_reservations`
- 受入テスト `packages/backend/tests/test_quint_upstream_quota.py::test_project_and_shared_limits_reserve_together`
- 公開操作 `portal/access_log_detail_api_access_logs_detail_get` → `packages/backend/tests/test_quint_upstream_quota.py::test_project_and_shared_limits_reserve_together`
- 公開操作 `portal/download_api_access_logs_download_get` → `packages/backend/tests/test_quint_upstream_quota.py::test_project_and_shared_limits_reserve_together`
- 受入テスト `packages/backend/tests/test_quint_upstream_quota.py::test_reservation_retry_preserves_limits`
- 受入テスト `tests/e2e/browser/test_traffic_limits.py::test_provider_changes_traffic_limits` / `shared-traffic-limit.png`

- 受入テスト `packages/frontend/tests/test_required_people_governance.py::test_invalid_alert_threshold_does_not_call_api`
- 受入テスト `tests/e2e/browser/test_traffic_limits.py::test_provider_sets_daily_project_limit_from_alert_form` / `daily-project-limit.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_traffic_limits.py::test_alert_threshold_recovery` / `alert-threshold-invalid.png` / `alert-threshold-saved.png`　必須条件 `mobile-light` `mobile-dark` `desktop-light` `desktop-dark`
- 受入テスト `tests/e2e/browser/test_portal.py::test_governance_console` / `alert.png`
- 受入テスト `packages/backend/tests/test_governance.py::test_alert_window_and_access_logs`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_threshold_history`""",
        rejected=r"""上限内の最後の1件を拒否する方法は採用しない。

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：test_governance_console の共通手順では、上限超過後にメトリクスの表示指標と業務操作履歴のIDを直接指定する。
- 2026-12-28 AC-01・AC-03・AC-04 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：利用件数のアラートを設定する共通テストで、通知の再作成前に受信一覧への復帰を確認する。
- 2026-12-26 AC-01 規則変更なし：提供者が利用量と通知条件を確認するテストで、権限別メニューから対象画面を開く。

- 2026-12-24 AC-03 規則変更なし：通知のみの動作ラベルの可視性と厳密な表示を確認し、同じ期間の通知のみの正規実行では個別停止の解除予定を表示しないことを試験する。

- 2026-12-24 AC-04 規則変更なし：通知のみの動作ラベルと実応答・通知到達・対象ルール自身の429の観測を別々に照合し、同じ設定世代で固有429を記録せず、所有者・管理者以外には観測を開示しないことを試験する。

- 2026-12-24 AC-04 規則変更なし：所有者・管理者の同一設定世代とUTC期間を維持したまま、終端状態と対象ルールの拒否の有無を既存一覧の一文で取得する。同じ通知と応答の試験に設定表を読むSQLが一回だけであることの検査を加える。

- 2026-12-23 規則変更なし：test_project_and_shared_limits_reserve_together で実際に上流へ転送した429に限り、登録時のOpenAPI info.version「1.0」と既存の公開版・承認根拠を照合する。転送前の429には追加せず、本人詳細・NDJSONの従来の一致条件も保持する。

- 2026-12-23 規則変更なし：監査向けの実行時仕様版の保持と共通監査記録の拡張後も、共有枠、個別上限、本人向け履歴の判定と権限を維持し、既存の実HTTPテストで照合する。

- 2026-12-23 規則変更なし：本番相当の合成素材では上限直前の件数だけを準備し、1,000件目の正規実行と次の実429、提供者限定の通知・解除予定を同じUTC日次条件で確認する。

- 2026-12-23 AC-04：同じ設定世代・UTC期間の通知到達と終端の実応答、対象ルール自身の429だけを所有者と管理者へ表示する。時刻境界と再設定で前の観測を持ち越さず、関連しない拒否と混同しない。

- 2026-12-23 規則変更なし：共通の test_governance_console の利用者削除を画面内の確定操作に合わせる。利用上限・通知・利用停止の条件と検証は維持する。

- 2026-12-21 AC-03 規則変更なし：上流まで転送した429と転送前の429を、監査詳細に記録した公開版・利用承認の有無でも照合する。上限の判定、本人詳細、エクスポートは変えない。

- 2026-12-20 AC-03 上限一覧にUTC集計期間と個別上限の解除予定を追加し、本人の履歴詳細だけに確定した429の種類を示す。監査の詳細・出力値、既存の上限、通知、429応答、予約、閲覧権限は変えない。

- 2026-12-22 AC-01 規則変更なし：test_provider_sets_daily_project_limit_from_alert_form で、提供者が本番の共有利用にUTCの日次1,000件の通知・停止を指定して保存し、同じ商品・所属・環境の設定だけが残ることを3画面幅の明暗で確認する。

- 2026-12-16 AC-01 規則変更なし：しきい値の入力誤りを項目直下に示し、設定を保つ。従来の上下限、通知と停止の規則は変えず、有効な値だけで保存されることを確認する。

- 2026-12-14 AC-02 規則変更なし：共有送信枠の誤解除を防ぐため、画面に確認を追加し、取消時は未送信、確定時は対象環境へ一度だけ送信することを検証する。枠の計算・権限は変えない。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-07 規則変更なし：test_governance_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 競合する予約の順序、通知のみの継続、設定変更後の件数を照合する。
- 2026-11-29 管理・通知・掲載終了をたどる受入試験で、HTTPステータスの結果区分と絞り込み後のログ保存を確認する。
- 2026-11-30 画面への入口を目的別に変更したため、共通ナビゲーションから対象機能へ移動して検証する。
- 2026-12-02 受入試験で必須表示を含むAPI名のラベルから編集中の商品を操作する。
- 2026-12-03 規則変更なし：共通の受入シナリオで、集計から開いたログの時刻を東京の端末表示と照合する。
- 2026-12-04 警報とアクセスログを各メニューに移し、検証先を更新した。
- 2026-12-04 受入テスト「governance_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 AC-02 複数プロジェクトからの短時間の集中を上流への転送前に制御する。
- 2026-12-05 共有の受入試験で、メトリクスが示した時間帯からログを開いて既存の業務手順を検証する。
- 2026-12-05 招待・通知・ルール設定を専用画面で開き、キャンセルから戻って同じ操作を完了できることを受入テストで確認する。
- 2026-12-05 受入テスト「governance_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_governance_console の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-07 規則変更なし：test_shared_traffic_history、test_threshold_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-01 規則変更なし：転送の5メソッドで利用枠・一回だけの通知・超過時の拒否を個別に観測する。""",
    ),
    RequirementSource(
        path="提供者は、利用条件で申請者の属性を指定したとき、利用申請を自動承認できる.md",
        identifier="REQ-044",
        title="**提供者**は、**利用条件**で申請者の属性を指定したとき、**利用申請**を**自動承認**できる",
        background=r"""**自動承認**は、同じ部署や役職からの申請に適用できる。条件に合う利用者から、同じ条件の申請が繰り返される。""",
        purpose=r"""明示した属性に該当する申請の待ち時間を減らすため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""申請者の部署または役職と提供者の指定条件を照合する。属性条件に一致しない申請は手動で判断する。""",
                (
                    Observation(
                        "Quint",
                        ("automatic.autoTest",),
                        r"""属性による自動承認と、自動経路でも規約同意を必要とすることを照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_provider_policy_console",
                            "test_delegation_search_and_personal_isolation",
                        ),
                        r"""役職・部署の実データと個人・プロジェクトの申請を照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_delegation_console.py::test_provider_policy_console` / `auto-approved.png`
- 受入テスト `packages/backend/tests/test_org_access.py::test_delegation_search_and_personal_isolation`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_automatic_decisions`""",
        rejected=r"""属性を確認せず一律に自動承認する方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：提供者が商品の「公開範囲」を開いて、属性を使った条件と委任先を確認する。
- 2026-12-26 AC-01 規則変更なし：test_provider_policy_console の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-07 規則変更なし：test_provider_policy_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 直前の申請が自動承認されても次の不一致の申請には引き継がないことを検査する。
- 2026-11-29 委任先の審査画面で承認・却下理由を入力し、確認後に却下する手順に合わせた。
- 2026-12-02 試験で委任先の却下に対する応答の成功と、その後の画面と権限を確かめる。
- 2026-12-04 受入テスト「provider_policy_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「provider_policy_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 確定ダイアログで選択された監査理由と、従来の操作経路を確認する。
- 2026-12-05 操作開始・判断前・完了の全画面を、役割・画面幅・コミットとともに受入テストで保存する。
- 2026-12-07 規則変更なし：test_automatic_decisions が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="提供者は、利用権を終了するとき、利用権を取り消すことができる.md",
        identifier="REQ-045",
        title="**提供者**は、**利用権**を終了するとき、**利用権**を取り消すことができる",
        background=r"""**利用権**には明示的な終了が必要になる。""",
        purpose=r"""承認の前提が失われた後にAPIが呼び出されることを防ぐため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""取り消し後は次の呼び出しから拒否し、接続先へ転送しない。""",
                (
                    Observation(
                        "実装検証",
                        ("test_managed_grant_revocation_confirmation",),
                        r"""提供者と担当リーダーが管理する同じ商品の利用権から、確認を経て選んだ一件だけが取消済みとなることを照合する。別環境と別担当の利用権は変わらない。呼び出しの拒否は既存試験で照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_chapter14_paired_shared_grant_revocation",),
                        r"""同一商品・本番環境の共有利用権を並べて対象を確認する。中止では両方を維持し、確定後は選んだ一件の状態・理由と次の呼び出しの拒否を照合する。隣のプロジェクトの状態や呼び出しは変わらない。""",
                    ),
                    Observation(
                        "Quint",
                        ("grants.lifecycleTest",),
                        r"""承認、掲載停止、権限取消の区別を実際の転送回数で照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_user_flow",),
                        r"""取消済みの権利を使用して上流が呼ばれないことを確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_managed_grant_revocation.py::test_managed_grant_revocation_confirmation` / `grant-confirm-before.png` / `grant-confirm-cancelled.png` / `grant-confirm-managed-after.png` / `grant-confirm-applicant-after.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark` `department-leader-mobile-light` `department-leader-wide-dark` `project-leader-mobile-dark` `project-leader-wide-light`
- 受入テスト `tests/e2e/browser/test_chapter14_shared_grants.py::test_chapter14_paired_shared_grant_revocation` / `grant-pair-selected.png` / `grant-pair-confirmation.png` / `grant-pair-revoked.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_portal.py::test_user_flow` / `08-revoked.png`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_grant_history`""",
        rejected=r"""発行済みの認証情報が失効するまで呼び出しを許す方法は採用しない。

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：test_user_flow の共通手順では、カタログを開いた直後の検索欄から対象商品を探す。
- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：権限の一覧から対象を選び、プロジェクト・環境・対象者を確認して取り消す。権限を切り替えても取消理由が混ざらないことを確認する。

- 2026-12-23 AC-01 規則変更なし：取消前に成功した同じ SKU 操作の実 HTTP 403 とリクエスト ID を検査し、業務操作履歴をその拒否の一件に限定して確認する。

- 2026-12-22 AC-01 規則変更なし：提供者が同じ商品・環境の共有利用権を比較し、選んだ一件の対象と影響を確定前に確認する。確定後は同じ画面の結果と実際の呼び出しを照合し、取消の条件や転送判定は変更しない。

- 2026-12-20 AC-01 規則変更なし：担当リーダーが確定した一件だけを取り消し、別環境と別担当の利用権が維持されることを既存の管理画面で照合する。

- 2026-12-19 AC-01 規則変更なし：取消後は選んだ利用権にだけ取消済みと理由を表示し、別の利用権は維持する。転送前の判定は変更しない。

- 2026-12-19 規則変更なし：共通の操作試験では、届いた利用申請で対象・段階・理由を確認してから承認する。要件の既存の判定と保存結果は変更しない。

- 2026-12-18 規則変更なし：共通の公開・利用導線で、公開承認の確認を通った後も既存の条件を照合する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-08 転送前の最終確認で確定済みの取消を反映するケースを追加する。

- 2026-12-07 規則変更なし：test_user_flow でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 商品・プロジェクト・環境と取消履歴を独立して照合する。
- 2026-12-05 運用操作の対象・影響・理由を確定前に確認し、取消時は更新しないことを検証する。
- 2026-12-07 規則変更なし：test_grant_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="提供者は、利用申請に複数の判断が必要なとき、承認順を設定できる.md",
        identifier="REQ-046",
        title="**提供者**は、**利用申請**に複数の判断が必要なとき、**承認順**を設定できる",
        background=r"""**承認順**を環境に合わせて設定する。""",
        purpose=r"""所属部署の確認を経てから提供者が本番利用を許可できるようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""**所属部署**または**上位部署**のリーダーから提供者に回す順序や、特定部署を含む個別の段階を選べる。すべての段階を経て利用権を付与する。""",
                (
                    Observation(
                        "Quint",
                        ("review.orderedTest",),
                        r"""部署承認の前後で承認担当と呼び出しの可否が変わる。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_ordered_review",
                            "test_three_environments_and_ordered_reviews",
                            "test_ordered_usage_journey",
                        ),
                        r"""カスタム段階の順序と判断者を実際の申請履歴に照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_provider_previews_unsaved_review",),
                        r"""未保存の利用審査に部署と環境を指定し、部署リーダーが最初、提供者が先行段階の完了待ちであることを確認する。試行では利用条件・公開審査の設定・申請件数を変えない。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_ordered_review` / `approved.png`
- 受入テスト `tests/e2e/browser/test_ordered_usage_journey.py::test_ordered_usage_journey` / `ordered-application-submitted.png` / `ordered-delegate-approved.png` / `ordered-approval-cancelled.png` / `ordered-provider-approved.png` / `ordered-usage-invoked.png` / `ordered-audit-execution.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_review_flow.py::test_provider_previews_unsaved_review` / `unsaved-ordered-access-review.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_product_offers.py::test_three_environments_and_ordered_reviews`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_ordered_history`""",
        rejected=r"""途中の承認だけで利用権を付与する方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：test_ordered_review で審査前に照合する利用目的を画面例と第09編に記録する。各段階の担当と最終承認まで利用できない条件は変えない。
- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：保存した経路から承認の進み具合を示し、複数の担当がいる場合にも順番と担当を確認できるようにした。

- 2026-12-21 AC-01 規則変更なし：利用者の申請、委任先と提供者の判断、承認済みの実行と監査を同じ申請で通し確認する。申請ID・承認の通信ID・実行IDを区別する。

- 2026-12-19 AC-01 規則変更なし：test_ordered_review の届いた申請から段階の承認を確定する前に、対象と理由の確認を経る。順序と判断者は変えない。

- 2026-12-19 AC-01 規則変更なし：test_provider_previews_unsaved_review で部署リーダーから提供者への順序を保存前に試し、利用条件と公開審査、申請件数が変わらないことを照合する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-07 規則変更なし：test_ordered_review でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 部署・提供者・申請者の審査順と役割を型で区別する。
- 2026-11-29 多段承認の各審査で対象商品の理由を入力し、順に承認できることを検証する。
- 2026-12-02 最終承認後の利用権を届いた申請から取り消し、呼び出しが拒否されることを追試する。
- 2026-12-03 規則変更なし：最終承認後の取消理由が空の場合と、確認画面で中止した場合に利用権が維持されることを確かめる。
- 2026-12-04 受入テスト「ordered_review」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「ordered_review」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 確定ダイアログで選択された監査理由と、従来の操作経路を確認する。
- 2026-12-07 規則変更なし：test_ordered_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="提供者は、利用申請を受けたとき、承認または却下を決定できる.md",
        identifier="REQ-047",
        title="**提供者**は、**利用申請**を受けたとき、**承認**または**却下**を決定できる",
        background=r"""**承認**には理由を伴う。""",
        purpose=r"""申請者が結果を理解し、必要に応じて目的や条件を見直せるようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""承認または**却下**の理由を記録し、申請者に表示する。最終承認で申請対象の利用権を付与し、古い判断の再送を拒否する。""",
                (
                    Observation(
                        "Quint",
                        ("review.orderedTest",),
                        r"""部署の承認に続いて提供者が承認するまで呼び出しを拒否する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_applicant_reads_both_decision_reasons", "test_user_flow", "test_reapply"),
                        r"""申請者の一覧で、環境ごとに記録された却下・承認の理由と状態を確認する。最終承認後の実行と、古い版の判断を再送した場合の競合応答を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""却下・取下げ・取消の後に再申請でき、重複した承認は拒否する。""",
                (
                    Observation(
                        "Quint",
                        ("grants.reapplyTest",),
                        r"""却下・取下げ・取消の後に再申請でき、重複した承認は拒否する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_user_flow", "test_reapply"),
                        r"""古い版への判断の再送と承認・却下理由の保存を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""提供者は担当商品の承認済み利用権を、プロジェクト・部署のリーダーは担当プロジェクト（配下を含む）に対する個人・共有の利用権と、担当組織に現在所属する人の個人専用利用権を管理画面で確認し、理由を付けて取り消せる。取消時に所属と版を再確認し、操作した人と対象を記録する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_managed_grant_revocation_confirmation",),
                        r"""提供者・担当部署リーダー・担当プロジェクトリーダーの取消確認で、商品・環境・利用対象・理由を照合する。中止は入力を保ち、確定は選んだ利用権だけを取り消す。本人の一覧に反映し、別担当の利用権は維持する。狭幅と通常幅の明暗で確認する。""",
                    ),
                    Observation(
                        "Quint",
                        ("portalaccess.manageGrantsTest",),
                        r"""担当する提供元または組織を持つリーダーが利用権管理画面を開ける。""",
                    ),
                    Observation(
                        "Quint",
                        ("grantmanagement.managedTest",),
                        r"""提供者、各リーダー、一般の所属者について一覧に含む範囲と取消結果を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_membership_removed_after_listing", "test_user_flow"),
                        r"""所属解除後の取消拒否と管理画面からの取消後の呼び出し拒否を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_grant_read_sets",),
                        r"""異なる人の個人利用権・共有利用権・別商品・別環境の保留を同居させ、提供者と担当リーダーの一覧と取消後に残る全行・公開列を確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_read_sets.py::test_grant_read_sets`
- 受入テスト `tests/e2e/browser/test_managed_grant_revocation.py::test_managed_grant_revocation_confirmation` / `grant-confirm-before.png` / `grant-confirm-cancelled.png` / `grant-confirm-managed-after.png` / `grant-confirm-applicant-after.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark` `department-leader-mobile-light` `department-leader-wide-dark` `project-leader-mobile-dark` `project-leader-wide-light`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_unit`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_integration`

- 受入テスト `tests/e2e/browser/test_portal.py::test_user_flow` / `05-approved.png`
- 受入テスト `tests/e2e/browser/test_reapply_shortcut.py::test_applicant_reads_both_decision_reasons` / `application-decision-reasons.png`
- 受入テスト `packages/backend/tests/test_catalog.py::test_reapply`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_grant_history`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_ordered_history`

- 受入テスト `packages/backend/tests/test_quint_grant_management.py::test_managed_grants`
- 公開操作 `portal/managedGrants` → `packages/backend/tests/test_quint_grant_management.py::test_managed_grants`
- 公開操作 `portal/decide` → `packages/backend/tests/test_quint_grant_management.py::test_managed_grants`
- 公開操作 `portal/decidePersonal` → `packages/backend/tests/test_quint_grant_management.py::test_managed_grants`
- 受入テスト `packages/backend/tests/test_quint_grant_management.py::test_membership_removed_after_listing`""",
        rejected=r"""申請内容が変わった後に古い判断で上書きする方法は採用しない。

### 変更履歴

- 2026-12-29 AC-01・AC-02・AC-03 規則変更なし：test_user_flow の共通手順では、カタログを開いた直後の検索欄から対象商品を探す。
- 2026-12-28 AC-03 規則変更なし：共通の認可モデルにログイン後の動画取得を追加した。portalaccess.manageGrantsTest で従来の操作権限を照合する。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：届いた申請とタスクの切り替えから同じ申請を判断する。承認後の利用権を選ぶ際は環境と対象者を照合する。

- 2026-12-23 規則変更なし：提供元への明示共有問い合わせの2画面と7操作を共有認可モデル portalaccess に登録する。管理者のみ割当を行い、他の既存経路の許可範囲は変更しない。

- 2026-12-23 AC-01・AC-02・AC-03 規則変更なし：共通試験の却下・再申請・承認・取消は維持し、判断の前後で同じ商品仕様と呼び出し先を照合する。

- 2026-12-21 規則変更なし：共有の portalaccess に組織集計と移管・廃止の管理者専用の読み取りを登録し、この要件で扱う従来の許可範囲は変えない。

- 2026-12-21 規則変更なし：共有の portalaccess に停止理由の専用監査入口を登録し、この要件の許可範囲は維持する。

- 2026-12-20 規則変更なし：共通認可の経路一覧に本人の有効な利用権を集計する読み取りAPIを登録する。既存の許可条件は変えない。

- 2026-12-20 AC-03 規則変更なし：担当部署と担当プロジェクトのリーダーが、本人の通常ログインで担当する行だけを表示し、取消確認を中止または確定できることを照合する。

- 2026-12-19 AC-03 規則変更なし：利用権の管理の確認で、商品・環境に加えて個人またはプロジェクト全体を示す。確認を中止すると理由を保ち、送信しない。

- 2026-12-19 規則変更なし：共通の操作試験では、届いた利用申請で対象・段階・理由を確認してから承認する。要件の既存の判定と保存結果は変更しない。

- 2026-12-18 規則変更なし：共通のタスク導線で、公開審査の確認を操作に加え、承認後に操作欄が閉じることを照合する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01 規則変更なし：承認理由と却下理由が申請者本人の画面に表示されることを操作ガイドと照合する。

- 2026-12-09 規則変更なし：利用権の状態遷移をドメイン層で判定するため、承認と取消の権限・結果を照合する。

- 2026-12-08 承認・却下の操作列と同じ利用権モデルに、承認後の転送前取消を追加する。

- 2026-12-07 規則変更なし：test_user_flow でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 商品・プロジェクト・環境と取消履歴を独立して照合する。部署・提供者・申請者の審査順と役割を型で区別する。
- 2026-12-02 担当組織で個人・共有の利用権を停止できるようにし、一覧と取消に同じ管理範囲を適用する。
- 2026-12-04 AC-03 認可の要件から生成した同じ判定を単体と結合で再生する。
- 2026-12-05 月間p95の取得を認証済み利用者の経路に追加し、共有する認可モデルの portalaccess.manageGrantsTest で権限境界を照合する。
- 2026-12-05 商品の共有送信枠の参照・設定を提供元の経路に追加し、portalaccess.manageGrantsTest の許可範囲を照合する。
- 2026-12-05 作成専用画面に対応する認可対象を追加し、既存の利用者と管理者の権限で検証する。
- 2026-12-05 運用操作の対象・影響・理由を確定前に確認し、取消時は更新しないことを検証する。
- 2026-12-05 共有する認可モデルにチャットと管理対象者の詳細を追加し、この要件の許可範囲を再確認した。
- 2026-12-05 旧版の提供終了操作を提供者の担当範囲に追加し、対象環境・終了日時・移行先の入力を形式モデルで確認する。
- 2026-12-07 規則変更なし：test_grant_history、test_managed_grants、test_ordered_history、test_portal_permissions_integration、test_portal_permissions_unit が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-03 規則変更なし：共有する権限判定の応答コードの検査式に識別子を付け、公開審査の判定の取り違えを区別する。
- 2026-12-27 AC-03 規則変更なし：異なる人の個人利用権・共有利用権・別商品・別環境の保留を同居させ、提供者と担当リーダーの一覧と取消後に残る全行・公開列を確認する。""",
    ),
    RequirementSource(
        path="提供者は、利用者の実行範囲を制限するとき、API操作を指定できる.md",
        identifier="REQ-048",
        title="**提供者**は、**利用者**の実行範囲を制限するとき、**API操作**を指定できる",
        background=r"""同じAPIでも参照と更新で許可する利用者が異なる。""",
        purpose=r"""商品単位の承認より細かく、利用者ごとの操作を制御するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""提供者が利用者ごとにメソッドとパスを選ぶ。全解除で全操作を停止し、個別設定を解除すれば承認済みの範囲を継承する。""",
                (
                    Observation(
                        "Quint",
                        ("credentials.operationsTest",),
                        r"""利用者と認証情報の両方が許可した操作だけを実行する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_person_operation_console",
                            "test_subscriber_operation_policy_is_scoped_and_resettable",
                        ),
                        r"""全操作を外した状態と個別設定がなく承認範囲を継承する状態を、390px・通常幅の明暗の画面で再読込後も区別する。アプリの設定は変えない。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""対象の商品版・提供環境・承認済み共有利用プロジェクト・本人の組み合わせで、既存の実効操作に追加制限を設定できる。追加制限は権限を増やさず、空の選択では対象に何も許可しない。解除後は既存の全体制限を保つ。二つの呼び出し経路で制限を同じように判定し、互換版を確認できるまでは新しい条件を保存しない。""",
                (
                    Observation(
                        "Quint",
                        ("scopedoperations.scopedOperationTest",),
                        r"""業務上の許可と観測を固定例の操作列で確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_scoped_operation_formal_replay",
                            "test_scoped_operation_rule_intersects_without_changing_shared_grants_or_keys",
                            "test_scoped_operation_keeps_legacy_global_values_and_guards_writes",
                            "test_scoped_operation_persisted_lifecycle",
                            "test_provider_restricts_one_shared_project_operation",
                        ),
                        r"""指定した操作と既存の挙動を同じ合成データの正規APIで照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_quint_scoped_operations.py::test_scoped_operation_formal_replay`
- 受入テスト `tests/e2e/browser/test_scoped_operation_policy.py::test_provider_restricts_one_shared_project_operation` / `scoped-project-selected.png` / `scoped-one-operation-removed.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_operation_policy.py::test_scoped_operation_keeps_legacy_global_values_and_guards_writes`
- 受入テスト `packages/backend/tests/test_operation_policy.py::test_scoped_operation_persisted_lifecycle`
- 受入テスト `tests/e2e/browser/test_operation_console.py::test_person_operation_console` / `selected.png` / `individual-zero-390-light.png` / `approval-inherited-390-light.png` / `individual-zero-390-dark.png` / `approval-inherited-390-dark.png` / `individual-zero-1440-light.png` / `approval-inherited-1440-light.png` / `individual-zero-1440-dark.png` / `approval-inherited-1440-dark.png`
- 受入テスト `packages/backend/tests/test_operation_policy.py::test_subscriber_operation_policy_is_scoped_and_resettable`
- 受入テスト `packages/backend/tests/test_operation_policy.py::test_scoped_operation_rule_intersects_without_changing_shared_grants_or_keys`
- 公開操作 `portal/set_operations_api_apis__key__operation_policy_put` → `packages/backend/tests/test_operation_policy.py::test_subscriber_operation_policy_is_scoped_and_resettable`
- 公開操作 `portal/get_operations_api_apis__key__operation_policy_get` → `packages/backend/tests/test_operation_policy.py::test_subscriber_operation_policy_is_scoped_and_resettable`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_operation_policy`""",
        rejected=r"""本人を識別できない共有キーで個別の制限を回避する方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：対象商品の「操作権限」で個人とプロジェクトの操作制限を設定する手順を確認する。
- 2026-12-26 AC-01 規則変更なし：test_person_operation_console の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-23 規則変更なし：承認済みの同じ商品の本番共有利用先2件を並べ、本人の3操作のうち1操作を外して保存しても、ほかの2操作と別共有利用先が使えることを実行して確認する。

- 2026-12-23 AC-02 規則変更なし：承認済みの同じ対象に対する操作の登録・参照・変更・解除を、実HTTPと確定した範囲別操作の行で照合する。

- 2026-12-23 AC-02：対象の商品版・提供環境・承認済み共有利用プロジェクト・本人の組み合わせで、既存の実効操作に追加制限を設定できる。追加制限は権限を増やさず、空の選択では対象に何も許可しない。解除後は既存の全体制限を保つ。二つの呼び出し経路で制限を同じように判定し、互換版を確認できるまでは新しい条件を保存しない。

- 2026-12-22 規則変更なし：許可された操作のみを明示的に開いて実行する。隔離HTTPS試験に合成在庫GETの受け口を追加しても、この操作別の許可範囲と拒否は変わらない。

- 2026-12-19 AC-01 規則変更なし：個別設定が0件の状態と承認範囲の継承を、390px・通常幅の明暗で再読込後も区別する。個別設定の解除で認証情報側の設定は変えない。

- 2026-12-14 AC-01 規則変更なし：test_person_operation_console で、提供者の操作指定と本人の権限を照合する既存試験を維持し、390pxではアプリの設定を横移動なしで確認する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-13 AC-01 規則変更なし：test_person_operation_console で本人の操作権限をすべて外した後も、アプリの設定は一覧で別に確認できることを検証する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-09 規則変更なし：名簿の取得方法を共通化し、利用者別の操作範囲を照合する。

- 2026-12-07 規則変更なし：test_person_operation_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 シークレット更新後に旧世代による再試行が拒否されることを検査する。
- 2026-12-03 権限判定をCedarの共通境界に移し、この要件の公開操作と受入結果を照合する。
- 2026-12-03 ブラウザーの初期読込を待ってから、画面の表示と操作範囲を検証する。
- 2026-12-04 受入テスト「person_operation_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「person_operation_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_person_operation_console の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-07 規則変更なし：test_operation_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="提供者は、商品の公開を申請したとき、承認の進捗を確認できる.md",
        identifier="REQ-049",
        title="**提供者**は、**商品**の公開を申請したとき、**承認の進捗**を確認できる",
        background=r"""**承認の進捗**を商品ごとに示す。初回公開と更新後の再公開では、提供者が商品を申請してから、決められた順番で承認を受ける。

関連するもう一方の業務は[承認の進捗](../index.md#req-030)を参照する。""",
        purpose=r"""提供者が審査待ちの商品を見分け、次に誰の判断が必要か確認するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""提供一覧に審査待ちと現在の担当を表示する。商品詳細には提出時の承認順と現在の段階番号を表示し、承認済み・承認待ち・未到達を区別する。却下と取り下げの後は、次に申請するときの承認順を示す。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_owner_sees_publication_progress",
                            "test_provider_sees_next_review_after_termination",
                            "test_owner_reads_future_graph_after_closed_review",
                        ),
                        r"""表示のみ：順番を指定した公開審査について、提供一覧の担当、提出時の順序と進捗、取下げ・却下後に次回適用される最新の承認順を確認する。390pxと通常幅の明暗で、同じ申請を提供一覧の対象環境から商品詳細の仕様版と並列段階へたどり、取下げ後の次回経路と区別する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_chapter12_submits_selected_draft",),
                        r"""表示のみ：390・1280・1440pxの明暗で、提供一覧から選んだ同じ検証用商品について、先行する並列審査2件の承認後に公開責任者だけが承認待ちとなること、公開後の提供一覧と同じ商品の変更履歴で公開版とOpenAPI規格の版を確認できることを照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""分岐や並列のある公開申請が却下または取り下げで終了した後、提供者の商品詳細に、次回の申請で適用する承認経路の先行段階と分岐条件を表示する。審査中の申請では、設定が更新されても提出時の経路の進捗を維持する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_owner_can_see_next_graph_publication",
                            "test_next_publication_flow_renders_graph",
                            "test_owner_reads_future_graph_after_closed_review",
                        ),
                        r"""表示のみ：審査状態や承認判定は変えず、提出済みの経路と次回の経路を分けて、却下と取り下げの両方で先行段階と条件をAPI・実画面から確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_chapter12_draft_publication.py::test_chapter12_submits_selected_draft` / `saved-draft-publication-preview.png` / `publication-parallel-final-waiting.png` / `publication-provider-release.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/frontend/tests/test_required_product_views.py::test_owner_sees_publication_progress`
- 受入テスト `packages/frontend/tests/test_required_product_views.py::test_provider_inventory_distinguishes_listing_status`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_publish_and_apply_from_product_page` / `review-progress.png`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_provider_sees_next_review_after_termination` / `withdrawn-next-order.png` / `rejected-next-order.png`
- 受入テスト `packages/backend/tests/test_quint_publication.py::test_publication_rejection_and_edits`
- 受入テスト `packages/backend/tests/test_quint_publication.py::test_owner_can_see_next_graph_publication`
- 受入テスト `packages/frontend/tests/test_review_flow_editor.py::test_next_publication_flow_renders_graph`
- 受入テスト `tests/e2e/browser/test_review_flow.py::test_owner_reads_future_graph_after_closed_review` / `graph-next-withdrawn.png` / `graph-next-rejected.png` / `publication-progress-inventory.png` / `publication-progress-parallel.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 公開操作 `portal/detail` → `packages/backend/tests/test_quint_publication.py::test_owner_can_see_next_graph_publication`

### 変更履歴
- 2026-12-23 AC-01 規則変更なし：第12編で提供者が同じ検証用商品の審査と公開を追い、先行2段階の承認済みと公開責任者の承認待ち、提供一覧で公開中になった商品に結び付く最初の公開版を幅3種類の明暗で照合する。

- 2026-12-22 AC-01・02 規則変更なし：test_chapter12_submits_selected_draft で提供一覧から選んだ保存済み下書きの対象環境・仕様版・次の承認経路を確定前に照合する。同じ商品への申請を一回だけ送信し、既存の提出時ルールで審査待ちになることを確認する。

- 2026-12-19 AC-01 規則変更なし：test_owner_reads_future_graph_after_closed_review で提供一覧の対象環境から同じ商品の仕様版と提出時の並列進捗を確認する。
- 2026-12-19 AC-02 規則変更なし：同じ商品を画面から取り下げた後に仕様版を維持し、次回の経路を進行中の経路と区別する。
- 2026-12-18 AC-01 規則変更なし：関連する受入テストで、タスクボードの承認前確認を経て既存の審査・保存・表示の結果を照合する。""",
        rejected=r"""申請後に変更された承認順で進捗を表示する案は、実際の担当と一致しないため採用しない。

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：test_publish_and_apply_from_product_page で、公開審査の進捗を確認した後、利用者が一覧から直接タグを指定し、条件を解除できることを確認する。
- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：商品ページから本番を申請する共通試験で、撮影時に自動承認後の対象と「利用中」の行を対応付ける。
- 2026-12-27 AC-01 規則変更なし：公開申請の進捗から掲載までを追い、初回の版を「変更履歴」で確認する。
- 2026-12-26 AC-01 規則変更なし：登録の最終段階から公開を申請し、対象の下書きと審査結果を照合する。

- 2026-12-14 規則変更なし：test_publish_and_apply_from_product_page の申請前の仕様確認を第04編の撮影と共通化し、応答仕様と実行不可の検査を維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01 規則変更なし：再申請後に新しい順序の最初を示すことを既存の進捗画面試験に追加する。

- 2026-12-11 AC-02 却下・取り下げ後に次回の分岐と並列の承認経路を確認できるようにし、申請中の経路とは区別する。

- 2026-12-11 AC-01 規則変更なし：順番を指定した審査中に設定を変更しても提出時の順序が維持され、取り下げ・却下後には次回の順序を確認できることをブラウザーで追試する。却下後は再読込が終わってから表示を照合する。

- 2026-12-07 規則変更なし：test_publish_and_apply_from_product_page でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-02 保存前の確認に合わせ、接続先・承認条件の展開と編集内容の確認を通る受入手順に更新した。

- 2026-11-28 公開と再公開の審査待ちを提供者が一覧と詳細で追えるようにした。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 商品登録から公開・利用申請に進む受入試験で、必須を明示したAPI識別名の入力欄を指定する。
- 2026-12-02 商品公開の受入テストでは、定義ファイルのタイトルが必須のAPI名欄に反映されたことを確認して公開申請する。
- 2026-12-02 商品登録から公開・利用申請までの試験で、必須のAPI名を入力し候補から商品タグを選ぶ。
- 2026-12-02 商品登録時にタグの自動入力と取り消しを行っても、公開から利用申請まで進めることを受入テストで確認する。
- 2026-12-04 受入テスト「publish_and_apply_from_product_page」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「publish_and_apply_from_product_page」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_publish_and_apply_from_product_page の開始画面・操作先を更新し、従来の業務結果も照合する。""",
    ),
    RequirementSource(
        path="提供者は、商品の内容が変わったとき、掲載内容を変更できる.md",
        identifier="REQ-050",
        title="**提供者**は、**商品**の内容が変わったとき、**掲載内容**を変更できる",
        background=r"""**掲載内容**には、説明の修正と実行契約の変更がある。""",
        purpose=r"""説明の修正で利用を中断せず、接続先や仕様の変更時にはあらためて同意を得るため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""名称・説明の編集では利用権を引き継ぐ。OpenAPI・接続先・ベースパスを変えた場合は下書きに戻し、承認待ちを終了して利用権を取り消す。保存済み商品の提供元で判定し、他の提供元による編集を拒否する。""",
                (
                    Observation(
                        "Quint",
                        ("portalaccess.assetOwnerTest",),
                        r"""保存済み商品の提供元で判定し、他の提供元による編集を拒否する。""",
                    ),
                    Observation(
                        "Quint",
                        ("products.editTest",),
                        r"""文言変更では承認済みの利用権を保持し、構造変更では取り消す。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_name_edit_preserves_listing_and_requests",
                            "test_provider_reviews_impact_before_saving",
                        ),
                        r"""名前と説明だけを保存したときは掲載・利用中・申請中が維持される。仕様を保存した別試験では掲載と利用権・申請の終了を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""構造変更で承認待ちの利用申請を終了する。""",
                (
                    Observation(
                        "Quint",
                        ("products.pendingEditTest",),
                        r"""構造変更で承認待ちの利用申請を終了する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_governance_console", "test_listing_revisions"),
                        r"""版や利用条件変更後のDBの権利と公開状態を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""提供者は保存前に編集案で終了する環境ごとの利用権・審査中の申請数、OpenAPIの差分、削除操作と必須入力の追加を確認できる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_preview_listing_change",
                            "test_provider_reviews_impact_before_saving",
                            "test_chapter13_prepares_successor_without_overwrite",
                        ),
                        r"""表示のみ：編集画面で環境別の終了件数、追加・削除・変更の操作、必須入力の追加、参照先の応答モデルの型変更を確認し、取消と保存が公開版・申請に与える実際の結果を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""提供者は変更前プレビューで、型・列挙値による入力の制限、成功応答・必須応答項目の保証終了を操作・項目・理由別に確認できる。内部参照を解決し、自動判定できない項目には要確認と表示する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_schema_contract_direction", "test_release_history"),
                        r"""表示のみ：同じ変更を入力と応答で逆方向に比較し、APIが返した警告を提供者画面で照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_preflight.py::test_schema_contract_direction`

- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_unit`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_integration`

- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_release_history` / `change-impact.png`

- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_provider_reviews_impact_before_saving` / `environment-impact.png`
- 受入テスト `tests/e2e/browser/test_chapter13_no_overwrite.py::test_chapter13_prepares_successor_without_overwrite` / `version-impact-without-overwrite.png` / `successor-prepared-without-overwrite.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_listing_metadata_edit.py::test_name_edit_preserves_listing_and_requests` / `edited-name-stays-published.png` / `listing-edit-existing-rights.png`
- 受入テスト `packages/backend/tests/test_preflight.py::test_preview_listing_change`
- 公開操作 `portal/previewListingChange` → `packages/backend/tests/test_preflight.py::test_preview_listing_change`

- 受入テスト `tests/e2e/browser/test_portal.py::test_governance_console` / `renamed.png`
- 受入テスト `packages/backend/tests/test_governance.py::test_listing_revisions`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_product_history`""",
        rejected=r"""接続先を変えても以前の承認を引き継ぐ方法は採用しない。

### 変更履歴

- 2026-12-29 AC-02 規則変更なし：test_governance_console で、名称変更と削除の後、提供一覧で変更後の名称を直接検索し、0件でも入力と解除操作を表示する。
- 2026-12-28 AC-04 規則変更なし：test_release_history で、OpenAPI定義を変更した後、保存前の［変更の影響を確認］を画面例と動画に示す。
- 2026-12-28 AC-03 規則変更なし：test_chapter13_prepares_successor_without_overwrite で、旧版の変更を保存せずに新版登録へ進むリンクと、新版には別途利用申請が必要な案内を採取する。
- 2026-12-28 AC-01 規則変更なし：共通の認可モデルにログイン後の動画取得を追加した。portalaccess.assetOwnerTest で従来の操作権限を照合する。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-02 規則変更なし：変更通知の作成を一度取り消し、受信一覧に戻ってから同じ宛先への送信を検証する。
- 2026-12-27 AC-04 規則変更なし：商品の「変更履歴」で提供者が保存した版ごとの変更点を照合する。
- 2026-12-26 AC-01 規則変更なし：提供一覧から版を選び、公開中の版を保ったまま後継版の編集へ進む手順をそろえた。

- 2026-12-23 規則変更なし：提供元への明示共有問い合わせの2画面と7操作を共有認可モデル portalaccess に登録する。管理者のみ割当を行い、他の既存経路の許可範囲は変更しない。

- 2026-12-23 規則変更なし：共通の test_governance_console の利用者削除を画面内の確定操作に合わせる。商品更新の条件と検証は維持する。

- 2026-12-21 規則変更なし：共有の portalaccess に組織集計と移管・廃止の管理者専用の読み取りを登録し、この要件で扱う従来の許可範囲は変えない。

- 2026-12-21 規則変更なし：共有の portalaccess に停止理由の専用監査入口を登録し、この要件の許可範囲は維持する。

- 2026-12-20 規則変更なし：共通の test_governance_console で、同じ429の履歴がプロジェクト別の期間上限と表示されることを確認する。商品説明の更新と利用権の維持は変えない。

- 2026-12-20 規則変更なし：共通認可の経路一覧に本人の有効な利用権を集計する読み取りAPIを登録する。既存の許可条件は変えない。

- 2026-12-23 AC-03 規則変更なし：第13編4秒の検証環境で同じ版の影響件数と必須項目を確かめ、保存せず同じ商品の新版登録を開く。旧版・他商品・申請・既存呼び出しを維持する。

- 2026-12-19 AC-03 規則変更なし：test_provider_reviews_impact_before_saving で参照先の応答モデルの項目・型の変更を、保存前プレビューと確定確認で照合する。
- 2026-12-18 規則変更なし：版履歴を確認する試験で、公開承認の確定前に対象と理由を確認する操作を通る。
- 2026-12-14 AC-01 規則変更なし：保存が失敗した時点では版・掲載・利用権を変更せず、同じ内容の再送で一度だけ更新することを照合する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 AC-03 規則変更なし：編集中の説明と保存前の確認は、画面幅に応じてナビの表示が切り替わった後に同じ描画状態で配置を測る。
- 2026-12-12 AC-03 規則変更なし：環境別の終了件数と仕様差分を表示する位置を画面幅に合わせ、同じ取消・保存の条件を検証する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01 規則変更なし：商品名と説明だけを保存し、掲載と既存の利用・審査が続くことを実画面で照合する。
- 2026-12-11 AC-03 規則変更なし：編集案のOpenAPI差分、必須入力の追加、環境別の終了件数を保存前に表示し、その後の取消と確定を実画面で照合する。
- 2026-12-11 AC-04 規則変更なし：再公開後は商品詳細の再読込が終わってから掲載状態と変更履歴を照合する。
- 2026-12-07 規則変更なし：test_governance_console、test_release_history でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-02 保存前の確認に合わせ、接続先・承認条件の展開と編集内容の確認を通る受入手順に更新した。

- 2026-12-02 保存後の履歴と合計件数では、編集案がどの環境の利用者に影響するか判断できなかった。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 申請中の改名で審査を閉じ、再申請後に公開できることを検査する。
- 2026-11-29 管理・通知・掲載終了をたどる受入試験で、HTTPステータスの結果区分と絞り込み後のログ保存を確認する。
- 2026-11-30 画面への入口を目的別に変更したため、共通ナビゲーションから対象機能へ移動して検証する。
- 2026-12-02 受入試験で必須表示を含むAPI名のラベルから編集中の商品を操作する。
- 2026-12-02 仕様変更の保存から再公開までを提供者・承認者の画面から操作して追試する。
- 2026-12-03 規則変更なし：共通の受入シナリオで、集計から開いたログの時刻を東京の端末表示と照合する。仕様変更後の下書き保存と、再公開後に説明だけを変更した場合の保存メッセージを照合する。
- 2026-12-03 権限判定をCedarの共通境界に移し、この要件の公開操作と受入結果を照合する。
- 2026-12-04 AC-01 認可の要件から生成した同じ判定を単体と結合で再生する。
- 2026-12-04 受入テスト「governance_console」、「release_history」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 AC-04 規則変更なし：既存の変更前プレビューに呼び出し側で確認すべき入出力の差分を表示する。
- 2026-12-05 月間p95の取得を認証済み利用者の経路に追加し、共有する認可モデルの portalaccess.assetOwnerTest で権限境界を照合する。
- 2026-12-05 商品の共有送信枠の参照・設定を提供元の経路に追加し、portalaccess.assetOwnerTest の許可範囲を照合する。
- 2026-12-05 共有の受入試験で、メトリクスが示した時間帯からログを開いて既存の業務手順を検証する。
- 2026-12-05 作成専用画面に対応する認可対象を追加し、既存の利用者と管理者の権限で検証する。
- 2026-12-05 受入テスト「governance_console・release_history」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 共有する認可モデルにチャットと管理対象者の詳細を追加し、この要件の許可範囲を再確認した。
- 2026-12-05 旧版の提供終了操作を提供者の担当範囲に追加し、対象環境・終了日時・移行先の入力を形式モデルで確認する。
- 2026-12-07 規則変更なし：test_portal_permissions_integration、test_portal_permissions_unit、test_product_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-01 規則変更なし：共有する権限判定の応答コードの検査式に識別子を付け、公開審査の判定の取り違えを区別する。""",
    ),
    RequirementSource(
        path="提供者は、商品の利用対象を限定するとき、公開範囲を設定できる.md",
        identifier="REQ-051",
        title="**提供者**は、**商品**の利用対象を限定するとき、**公開範囲**を設定できる",
        background=r"""**公開範囲**は商品ごとに異なる。""",
        purpose=r"""対象外の商品名や仕様が検索結果を通じて伝わることを防ぐため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""部署を指定すると子孫部署も含む。検索・詳細表示・申請・呼び出しで同じ公開条件を確認する。""",
                (
                    Observation(
                        "Quint",
                        ("audience.visibilityTest",),
                        r"""提供元・所属・属性を区別してカタログの公開判定を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_delegation_search_and_personal_isolation",),
                        r"""組織階層・直接割当・検索結果・申請と実行を共通条件で照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_restricted_catalog_accepts_each_audience",),
                        r"""親部署を選んだとき、実画面で子部署の利用者が商品と利用申請への入口を開けることを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""名称を公開した任意属性の値も指定できる。プロジェクト・部署・任意属性のいずれかに該当すれば閲覧対象となる。任意属性はその値への直接所属で判断する。""",
                (
                    Observation(
                        "Quint",
                        ("audience.visibilityTest",),
                        r"""提供元・所属・属性を区別してカタログの公開判定を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_metadata_audience_and_transfer",),
                        r"""組織階層・直接割当・検索結果・申請と実行を共通条件で照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_restricted_catalog_accepts_each_audience",),
                        r"""部署・プロジェクト・任意属性の条件をそれぞれ一つだけ満たすと商品が表示され、どれも満たさないと検索候補に出ないことを確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_metadata_value_becomes_catalog_audience",),
                        r"""390pxと通常幅の明暗で、名称が非公開の属性を選択候補に表示せず、公開属性の選択だけでは自動承認の部署・役職設定が変更されないことを確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_delegation_console.py::test_provider_policy_console` / `policy.png`
- 受入テスト `tests/e2e/browser/test_restricted_catalog_audience.py::test_provider_preserves_parent_department_audience` / `saved-parent-department.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_restricted_catalog_audience.py::test_restricted_catalog_accepts_each_audience` / `catalog-matching-audience-1.png` / `catalog-matching-audience-2.png` / `catalog-matching-audience-3.png`
- 受入テスト `tests/e2e/browser/test_metadata_product_audience.py::test_metadata_value_becomes_catalog_audience` / `metadata-selected-for-product.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_org_access.py::test_delegation_search_and_personal_isolation`
- 公開操作 `portal/read_api_apis__key__policy_get` → `packages/backend/tests/test_org_access.py::test_delegation_search_and_personal_isolation`
- 受入テスト `packages/backend/tests/test_user_metadata.py::test_individual_metadata_visibility_keeps_siblings_and_rosters_separate`
- 公開操作 `portal/configure_api_apis__key__policy_put` → `packages/backend/tests/test_user_metadata.py::test_individual_metadata_visibility_keeps_siblings_and_rosters_separate`
- 受入テスト `packages/backend/tests/test_user_metadata.py::test_metadata_audience_and_transfer`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_audience_policy`
- 受入テスト `packages/backend/tests/test_required_metadata.py::test_public_metadata_restricts_catalog_to_direct_value_members`""",
        rejected=r"""詳細画面だけで閲覧を制限する方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：商品の「公開範囲」で属性値を選び、対象者だけに表示されることを照合する。
- 2026-12-26 AC-01 規則変更なし：test_provider_policy_console の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-24 AC-02 規則変更なし：提供者の公開条件で新たに選べる値を表示しない負例を、値ごとの公開条件を含む候補生成に合わせて照合する。既存観測点を維持する。

- 2026-12-23 規則変更なし：共通監査記録の拡張後も、商品の公開範囲の設定と利用権の境界を従来の実HTTPテストで照合する。

- 2026-12-23 規則変更なし：公開先候補では個別の値が全員に見える場合だけ、その値を新たに選べることを test_individual_metadata_visibility_keeps_siblings_and_rosters_separate で照合する。

- 2026-12-21 AC-01 規則変更なし：test_provider_preserves_parent_department_audience で、提供者が親部署だけを公開先に保存し、再読込した画面に親部署と子孫部署を含む説明が残ることを3画面幅の明暗で確認する。
- 2026-12-19 AC-02 規則変更なし：test_metadata_value_becomes_catalog_audience で非公開属性を候補に表示せず、公開範囲の変更と自動承認設定を分けることを照合する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01 規則変更なし：親部署を指定した後、子部署の利用者が商品を開けることを実画面で照合する。

- 2026-12-11 AC-02 規則変更なし：プロジェクトや任意属性の条件を一つだけ満たす利用者が商品を開けることを実画面で照合する。

- 2026-12-07 規則変更なし：test_provider_policy_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-25 #51 の任意属性による公開を提供者の要件にも反映した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 複数の公開条件を追加・解除した後の閲覧可否を検査する。
- 2026-11-29 委任先の審査画面で承認・却下理由を入力し、確認後に却下する手順に合わせた。
- 2026-12-02 試験で委任先の却下に対する応答の成功と、その後の画面と権限を確かめる。
- 2026-12-03 権限判定をCedarの共通境界に移し、この要件の公開操作と受入結果を照合する。
- 2026-12-04 受入テスト「provider_policy_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「provider_policy_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 確定ダイアログで選択された監査理由と、従来の操作経路を確認する。
- 2026-12-05 操作開始・判断前・完了の全画面を、役割・画面幅・コミットとともに受入テストで保存する。
- 2026-12-07 規則変更なし：test_audience_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="提供者は、商品の提供を終了するとき、商品を削除できる.md",
        identifier="REQ-052",
        title="**提供者**は、**商品**の提供を終了するとき、**商品**を削除できる",
        background=r"""提供終了後も、いつ誰がその商品を利用したかを調べる場合がある。""",
        purpose=r"""新規申請と既存利用の両方を終了し、調査に必要な履歴を残すため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""提供者は自身の提供する商品を削除できる。利用権を終了し、監査記録を保持する。""",
                (
                    Observation(
                        "Quint",
                        ("products.deleteTest",),
                        r"""商品削除後は非公開となり既存の利用権も終了する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_governance_console", "test_listing_revisions"),
                        r"""論理削除後の利用権終了と監査記録の保持を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""提供者が旧版を削除するときは対象版と全対象環境の影響を確認画面で示し、取消は送信を伴わない。削除成功後、同じ商品・提供者の唯一の指定後継版で該当環境が提供中である事実を再取得できた場合だけ後継へ進む。不明時は一覧に戻る。旧版の削除と監査保持を照合し、後継や別商品を変更しない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_provider_edits_description_and_schedules_successor",
                            "test_cancel_deletion_of_old_version",
                        ),
                        r"""表示のみ：削除確認・取消と実際の削除後の復帰先、旧版の記録保持を合成画面で確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_provider_inquiries.py::test_deleting_product_revokes_assigned_inquiry`
- 受入テスト `tests/e2e/browser/test_portal.py::test_governance_console` / `deleted.png`
- 受入テスト `tests/e2e/browser/test_version_migration.py::test_cancel_deletion_of_old_version` / `deletion-cancelled.png`
- 受入テスト `tests/e2e/browser/test_version_migration.py::test_provider_edits_description_and_schedules_successor` / `old-version-deleted.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_governance.py::test_listing_revisions`
- 公開操作 `portal/delete_api_apis__key__delete` → `packages/backend/tests/test_governance.py::test_listing_revisions`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_product_history`""",
        rejected=r"""商品とともに監査記録を消去する方法は採用しない。

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：test_governance_console で、名称変更と削除の後、提供一覧で変更後の名称を直接検索し、0件でも入力と解除操作を表示する。
- 2026-12-28 AC-02 規則変更なし：test_provider_edits_description_and_schedules_successor で、掲載の取下げボタンを押す前の表示を追加で採取し、新規受付の終了と既存の利用権を区別する。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：掲載終了も確認する共通テストで、通知の入力を取り消した後に受信一覧への復帰を確認する。
- 2026-12-26 AC-02 規則変更なし：test_provider_edits_description_and_schedules_successor の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-23 AC-02 規則変更なし：旧版の削除後に実際に指定後継版へ復帰し監査が残る画面を、全6条件で同じ名称の受入証跡に追加する。

- 2026-12-23 規則変更なし：商品削除に合わせて新しい提供元宛ての問い合わせの担当を解除する。利用者本人の受付は保持する。

- 2026-12-23 AC-02 追加：旧版削除の確認と実際の後継版への復帰を明示する。

- 2026-12-23 AC-01：画面内で旧版削除を確認し、中止と実行、後継版の再確認と監査保持を照合する。

- 2026-12-23 規則変更なし：共通の test_governance_console の利用者削除を画面内の確定操作に合わせる。提供終了条件と検証は維持する。

- 2026-12-20 規則変更なし：共通の test_governance_console で、同じ429の履歴がプロジェクト別の期間上限と表示されることを確認する。商品を削除する場合の既存条件は変えない。

- 2026-12-19 規則変更なし：削除の確認に対象のAPIと仕様の版、利用権と審査中の申請の終了、監査記録の保持を表示する。確認を取り消すと削除は送信されない。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-09 規則変更なし：提供終了時の利用権の状態遷移をドメイン層に分離したため、終了後の呼び出し拒否を照合する。

- 2026-12-07 規則変更なし：test_governance_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 申請中の改名で審査を閉じ、再申請後に公開できることを検査する。
- 2026-11-29 管理・通知・掲載終了をたどる受入試験で、HTTPステータスの結果区分と絞り込み後のログ保存を確認する。
- 2026-11-30 画面への入口を目的別に変更したため、共通ナビゲーションから対象機能へ移動して検証する。
- 2026-12-02 受入試験で必須表示を含むAPI名のラベルから編集中の商品を操作する。
- 2026-12-03 規則変更なし：共通の受入シナリオで、集計から開いたログの時刻を東京の端末表示と照合する。
- 2026-12-03 権限判定をCedarの共通境界に移し、この要件の公開操作と受入結果を照合する。
- 2026-12-04 受入テスト「governance_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 共有の受入試験で、メトリクスが示した時間帯からログを開いて既存の業務手順を検証する。
- 2026-12-05 招待・通知・ルール設定を専用画面で開き、キャンセルから戻って同じ操作を完了できることを受入テストで確認する。
- 2026-12-05 受入テスト「governance_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_governance_console の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-07 規則変更なし：test_product_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="提供者は、商品の新規受付を終えるとき、掲載を停止できる.md",
        identifier="REQ-053",
        title="**提供者**は、**商品**の新規受付を終えるとき、**掲載**を停止できる",
        background=r"""<!-- 形式モデル compositions/listing.qnt -->

**掲載**を終了しても、利用中のプロジェクトが残る場合がある。""",
        purpose=r"""既存の連携を継続しながら、新たな利用の受付を終了するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""掲載を取り下げた時点で新規の利用申請を止める。すでに付与した利用権は明示的に取り消すまで有効とする。""",
                (
                    Observation(
                        "Quint",
                        ("grants.closedTest",),
                        r"""掲載を終了した商品には新たに利用申請できない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_user_flow", "test_lifecycle"),
                        r"""提供者が掲載を取り下げると、利用者の開いたままの申請フォームでも新規申請は拒否される。カタログから消える一方、既存利用者は自分の申請から開いてHTTP 200で呼び出せる。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""掲載終了後も既存の承認済み利用権で呼び出せ、取消後は転送しない。""",
                (
                    Observation(
                        "Quint",
                        ("grants.lifecycleTest",),
                        r"""掲載終了後も既存の承認済み利用権で呼び出せ、取消後は転送しない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_user_flow", "test_lifecycle"),
                        r"""掲載停止後の新規申請と既存の利用権を別々に確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_portal.py::test_user_flow` / `07-unlisted.png`
- 受入テスト `packages/backend/tests/test_catalog.py::test_lifecycle`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_grant_history`""",
        rejected=r"""掲載停止と同時に既存の利用権を取り消す方法は採用しない。

### 変更履歴

- 2026-12-29 AC-01・AC-02 規則変更なし：test_user_flow の共通手順では、カタログを開いた直後の検索欄から対象商品を探す。
- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：test_user_flow の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-23 AC-01・AC-02 規則変更なし：掲載取下げ後に商品を開き直し、仕様で同じ在庫操作を展開して承認済みの認証情報で HTTP 200、利用権取消後に同じ操作で HTTP 403 を観測する。

- 2026-12-19 規則変更なし：共通の操作試験では、届いた利用申請で対象・段階・理由を確認してから承認する。要件の既存の判定と保存結果は変更しない。

- 2026-12-18 規則変更なし：共通の公開・利用導線で、公開審査が確認を経てから終わることを照合する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01 規則変更なし：掲載の取り下げは新規受付だけを終え、既存利用は続くことを操作ガイドと既存の実画面試験に対応付ける。

- 2026-12-08 掲載停止の規則と同じ利用権モデルに転送前取消の操作列を追加する。

- 2026-12-07 規則変更なし：test_user_flow でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 商品・プロジェクト・環境と取消履歴を独立して照合する。
- 2026-12-05 運用操作の対象・影響・理由を確定前に確認し、取消時は更新しないことを検証する。
- 2026-12-07 規則変更なし：test_grant_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="提供者は、商品を登録するとき、API識別名を指定できる.md",
        identifier="REQ-054",
        title="**提供者**は、**商品**を登録するとき、**API識別名**を指定できる",
        background=r"""<!-- 形式モデル recovery/specwrite.qnt -->

**API識別名**は、提供者が決める。""",
        purpose=r"""利用者がURLから呼び出し対象を判断し、設定ファイルや手順書に記載できるようにする。""",
        conditions=(
            Policy(
                "AC-01",
                r"""登録時に半角小文字の英字で始まる名前を指定する。数字とハイフンを含められ、全商品で一意とする。新規登録の入力中は形式の誤りを入力欄の近くに示し、商品名と識別名の表示例を更新する。登録済みの商品にも初回に限り設定でき、従来のUUID付きURLと承認済みの利用権はそのまま使える。""",
                (
                    Observation(
                        "Quint",
                        ("slug.reservedTest",),
                        r"""作成・改名・削除・再登録時の識別名の予約を検査する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_api_slug_is_unique_and_fixed",
                            "test_api_slug_openapi_matches_http",
                            "test_existing_api_keeps_grants_when_named",
                            "test_user_flow",
                        ),
                        r"""識別名の一意制約、使用文字、既存URLとの互換性をDB・HTTPで確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_product_identifier_retry",),
                        r"""三つの幅の明暗で、提供一覧から新規登録を開き、欄直下で形式の修正理由を読み、識別名を訂正して他の入力を保つ。訂正時は作成を送らず、重複の拒否と同じ提供者での再ログインを経て下書きを一件だけ保存し、既存商品を変えないことを確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_quint_governance.py::test_reserved_name_history`
- 受入テスト `packages/backend/tests/test_catalog.py::test_api_slug_is_unique_and_fixed`
- 受入テスト `packages/backend/tests/test_catalog.py::test_api_slug_openapi_matches_http`
- 公開操作 `portal/register` → `packages/backend/tests/test_catalog.py::test_api_slug_openapi_matches_http`
- 公開操作 `portal/edit_api_apis__key__put` → `packages/backend/tests/test_catalog.py::test_api_slug_openapi_matches_http`
- 公開操作 `portal/previewListingChange` → `packages/backend/tests/test_catalog.py::test_api_slug_openapi_matches_http`
- 受入テスト `packages/backend/tests/test_catalog.py::test_existing_api_keeps_grants_when_named`
- 受入テスト `tests/e2e/browser/test_portal.py::test_user_flow` / `06-invoked.png`
- 受入テスト `tests/e2e/browser/test_product_identifier_retry.py::test_product_identifier_retry` / `identifier-format.png` / `duplicate-identifier.png` / `identifier-resumed.png` / `identifier-fixed.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`""",
        rejected=r"""表示上の名称をURLに直接使うと、名称変更で呼び出し先が変わるため採用しない。

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：test_user_flow の共通手順では、カタログを開いた直後の検索欄から対象商品を探す。
- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：識別名の形式を基本情報の入力中にも検査し、誤りを訂正しても他の段階の入力を保持する。

- 2026-12-23 規則変更なし：共通監査記録の拡張後も、登録・編集での商品識別名と同じ公開操作の契約を従来の実HTTPテストで照合する。

- 2026-12-23 AC-01 規則変更なし：共通試験で登録した識別名と同じ呼び出し URL を検査し、同じ在庫操作を掲載取下げ後にも選び直す。

- 2026-12-23 AC-01 規則変更なし：第10編の欄直下の形式エラーと訂正を、一覧から開いた既存の登録画面で390・1280・1440pxの明暗で照合する。未送信と他の入力の保持、重複拒否、再ログイン、下書きの再取得と既存商品の不変を続けて確認する。

- 2026-12-19 規則変更なし：共通の操作試験では、届いた利用申請で対象・段階・理由を確認してから承認する。要件の既存の判定と保存結果は変更しない。

- 2026-12-18 規則変更なし：共通の新規登録導線で、登録後の公開審査は確認を通して確定する。
- 2026-12-18 AC-01 規則変更なし：test_product_identifier_retry で、形式違反を保存前に欄で案内し、再ログイン後も入力した説明が残ることを確認する。
- 2026-12-18 AC-01 規則変更なし：重複と再ログイン後の訂正・保存を明暗と二つの幅で確認する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-09 AC-01 規則変更なし：登録・編集の公開入力契約に既存のUUID衝突制約を反映し、HTTPと照合する。

- 2026-12-07 規則変更なし：test_user_flow でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-30 同じ提供元・識別名の登録を再送したとき、DB確定前に書いた同じ仕様を再利用する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 業務判定からHTTP応答への対応を実装再生で照合する。
- 2026-12-05 運用操作の対象・影響・理由を確定前に確認し、取消時は更新しないことを検証する。
- 2026-12-07 規則変更なし：test_reserved_name_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="提供者は、環境に応じて申請を受け付けるとき、利用条件を設定できる.md",
        identifier="REQ-055",
        title="**提供者**は、**環境**に応じて申請を受け付けるとき、**利用条件**を設定できる",
        background=r"""**利用条件**は本番と検証で異なる場合がある。""",
        purpose=r"""本番で必要な同意やテスト実施IDを確認してから承認に進むため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""環境ごとに説明、同意が必要な規約、必須項目と受理する値を指定する。自動承認にも同じ入力条件を適用する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_draft_keeps_settings_by_environment",),
                        r"""検証と本番で別の利用説明・規約・承認条件を下書きに保存し、再編集時に混同しないことを確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_application_consent_is_isolated_by_environment",),
                        r"""二つの環境を行き来しても同意を流用せず、選択した環境の規約本文・改訂版・回答だけを保存する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_environment_approval_modes",),
                        r"""390pxと通常幅の明暗で、自動承認と手動審査の両方で、選択環境の必須回答と規約への同意がそろうまで申請を送らず、そろえた後に選択環境の回答だけを保存する。""",
                    ),
                    Observation(
                        "Quint",
                        ("review.termsTest",),
                        r"""古い条件版、未同意、不正な追加回答による申請を拒否する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_publish_and_apply_from_product_page",
                            "test_apply_environment_requirements_before_auto_approval",
                            "test_provider_edits_sandbox_requirements",
                        ),
                        r"""環境別の設定・読み戻しを確認する。未入力と未同意では修正欄の直下に理由を表示して焦点を戻し、他の入力は保持する。不正な値を拒否し、条件を満たした申請だけを承認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""環境別の自動承認では規約への同意を要求し、商品共通の属性承認では条件の一致を要求する。""",
                (
                    Observation(
                        "Quint",
                        ("automatic.autoTest",),
                        r"""環境別の自動承認では規約への同意を要求し、商品共通の属性承認では条件の一致を要求する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_publish_and_apply_from_product_page",
                            "test_three_environments_and_ordered_reviews",
                            "test_provider_edits_sandbox_requirements",
                        ),
                        r"""申請フォームの必須項目・規約版と登録値の照合を実装で確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_environment_approval_modes",),
                        r"""商品共通の所属部署・役職に一致する利用者が、環境指定の自動承認・商品共通の属性承認では承認され、明示的な手動審査では承認待ちになることを、実画面と保存した申請で区別する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""提供者は商品内の環境ごとに、自動承認する申請者の直接所属の部署を指定できる。不一致の申請は選択した手動審査順に回し、手動審査が指定されていない場合は提供者が判断する。規約、版と必須回答は従来どおり先に確認し、旧形式の編集が新しい設定を省略したときはその環境の設定を保つ。""",
                (
                    Observation(
                        "Quint",
                        ("environmentoffers.environmentOfferTest",),
                        r"""同意を検査してから対象環境の部署条件を評価し、不一致の申請は手動審査に残す。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_environment_department_approval_preserves_consent_and_manual_route",
                            "test_environment_auto_department_survives_old_edit_and_tracks_transfer",
                            "test_environment_department_is_stored_with_safe_manual_fallback",
                            "test_provider_saves_independent_environment_policy",
                        ),
                        r"""同じ商品・利用者について検証では自動承認し、本番では部署→提供者の審査に回る。規約未同意や回答不足は書き込まず、他人からの設定と公開応答への部署情報の混入を防ぐ。部署移管後の参照と旧形式の値保持も照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_chapter11_environment_conditions.py::test_provider_edits_sandbox_requirements` / `sandbox-environment-requirements.png` / `sandbox-environment-fields.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_draft_keeps_settings_by_environment` / `environment-sandbox-before-save.png` / `environment-production-before-save.png` / `environment-sandbox-reopened.png` / `environment-production-reopened.png`　必須条件 `mobile-dark` `mobile-light` `wide-dark` `wide-light`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_publish_and_apply_from_product_page` / `terms.png`
- 受入テスト `tests/e2e/browser/test_application_summary.py::test_application_consent_is_isolated_by_environment` / `environment-consent-blocked.png` / `environment-consent-saved.png`　必須条件 `mobile-light` `mobile-dark` `desktop-light` `desktop-dark`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_apply_environment_requirements_before_auto_approval` / `missing-environment-answer.png` / `invalid-environment-answer.png` / `valid-environment-answer.png`
- 受入テスト `tests/e2e/browser/test_environment_approval_modes.py::test_environment_approval_modes` / `environment-sandbox-before.png` / `environment-sandbox-after.png` / `environment-production-before.png` / `environment-production-after.png` / `environment-staging-after.png`　必須条件 `mobile-light` `mobile-dark` `desktop-light` `desktop-dark`
- 受入テスト `packages/backend/tests/test_product_offers.py::test_three_environments_and_ordered_reviews`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_automatic_decisions`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_ordered_history`

- 受入テスト `packages/backend/tests/test_environment_offer_policy.py::test_environment_department_approval_preserves_consent_and_manual_route`
- 受入テスト `packages/backend/tests/test_environment_offer_policy.py::test_environment_auto_department_survives_old_edit_and_tracks_transfer`
- 受入テスト `packages/backend/tests/test_environment_offer_policy.py::test_environment_department_is_stored_with_safe_manual_fallback`
- 受入テスト `packages/backend/tests/test_quint_environment_offers.py::test_environment_offer_formal_policy`
- 受入テスト `tests/e2e/browser/test_chapter11_environment_policy.py::test_provider_saves_independent_environment_policy` / `environment-department-rule.png` / `environment-token-rule.png` / `environment-policy-saved.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 公開操作 `portal/apply` → `packages/backend/tests/test_environment_offer_policy.py::test_environment_department_approval_preserves_consent_and_manual_route`
- 公開操作 `portal/detail` → `packages/backend/tests/test_environment_offer_policy.py::test_environment_department_approval_preserves_consent_and_manual_route`
- 公開操作 `portal/register` → `packages/backend/tests/test_environment_offer_policy.py::test_environment_department_approval_preserves_consent_and_manual_route`
- 公開操作 `portal/edit_api_apis__key__put` → `tests/e2e/browser/test_chapter11_environment_policy.py::test_provider_saves_independent_environment_policy`

### 変更履歴

- 2026-12-29 AC-01・AC-02 規則変更なし：test_publish_and_apply_from_product_page で、公開審査の進捗を確認した後、利用者が一覧から直接タグを指定し、条件を解除できることを確認する。
- 2026-12-28 AC-01・AC-02 規則変更なし：test_publish_and_apply_from_product_page で、［提供するAPI］で［APIを登録］を待ち、利用申請の例は一覧のAPI名を選ぶ前に採取する。詳細でのレスポンス表示も引き続き照合する。
- 2026-12-28 AC-01・AC-02・AC-03 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：商品ページから本番を申請する共通試験で、撮影時に自動承認後の対象と「利用中」の行を対応付ける。
- 2026-12-27 AC-03 規則変更なし：提供者の「公開範囲」で環境別の利用設定を開き、部署の自動承認と手動審査の設定を照合する。
- 2026-12-27 AC-01 規則変更なし：下書きの委任先を「公開範囲」で確認し、編集画面に戻って環境ごとの承認方式を照合する。
- 2026-12-26 AC-01 規則変更なし：test_provider_edits_sandbox_requirements の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-23 規則変更なし：検証環境の部署自動承認、明示の手動フロー、同じ条件の保存結果を旧合成素材から独立して確認する。

- 2026-12-23 AC-03 環境別に部署一致で自動承認し、規約を通った不一致を手動審査へ渡す。environmentoffers.environmentOfferTest と既存の提供者設定の同じ値を照合する。

- 2026-12-19 AC-01・AC-02 規則変更なし：test_environment_approval_modes で環境別の同意・必須回答と環境指定の自動承認、明示的な手動審査、商品共通の属性承認を実画面で照合する。
- 2026-12-19 規則変更なし：商品全体の委任先を環境別の利用・承認条件とは別の画面で照合する。
- 2026-12-19 AC-01 規則変更なし：test_draft_keeps_settings_by_environment で環境別の下書きと再編集の設定を照合する。
- 2026-12-18 AC-01 規則変更なし：関連する受入テストで、タスクボードの承認前確認を経て既存の審査・保存・表示の結果を照合する。""",
        rejected=r"""自動承認の場合に規約や必須入力の確認を省く方法は採用しない。

### 変更履歴

- 2026-12-23 AC-01 規則変更なし：test_provider_edits_sandbox_requirements で選んだ検証環境の注意・規約・必須項目を保存し、本番に混ぜない。

- 2026-12-23 AC-02 規則変更なし：未確認の条件版・未回答・未同意を拒否し、条件を満たした検証環境のみ自動承認することを照合する。

- 2026-12-16 AC-01 規則変更なし：二つの環境に異なる規約がある場合、一方の同意が他方を満たさないことと選択した規約本文の保存を確認する。

- 2026-12-14 規則変更なし：test_publish_and_apply_from_product_page の申請前の仕様確認を第04編の撮影と共通化し、応答仕様と実行不可の検査を維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-13 AC-01 規則変更なし：必須欄と規約の不足は修正する欄に示して入力を保持し、連打でも申請が1件だけ登録されることを390pxで検査する。

- 2026-12-11 AC-01 規則変更なし：自動承認の申請画面で環境別の規約・必須入力・受理値を確認する。

- 2026-12-07 規則変更なし：test_publish_and_apply_from_product_page でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-02 保存前の確認に合わせ、接続先・承認条件の展開と編集内容の確認を通る受入手順に更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 直前の申請が自動承認されても次の不一致の申請には引き継がないことを検査する。部署・提供者・申請者の審査順と役割を型で区別する。
- 2026-11-29 商品登録から公開・利用申請に進む受入試験で、必須を明示したAPI識別名の入力欄を指定する。
- 2026-12-02 商品公開の受入テストでは、定義ファイルのタイトルが必須のAPI名欄に反映されたことを確認して公開申請する。
- 2026-12-02 商品登録から公開・利用申請までの試験で、必須のAPI名を入力し候補から商品タグを選ぶ。
- 2026-12-02 商品登録時にタグの自動入力と取り消しを行っても、公開から利用申請まで進めることを受入テストで確認する。
- 2026-12-04 受入テスト「publish_and_apply_from_product_page」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「publish_and_apply_from_product_page」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_publish_and_apply_from_product_page の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-07 規則変更なし：test_automatic_decisions、test_ordered_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="監査担当は、APIの利用経緯を調べるとき、業務監査とアクセスログを照合できる.md",
        identifier="REQ-056",
        title="**監査担当**は、**API**の利用経緯を調べるとき、**業務監査**と**アクセスログ**を照合できる",
        background=r"""**監査担当**は、公開・申請・判断と実行の記録を横断して調査する。""",
        purpose=r"""誰がいつどの商品をどの権限で呼び出したかを再現するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""**業務監査**と**アクセスログ**を**リクエストID**で結ぶ。提供元、主体、プロジェクト、環境、判断理由を追跡する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_approved_calls_reach_upstream",
                            "test_upstream_unavailable",
                            "test_audit_attribution_and_reason",
                        ),
                        r"""HTTP 502の業務監査とアクセスログを同じIDで照合する。監査担当の実画面で、成功した呼び出しの開始・終了から提供元・実行者・プロジェクト・環境を確認し、別IDで承認の対象と理由を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_audit_export_notice",),
                        r"""表示のみ：呼び出しの識別子と別の承認記録を区別し、保持していない公開版番号や審査との対応は推定しない。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""管理者と監査担当は、監査履歴で全体の呼び出しを確認できる。監査履歴の詳細表はページをスクロールして末尾まで読める。公開・申請・承認は業務操作履歴から照合する。管理者・監査担当・担当リーダーが監査画面を開ける。リーダーの記録は担当範囲に限る。""",
                (
                    Observation(
                        "Quint",
                        ("portalaccess.auditTest",),
                        r"""管理者・監査担当・担当リーダーが監査画面を開ける。リーダーの記録は担当範囲に限る。""",
                    ),
                    Observation(
                        "Quint",
                        ("audit.auditLogTest",),
                        r"""監査画面は役割と呼び出し時点の帰属を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_auditor_cross_checks_exports",),
                        r"""同じリクエストIDに属する実際のログと業務監査を突き合わせる。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""監査担当はPC幅とスマートフォン幅のどちらでも、ログイン後ホームから5操作以内で既知のリクエストIDのHTTPステータスと同じIDの開始・終了を照合できる。""",
                (
                    Observation(
                        "実装検証",
                        ("test_five_action_trace",),
                        r"""表示のみ：2件の呼び出しのうち選んだ1件の記録を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""監査履歴と業務操作履歴は狭い画面でも同じタブから切り替えられる。両方でリクエストIDを、監査履歴では期間を、業務操作履歴では操作を最初から指定できる。監査履歴の追加の絞り込みは「詳細条件」で実行する。表が画面下端を超える件数なら、結果表に使う画面高の割合は、幅320×高さ640pxで52%以上、390×844pxで62%以上、1366×572pxで65%以上、通常のPC画面で70%以上とする。狭い画面では表内で横に移動し、見出しと列を対応させる。""",
                (
                    Observation(
                        "実装検証",
                        ("test_audit_list_area",),
                        r"""表示のみ：監査担当で320px・390px幅と高低二種類のPC幅を計測する。明暗で検索条件と保存、狭幅の横移動、既知IDの検索と業務操作履歴の同IDへの遷移を確かめる。高さに余裕がある画面では共通の見出し上の余白を保つ。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""監査担当と管理者が取得した監査履歴の同じページからリクエストを選ぶと、広い画面では左にそのページの選択一覧、右に呼び出しの詳細を表示する。狭幅では詳細だけを表示する。監査履歴一覧への戻り先は検索条件・ページを保ち、最後に選んだ行へフォーカスを戻す。一覧を開いていない共有URLと担当範囲だけのリーダーには、従来どおり詳細だけを表示する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_audit_detail_keeps_paired_history",),
                        r"""表示のみ：監査担当が22件から絞り込み後の二ページ目を開き、390px・1440pxの明暗で同じリクエストの詳細、一覧復帰とフォーカス、別コンテキストの直接URLを確認する。広幅では取得済みの別の行に切り替え、一覧の追加取得がないことを確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_audit_list_retries_return",),
                        r"""表示のみ：二ページ目へ戻るときにHTTP 503なら、同じ検索条件と位置に再試行し、選んだリクエストへ戻る。HTTP 200で記録がなければ一覧の見出しへ戻り、別の行を選ばない。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_audit_pair_uses_only_the_selected_page",
                            "test_audit_pair_ignores_old_detail_and_replaced_list",
                        ),
                        r"""表示のみ：監査担当と管理者、担当範囲だけのリーダー、別利用者の取得結果、直接URL、ページ外の選択を区別し、詳細一件の既存読込を保つ。別の行や戻った直後の遅い応答、別の検索結果が詳細の組合せを上書きしないことも確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-06",
                r"""新規の転送は確定時の公開仕様と、実際に利用を許可した承認根拠を、根拠を確認できる場合に限り記録する。人による最終承認は別の監査IDで、現在その承認を閲覧できる場合だけ開く。自動承認は種別を明示し、過去の記録・不一致・転送前の拒否は推定せず未記録とする。本人詳細、一覧、JSON Linesに新しい項目は出さない。""",
                (
                    Observation(
                        "Quint",
                        ("invocationevidence.invocationEvidenceTest",),
                        r"""新版の公開や再観測で以前の実行記録を書き換えず、未転送の拒否では公開版と承認根拠を記録しない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_audit_export_notice",),
                        r"""監査担当の画面で、実行IDと実行時の公開版、実際に適用した別IDの承認から対象と判断理由を確認する。通常のJSON Linesには詳細用の新項目を含めない。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_invocation_audit_uses_the_executed_release_and_final_approval",
                            "test_invocation_audit_distinguishes_automatic_unknown_and_missing_release",
                            "test_audit_detail_only_links_an_approval_within_current_business_scope",
                            "test_audit_detail_displays_only_recorded_provenance",
                            "test_all_invocation_methods_record_the_selected_personal_approval",
                        ),
                        r"""正常と上流失敗を転送時の版・承認に結び、再公開後も先の記録を変えない。未記録、拒否、旧アプリで更新した承認、版の不一致、自動承認を区別し、現在の業務監査範囲外の承認参照を返さない。""",
                    ),
                ),
            ),
            Policy(
                "AC-07",
                r"""新規の実際に転送した呼び出しについて、確定した公開仕様そのもののinfo.versionを同一トランザクションの確定根拠から保存し、現在の仕様から推測しない。旧記録や転送前に拒否した呼び出しでは未記録のまま保持する。権限がある監査詳細だけで表示する。同じ実行IDを条件としたアクセスログと業務操作履歴の実ファイルを取得した場合、両結果と実際の件数を同一セッションで表示し、ダウンロード開始と端末の保存完了を区別する。個人ログ・通常のエクスポートへ新しい内部属性を追加しない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_invocation_audit_uses_the_executed_release_and_final_approval",
                            "test_invocation_audit_distinguishes_automatic_unknown_and_missing_release",
                            "test_audit_export_notice",
                            "test_audit_detail_displays_only_recorded_provenance",
                        ),
                        r"""実行当時の公開版のバージョンを保持して旧版の再利用・未記録・権限外を拒否し、同じIDの実ファイルと件数、条件切替時の消去を照合する。""",
                    ),
                    Observation(
                        "Quint",
                        ("invocationspec.specHistoryTest",),
                        r"""旧記録、転送前拒否、変更前後の実応答、個人画面と権限内の監査投影を独立した操作列で照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/frontend/tests/test_access_log_detail.py::test_direct_audit_log_only_reuses_same_reader_and_unit`
- 受入テスト `packages/frontend/tests/test_log_navigation_boundaries.py::test_audit_log_list_discriminates_denied_missing_empty_and_result`
- 受入テスト `packages/frontend/tests/test_log_navigation_boundaries.py::test_audit_row_and_modified_link_are_independent`
- 受入テスト `tests/e2e/browser/test_audit_export_notice.py::test_audit_export_notice` / `audit-access-download-notice.png` / `audit-recorded-fields-only.png` / `audit-execution-download-notice.png` / `audit-approval-download-notice.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_audit_detail_keeps_paired_history` / `audit-pair.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_audit_list_retries_return` / `audit-list-retry-error.png` / `audit-list-retry-returned.png`　必須条件 `mobile-dark` `wide-light`
- 受入テスト `packages/frontend/tests/test_access_log_detail.py::test_audit_pair_uses_only_the_selected_page`
- 受入テスト `packages/frontend/tests/test_access_log_detail.py::test_audit_pair_ignores_old_detail_and_replaced_list`
- 受入テスト `tests/e2e/browser/test_audit_list_area.py::test_audit_list_area` / `audit-list-history.png` / `audit-list-operations.png`　必須条件 `small-dark` `mobile-light` `short-desktop` `desktop-dark`
- 受入テスト `tests/e2e/browser/test_audit_shortcut.py::test_five_action_trace` / `five-action-trace.png`
- 受入テスト `tests/e2e/browser/test_audit_shortcut.py::test_audit_attribution_and_reason` / `audit-call-attribution.png` / `approval-audit-reason.png`

- 受入テスト `packages/backend/tests/test_quint_invocation_evidence.py::test_invocation_evidence_history`
- 受入テスト `packages/backend/tests/test_quint_invocation_spec.py::test_invocation_spec_history`
- 受入テスト `packages/backend/tests/test_invocation_audit_snapshot.py::test_invocation_audit_uses_the_executed_release_and_final_approval`
- 受入テスト `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 公開操作 `portal/DELETE /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 公開操作 `portal/GET /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 公開操作 `portal/PATCH /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 公開操作 `portal/POST /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 公開操作 `portal/PUT /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 公開操作 `portal/apply` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_invocation_audit_uses_the_executed_release_and_final_approval`
- 公開操作 `portal/decide` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_invocation_audit_uses_the_executed_release_and_final_approval`
- 公開操作 `portal/decidePersonal` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 受入テスト `packages/backend/tests/test_invocation_audit_snapshot.py::test_invocation_audit_distinguishes_automatic_unknown_and_missing_release`
- 受入テスト `packages/backend/tests/test_invocation_audit_snapshot.py::test_audit_detail_only_links_an_approval_within_current_business_scope`
- 受入テスト `packages/frontend/tests/test_access_log_detail.py::test_audit_detail_displays_only_recorded_provenance`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_unit`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_integration`

- 受入テスト `packages/backend/tests/test_governance.py::test_log_download_pages`
- 公開操作 `portal/access_logs_api_access_logs_get` → `packages/backend/tests/test_governance.py::test_log_download_pages`
- 公開操作 `portal/download_api_access_logs_download_get` → `packages/backend/tests/test_governance.py::test_log_download_pages`
- 公開操作 `portal/audit` → `tests/e2e/browser/test_requirement_flows.py::test_auditor_cross_checks_exports`

- 受入テスト `tests/e2e/aws/test_portal.py::test_upstream_unavailable`

- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_auditor_cross_checks_exports` / `trace-access-detail.png` / `trace-audit.png`
- 受入テスト `tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream`
- 受入テスト `packages/backend/tests/test_org_access.py::test_access_log_scopes`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_log_history`""",
        rejected=r"""別々の記録に照合できない識別子を付ける方法は採用しない。

### 変更履歴

- 2026-12-29 AC-04 規則変更なし：IDと期間または操作をすぐに指定できるようにし、画面寸法ごとに結果表の表示範囲を測定する。狭い画面では初期位置で先頭2列の末尾まで読めることを確認する。
- 2026-12-28 AC-02 規則変更なし：test_auditor_cross_checks_exports で、監査履歴とアクセス記録の突合を維持し、リクエストIDの利用者向け見本は利用者の一覧で採取する。
- 2026-12-28 AC-02 規則変更なし：test_auditor_cross_checks_exports で監査履歴とアクセス記録の照合を維持し、利用者向けアクセスログの画面例だけを利用者の試験へ移す。
- 2026-12-28 AC-02 規則変更なし：共通の認可モデルにログイン後の動画取得を追加した。portalaccess.auditTest で従来の操作権限を照合する。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-04 規則変更なし：監査履歴と業務操作履歴の切り替え中もタブの位置を保ち、操作間の余白と結果表の高さを実測する。
- 2026-12-26 AC-02 規則変更なし：監査履歴では閲覧できる名称と記録された識別子・実行時の版を区別し、同じ呼び出しを業務操作履歴で照合する。

- 2026-12-23 規則変更なし：test_project_and_shared_limits_reserve_together で実際に上流へ転送した429に限り、登録時のOpenAPI info.version「1.0」と既存の公開版・承認根拠を照合する。転送前の429には追加せず、本人詳細・NDJSONの従来の一致条件も保持する。

- 2026-12-23 規則変更なし：監査一覧の権限拒否・取得失敗・検索結果なし・記録表示と、別タブ操作の選択境界を単体試験でも照合する。

- 2026-12-23 規則変更なし：提供元への明示共有問い合わせの2画面と7操作を共有認可モデル portalaccess に登録する。管理者のみ割当を行い、他の既存経路の許可範囲は変更しない。

- 2026-12-23 AC-06 規則変更なし：個別詳細に記録のない追加OpenAPI仕様値を未記録と表示する一方で、実行版番号と承認根拠の従来表示、本人詳細への非投影を維持する。

- 2026-12-23 AC-07 追加：実際に使用した仕様のバージョン値と対応する両保存開始結果を追加する。

- 2026-12-21 AC-01 規則変更なし：test_audit_export_notice の同一操作で第16編0秒の実行ID入力、8秒の開始・応答、13秒の別承認IDの理由を6表示で照合する。元映像の4秒は表示面の対応が確定していないため撮影済みにしない。
- 2026-12-22 AC-01 規則変更なし：監査担当が同じ実行IDと元の検索範囲でアクセス履歴へ戻り、関連しない記録を含めないことを確認する。再検索、画面遷移、再ログイン後に後着した古い組織構成・絞り込み候補・アクセスログの取得結果は破棄する。

- 2026-12-21 規則変更なし：共有の portalaccess に組織集計と移管・廃止の管理者専用の読み取りを登録し、この要件で扱う従来の許可範囲は変えない。
- 2026-12-21 AC-06：新規転送時に照合した公開版と適用された承認根拠を記録する。旧記録は推定せず、判断の参照は既存の業務監査の閲覧範囲で再判定する。

- 2026-12-21 AC-01 規則変更なし：監査担当が実行とは別の利用申請承認IDを選び、判断者と対象を実際の業務ファイルで照合する。第16編18秒の原画と赤枠を6条件で残す。

- 2026-12-21 AC-01 規則変更なし：呼び出しの識別子と別の承認記録を区別し、保持していない公開版番号や審査との対応は推定しない。出力形式や監査の閲覧範囲は変更しない。

- 2026-12-20 規則変更なし：共通認可の経路一覧に本人の有効な利用権を集計する読み取りAPIを登録する。既存の許可条件は変えない。

- 2026-12-17 AC-05 規則変更なし：test_audit_list_retries_return で二ページ目から開いた詳細の復帰時にHTTP 503の一時障害と検索0件を区別し、明示的な再試行または見出しに戻る場合を確認する。

- 2026-12-16 AC-05 規則変更なし：詳細を開いた広幅で監査結果を選び直せるようにし、狭幅・共有URL・担当範囲のみは既存の専用詳細を保つ。四条件の個別画像と一覧に戻る操作を記録する。

- 2026-12-14 AC-04 規則変更なし：四つの表示条件で同じ論理名の画像をケースごとに別々に保存し、二つの一覧の画像と全条件の実行を証跡で確認する。
- 2026-12-14 AC-04 規則変更なし：二つの監査一覧で検索条件を閉じた最初の結果表の高さを実測し、ID照合と表内スクロールを追試する。見出し上の余白を詰めるのは高さの限られた場合だけとする。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01 規則変更なし：監査担当が呼び出しの主体・提供元・対象を追い、判断操作のIDから承認理由を確認する手順を追試する。

- 2026-12-07 規則変更なし：test_auditor_cross_checks_exports でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-05 番号選択した履歴の件数と順序、末尾からの読み飛ばしを同時刻のログで検証する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 権限の異なる閲覧者が続けて監査ログを照会する場合を検査する。
- 2026-11-29 接続先の停止を導入した 0f66df75 の応答と監査・アクセス記録の照合を受入先に加えた。
- 2026-11-29 AC-02 同一リクエストIDのアクセスログ詳細と業務操作履歴の両方を証跡に残す。
- 2026-11-29 AC-01 接続先停止時は実測した502応答、業務監査2行、対応するアクセス記録を本文に並べる。
- 2026-12-01 AC-02 規則変更なし：深いページでも監査履歴を同じ順序・閲覧範囲で取得できることを、照合・出力の受入テストで確認する。
- 2026-12-01 利用権の拒否・許可を同一ログインのトレースIDで照合し、商品・環境・プロジェクトと、接続先のパラメータまたは例外情報を検査する。
- 2026-12-02 AC-02 規則変更なし：同じ記録の全項目と操作を画面全体で撮影できることを検証する。
- 2026-12-02 Cognitoの更新資格で開いた画面セッションを使い、既存の利用権と業務操作を検証する。
- 2026-12-02 監査の照合時に操作で絞り込んだ結果も追試する。
- 2026-12-03 規則変更なし：業務操作履歴の表示時刻を、元の記録を東京時刻に換算した値と照合する。
- 2026-12-04 AC-02 認可の要件から生成した同じ判定を単体と結合で再生する。
- 2026-12-04 受入テスト「auditor_cross_checks_exports」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 AC-03 規則変更なし：既存の監査範囲で一覧から対象の業務操作を直接選べるようにした。
- 2026-12-21 規則変更なし：認可モデル portalaccess.auditTest の既存監査入口に停止理由の専用取得を登録する。対象ごとの資格は停止理由の形式モデルで別に照合する。
- 2026-12-05 月間p95の取得を認証済み利用者の経路に追加し、共有する認可モデルの portalaccess.auditTest で権限境界を照合する。
- 2026-12-05 商品の共有送信枠の参照・設定を提供元の経路に追加し、portalaccess.auditTest の許可範囲を照合する。
- 2026-12-05 作成専用画面に対応する認可対象を追加し、既存の利用者と管理者の権限で検証する。
- 2026-12-05 受入テスト「auditor_cross_checks_exports」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 共有する認可モデルにチャットと管理対象者の詳細を追加し、この要件の許可範囲を再確認した。
- 2026-12-05 操作開始・判断前・完了の全画面を、役割・画面幅・コミットとともに受入テストで保存する。
- 2026-12-05 旧版の提供終了操作を提供者の担当範囲に追加し、対象環境・終了日時・移行先の入力を形式モデルで確認する。
- 2026-12-07 規則変更なし：test_log_history、test_portal_permissions_integration、test_portal_permissions_unit が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-02 規則変更なし：共有する権限判定の応答コードの検査式に識別子を付け、公開審査の判定の取り違えを区別する。""",
    ),
    RequirementSource(
        path="監査担当は、業務監査の記録を保存するとき、アクセスログと業務監査をダウンロードできる.md",
        identifier="REQ-057",
        title="**監査担当**は、**業務監査**の記録を保存するとき、**アクセスログ**と**業務監査**をダウンロードできる",
        background=r"""調査対象を期間や条件で絞ってポータルの外で確認する場合がある。""",
        purpose=r"""画面で確認した範囲を、後から照合できる形式で持ち出すため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""閲覧範囲内で条件に該当するアクセスログと業務監査をJSON Lines形式で保存できるようにする。""",
                (
                    Observation(
                        "Quint",
                        ("audit.personalLogTest",),
                        r"""本人画面では管理権限を持つ利用者にも他人の呼び出しを開示しない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_auditor_cross_checks_exports",),
                        r"""業務画面：監査担当がリクエストIDで絞り込んだアクセスログと業務監査をダウンロードし、JSON Linesの行、呼び出しの主体と結果、開始と終了を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_audit_export_notice", "test_audit_download_counts_only_handed_off_file"),
                        r"""出力の表示確認：実際にブラウザーへ渡したアクセスログと業務監査それぞれのファイル名・件数を照合する。取得が途中で止まった場合は開始を案内しない。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""監査画面では担当範囲と役割に応じて取得可能なログを制限する。""",
                (
                    Observation(
                        "Quint",
                        ("audit.auditLogTest",),
                        r"""監査画面では担当範囲と役割に応じて取得可能なログを制限する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_auditor_cross_checks_exports",
                            "test_log_download_pages",
                            "test_access_log_scopes",
                            "test_lead_access_audit",
                        ),
                        r"""保存したJSON Linesの行と取得範囲を確認する。担当解除後に同じフィルターで照会した詳細とJSON Linesの両方を拒否し、ファイルや記録を返さないことも検証する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_audit_export_notice.py::test_audit_export_notice` / `audit-access-download-notice.png` / `audit-recorded-fields-only.png` / `audit-execution-download-notice.png` / `audit-approval-download-notice.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/frontend/tests/test_access_log_download.py::test_audit_download_counts_only_handed_off_file`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_auditor_cross_checks_exports` / `access-export.png`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_lead_access_audit` / `department-audit.png` / `audit-detail-unavailable-after-handover.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_governance.py::test_log_download_pages`
- 受入テスト `packages/backend/tests/test_org_access.py::test_access_log_scopes`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_log_history`""",
        rejected=r"""記録を全件一括でしか保存できない方法は採用しない。

### 変更履歴

- 2026-12-29 AC-01・AC-02 規則変更なし：test_auditor_cross_checks_exports、test_lead_access_audit で、担当範囲を詳細条件で選択し、業務操作履歴のIDと操作を直接指定して保存した記録を照合する。
- 2026-12-28 AC-01・AC-02 規則変更なし：test_auditor_cross_checks_exports で、監査履歴とアクセス記録の突合を維持し、リクエストIDの利用者向け見本は利用者の一覧で採取する。
- 2026-12-28 AC-01・AC-02 規則変更なし：test_auditor_cross_checks_exports では監査用出力と画面の対応を検査し、利用者向けの絞り込み画面は利用者の試験で採取する。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：監査履歴と業務操作履歴の切り替えから、選択した条件で保存する操作を照合する。

- 2026-12-23 AC-01 規則変更なし：同じ実行IDの2種類のダウンロード結果を画面に関連付けるが、既存の権限、抽出条件、JSONL内容と別IDの除外を維持する。

- 2026-12-21 AC-01 規則変更なし：test_audit_export_notice で、先行する実行IDの検索・照合と別の承認理由を明示してから、既存の18秒に対応する承認側のダウンロード開始を同一シナリオで確認する。保存完了の意味は変更しない。
- 2026-12-22 AC-01 規則変更なし：業務操作履歴から同じ権限・検索範囲・実行IDのアクセスログを再取得し、第16編21.5秒の一覧復帰とアクセス用JSON Lines 1行を6表示で照合する。保存完了は表明しない。

- 2026-12-21 AC-02 規則変更なし：担当解除後は同じ検索条件の保存・詳細がともに拒否され、添付ファイルも記録も返らないことを既存の権限で確認する。

- 2026-12-21 AC-01 規則変更なし：監査担当が利用申請の承認1件の業務JSON Linesを受け取り、実ファイルと開始通知の件数を照合する。OS保存は保証せず6条件で画面を残す。

- 2026-12-21 AC-01 規則変更なし：実際にブラウザーへ渡したアクセスログと業務監査それぞれのファイル名・件数を照合する。取得が途中で止まった場合は開始を案内しない。出力形式や監査の閲覧範囲は変更しない。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-10 AC-01 規則変更なし：試験が観測する範囲を明記し、既存の業務画面の追試を受入条件に結び付ける。
- 2026-12-07 規則変更なし：test_auditor_cross_checks_exports でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-05 ログ出力の検証データを番号選択でも使い、本人と別の利用者で件数が分かれることを確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 権限の異なる閲覧者が続けて監査ログを照会する場合を検査する。
- 2026-11-29 AC-01 保存した記録と同じIDが画面にも表示されることを照合する。
- 2026-12-02 履歴の出力と照合を検証する際に、監査履歴の詳細全体も撮影する。
- 2026-12-02 監査の照合時に操作で絞り込んだ結果も追試する。
- 2026-12-03 規則変更なし：業務操作履歴の表示時刻を、元の記録を東京時刻に換算した値と照合する。
- 2026-12-04 受入テスト「auditor_cross_checks_exports」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 規則変更なし：ID検索から既存のアクセス記録・業務監査の出力を追試する。
- 2026-12-05 受入テスト「auditor_cross_checks_exports」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-07 規則変更なし：test_log_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="管理者は、APIのエラーを調べるとき、運用ログから対象と復旧作業を確認できる.md",
        identifier="REQ-058",
        title="**管理者**は、**API**のエラーを調べるとき、**運用ログ**から対象と復旧作業を確認できる",
        background=r"""**運用ログ**をAPI、認可、チャットワーカー、推論モデル、DB移行、ポータル画面で使う。""",
        purpose=r"""同じ503でも、一時的な通信障害と、片方のシステムにだけデータが残った状態では対応が異なる。""",
        conditions=(
            Policy(
                "AC-01",
                r"""| level | 判定 | 例 |
| --- | --- | --- |
| INFO | 正常に処理した | カタログ取得 |
| WARN | 利用者が入力や権限を見直す必要がある | 入力不備、未認証、権限不足 |
| ERROR | サーバー・接続先・画面の処理で失敗した | DB接続失敗、予期しない描画例外 |
| CRITICAL | 運用担当者による復旧作業が必要と判明した | カタログの保存JSONの破損、Cognitoとポータル間の利用者削除の未完了 |""",
                (
                    Observation(
                        "実装検証",
                        ("test_http_log", "test_shared_record_levels_and_identifiers"),
                        r"""HTTPの構造化ログと、ブラウザー・API・モデル共通の重要度および復旧指示を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""サーバーの各イベントはCloudWatch Logs、画面内で起きたイベントはブラウザーコンソールに出力する。UTCの発生日時は `at`、発生元は `source`、原因は `reason` を見る。APIの呼び出しは `request_id` で応答ヘッダーの `X-Request-ID` と照合する。画面からのアクセスでは `screen` に画面IDを記録する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_http_log",
                            "test_screen_error_context",
                            "test_model_worker_error_has_request_context",
                        ),
                        r"""ログに必要な項目と復旧手順を実際の構造化ログで確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""`method` と `route` は呼び出したAPI、`asset_id` はカタログの商品、`operation` は転送先の操作や画面内の処理を示す。`actor_id` は操作した利用者またはシステム、`target_subject_id` は操作対象として特定した利用者を示す。該当しない項目や特定できない項目は null とする。認証ヘッダー、クエリ文字列、リクエスト本文、例外の自由記述は記録しない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_http_log",
                            "test_model_worker_error_has_request_context",
                            "test_model_worker_privacy_guard_rejects_synthetic_text",
                        ),
                        r"""ログに必要な項目と復旧手順を実際の構造化ログで確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""CRITICAL の `operator_action` には対象、照合するデータ、修正または再実行する操作、復旧の確認方法を日本語で記載する。API呼び出し履歴のJSONLには発生時の分類を引き継ぐ。旧形式の履歴は保存済みのHTTPステータスから分類し、当時記録していない画面や作業は null とする。""",
                (
                    Observation(
                        "実装検証",
                        ("test_member_partial_deletion",),
                        r"""ログに必要な項目と復旧手順を実際の構造化ログで確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""利用者一覧を取得する際、外部名簿との通信や名簿サービスの障害で結果を確認できなければ503を返す。復旧後、管理者は同じページを再取得できる。招待先のアカウントを作成する前に名簿サービスが一時停止した場合も503を返し、復旧後に同じ利用者を招待できる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_directory_temporarily_unavailable",
                            "test_external_list_recovers_from_transient_errors",
                            "test_account_creation_outage_can_be_retried",
                        ),
                        r"""外部名簿アダプターの一時障害を503で返し、同じ一覧取得・招待の再試行後に回復することをAPIで確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_member_directory_retry_keeps_search_and_invitation",),
                        r"""業務画面：管理者がガイドから一覧を開き、503後も同じ検索と招待を再試行でき、同じ招待先が一件だけ表示されることを照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-06",
                r"""アプリケーションの運用ログは共通の型で検証したJSONを1件ずつ出力する。運用担当者は、型から生成した項目表で項目名・和名・内容・出力条件・すべての列挙値を確認できる。""",
                (
                    Observation(
                        "実装検証",
                        ("test_writer_rejects_invalid_records", "test_log_document_matches_contract"),
                        r"""表示のみ：出力前の検証結果と、保存したログ項目表が型からの再生成結果と一致することを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-07",
                r"""管理者は、APIのメソッド・経路と配備するLambda関数から、出力され得るイベントと実装箇所を確認できる。登録されたAPI、配備設定、ログ出力の実装から一覧を再生成し、掲載版との差分を検査する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_route_and_lambda_log_inventory", "test_published_log_inventory"),
                        r"""表示のみ：API本体と前段の認可を区別し、標準構成から再生成したログ一覧が掲載版と一致することを確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/tools/tests/test_log_inventory.py::test_route_and_lambda_log_inventory`
- 受入テスト `packages/infra/tests/test_cdk_regression.py::test_published_log_inventory`

- 受入テスト `packages/api-auth/tests/test_diagnostics.py::test_denial_audit_failure_reports_storage_error`
- 受入テスト `tests/e2e/aws/test_lambda_alerts.py::test_sns_error_delivery`

- 受入テスト `packages/logging/tests/test_logging.py::test_writer_rejects_invalid_records`
- 受入テスト `tests/architecture/logging/test_contract.py::test_log_document_matches_contract`

- 受入テスト `packages/backend/tests/test_required_member_directory.py::test_directory_temporarily_unavailable`
- 受入テスト `packages/backend/tests/test_required_member_directory.py::test_external_list_recovers_from_transient_errors`
- 受入テスト `packages/backend/tests/test_required_member_directory.py::test_account_creation_outage_can_be_retried`
- 受入テスト `tests/e2e/browser/test_member_profile_console.py::test_member_directory_retry_keeps_search_and_invitation` / `directory-retry.png`

- 受入テスト `packages/backend/tests/test_request_logs.py::test_http_log`
- 受入テスト `packages/backend/tests/test_request_logs.py::test_member_partial_deletion`
- 受入テスト `packages/frontend/tests/test_screen_logs.py::test_screen_error_context`
- 受入テスト `packages/logging/tests/test_logging.py::test_shared_record_levels_and_identifiers`
- 受入テスト `packages/backend/tests/test_request_logs.py::test_model_worker_error_has_request_context`　必須条件 `function-error` `transport-error`
- 受入テスト `packages/backend/tests/test_request_logs.py::test_model_worker_privacy_guard_rejects_synthetic_text`""",
        rejected=r"""すべての5xxを一律にCRITICALとする案では、担当者による復旧が必要なものを識別できない。

### 変更履歴

- 2026-12-28 AC-05 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-05 規則変更なし：test_member_directory_retry_keeps_search_and_invitation の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-21 規則変更なし：移管事前確認の移管先と一覧の集計対象キーをクエリログでマスクする。表示に使う値とログに残す情報を分ける。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01・AC-02・AC-03 規則変更なし：重要度と復旧指示、画面・モデルの役割・追跡ID、失敗理由・例外フレーム、質問本文の非記録を合成試験の別の観測点で確認する。
- 2026-12-10 AC-05 規則変更なし：一時503後に同じ条件で利用者一覧を再取得し、入力を失わず招待を一件だけ完了する操作ガイドと実画面試験を追加する。
- 2026-11-25 一時的な外部名簿障害と復旧後の再試行を再現できるようにした。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-12-01 バックエンドの予期しない500では、秘密情報を含む例外本文を除き、失敗したファイル・行・関数まで確認する。
- 2026-12-01 利用者削除の障害ログの受入試験を、対象識別子からログイン名を解決する操作に合わせた。
- 2026-12-04 利用者の削除と記録の照合先を組織・管理のAPIに合わせた。
- 2026-12-04 AC-06 運用ログの出力と項目定義書を同じ型で照合し、独自形式の追加を検出する。
- 2026-12-04 障害時の例外・関数版・処理対象を同じ通知まで照合し、拒否記録の保存障害で例外を取り違えないことを確認する。
- 2026-12-05 AC-07 APIやLambdaごとの調査で、イベントの出力元を実装までたどれるようにした。
- 2026-12-05 障害ログ5種が同じS3ファイルに入る場合も、1通の通知から各要求ID・例外・ストリームを追跡できることを検証する。
- 2026-12-05 規則変更なし：既存の原因追跡の受入テストで、障害メールに同じLambda実行の通常ログが入ることも照合する。
- 2026-12-09 規則変更なし：外部名簿のクライアントを共通化し、一部削除に失敗したときの診断を同じ条件で確認する。
- 2026-12-23 CDK共通試験の初期状態に空の互換下限を追加し、配備時ログ一覧の観測をこれまでと同じ内容で続ける。""",
    ),
    RequirementSource(
        path="管理者は、APIへの不正アクセスを検知したとき、対象のAPIへのアクセスを一時停止できる.md",
        identifier="REQ-059",
        title="**管理者**は、**API**への不正アクセスを検知したとき、対象の**API**へのアクセスを一時停止できる",
        background=r"""不正な呼び出しの疑いがある場合、個別の利用権取消だけでは対象API全体を保護できない。""",
        purpose=r"""調査中に新たな呼び出しが接続先へ届くのを止めるため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""不正アクセスを検知し、対象APIに対する全アクセスを人の判断で一時停止できるようにする。""",
                (
                    Observation(
                        "Quint",
                        ("entitlement.stopTest",),
                        r"""有効な利用権でも停止・公開範囲外・キー失効時は拒否する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_admin_stops_target_after_denial",
                            "test_admin_confirms_exact_api_version_stop",
                            "test_lifecycle",
                            "test_stop_scope_before_confirmation",
                        ),
                        r"""管理者の一時停止後に既存の資格で転送が拒否されることを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""新しい確認画面では、管理者が対象API版の停止を確定するときに、空白を除き1〜500文字の停止理由を入力する。停止していない状態から停止に変わるときにだけ、その操作と同じトランザクションで専用の記録を残す。理由なしの既存クライアントは引き続き使え、その理由は未記録とし、過去分も補わない。取消・処理失敗・再開・同じ状態の指定では新たな停止理由を残さない。理由を表示するのは、対象と停止イベントの識別子が専用記録と一致するときだけとする。直近の停止イベントに理由がなければ以前の理由を表示しない。理由を取得できるのは管理者・監査担当に限る。通常の監査、通知、通常ログとエクスポートには理由を出さない。従来の停止と再開の権限・効果は変えない。""",
                (
                    Observation(
                        "Quint",
                        ("stopreasons.stopReasonTest",),
                        r"""停止への遷移だけが専用記録を増やし、現在の役割と担当に応じて専用読取に限り理由を返すことを照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_limited_stop_reason",
                            "test_stop_reasons_follow_confirmed_transitions",
                            "test_stop_reason_is_never_in_standard_records",
                            "test_stop_reason_legacy_events_do_not_reuse_older_text",
                            "test_suspension_controls_all_environments",
                            "test_asset_stop_dialog_does_not_open_close_or_send_while_busy",
                            "test_asset_stop_action_requires_reason_and_preserves_failure",
                            "test_cancel_confirmation_leaves_publication_and_grants",
                        ),
                        r"""停止確認の取消、理由の保存と未記録、対象別の限定取得および通常の記録への非露出を確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_admin_api_stop_scene.py::test_admin_confirms_exact_api_version_stop` / `api-stop-confirmation.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_stop_scope_preview.py::test_stop_scope_before_confirmation` / `api-before-stop.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_admin_stops_target_after_denial` / `suspended.png`
- 受入テスト `packages/backend/tests/test_catalog.py::test_lifecycle`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_entitlement_policy`
- 受入テスト `tests/e2e/browser/test_stop_reasons.py::test_limited_stop_reason` / `api-stop-reason.png`
- 受入テスト `packages/backend/tests/test_stop_reasons.py::test_stop_reasons_follow_confirmed_transitions`
- 受入テスト `packages/backend/tests/test_stop_reasons.py::test_stop_reason_is_never_in_standard_records`
- 受入テスト `packages/backend/tests/test_stop_reasons.py::test_stop_reason_legacy_events_do_not_reuse_older_text`
- 受入テスト `packages/backend/tests/test_quint_stop_reasons.py::test_stop_reason_history`
- 受入テスト `packages/frontend/tests/test_asset_stop_dialog.py::test_asset_stop_dialog_does_not_open_close_or_send_while_busy`
- 受入テスト `packages/frontend/tests/test_asset_stop_dialog.py::test_asset_stop_action_requires_reason_and_preserves_failure`
- 受入テスト `packages/frontend/tests/test_required_product_actions.py::test_suspension_controls_all_environments`
- 受入テスト `packages/frontend/tests/test_required_product_actions.py::test_cancel_confirmation_leaves_publication_and_grants`
- 公開操作 `portal/set_suspension` → `packages/backend/tests/test_stop_reasons.py::test_stop_reasons_follow_confirmed_transitions`
- 公開操作 `portal/stop_reason_api_audit_stop_reason_get` → `packages/backend/tests/test_stop_reasons.py::test_stop_reasons_follow_confirmed_transitions`""",
        rejected=r"""検知後に通知するだけで人が停止できない運用は採用しない。

### 変更履歴

- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：管理者が「アクセス制御」で停止する対象を確認し、拒否された後にやり直す手順を照合する。
- 2026-12-26 AC-01 規則変更なし：送信先の一覧と入力欄の選択が連動し、プロジェクトから全利用者に戻して一時停止を周知できることを確認する。

- 2026-12-23 規則変更なし：利用権のQuint再生で実モデルの環境指定なし認証情報を用い、従来の許可・拒否を同じ操作列で照合する。

- 2026-12-23 AC-02 規則変更なし：停止の確定だけでは通知を送らず、停止後に管理者が既存の全利用者向け通知を別途確定する一連の手順を照合する。

- 2026-12-23 AC-01 規則変更なし：合成の呼び出し拒否を監査の同じIDからたどって対象版を開く。停止確定後は同じ版の状態と、周知が送信を伴わない別画面への導線であることを6条件で確認する。

- 2026-12-22 AC-02 規則変更なし：test_asset_stop_dialog_does_not_open_close_or_send_while_busy と test_asset_stop_action_requires_reason_and_preserves_failure で、処理中の再操作・空の理由を拒み、通信失敗時は成功を表示せず、同じ対象への確定だけを送ることを確かめる。

- 2026-12-22 AC-01・02 規則変更なし：test_admin_confirms_exact_api_version_stop で対象と全環境への影響・理由・取消・確定を同じ画面で照合する。test_stop_scope_before_confirmation、test_limited_stop_reason、test_admin_stops_target_after_denial は確認操作の変更に追従し、既存の限定保存・監査と対象外の版を維持する。

- 2026-12-22 AC-01・02 規則変更なし：test_stop_scope_before_confirmation と test_limited_stop_reason の共用シナリオでプロジェクトの確認画面に追従する。商品版の停止前表示・取消・限定取得の検証は変更しない。

- 2026-12-21 規則変更なし：既存受入テスト test_stop_scope_before_confirmation、test_admin_stops_target_after_denial は停止の確定時に理由を入力し、これまでの検証対象と代表画像を維持する。

- 2026-12-21 AC-02 追加：確定した停止への遷移について理由を専用記録に保存し、現在の対象管理・監査資格に限り表示する。通常の監査と出力には理由を加えない。 停止時の入力・DB障害では例外の分類だけを診断に渡し、理由・原因オブジェクト・SQLパラメーターが通常ログへ出ないことを確認する。

- 2026-12-21 AC-01 規則変更なし：一時停止前に対象APIの全環境・全利用者への影響と、掲載変更・個別取消・通知送信ではないことを案内する。確認の取消では送信しないことを確かめる。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 停止・範囲外・キー失効が重なる場合の判定を検査する。
- 2026-12-02 監査履歴から対象APIを開くリンクをたどり、一時停止を検証する。
- 2026-12-03 Quintの利用権ケースを共通の呼び出し認可境界で再生し、従来の許可・拒否を照合する。
- 2026-12-05 確定ダイアログで選択された監査理由と、従来の操作経路を確認する。
- 2026-12-07 規則変更なし：test_entitlement_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="管理者は、プロフィールの連絡先を補うとき、既存の利用者のメールアドレスを同期できる.md",
        identifier="REQ-060",
        title="**管理者**は、**プロフィール**の連絡先を補うとき、既存の**利用者**のメールアドレスを同期できる",
        background=r"""Cognitoで登録した人のメールが所属一覧に未登録の場合がある。""",
        purpose=r"""別アカウントへの誤登録を避けて連絡先を表示するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""運用コマンドは既定で反映候補の件数を表示する。適用時にはCognitoの利用者識別子を照合し、削除済みや識別子不一致の利用者を除外する。氏名を保ったままメールを補完する。""",
                (
                    Observation(
                        "Quint",
                        ("email.contactTest",),
                        r"""同期の事前確認・識別子の不一致・無効化・退職・適用と再試行の保存結果を比較する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_sync_uses_verified_subject_and_preserves_names",),
                        r"""Cognitoの利用者識別子と保存した氏名を同期処理で確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_directory_sync_commits_only_verified_changes",),
                        r"""確認済みの本人のプロフィールを一行ずつ作成・変更し、本人の不一致では保存しない。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_operation_effects.py::test_directory_sync_commits_only_verified_changes`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_directory_email_history`
- 受入テスト `packages/tools/tests/test_sync_member_emails.py::test_sync_uses_verified_subject_and_preserves_names`

### 変更履歴

- 2026-11-25 #48 の既存アカウント向けメール補完を要件とテストに結び付けた。
- 2026-11-25 開発ツールとアーキテクチャテストをパッケージ構成に合わせて移設したため、受入テストの参照先を更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 本人確認を伴わない同期では直前の連絡先を保持することを検査する。
- 2026-12-07 規則変更なし：test_directory_email_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-01 規則変更なし：確認済みの本人のプロフィールを一行ずつ作成・変更し、本人の不一致では保存しない。""",
    ),
    RequirementSource(
        path="管理者は、メタデータの閲覧範囲を決めるとき、所属に基づく公開条件を設定できる.md",
        identifier="REQ-061",
        title="**管理者**は、**メタデータ**の閲覧範囲を決めるとき、**所属**に基づく公開条件を設定できる",
        background=r"""部署名は全員が使う一方、横断プロジェクトの存在を知る必要がある人は限られる。""",
        purpose=r"""部署の上長は、部下の兼務先を把握して業務を調整する。組織によって管理に使う属性が異なる。""",
        conditions=(
            Policy(
                "AC-01",
                r"""管理者は標準・任意の項目ごとに、値の名称を全利用者に公開するか、所属者と管理者に限定するか、所属者が属する項目のリーダーにも公開するかを選ぶ。関連閲覧では、リーダーの担当グループと配下のメンバーの兼務先と、そのメンバーの所属だけを表示する。担当外の人の名簿、兼務先の管理権限やAPI利用権は開放しない。所属・リーダー・公開条件の変更は次の取得から反映する。""",
                (
                    Observation(
                        "Quint",
                        ("metadataview.supervisorTest",),
                        r"""条件の切り替えと兼務、リーダー権限の有無を同じ閲覧者で照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_configurable_visibility_fields", "test_metadata_supervisor_console"),
                        r"""任意項目をリーダーの判定元に選び、設定変更と非公開の親を検証する。画面では3つの公開範囲を切り替え、上長に見える兼務先・名簿と管理操作の非表示を区別する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""管理者は任意属性の選択した値について名称の公開範囲を項目の設定から独立して設定し、または項目設定に戻せる。所属者・管理者、全利用者、所属者の指定項目のリーダーのいずれかを選ぶ。別の値や既存項目の設定、所属、名簿の既存閲覧条件、管理権限およびAPI利用権は変更しない。全利用者への名称公開は名簿を公開しない。リーダーを指定した場合も担当範囲のメンバーの兼務先だけを閲覧できる。設定の識別子は管理者だけが取得でき、旧クライアントによる項目単位の編集で個別設定を失わない。個別値の条件を読み取れない旧サーバーへの読み取りでは、項目全体を所属者・管理者に限定して新しい制限を迂回させない。旧サーバーによる設定の書き込みは個別設定を導入した後の運用に用いない。個別値の新しい書き込みは互換版の段階配備を確認できるまでは行わず、保存済みの条件の評価や項目の通常編集は維持する。""",
                (
                    Observation(
                        "Quint",
                        ("metadata_value.independentValueTest",),
                        r"""項目既定と選択値の名称・担当者の名簿を独立にし、旧評価は明示個別条件があるとき公開しない。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_individual_metadata_visibility_keeps_siblings_and_rosters_separate",
                            "test_metadata_value_independent_visibility",
                            "test_admin_sets_one_attribute_value_visibility",
                            "test_save_individual_attribute_value_scope",
                        ),
                        r"""別値への設定波及、公開名簿、管理権限・所属・利用権への副作用を拒否する。管理者が選んだ値、設定保存と読み戻し、名称公開と名簿の区別を6条件で照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_quint_metadata_value.py::test_metadata_value_independent_visibility`
- 受入テスト `packages/backend/tests/test_user_metadata.py::test_metadata_value_release_preserves_reads_and_regular_edit`
- 受入テスト `packages/backend/tests/test_user_metadata.py::test_individual_metadata_visibility_keeps_siblings_and_rosters_separate`
- 受入テスト `packages/frontend/tests/test_required_people_metadata.py::test_save_individual_attribute_value_scope`
- 受入テスト `tests/e2e/browser/test_chapter17_attribute_assignment.py::test_admin_sets_one_attribute_value_visibility` / `chapter17-value-visibility.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`

- 受入テスト `packages/backend/tests/test_quint_metadataview.py::test_metadata_supervisor_visibility`
- 受入テスト `packages/backend/tests/test_user_metadata.py::test_configurable_visibility_fields`
- 受入テスト `tests/e2e/browser/test_metadata_console.py::test_metadata_supervisor_console` / `metadata-supervisor-projects.png` / `metadata-related-roster.png`

- 公開操作 `portal/workspace_api_workspace_get` → `packages/backend/tests/test_quint_metadataview.py::test_metadata_supervisor_visibility`
- 公開操作 `portal/save_field_api_workspace_metadata__key__put` → `packages/backend/tests/test_user_metadata.py::test_configurable_visibility_fields`
- 公開操作 `portal/me` → `packages/backend/tests/test_user_metadata.py::test_configurable_visibility_fields`""",
        rejected=r"""部署とプロジェクトだけを対象に固定しない。

### 変更履歴

- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-02 規則変更なし：属性一覧と編集画面の両方で選択中の属性を確認し、指定した値だけの公開範囲を保存する。

- 2026-12-24 AC-01 規則変更なし：項目全体の名称を見られる人の選択肢だけを異なる文言にする負例を、値ごとの公開条件とは区別して既存観測点で照合する。

- 2026-12-23 AC-02 追加：任意属性の値ごとの名称公開条件と名簿の境界を設定し、既存項目の設定と利用権を維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01 規則変更なし：3通りの公開範囲と兼務先で読める名簿・管理操作を実画面で照合する。
- 2026-11-28 部下の兼務先を把握できるよう、リーダーの所属項目を管理画面で指定できるようにした。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 組織所属と管理者判定の英語名を統一し、メタデータの設定・閲覧操作を再検証する。
- 2026-11-29 権限別のナビゲーションリンクから移動し、上長が部下の兼務先を確認できることを検証する。
- 2026-11-30 画面への入口を目的別に変更したため、共通ナビゲーションから対象機能へ移動して検証する。
- 2026-12-03 権限判定をCedarの共通境界に移し、この要件の公開操作と受入結果を照合する。
- 2026-12-07 規則変更なし：test_metadata_supervisor_visibility が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="管理者は、公開条件を設定するとき、承認順を図で編集できる.md",
        identifier="REQ-106",
        title="**管理者**は、公開条件を設定するとき、**承認順**を図で編集できる",
        background=r"""<!-- 形式モデル recovery/reviewrace.qnt -->

管理者は公開申請の経路を設定し、提供者は商品ごとに各環境の利用申請の経路を設定する。""",
        purpose=r"""独立して審査できる担当者が互いを待たずに作業し、必要な承認がすべて揃った時点で次の審査や公開・利用開始に進めるようにする。""",
        conditions=(
            Policy(
                "AC-01",
                r"""各段階は先行段階・承認担当・実行条件をJSONで保持する。環境、対象プロジェクト、申請者の所属部署で一致・不一致を判定し、対象外の段階を除外する。担当プロジェクトのメンバーは誰か一人が承認すればその段階を完了できる。本人による承認を拒否し、対象の先行段階がすべて完了するまで後続を開かない。提出時の経路を保存し、公開ポリシーの変更は次の申請から適用する。""",
                (
                    Observation(
                        "Quint",
                        (
                            "approvalflow.joinTest",
                            "approvalflow.skipTest",
                            "approvalflow.firstThenJoinTest",
                        ),
                        r"""本人・重複の拒否、並列段階の両順序と条件外段階の合流を照合し、公開・利用の判断履歴を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_approval_reference_rule_rejects_self_early_join_and_foreign_progress",
                            "test_review_nodes_unit",
                        ),
                        r"""独立したPython参照規則の全到達状態を、Quint操作列と実装の段階選択へ再生する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_publication_waits_for_required_reviewers",),
                        r"""公開審査を実画面で進め、先行の片方だけでは後続に到達しないこと、両方が完了すると対象外の段階を待たずに後続を開始できること、提出済みの経路を保つことを照合する。 管理者詳細に残る判断段階が表示され、前提が揃うまでは最終段階を操作できず、提出者には承認ボタンがないことも確かめる。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_permission_influences",),
                        r"""先行承認、条件による段階の除外、担当所属と自己承認が個別に合流の判定を変える組を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""管理者と提供者は編集したい段階を図または選択欄で選び、並列・後続段階の追加、先行段階の複数選択、条件の編集、段階の削除を行える。""",
                (
                    Observation(
                        "実装検証",
                        ("test_design_review_flow", "test_unsaved_parallel_publication_convergence"),
                        r"""表示のみ：管理者はタスクから提供ガイドラインを直接開き、公開承認図と段階の設定を通常幅では左右、狭幅では上下で確認する。提供者に管理者の入口を表示しない。公開・利用の各編集で経路を組み、保存後に版・先行段階・担当・実行条件を読み戻す。品質管理とセキュリティの並列承認から公開責任者へ合流する例で、図と選択欄の同期、キーボードによる段階の選択・削除、削除後に残る先行段階を確認する。 全環境を対象とする未保存の並列二段階と合流先の設定、経路図の一致、保存済み設定が変わらないことも照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""管理者と提供者は未保存の図に申請者・所属・環境を指定し、実際の判定による経路・条件・担当候補と候補のいない段階を申請前に確認できる。公開審査の試行は管理者、利用審査の試行は指定した提供元の担当者に限る。""",
                (
                    Observation(
                        "Quint",
                        ("portalaccess.reviewTrialTest",),
                        r"""公開審査の試行は管理者、利用審査の試行は指定した提供元の担当者に限る。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_trial_review_flow",
                            "test_design_review_flow",
                            "test_provider_previews_unsaved_review",
                        ),
                        r"""表示のみ：未保存の段階を試行し、条件外、先行段階、候補の有無、閲覧範囲外の候補の人数表示と申請者本人の除外を照合する。利用・公開の保存済み設定と申請件数は変化しない。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_decision_replay.py::test_permission_influences`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_unit`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_integration`

- 受入テスト `packages/backend/tests/test_preflight.py::test_trial_review_flow`
- 公開操作 `portal/trialReviewFlow` → `packages/backend/tests/test_preflight.py::test_trial_review_flow`

- 受入テスト `packages/backend/tests/test_quint_approval_flow.py::test_skipped_stage_keeps_its_predecessor`
- 受入テスト `packages/frontend/tests/test_review_flow_editor.py::test_edit_restore_and_remove_review_node`
- 受入テスト `packages/frontend/tests/test_review_flow_editor.py::test_parallel_progress_labels`

- 受入テスト `packages/backend/tests/test_quint_approval_flow.py::test_review_nodes_unit`
- 受入テスト `packages/tools/tests/test_requirement_formalization.py::test_approval_reference_rule_rejects_self_early_join_and_foreign_progress`
- 受入テスト `packages/backend/tests/test_quint_approval_flow.py::test_parallel_review_integration`
- 受入テスト `packages/backend/tests/test_quint_approval_flow.py::test_invalid_review_graph`
- 受入テスト `tests/e2e/browser/test_review_flow.py::test_unsaved_parallel_publication_convergence` / `unconditional-convergence.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_review_flow.py::test_design_review_flow` / `approval-graph.png` / `review-policy-before.png` / `review-policy-persisted.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_review_flow.py::test_provider_previews_unsaved_review` / `unsaved-access-review.png` / `unsaved-ordered-access-review.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_publication_join.py::test_publication_waits_for_required_reviewers` / `publication-join-waiting.png` / `publication-join-ready.png` / `publication-join-complete.png` / `publication-join-admin-pending.png` / `publication-join-admin-final.png`

- 公開操作 `portal/publication_requests_api_publication_requests_get` → `packages/backend/tests/test_quint_approval_flow.py::test_parallel_review_integration`
- 公開操作 `portal/apply` → `packages/backend/tests/test_quint_approval_flow.py::test_parallel_review_integration`
- 公開操作 `portal/configure_publication_policy_api_publication_policy_put` → `packages/backend/tests/test_quint_approval_flow.py::test_parallel_review_integration`
- 公開操作 `portal/decide` → `packages/backend/tests/test_quint_approval_flow.py::test_parallel_review_integration`
- 公開操作 `portal/decidePersonal` → `packages/backend/tests/test_quint_approval_flow.py::test_parallel_review_integration`
- 公開操作 `portal/decide_publication_api_apis__key__publication_decisions_post` → `packages/backend/tests/test_quint_approval_flow.py::test_parallel_review_integration`
- 公開操作 `portal/detail` → `packages/backend/tests/test_quint_approval_flow.py::test_parallel_review_integration`
- 公開操作 `portal/edit_api_apis__key__put` → `tests/e2e/browser/test_review_flow.py::test_design_review_flow`
- 公開操作 `portal/publish` → `packages/backend/tests/test_quint_approval_flow.py::test_parallel_review_integration`
- 公開操作 `portal/read_publication_policy_api_publication_policy_get` → `packages/backend/tests/test_quint_approval_flow.py::test_parallel_review_integration`
- 公開操作 `portal/register` → `packages/backend/tests/test_quint_approval_flow.py::test_parallel_review_integration`
- 公開操作 `portal/requests` → `packages/backend/tests/test_quint_approval_flow.py::test_parallel_review_integration`

### 変更履歴

- 2026-12-28 AC-02・AC-03 規則変更なし：test_design_review_flow で管理者がタスクボードから公開条件と承認経路の編集に進むリンクも採取する。編集後の試行と保存の区別は変わらない。
- 2026-12-28 AC-03 規則変更なし：共通の認可モデルにログイン後の動画取得を追加した。portalaccess.reviewTrialTest で従来の操作権限を照合する。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：管理者が公開条件の編集を開く共通ナビの手順を調整し、承認順の編集結果を引き続き検証する。

- 2026-12-23 規則変更なし：提供元への明示共有問い合わせの2画面と7操作を共有認可モデル portalaccess に登録する。管理者のみ割当を行い、他の既存経路の許可範囲は変更しない。

- 2026-12-23 規則変更なし：個別値の表示情報を扱う組織モデルに変わっても、既存承認経路の試行は申請や保存を発生させないことを test_trial_review_flow で照合する。

- 2026-12-21 規則変更なし：共有の portalaccess に組織集計と移管・廃止の管理者専用の読み取りを登録し、この要件で扱う従来の許可範囲は変えない。

- 2026-12-21 規則変更なし：共有の portalaccess に停止理由の専用監査入口を登録し、この要件の許可範囲は維持する。

- 2026-12-20 規則変更なし：共通認可の経路一覧に本人の有効な利用権を集計する読み取りAPIを登録する。既存の許可条件は変えない。

- 2026-12-19 AC-01 規則変更なし：管理者の審査詳細で承認済み・承認待ち・未到達を分け、前提を満たす前に最終段階を操作せず、提出者には承認操作を表示しないことを照合する。
- 2026-12-19 AC-03 規則変更なし：test_provider_previews_unsaved_review で先行段階と未到達、担当候補の人数、本人除外、試行前後の保存済み設定を照合する。
- 2026-12-23 AC-02 規則変更なし：第19編8.5秒の全環境並列審査と合流の未保存状態を、条件付きの試行と区別して実画面で照合する。
- 2026-12-20 AC-02・AC-03 規則変更なし：管理者の公開承認を第19編の6場面として撮影する。環境別の公開試行2件はJSONと画面を比較し、保存は成功直後を記録する。原画と赤枠の案内画像を同じ版のJUnitに照合する。
- 2026-12-20 AC-02 規則変更なし：承認図と編集欄の同期、キーボードによる中間段階の削除と先行の保持、条件の再読込を実画面で照合する。
- 2026-12-20 AC-02 規則変更なし：320pxでも管理者専用の編集入口と審査タスクの絞り込みが接近しすぎないことを確認する。
- 2026-12-19 AC-02 規則変更なし：test_design_review_flow で管理者専用の入口、通常幅・狭幅の配置、保存済み版の更新と再読込を確認する。
- 2026-12-19 AC-03 規則変更なし：test_design_review_flow で公開承認の試行が試行APIだけを実行し、保存済み版を変えないことを確認する。
- 2026-12-18 AC-02 規則変更なし：390・1280・1440pxの明暗で、公開承認順の追加・保存をEnterで操作し、再読込後の先行段階を照合する。
- 2026-12-18 AC-03 規則変更なし：同じ幅と明暗で未保存の利用審査をEnterで試行し、閲覧範囲外の候補は人数だけを表示することを照合する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01 規則変更なし：公開の実画面で並列の先行段階、条件対象外、後続の開始と提出済み経路を照合する。
- 2026-12-11 AC-03 規則変更なし：提供者が未保存の経路に申請者・所属・環境を入力し、対象外と担当候補を確認する手順を追試する。

- 2026-12-09 規則変更なし：test_parallel_review_integration で自己承認と履歴の観測点を区別し、同一テスト内の別の失敗による誤検出を防ぐ。

- 2026-12-09 規則変更なし：利用権の状態遷移と名簿接続の移設後も、承認・却下・試行で同じ担当候補を返す。

- 2026-12-02 保存前の確認に合わせ、接続先・承認条件の展開と編集内容の確認を通る受入手順に更新した。

- 2026-12-02 経路の保存と提出後の判定だけを検証しており、提出前に担当不在や条件外の段階を確認できなかった。

- 2026-12-01 公開・利用審査の並列段階ごとに担当者を指定できるようになり、担当変更後も各段階の判断権限と合流条件を維持する。

- 2026-11-30 同じ版を読んだ二人の承認を重ね、競合後も両方の判断と履歴が残ることを確認する。

- 2026-11-29 公開・利用の審査を並行して進め、条件に該当する承認の全件完了を待てるように追加した。
- 2026-12-03 権限判定をCedarの共通境界に移し、この要件の公開操作と受入結果を照合する。
- 2026-12-04 承認フローの試行で提供者向けのルーターを参照する。
- 2026-12-04 AC-03 認可の要件から生成した同じ判定を単体と結合で再生する。
- 2026-12-05 AC-01 担当所属を兼ねる申請本人と二重承認を独立した判断結果で検証し、最終承認を実際の記録から確認する。
- 2026-12-05 月間p95の取得を認証済み利用者の経路に追加し、共有する認可モデルの portalaccess.reviewTrialTest で権限境界を照合する。
- 2026-12-05 商品の共有送信枠の参照・設定を提供元の経路に追加し、portalaccess.reviewTrialTest の許可範囲を照合する。
- 2026-12-05 作成専用画面に対応する認可対象を追加し、既存の利用者と管理者の権限で検証する。
- 2026-12-05 確定ダイアログで選択された監査理由と、従来の操作経路を確認する。
- 2026-12-05 共有する認可モデルにチャットと管理対象者の詳細を追加し、この要件の許可範囲を再確認した。
- 2026-12-05 旧版の提供終了操作を提供者の担当範囲に追加し、対象環境・終了日時・移行先の入力を形式モデルで確認する。
- 2026-12-07 規則変更なし：test_parallel_review_integration、test_portal_permissions_integration、test_portal_permissions_unit、test_review_nodes_unit が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-07 AC-01 規則変更なし：並列承認の本人・重複・早期合流・別環境干渉を独立Python参照規則の192決定で検査し、Quint操作列と実装へ再生する。

- 2026-12-18 AC-01 規則変更なし：関連する受入テストで、タスクボードの承認前確認を経て既存の審査・保存・表示の結果を照合する。
- 2026-12-27 AC-01 規則変更なし：先行承認、条件による段階の除外、担当所属と自己承認が個別に合流の判定を変える組を確認する。
- 2026-12-27 AC-03 規則変更なし：共有する権限判定の応答コードの検査式に識別子を付け、公開審査の判定の取り違えを区別する。""",
    ),
    RequirementSource(
        path="管理者は、利用者に周知するとき、通知を配信できる.md",
        identifier="REQ-062",
        title="**管理者**は、**利用者**に周知するとき、**通知**を配信できる",
        background=r"""**通知**は運営側や提供者から届く。""",
        purpose=r"""対象者が自分に関係する案内を確認済みか判別できるようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""管理者は全体または所属先へ、提供者は申請元へ送信できる。受信者はベルで確認して既読にでき、未読は個人別に管理する。""",
                (
                    Observation(
                        "Quint",
                        ("notifications.readTest",),
                        r"""同じ通知を二度開いても他の受信者の未読数を変えない。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_independent_notification_counts",
                            "test_governance_console",
                            "test_notification_read_state_is_personal",
                        ),
                        r"""管理者の全体・所属先への配信と提供者の申請元への配信、ベルの件数、二人の受信者それぞれの既読状態を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_notification_retry_keeps_audience_and_message",
                            "test_notification_result_distinguishes_global_and_product",
                            "test_send_notice_to_selected_audience",
                        ),
                        r"""送信前の取消や失敗では保存せず、再試行では宛先と入力内容を保つ。全体・所属先・申請元への送信後、既存の通知IDと宛先を送信者の結果と受信箱で照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_global_notice_does_not_require_project_membership",
                            "test_admin_confirms_exact_api_version_stop",
                        ),
                        r"""停止した版の操作と全利用者通知の配信を分け、同一通知の受信、所属なし、本人の既読非波及を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_key_and_mailbox_read_sets",),
                        r"""全体と二つの所属先の通知を同時に用意し、受信者別の対象行・件数・重複・既読の独立性を照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""送信先は登録したプロジェクト名と親部署で表示する。提供者にはAPI名・環境も表示する。未登録の名称は識別子で補う。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_notification_recipient_dropdown_uses_display_names",
                            "test_governance_console",
                            "test_unregistered_notice_recipient_shows_project_id",
                        ),
                        r"""表示のみ：管理者・提供者の実画面で登録名と親部署、商品名と環境、未登録時の識別子を確認し、選択した値を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_notification_result_distinguishes_global_and_product",),
                        r"""提供者の選択肢は商品・プロジェクト・環境を表示し、送信結果は商品と実際の配信範囲であるプロジェクトを示す。環境で宛先は絞らない。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_read_sets.py::test_key_and_mailbox_read_sets`
- 受入テスト `tests/e2e/browser/test_admin_api_stop_scene.py::test_admin_confirms_exact_api_version_stop` / `global-stop-notice-compose.png` / `global-stop-notice-sent.png` / `global-stop-notice-received.png` / `global-stop-notice-read.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_required_messages.py::test_global_notice_does_not_require_project_membership`
- 受入テスト `tests/e2e/browser/test_portal.py::test_governance_console` / `notices.png`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_notification_read_state_is_personal` / `notification-own-read.png` / `notification-other-unread.png`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_unregistered_notice_recipient_shows_project_id` / `notice-admin-project-fallback.png` / `notice-provider-project-fallback.png`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_notification_retry_keeps_audience_and_message` / `notice-send-retry.png` / `notice-send-result.png`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_notification_result_distinguishes_global_and_product` / `notice-result-global.png` / `notice-result-provider.png`
- 受入テスト `packages/frontend/tests/test_required_people_governance.py::test_send_notice_to_selected_audience`
- 受入テスト `packages/frontend/tests/test_notification_recipients.py::test_notification_recipient_dropdown_uses_display_names`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_read_history`
- 受入テスト `packages/backend/tests/test_required_messages.py::test_independent_notification_counts`
- 公開操作 `portal/inbox_api_notifications_get` → `packages/backend/tests/test_required_messages.py::test_independent_notification_counts`
- 公開操作 `portal/send_api_notifications_post` → `packages/backend/tests/test_required_messages.py::test_independent_notification_counts`""",
        rejected=r"""一人が読んだ時点で全員を既読にする方法は採用しない。

### 変更履歴

- 2026-12-29 AC-01・AC-02 規則変更なし：test_governance_console の共通手順では、上限超過後にメトリクスの表示指標と業務操作履歴のIDを直接指定する。
- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01、AC-02 規則変更なし：通知を作成中にタブから受信一覧を開けるようにし、取り消した入力欄が消えてから再作成と送信を確認する。
- 2026-12-27 AC-01 規則変更なし：「アクセス制御」で停止対象を確定した後、対象者へ届く通知を確認する。
- 2026-12-26 AC-01 規則変更なし：送信先の一覧と入力欄の選択が連動し、プロジェクトから全利用者に戻して一時停止を周知できることを確認する。

- 2026-12-23 AC-01：版を一時停止した管理者が、既存の全利用者向け通知を別操作で配信する。同じ通知ID・宛先・件名・本文を管理者の送信結果と利用者の受信箱で照合し、未所属でも受信できることと、本人の既読が他の利用者に波及しないことを確認する。

- 2026-12-23 規則変更なし：共通の test_governance_console の利用者削除を画面内の確定操作に合わせる。通知配信条件と検証は維持する。

- 2026-12-20 AC-01 規則変更なし：既存の送信応答が返す通知IDと配信範囲を送信者本人に表示する。取消・配信前失敗の無送信、再試行の入力保持、同じ通知の一回の記録を照合する。
- 2026-12-20 AC-02 規則変更なし：提供者は選択した商品と申請元を送信結果で確認できる。環境は選択用の文脈であり、受信者を絞る条件ではない。

- 2026-12-20 規則変更なし：共通の test_governance_console で、同じ429の履歴がプロジェクト別の期間上限と表示されることを確認する。通知の送受信と本人の既読は変えない。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-20 AC-01 規則変更なし：管理者の通知送信と、受信者の未読から既読への変化を390・1280・1440pxの明暗で同じ場面の原画・赤枠に記録する。
- 2026-12-11 AC-01 規則変更なし：管理者から全体と所属先に配信し、別々の実ブラウザーセッションで受信者ごとの未読数と既読状態を照合する。

- 2026-12-11 AC-02 規則変更なし：登録名を表示し識別子で送信する既存の受入結果に加え、管理者・提供者の画面で未登録のプロジェクトが識別子で表示されることを追試する。

- 2026-12-07 規則変更なし：test_governance_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-05 通知の番号選択に使う受信総数が、個人別の既読操作後も維持されることを検証する。

- 2026-11-25 #42 の送信先表示を通知の受入条件に加えた。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 管理・通知・掲載終了をたどる受入試験で、HTTPステータスの結果区分と絞り込み後のログ保存を確認する。
- 2026-11-30 画面への入口を目的別に変更したため、共通ナビゲーションから対象機能へ移動して検証する。
- 2026-12-02 受入試験で必須表示を含むAPI名のラベルから編集中の商品を操作する。
- 2026-12-03 規則変更なし：共通の受入シナリオで、集計から開いたログの時刻を東京の端末表示と照合する。
- 2026-12-04 受入テスト「governance_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 共有の受入試験で、メトリクスが示した時間帯からログを開いて既存の業務手順を検証する。
- 2026-12-05 招待・通知・ルール設定を専用画面で開き、キャンセルから戻って同じ操作を完了できることを受入テストで確認する。
- 2026-12-05 受入テスト「governance_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_governance_console の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-07 規則変更なし：test_read_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-01 規則変更なし：全体と二つの所属先の通知を同時に用意し、受信者別の対象行・件数・重複・既読の独立性を照合する。""",
    ),
    RequirementSource(
        path="管理者は、利用者の在籍状況が変わったとき、利用者を追加または削除できる.md",
        identifier="REQ-063",
        title="**管理者**は、**利用者**の在籍状況が変わったとき、**利用者**を追加または削除できる",
        background=r"""**管理者**は入退社に伴う利用資格の変更を扱う。""",
        purpose=r"""退職後の資格によるAPI利用を止めるため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""ユーザーの追加と削除を管理者に許可し、削除後は既発行の個人トークンによる利用も停止する。""",
                (
                    Observation(
                        "Quint",
                        ("portalaccess.adminTest",),
                        r"""管理者だけが利用者の詳細で権限と在籍状態を管理できる。""",
                    ),
                    Observation(
                        "Quint",
                        ("retirement.oldTokenTest",),
                        r"""発行済みトークンを削除の前後で再利用し、応答と転送回数を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_governance_console",
                            "test_cognito_member_lifecycle",
                            "test_invitation_profile_and_retirement",
                        ),
                        r"""招待・退職後の既発行資格は外部名簿との連携を含めて確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_invalid_invitation_email_can_be_corrected",
                            "test_invitation_email_feedback_is_scoped",
                        ),
                        r"""招待メールの形式不備をその欄に日本語で案内し、名簿は変わらない。入力を保って訂正した一件だけが登録され、同じ利用者のプロフィールを開ける。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_duplicate_invitation_keeps_input_until_corrected",),
                        r"""メールアドレスの重複で拒否されても入力を維持し、メールだけを訂正すると既存利用者を変えず新規1件になることを確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_member_removal_warns_about_issued_tokens", "test_confirm_member_removal"),
                        r"""削除対象とログイン・発行済みの個人トークンへの影響を確認に示す。明暗と広狭の4条件で取消時に削除が送られず同じ利用者が名簿に残ることを確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_admin_sees_only_confirmed_member_retirement",
                            "test_member_retirement_acknowledgement_is_exact",
                            "test_member_retirement_notice_stays_with_current_admin",
                        ),
                        r"""同名の別人と区別して名簿の対象行からアカウントの詳細に進む段階では削除を送らず、最後の管理者の剥奪と自分の削除を拒否する。対象の削除確定後に限り、同じ管理者の名簿で対象と発行済みの個人トークンへの影響を案内する。対象以外の名簿行は変わらず、確定しない応答や別の操作画面では通知しない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_external_directory_pagination",),
                        r"""実装の利用者一覧を開き、次ページの取得で外部名簿に同じトークンを渡すことを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""管理者は、利用者一覧の次のページをキーボードで開いたとき、結果の件数から続けて読める。詳細から戻ると、同じ検索条件とページで、開いた行が再び選べる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_member_cursor_restores_row",
                            "test_member_page_focuses_current_results",
                            "test_member_cursor_retries_return_without_losing_row",
                        ),
                        r"""表示のみ：キーボードで次のページを開き、表示中の名簿を取得できた場合だけ件数にフォーカスする。個別の管理画面から戻ると、同じ開始位置と検索条件で一覧を読み直し、開いた行と表のスクロール位置に戻る。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_unit`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_integration`

- 受入テスト `packages/backend/tests/test_quint_governance.py::test_retired_token_history`

- 受入テスト `tests/e2e/browser/test_portal.py::test_governance_console` / `member-removed.png`
- 受入テスト `tests/e2e/browser/test_member_removal_confirmation.py::test_member_removal_warns_about_issued_tokens` / `member-remove-before.png` / `member-remove-cancelled.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `packages/frontend/tests/test_required_people_governance.py::test_confirm_member_removal`
- 受入テスト `tests/e2e/browser/test_chapter17_member_retirement.py::test_admin_sees_only_confirmed_member_retirement` / `member-retirement-selected-row.png` / `member-retirement-result.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/frontend/tests/test_member_retirement_notice.py::test_member_retirement_acknowledgement_is_exact`
- 受入テスト `packages/frontend/tests/test_member_retirement_notice.py::test_member_retirement_notice_stays_with_current_admin`

- 受入テスト `tests/e2e/browser/test_portal.py::test_governance_console` / `members.png`
- 受入テスト `tests/e2e/aws/test_portal.py::test_cognito_member_lifecycle`
- 受入テスト `packages/backend/tests/test_required_people.py::test_invitation_profile_and_retirement`
- 公開操作 `portal/invite_api_members_post` → `packages/backend/tests/test_required_people.py::test_invitation_profile_and_retirement`
- 公開操作 `portal/list_members_api_members_get` → `packages/backend/tests/test_required_people.py::test_invitation_profile_and_retirement`
- 受入テスト `packages/backend/tests/test_required_member_directory.py::test_external_directory_pagination`
- 受入テスト `tests/e2e/browser/test_member_cursor_return.py::test_member_cursor_retries_return_without_losing_row` / `member-retry-error.png` / `member-retry-returned.png` / `member-restart-conflict.png` / `member-restarted-first.png`　必須条件 `mobile-dark` `desktop-light`
- 受入テスト `tests/e2e/browser/test_member_cursor_return.py::test_member_cursor_restores_row` / `member-cursor-return.png`
- 受入テスト `packages/frontend/tests/test_list_return.py::test_member_page_focuses_current_results`
- 公開操作 `portal/managed_profile_api_members__subject__profile_get` → `packages/backend/tests/test_required_people.py::test_invitation_profile_and_retirement`
- 公開操作 `portal/remove_member_api_members__subject__delete` → `packages/backend/tests/test_required_people.py::test_invitation_profile_and_retirement`
- 公開操作 `portal/update_managed_profile_api_members__subject__profile_patch` → `packages/backend/tests/test_required_people.py::test_invitation_profile_and_retirement`
- 受入テスト `packages/frontend/tests/test_portal_usability.py::test_invitation_email_feedback_is_scoped`
- 受入テスト `tests/e2e/browser/test_invitation_format_correction.py::test_invalid_invitation_email_can_be_corrected` / `invite-email-format-rejected.png` / `invite-email-corrected-roster.png` / `invite-email-corrected-profile.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_duplicate_member_invitation.py::test_duplicate_invitation_keeps_input_until_corrected` / `duplicate-invitation-error.png` / `corrected-invitation-added.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`""",
        rejected=r"""ユーザーを削除した後も個人トークンの期限まで利用を許す方法は採用しない。

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：test_governance_console の共通手順では、上限超過後にメトリクスの表示指標と業務操作履歴のIDを直接指定する。
- 2026-12-28 AC-01 規則変更なし：共通の認可モデルにログイン後の動画取得を追加した。portalaccess.adminTest で従来の操作権限を照合する。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-02 規則変更なし：ユーザー管理のタブと検索結果と詳細画面の戻り先で同じURLを使い、同じ検索対象なら選択行とページを復元する。
- 2026-12-27 AC-01 規則変更なし：利用者の削除を検証する共通テストで、通知の再作成前に受信一覧への復帰を確認する。
- 2026-12-26 AC-01 規則変更なし：ユーザーの追加では登録先と招待する利用者の入力欄を並べ、選んだ所属と役割を確認できるようにした。

- 2026-12-23 規則変更なし：提供元への明示共有問い合わせの2画面と7操作を共有認可モデル portalaccess に登録する。管理者のみ割当を行い、他の既存経路の許可範囲は変更しない。

- 2026-12-23 AC-01 規則変更なし：第17編の退任対象を、名簿のメールアドレスとアカウント識別子で区別して詳細へ進む直前に撮影する。送信前に名簿は変わらず、最後の管理者と操作中の管理者本人は既存の規則で保護されることを照合する。

- 2026-12-23 AC-01 規則変更なし：対象とログイン・発行済みの個人トークンへの影響を画面内に示し、取消では削除せず確定結果と同じ対象を照合する。

- 2026-12-22 AC-01 規則変更なし：利用者の削除を正規の応答で確認したときだけ、同じ管理者の名簿に対象と発行済みの個人トークンへの影響を表示する。

- 2026-12-21 規則変更なし：共有の portalaccess に組織集計と移管・廃止の管理者専用の読み取りを登録し、この要件で扱う従来の許可範囲は変えない。

- 2026-12-21 規則変更なし：共有の portalaccess に停止理由の専用監査入口を登録し、この要件の許可範囲は維持する。

- 2026-12-20 規則変更なし：共通の test_governance_console で、同じ429の履歴がプロジェクト別の期間上限と表示されることを確認する。名簿と利用者の管理は変えない。

- 2026-12-20 規則変更なし：共通認可の経路一覧に本人の有効な利用権を集計する読み取りAPIを登録する。既存の許可条件は変えない。

- 2026-12-19 AC-01 規則変更なし：招待メールの形式不備を既存の入力位置に日本語で案内する。HTTP 422と登録の規則は変えず、保持した入力を訂正すると一件だけ登録され、同じ利用者のプロフィールで確認できることを検査する。

- 2026-12-18 AC-01 規則変更なし：既発行の個人トークン停止を削除の確認に明記し、取り消しても送信せず同じ利用者が残ることを検査する。削除・認可の条件は変えない。

- 2026-12-17 AC-01 規則変更なし：招待時に既存のメールアドレスで拒否されたあと、入力を保って訂正できることを合成で確認する。

- 2026-12-17 AC-02 規則変更なし：名簿の二ページ目へ戻る際の競合を一時障害や該当なしと区別し、先頭から読み直すと同じ条件を使って初回ページが表示され、以前の行を選ばないことを狭幅・広幅で確認する。

- 2026-12-16 AC-02 規則変更なし：詳細から戻るときの一時障害で行を誤選択せず、再取得に成功すれば同じ行に戻り、条件を変えた場合は以前の行を復元しないことを確認する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-15 AC-02 規則変更なし：390pxと1440pxで名簿の詳細と一覧を往復し、戻るリンクでもブラウザーの戻る操作でも、Web Storageの保存値が変わらず、一時的な変更も発生しないことを確認する。
- 2026-12-14 AC-02 規則変更なし：名簿の次ページで結果にフォーカスし、個別管理から同じ条件と行へ戻る表示を、在籍と権限の規則から分けて検証する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-10 AC-01 規則変更なし：外部名簿で次ページを開くとき、公開カーソルを外部名簿に渡すことを受入テストで確認する。

- 2026-12-09 規則変更なし：Cognitoの接続設定を共通化し、招待・照会・更新・削除の既存結果を照合する。

- 2026-12-07 規則変更なし：test_governance_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 追加後と削除後の利用者一覧をそれぞれ保存するため。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 同じ発行済み個人トークンが削除後に転送されないことを確認する。
- 2026-11-29 管理者判定の関数名を統一し、招待からプロフィール変更・退会までの公開操作を受入テストに対応付けた。
- 2026-11-29 管理・通知・掲載終了をたどる受入試験で、HTTPステータスの結果区分と絞り込み後のログ保存を確認する。
- 2026-11-30 画面への入口を目的別に変更したため、共通ナビゲーションから対象機能へ移動して検証する。
- 2026-12-01 削除対象を利用者識別子から解決し、ログイン名をURLに含めずに削除できるようにした。
- 2026-12-02 Cognitoの更新資格で開いた画面セッションを使い、既存の利用権と業務操作を検証する。
- 2026-12-02 受入試験で必須表示を含むAPI名のラベルから編集中の商品を操作する。
- 2026-12-03 規則変更なし：共通の受入シナリオで、集計から開いたログの時刻を東京の端末表示と照合する。
- 2026-12-03 権限判定をCedarの共通境界に移し、この要件の公開操作と受入結果を照合する。
- 2026-12-04 利用停止したトークンの履歴を新しい利用者向けAPI配置で確認する。
- 2026-12-04 AC-01 認可の要件から生成した同じ判定を単体と結合で再生する。
- 2026-12-04 受入テスト「governance_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 月間p95の取得を認証済み利用者の経路に追加し、共有する認可モデルの portalaccess.adminTest で権限境界を照合する。
- 2026-12-05 商品の共有送信枠の参照・設定を提供元の経路に追加し、portalaccess.adminTest の許可範囲を照合する。
- 2026-12-05 共有の受入試験で、メトリクスが示した時間帯からログを開いて既存の業務手順を検証する。
- 2026-12-05 作成専用画面に対応する認可対象を追加し、既存の利用者と管理者の権限で検証する。
- 2026-12-05 受入テスト「governance_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 portalaccess.adminTest に管理対象者の詳細を加え、名簿の検索・権限変更との分離を確認する。
- 2026-12-05 旧版の提供終了操作を提供者の担当範囲に追加し、対象環境・終了日時・移行先の入力を形式モデルで確認する。
- 2026-12-07 規則変更なし：test_portal_permissions_integration、test_portal_permissions_unit、test_retired_token_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-01 規則変更なし：共有する権限判定の応答コードの検査式に識別子を付け、公開審査の判定の取り違えを区別する。""",
    ),
    RequirementSource(
        path="管理者は、利用者を属性で分類するとき、メタデータを設定できる.md",
        identifier="REQ-064",
        title="**管理者**は、**利用者**を属性で分類するとき、**メタデータ**を設定できる",
        background=r"""利用者は部署やプロジェクトを兼務する。所属会社、雇用区分、役職などの分類も組織ごとに異なる。""",
        purpose=r"""**メタデータ**で利用者を分類すれば、管理者が新しい分類を追加できる。利用者はプロフィールで自分の値を確認できる。""",
        conditions=(
            Policy(
                "AC-01",
                r"""メタデータのナビゲーションに各項目を表示する。属性一覧では部署とプロジェクトを「標準項目」と表示する。部署とプロジェクトの一覧には確認できる内容を示し、件数を左、管理者の作成リンクを右に配置する。管理者は項目を登録し、値をグループとして作成して、利用者とグループ内の役割を割り当てる。値の名称を公開する設定と、所属者名簿の閲覧権限を個別に扱う。提供者が指定した任意属性の値はAPI商品の公開条件に使える。""",
                (
                    Observation(
                        "Quint",
                        ("audience.visibilityTest",),
                        r"""提供元・所属・属性を区別してカタログの公開判定を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_metadata_groups_and_visibility",
                            "test_metadata_value_becomes_catalog_audience",
                        ),
                        r"""部署・プロジェクトと任意属性の作成、非公開の値を公開先の候補に出さないこと、公開先の変更で自動承認を変えないことを確認する。属性値の名前が読めても名簿や制限商品は出ず、所属者が商品を見つけても利用申請は別に必要なことを、390pxと通常幅の明暗で照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_attribute_value_recovers_from_invalid_identifier",),
                        r"""390pxと通常幅の明暗で識別子の形式エラーを欄に結び付け、名称と上位の値を保持し、修正後の保存を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_admin_assigns_exact_attribute_member",),
                        r"""管理者画面：幅3種類の明暗で、任意属性の同じ値と同名の利用者二人を区別し、選んだ一人をリーダーではなくメンバーとして保存する。再読込後の名簿と本人の値を照合し、他人の所属、所属プロジェクト、管理者権限を変えないことを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""利用者は自分のプロフィールで設定値とグループ内の役割を確認できる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_profile_lists_assigned_values_and_roles",
                            "test_metadata_assignment_console",
                        ),
                        r"""390pxと通常幅の明暗で管理者が割り当てた値と役割を本人のプロフィールに照合する。他人の値と役割は出ない。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_mobile_department_directory` / `mobile-department-directory.png`


- 受入テスト `tests/e2e/browser/test_chapter17_attribute_assignment.py::test_admin_assigns_exact_attribute_member` / `chapter17-selected-attribute-member.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_metadata_console.py::test_metadata_assignment_console` / `user-metadata.png` / `metadata-role-assigned.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_unit_input_recovery.py::test_attribute_value_recovers_from_invalid_identifier` / `attribute-invalid-390-light.png` / `attribute-corrected-390-light.png` / `attribute-invalid-390-dark.png` / `attribute-corrected-390-dark.png` / `attribute-invalid-1440-light.png` / `attribute-corrected-1440-light.png` / `attribute-invalid-1440-dark.png` / `attribute-corrected-1440-dark.png`
- 受入テスト `tests/e2e/browser/test_metadata_product_audience.py::test_metadata_value_becomes_catalog_audience` / `metadata-standard-fields.png` / `metadata-value-and-role.png` / `metadata-selected-for-product.png` / `metadata-assigned-catalog.png` / `metadata-public-name-no-roster.png` / `metadata-unassigned-catalog.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_user_metadata.py::test_metadata_groups_and_visibility`
- 受入テスト `packages/backend/tests/test_user_metadata.py::test_metadata_audience_and_transfer`
- 受入テスト `packages/frontend/tests/test_required_people_metadata.py::test_profile_lists_assigned_values_and_roles`
- 受入テスト `packages/backend/tests/test_required_metadata.py::test_public_metadata_restricts_catalog_to_direct_value_members`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_audience_policy`""",
        rejected=r"""部署以外の属性を一律にプロジェクトとして扱うと、所属会社や雇用区分を登録しただけでAPIの利用範囲が変わる。

### 変更履歴

- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：組織と属性一覧のタブをそろえ、狭い画面での移動と公開範囲への反映を確かめる。
- 2026-12-27 AC-01 規則変更なし：部署名から詳細を開く説明に合わせ、幅320pxでも説明・作成操作・一覧の間に余白があることを確認する。

- 2026-12-26 AC-01 規則変更なし：利用者管理から属性の一覧へ移る入口をそろえ、選んだ属性値の所属を確認する。

- 2026-12-24 AC-01 規則変更なし：公開が許可された属性値が商品の公開候補に表示されない負例で、表示する値と既存観測点を維持する。

- 2026-12-23 AC-01 規則変更なし：第17編の任意属性「担当領域」の値「倉庫運用」に、選んだ利用者だけをメンバーとして割り当てる画面を3種類の幅の明暗で照合する。現行の個別フォームを使い、名簿・利用権・公開範囲の規則は変えない。

- 2026-12-19 AC-01 規則変更なし：任意属性名の公開、名簿閲覧、商品の表示範囲と利用申請が別であることを、同じ属性と商品、所属・非所属の通常画面で比較する。

- 2026-12-19 AC-02 規則変更なし：管理者が割り当てた任意の値・役割と本人のプロフィールを390pxと通常幅の明暗で照合する。

- 2026-12-19 AC-01 規則変更なし：test_metadata_value_becomes_catalog_audience で非公開の属性値を提供者の商品公開候補に表示しないことを確認する。

- 2026-12-18 AC-01 規則変更なし：test_metadata_value_becomes_catalog_audience で、任意属性の設定・公開条件・閲覧を390pxと通常幅の明暗で確認する。

- 2026-12-16 AC-01 表示改善：属性値の作成で既存の識別子エラーを該当欄に結び、名称・識別子・上位の値を保持する。APIの形式判定や保存・権限の規則は変更しない。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01 規則変更なし：標準項目・任意属性・名簿と商品の公開条件を実画面で照合する。

- 2026-12-11 AC-02 規則変更なし：本人の属性値と役割が表示され、別の利用者の値・役割が表示されないことを実画面で確認する。

- 2026-11-25 #51 のプロフィール表示と属性別の閲覧制御を受入テスト欄から追跡できるようにした。
- 2026-11-25 属性名の公開範囲と本人のプロフィール表示を単体テストでも確認できるようにした。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 複数の公開条件を追加・解除した後の閲覧可否を検査する。
- 2026-11-29 属性・プロフィールの一覧リンクから移動し、割り当てた属性が本人に表示されることを検証する。
- 2026-11-30 画面への入口を目的別に変更したため、共通ナビゲーションから対象機能へ移動して検証する。
- 2026-12-02 AC-01 規則変更なし：標準項目の表示名を明確にし、一覧の件数と作成操作の配置を揃えた。

- 2026-12-02 未登録・1件・複数件の部署一覧で、幅320pxの作成操作と内容の間隔を測定する。
- 2026-12-07 規則変更なし：test_audience_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="管理者は、商品の公開を審査するとき、承認順を設定できる.md",
        identifier="REQ-065",
        title="**管理者**は、**商品**の公開を審査するとき、**承認順**を設定できる",
        background=r"""<!-- 形式モデル recovery/interleavings.qnt -->

所属プロジェクトのメンバーは誰でも商品の提供と利用を申請できる。登録者は公開責任を提供プロジェクトに置くか、個人を指名する。""",
        purpose=r"""商品を登録する人と掲載を判断する人の責任を区別し、必要な部署やプロジェクトが順に仕様を確認できるようにする。""",
        conditions=(
            Policy(
                "AC-01",
                r"""管理者は提供ガイドラインと公開に必要な承認段階を定める。初期設定は管理者承認の一段。申請時の順番を保持し、申請者本人と順番が来ていない人の判断を拒否する。最終承認で接続が確認できたときに掲載する。接続に失敗した場合は同じ申請・版の最終承認を待ち、復旧後に再試行すると公開版が一つだけ記録される。""",
                (
                    Observation(
                        "Quint",
                        ("publication.orderedTest",),
                        r"""定めた順番に従って最終承認を終えた時点で一版だけ掲載する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_publication_keeps_submitted_order",),
                        r"""公開の承認順を管理画面で変更しても、提出済みの申請は元の段階で進み、新しい申請だけが更新後の順番で進むことを確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_publication_task_shows_only_matching_review_material",),
                        r"""390pxと通常幅の明暗で、審査に使う改訂番号、OpenAPIに記載されたAPI版、公開対象環境を、同じ改訂のときに判断理由欄と同じ画面で表示する。提供者が編集して再申請したとき、古いタスクに新しい版や環境を表示しない。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""接続確認の失敗時は同じ審査段階を保ち、再試行の成功時に一版だけ掲載する。""",
                (
                    Observation(
                        "Quint",
                        ("publication.retryTest",),
                        r"""接続確認の失敗時は同じ審査段階を保ち、再試行の成功時に一版だけ掲載する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_retry_publication_check_from_task", "test_failed_probe_keeps_draft"),
                        r"""接続確認失敗の応答を隔離ブラウザーで受けた後、同じ申請・判断理由で再試行し、公開版が一つだけ増えることを確認する。390pxと通常幅の明暗で、失敗中は提供一覧が承認待ちで商品詳細は未掲載、利用者のカタログにも表示されず、復旧後は再読込した同じ商品の提供一覧・商品詳細・カタログで同じ公開版に到達する。別のAPI試験では接続先を模擬し、失敗後の下書きと再公開版を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_stale_publication_tab_keeps_one_release",),
                        r"""390pxと通常幅の明暗で、二つのタブから同じ改訂を通常の確認操作で承認する。古い方は成功を表示せず最新のタスクに戻り、先の判断理由・公開版・改訂だけが残ることを照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""申請中の登録内容の編集、申請取り下げ、却下で審査を終了する。再申請は最初の段階から始める。""",
                (
                    Observation(
                        "Quint",
                        ("publicationchanges.restartTest",),
                        r"""編集・取り下げ・却下で審査が閉じ、再申請後も以前の判断は無効となる。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_publication_rejection_and_edits",
                            "test_provider_sees_next_review_after_termination",
                        ),
                        r"""編集・取下げ・却下後の商品版と申請状態を実装再生で確認する。画面から取下げ・却下後に再申請し、最新の順序の最初から始まり以前の判断を引き継がないことを確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""利用の条件は商品の提供プロジェクトが環境別に設定する。自動承認、個人・管理者・指定組織のリーダーなどの承認、これらの順序を指定できる。

提供元の管理・代理審査権限を持たない指名者が承認完了後に再送すると、現在の担当から外れているため403となる。提供元の担当者が同じ操作を再送すると、判断権限を確認した後、既に完了した申請として409となる。""",
                (
                    Observation(
                        "Quint",
                        ("usagereview.orderedTest",),
                        r"""指名された利用者と提供プロジェクトのリーダーが順に承認したときに利用権を発行する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_named_and_project_usage_approvals",),
                        r"""個人指名とプロジェクトリーダーの所属判定を利用申請APIで確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_provider_keeps_distinct_review_routes",
                            "test_provider_edits_sandbox_requirements",
                        ),
                        r"""検証の自動承認と本番の段階承認を提供者の画面で指定・読み戻しし、同じ商品の各申請が環境別に進むことを照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_provider_previews_department_then_provider",),
                        r"""検証では未保存の承認順を画面で選べる。保存後は本番の設定を保ち、同じ申請について所属部署のリーダー、提供者の順に判断した後だけ検証で呼び出せることを照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""管理者がタスクボードから初回公開の最終承認を行い、実際の接続確認が成功した同じ商品・改訂の第1版を読み戻せたときだけ、元の一覧へ戻った本人に公開版、接続確認の成功、判断理由、同じ応答のリクエストIDを一度表示する。デモの接続処理、失敗、別商品・別改訂、画面移動、権限変更、別セッション、再読込や完了履歴から成功を表示しない。公開・審査権限やAPIの契約は変えない。""",
                (
                    Observation(
                        "実装検証",
                        ("test_first_publication_shows_verified_receipt",),
                        r"""表示のみ：実際のHTTPS接続確認の失敗後、同じ公開審査を再試行する。同じ応答の商品・改訂・リクエストIDと読み戻した最初の公開版を照合し、その操作に限り一時的な成功を表示する。再読込後や履歴から成功を推測しない。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_receipt_starts_only_for_initial_selected_review",
                            "test_receipt_requires_correlated_publish_and_readback",
                            "test_decision_records_only_the_post_response_trace",
                            "test_return_to_board_shows_receipt_once_to_original_session",
                        ),
                        r"""表示のみ：不一致やデモでは受領を作らず、元の本人が同じ操作から戻る場合だけ一度表示する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_chapter11_environment_conditions.py::test_provider_edits_sandbox_requirements` / `sandbox-environment-requirements.png` / `sandbox-environment-fields.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_publish_and_apply_from_product_page` / `review-progress.png`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_provider_sees_next_review_after_termination` / `withdrawn-restarted.png` / `rejected-restarted.png`
- 受入テスト `tests/e2e/browser/test_publication_retry.py::test_retry_publication_check_from_task` / `publication-retry-submitted.png` / `publication-check-failed.png` / `publication-check-retried.png` / `publication-check-one-release.png` / `publication-retry-inventory-pending.png` / `publication-retry-detail-unlisted.png` / `publication-retry-catalog-unlisted.png` / `publication-retry-inventory-published.png` / `publication-retry-detail-release.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_publication_stale_approval.py::test_stale_publication_tab_keeps_one_release` / `publication-stale-before.png` / `publication-stale-refreshed.png` / `publication-stale-history.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_publication_first_receipt.py::test_first_publication_shows_verified_receipt` / `first-publication-receipt.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/frontend/tests/test_publication_receipt.py::test_receipt_starts_only_for_initial_selected_review`
- 受入テスト `packages/frontend/tests/test_publication_receipt.py::test_receipt_requires_correlated_publish_and_readback`
- 受入テスト `packages/frontend/tests/test_publication_receipt.py::test_decision_records_only_the_post_response_trace`
- 受入テスト `packages/frontend/tests/test_publication_receipt.py::test_return_to_board_shows_receipt_once_to_original_session`
- 受入テスト `tests/e2e/browser/test_publication_review_material.py::test_publication_task_shows_only_matching_review_material` / `review-material-matching.png` / `review-material-stale.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_publication_policy_snapshot.py::test_publication_keeps_submitted_order` / `saved-next-review-policy.png` / `old-review-order-kept.png` / `original-order-published.png`
- 受入テスト `tests/e2e/browser/test_usage_review_policy.py::test_provider_keeps_distinct_review_routes` / `saved-environment-routes.png`
- 受入テスト `tests/e2e/browser/test_usage_review_policy.py::test_provider_previews_department_then_provider` / `department-provider-before-save.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_integrations.py::test_failed_probe_keeps_draft`

- 受入テスト `packages/backend/tests/test_quint_publication.py::test_publication_review`
- 受入テスト `packages/backend/tests/test_quint_publication.py::test_publication_rejection_and_edits`
- 受入テスト `packages/backend/tests/test_quint_publication.py::test_named_and_project_usage_approvals`

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：test_publish_and_apply_from_product_page で、公開審査の進捗を確認した後、利用者が一覧から直接タグを指定し、条件を解除できることを確認する。
- 2026-12-28 AC-01・AC-04・AC-02・AC-03・AC-05 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：隔離した受入試験で公開審査の再試行と、自動承認で本番が利用中になる場面を区別して記録する。
- 2026-12-27 AC-04 規則変更なし：タスクから開いた商品の操作と公開審査の再確認を、新しいタブ配置で照合する。
- 2026-12-26 AC-03 規則変更なし：test_provider_edits_sandbox_requirements の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-23 AC-03 規則変更なし：test_provider_previews_department_then_provider で、検証の承認順を選択しても保存前は更新せず、保存後は本番の設定を保ち、所属部署のリーダーから提供者へ実際に引き継ぐことを確認する。
- 2026-12-23 AC-05 UI表示追加：実HTTPS接続と同じ初回公開版を読み戻したときの受領表示を、既存の公開判定とは別の受入条件として定める。失敗・デモ・別の操作や本人・再読込では成功を推測せず、既存AC-04の業務規則、認可とAPI契約を維持する。
- 2026-12-21 AC-04 規則変更なし：提供者が画面から送信した公開申請と、審査者の最終接続確認の失敗・再試行を同じ商品ID・審査版で照合する。
- 2026-12-19 AC-04 規則変更なし：test_stale_publication_tab_keeps_one_release で古い審査タブを最新の一覧に戻し、先の判断理由と単一の公開版が保たれることを照合する。
- 2026-12-19 AC-01 規則変更なし：test_publication_task_shows_only_matching_review_material で同じ改訂の定義版と対象環境を示し、再申請の資料を前の改訂のタスクへ混ぜないことを確認する。
- 2026-12-21 AC-04 規則変更なし：test_retry_publication_check_from_task の承認理由と合成接続エラーの再試行を、3画面幅の明暗で撮影し、同じ提供商品の公開まで照合する。

- 2026-12-19 AC-04 規則変更なし：test_retry_publication_check_from_task で、接続確認の失敗中と復旧後を提供一覧・商品詳細・カタログで読み直し、同じ商品と単一の公開版を照合する。
- 2026-12-19 AC-04 規則変更なし：接続未確認からの失敗表示を同じ申請・改訂に結び付け、別の改訂の結果として表示しない。
- 2026-12-18 AC-01 規則変更なし：関連する受入テストで、タスクボードの承認前確認を経て既存の審査・保存・表示の結果を照合する。
- 2026-12-27 AC-03 規則変更なし：並列承認の一方の応答消失、同じ版での再送、最新版からの再試行と合流後の履歴を照合する。""",
        rejected=r"""商品の登録者が自分の申請だけで公開を確定する方法は採用しない。

### 変更履歴

- 2026-12-23 AC-03 規則変更なし：test_provider_edits_sandbox_requirements で検証と本番の審査を区別し、提供者の現行編集画面から保存した検証環境の条件を実際の申請結果と照合する。

- 2026-12-14 規則変更なし：test_publish_and_apply_from_product_page の申請前の仕様確認を第04編の撮影と共通化し、応答仕様と実行不可の検査を維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-03 規則変更なし：提供者が環境別の承認経路を保存し、検証と本番の申請がそれぞれの経路で進むことを追試する。

- 2026-12-11 AC-01 規則変更なし：管理画面で承認順を変更しても、提出済みの申請は元の順で完了することを追試する。

- 2026-12-11 AC-04 規則変更なし：接続失敗で同じ段階と入力を保持し、再試行で公開版を一つだけ作ることを操作ガイドと画面で追試する。

- 2026-12-11 AC-02 規則変更なし：掲載に至らなかった審査は終了し、再申請は設定済みの最初の段階から始まることを操作ガイドと照合する。

- 2026-12-07 規則変更なし：test_publish_and_apply_from_product_page でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-02 保存前の確認に合わせ、接続先・承認条件の展開と編集内容の確認を通る受入手順に更新した。

- 2026-11-28 提供・利用の固定ロールを廃止し、責任の指定と公開・利用の承認順で管理するため追加した。
- 2026-11-28 最終承認の接続失敗と復旧時の再試行を検証対象に加えた。
- 2026-11-28 保存した順番で公開審査が進み、次の管理者を示す画面を追加した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 公開申請を判断する役割を型で区別する。指名されていた人と提供元の担当者による承認完了後の再送を区別する。業務判定からHTTP応答への対応を実装再生で照合する。
- 2026-11-29 商品登録から公開・利用申請に進む受入試験で、必須を明示したAPI識別名の入力欄を指定する。
- 2026-12-02 商品公開の受入テストでは、定義ファイルのタイトルが必須のAPI名欄に反映されたことを確認して公開申請する。
- 2026-12-02 商品登録から公開・利用申請までの試験で、必須のAPI名を入力し候補から商品タグを選ぶ。
- 2026-12-02 商品登録時にタグの自動入力と取り消しを行っても、公開から利用申請まで進めることを受入テストで確認する。
- 2026-12-04 掲載依頼の審査を提供者向けAPIの移動先で検証する。
- 2026-12-04 受入テスト「publish_and_apply_from_product_page」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「publish_and_apply_from_product_page」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_publish_and_apply_from_product_page の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-07 規則変更なし：test_named_and_project_usage_approvals、test_publication_rejection_and_edits、test_publication_review が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="管理者は、管理者の担当者が変わったとき、利用者の管理者権限を変更できる.md",
        identifier="REQ-066",
        title="**管理者**は、**管理者**の担当者が変わったとき、**利用者**の管理者権限を変更できる",
        background=r"""<!-- 形式モデル recovery/interleavings.qnt -->

運用担当者は個人のメールアドレスでログインし、複数人で管理業務を分担する。""",
        purpose=r"""担当者の交代時に、個人の認証情報や MFA を他人に渡さずに引き継ぐため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""管理者はユーザー管理で登録済みの人に管理者権限を付与・剥奪できる。プロジェクトの所属を保ち、操作後のリクエストから権限を反映する。一般利用者の自己昇格と最後の一人の剥奪を拒否する。""",
                (
                    Observation(
                        "Quint",
                        ("administrators.handoverTest",),
                        r"""二人の担当者が付与・剥奪を行い、それぞれが同一セッションで管理画面を利用できるかを観測する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_manage_admin_role", "test_handover_keeps_selected_account_project"),
                        r"""390pxと通常幅の明暗で、選んだアカウントの管理者権限を付与・剥奪して表示と元の所属を照合する。元の管理者は維持する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_admin_removal_preserves_other_memberships",),
                        r"""管理者を削除した後の名簿・所属・再試行と監査件数を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_business_examples",),
                        r"""最後の一人の剥奪から引継ぎまで、各段階の応答、確定行、監査件数を独立した業務例と比較する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""最初の権限変更で既存の管理者を引き継ぐ。対象者はアカウントの識別子で照合する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_external_admin_handover",),
                        r"""Cognito のページ送り、障害と識別子の不一致を外部名簿の応答で確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_first_admin_grant_preserves_existing_account",
                            "test_handover_keeps_selected_account_project",
                        ),
                        r"""業務画面：同じ氏名の二人がいる合成名簿からユーザー名で選んだアカウントだけを変更し、初回の変更で既存の管理者を残す。外部名簿のページ送りや識別子照合はAPIの試験で確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_decision_replay.py::test_business_examples`
- 受入テスト `packages/backend/tests/test_operation_effects.py::test_admin_removal_preserves_other_memberships`
- 受入テスト `packages/frontend/tests/test_portal_access_boundaries.py::test_admin_role_changes_respect_confirmation_and_actor`

- 受入テスト `packages/backend/tests/test_quint_administrators.py::test_admin_role_handover`
- 受入テスト `packages/backend/tests/test_required_member_directory.py::test_external_admin_handover`
- 公開操作 `portal/update_admin_role_api_members__subject__admin_role_put` → `packages/backend/tests/test_required_member_directory.py::test_external_admin_handover`
- 受入テスト `tests/e2e/browser/test_admin_handover_identity.py::test_first_admin_grant_preserves_existing_account` / `admin-handover-before.png` / `admin-handover-selected.png` / `admin-handover-after.png`
- 受入テスト `tests/e2e/browser/test_admin_roles.py::test_manage_admin_role` / `multiple-admins.png` / `admin-role-same-membership.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_chapter17_admin_handover.py::test_handover_keeps_selected_account_project` / `handover-selected-account-before.png` / `handover-selected-account-after.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`""",
        rejected=r"""一つの管理者アカウントを共有すると、権限変更の実行者を識別できない。

### 変更履歴

- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：ユーザーと管理者の表示を切り替え、対象アカウントを確認して権限を変更する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-23 AC-01 規則変更なし：test_handover_keeps_selected_account_project で選んだアカウントと所属を付与前後で照合する。

- 2026-12-23 AC-02 規則変更なし：同名の別アカウントと元の管理者を変更しない同一版の画面検証を追加する。

- 2026-12-19 AC-01 規則変更なし：通常の付与・剥奪で選んだ一人の所属と既存管理者を維持し、画面の結果を390pxと通常幅の明暗で確認する。

- 2026-12-11 AC-02 規則変更なし：同じ氏名で別のアカウントを用い、管理画面の対象と初回の変更後に残る既存管理者を照合する。

- 2026-12-09 規則変更なし：管理者権限の更新に共通の名簿接続を使い、更新後の権限を照合する。

- 2026-12-07 規則変更なし：test_manage_admin_role でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-28 管理者を個人単位で追加・交代できるようにした。
- 2026-11-28 一般メンバーへの提供・利用ロールの割り当てを廃止した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 最終管理者の保持を権限変更後に検査する。
- 2026-11-29 管理者判定の関数名を統一し、権限移管の公開操作を既存の引き継ぎテストと対応付けた。
- 2026-12-02 自己剥奪後の遷移、操作取消と他人への付与を受入テストに追加した。
- 2026-12-03 権限判定をCedarの共通境界に移し、この要件の公開操作と受入結果を照合する。
- 2026-12-04 受入テスト「manage_admin_role」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「manage_admin_role」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_manage_admin_role の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-05 操作開始・判断前・完了の全画面を、役割・画面幅・コミットとともに受入テストで保存する。
- 2026-12-07 規則変更なし：test_admin_role_handover が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-01 規則変更なし：管理者を削除した後の名簿・所属・再試行と監査件数を確認する。
- 2026-12-27 AC-02 規則変更なし：外部名簿に複数ページの初期管理者を設定し、保存された名簿の版と照合する。
- 2026-12-27 AC-01 規則変更なし：最後の一人の剥奪から引継ぎまで、各段階の応答、確定行、監査件数を独立した業務例と比較する。
- 2026-12-27 AC-01 規則変更なし：管理者自身の剥奪と他の管理者の利用者削除が同じ版を読んだ場合を両順で再生し、残る一人と再送時の再認可を照合する。""",
    ),
    RequirementSource(
        path="管理者は、運営あての問い合わせを受けたとき、利用者に回答できる.md",
        identifier="REQ-067",
        title="**管理者**は、運営あての**問い合わせ**を受けたとき、**利用者**に回答できる",
        background=r"""チャットや問い合わせ画面から届いた質問は受付番号単位で扱う。""",
        purpose=r"""<!-- 形式モデル tables/provider_inquiries.qnt -->

送信した本人が後から回答を読めるようにするため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""「問い合わせ」で「運営あて」を選び、未回答の行から回答を送信する。送信者は自分の問い合わせで同じ受付番号の回答を確認できる。他の一般利用者は閲覧・回答できない。""",
                (
                    Observation(
                        "Quint",
                        ("inquiries.inquiryTest",),
                        r"""受付番号の再送で重複せず、管理者の回答を送信者に表示する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_inquiry_requires_explicit_submission_and_private_reply",),
                        r"""受付番号と回答本文・閲覧者を実際の問い合わせ履歴で照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_submit_from_inquiries",),
                        r"""業務画面：管理者が「運営あて」から受付番号で照合して回答し、送信者が自分の一覧で回答を読み戻す。第三者の拒否は既存のAPI・形式検証にも対応する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_operations_inquiry_list_resolves_conflict",),
                        r"""運営あて一覧の未回答を同じ受付番号で選ぶ。回答の送信中に押し直しても送信を増やさず、別の管理者が先に確定したときはその回答だけを再表示する。未確定の競合では入力を維持する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_inquiry_demo_receipt_and_answer",),
                        r"""運営が同じ受付にだけ回答し、本人の詳細で回答待ちから利用者確認待ちへ変わる。幅と明暗の6条件で照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""自分の問い合わせの一覧では「回答待ち」「利用者確認待ち」「完了」を区別する。送信者は受付番号をキー操作でも選んで同じ問い合わせの詳細を開き、本人確認後に一覧へ戻ると「完了」を確認できる。""",
                (
                    Observation(
                        "実装検証",
                        ("test_own_inquiry_receipt_status",),
                        r"""表示のみ：受付番号から開く詳細と一覧の3状態を、明暗と2つの画面幅で照合する。既存の送信・運営の回答・本人確認を同じ受付番号で通し、確認せず詳細を離れた場合と別の利用者の閲覧では確認を送らず、本人の送信と監査記録だけがそれぞれ1件増えることも照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_own_inquiry_paired_view",),
                        r"""表示のみ：狭い画面で詳細を専用表示し、広い画面で一覧と並べる。戻ると同じページの選択操作へフォーカスを戻し、古い応答や別ページの受付を表示しない。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""管理者の運営あて一覧と選択詳細では、同じ受付の任意件名、現在の登録送信者名と質問本文を確認して回答し、送信後も同じ受付を保持する。登録のない名前は未設定とし、メールおよび内部識別子はこの表示へ返さない。他の利用者へ送信者名を投影しない。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_inquiry_titles_and_admin_only_sender_names",
                            "test_inquiry_demo_receipt_and_answer",
                        ),
                        r"""表示のみ：管理者の表示と本人の受信を同じ受付で照合し、他人の閲覧と回答を拒否する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""利用者が閲覧できる商品の提供元へ共有を明示した新しい問い合わせは、運営あてとは別に受け付ける。管理者が現在の提供元の担当者を一人指定する。担当本人であり現在もその提供元の権限を持つ場合にだけ、タスクと詳細・回答の操作を許可する。割当の取消・変更、提供担当権限の失効、商品の削除・移管により古い担当者を拒否する。送信者の氏名・メール・内部識別子を提供者へ返さず、本文も割当の確認前や一覧へ返さない。従来の運営あて受付を共有範囲に含めない。""",
                (
                    Observation(
                        "Quint",
                        ("providerinquiries.assignmentTest",),
                        r"""明示共有のない送信、割当前・割当外・解除後の閲覧を拒否する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_provider_inquiry_policy_replay",
                            "test_provider_inquiry_sharing_assignment_and_revocation",
                            "test_provider_inquiry_contract_missing_target_and_premature_confirmation",
                            "test_provider_inquiry_contract_fails_closed_on_live_directory_outage",
                            "test_provider_reads_only_assigned_opt_in_inquiry",
                        ),
                        r"""現行役割の再照合、同じ担当受付の返信と本人の読戻し、個人属性を出さない一覧を実装で確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/frontend/tests/test_provider_inquiry_boundaries.py::test_admin_assignment_candidates_only_for_the_visible_receipt`
- 受入テスト `packages/frontend/tests/test_provider_inquiry_boundaries.py::test_out_of_order_reads_do_not_replace_newer_assignment_state`
- 受入テスト `packages/frontend/tests/test_provider_inquiry_boundaries.py::test_create_form_accepts_only_current_matching_public_product`
- 受入テスト `packages/frontend/tests/test_provider_inquiry_boundaries.py::test_form_input_events_keep_the_draft_and_record_explicit_unchecking`
- 受入テスト `packages/frontend/tests/test_provider_inquiry_boundaries.py::test_send_rejects_stale_form_and_field_limits_then_ignores_completion_after_navigation`
- 受入テスト `packages/frontend/tests/test_provider_inquiry_boundaries.py::test_assignment_selection_and_reply_respect_selected_receipt_and_navigation`
- 受入テスト `packages/frontend/tests/test_provider_inquiry_boundaries.py::test_inquiry_navigation_preserves_scope_and_offers_only_appropriate_entries`
- 受入テスト `packages/frontend/tests/test_provider_inquiry_boundaries.py::test_detail_exposes_only_current_role_permitted_controls`
- 受入テスト `packages/frontend/tests/test_provider_inquiry_boundaries.py::test_task_board_only_renders_pending_provider_work_and_drops_old_account_responses`
- 受入テスト `packages/frontend/tests/test_inquiry_selection_boundaries.py::test_incoming_selection_keeps_page_and_refuses_other_scope`
- 受入テスト `packages/frontend/tests/test_inquiry_selection_boundaries.py::test_incoming_navigation_does_not_restore_stale_focus`
- 受入テスト `packages/frontend/tests/test_inquiry_selection_boundaries.py::test_inquiry_page_scope_and_paging`
- 受入テスト `packages/frontend/tests/test_inquiry_selection_boundaries.py::test_inquiry_reply_error_distinguishes_conflict_and_retry`
- 受入テスト `packages/frontend/tests/test_inquiry_selection_boundaries.py::test_inquiry_detail_preserves_title_sender_and_answer_state`
- 受入テスト `packages/frontend/tests/test_inquiry_selection_boundaries.py::test_inquiry_list_keeps_admin_and_owner_selection_separate`
- 受入テスト `packages/frontend/tests/test_inquiry_selection_boundaries.py::test_task_board_provider_scope_and_late_response`
- 受入テスト `packages/backend/tests/test_quint_provider_inquiries.py::test_provider_inquiry_policy_replay`
- 公開操作 `portal/submit_provider_inquiry_api_provider_inquiries_post` → `packages/backend/tests/test_provider_inquiries.py::test_provider_inquiry_sharing_assignment_and_revocation`
- 公開操作 `portal/list_provider_inquiries_api_provider_inquiries_get` → `packages/backend/tests/test_provider_inquiries.py::test_provider_inquiry_sharing_assignment_and_revocation`
- 公開操作 `portal/provider_inquiry_api_provider_inquiries__inquiry_id__get` → `packages/backend/tests/test_provider_inquiries.py::test_provider_inquiry_sharing_assignment_and_revocation`
- 公開操作 `portal/provider_inquiry_candidates_api_provider_inquiries__inquiry_id__assignment_get` → `packages/backend/tests/test_provider_inquiries.py::test_provider_inquiry_sharing_assignment_and_revocation`
- 公開操作 `portal/set_provider_inquiry_assignment_api_provider_inquiries__inquiry_id__assignment_put` → `packages/backend/tests/test_provider_inquiries.py::test_provider_inquiry_sharing_assignment_and_revocation`
- 公開操作 `portal/reply_to_provider_inquiry_api_provider_inquiries__inquiry_id__reply_put` → `packages/backend/tests/test_provider_inquiries.py::test_provider_inquiry_sharing_assignment_and_revocation`
- 公開操作 `portal/confirm_provider_inquiry_api_provider_inquiries__inquiry_id__confirmation_put` → `packages/backend/tests/test_provider_inquiries.py::test_provider_inquiry_sharing_assignment_and_revocation`
- 受入テスト `packages/backend/tests/test_provider_inquiries.py::test_provider_inquiry_sharing_assignment_and_revocation`
- 受入テスト `packages/backend/tests/test_provider_inquiries.py::test_provider_inquiry_contract_missing_target_and_premature_confirmation`
- 受入テスト `packages/backend/tests/test_provider_inquiries.py::test_provider_inquiry_contract_fails_closed_on_live_directory_outage`
- 受入テスト `tests/e2e/browser/test_provider_inquiry_scene.py::test_provider_reads_only_assigned_opt_in_inquiry` / `provider-inquiry-assigned.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`

- 受入テスト `packages/backend/tests/test_chat_api.py::test_inquiry_titles_and_admin_only_sender_names`
- 受入テスト `tests/e2e/browser/test_portal.py::test_submit_from_inquiries` / `answered.png`

- 受入テスト `tests/e2e/browser/test_inquiry_receipt_status.py::test_own_inquiry_receipt_status` / `inquiry-awaiting.png` / `inquiry-completed.png`
- 受入テスト `tests/e2e/browser/test_own_inquiry_view.py::test_own_inquiry_paired_view` / `own-inquiry-paired-detail.png` / `own-inquiry-paired-return.png`　必須条件 `mobile-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_inquiry_retry.py::test_operations_inquiry_list_resolves_conflict` / `inquiry-list-pending.png` / `inquiry-list-busy.png` / `inquiry-list-conflict.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`

- 受入テスト `packages/backend/tests/test_chat_api.py::test_inquiry_requires_explicit_submission_and_private_reply`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_private_inquiry_history`
- 公開操作 `portal/reply_to_inquiry_api_inquiries__inquiry_id__reply_put` → `packages/backend/tests/test_quint_governance.py::test_private_inquiry_history`

- 受入テスト `tests/e2e/browser/test_inquiry_demo_receipt.py::test_inquiry_demo_receipt_and_answer` / `inquiry-demo-answered.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`

### 変更履歴

- 2026-12-28 AC-01・AC-02・AC-03・AC-04 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-02 規則変更なし：問い合わせの一覧の行から詳細を開き、確認できる範囲と選択中のタブを保つ。
- 2026-12-27 AC-03 規則変更なし：運営あての問い合わせで、先頭の受付のプレビューと、受付を選んで回答できる状態を区別して配置を確認する。

- 2026-12-26 AC-03 規則変更なし：運営あての受付一覧と選択中の件名・送信者・回答を並べ、送信前後で受付番号を照合できるようにした。

- 2026-12-23 規則変更なし：初期状態の代入と次状態の操作を分離し、QuintからTLA+への変換に対応する。同じ操作列・期待状態・不変条件を維持する。

- 2026-12-23 規則変更なし：提供元の受付・共有同意・現在商品・現在担当・古い応答・許可操作の境界を単体でも照合する。

- 2026-12-23 規則変更なし：現在の本人・運営・提供元担当の受付範囲、同じページへの復帰、遅い応答、競合時の確定済み回答、未登録値を単体試験でも照合する。

- 2026-12-23 AC-04 規則変更なし：提供元の回答を送信者本人が同じ受付で確認し、確認操作の応答と画面の完了を一続きに照合する。

- 2026-12-23 AC-04 追加：提供元を明示選択した新規受付だけを独立保存し、現在の提供担当権限と管理者の割当が揃った本人の詳細・返信に限定する。

- 2026-12-23 AC-03 追加：運営受付の件名・送信者表示と同一受付への回答を追加する。

- 2026-12-23 AC-01 管理者の運営あてだけで送信者名と件名を照合し、回答の確定後も同じ受付と選択を保持する。本人以外の閲覧・回答拒否を維持する。

- 2026-12-23 AC-01・AC-02 規則変更なし：運営が同じ受付にだけ回答し、本人の詳細で回答待ちから利用者確認待ちへ変わる。幅と明暗の6条件で照合する。

- 2026-12-22 AC-02 規則変更なし：一覧内で同じ受付を開き、同じページと操作へ戻る。直リンクを先にたどれる順序、別ページに移った後の古い応答、問い合わせを操作しないことを検証する。

- 2026-12-21 AC-02 規則変更なし：本人の送信から運営の回答と同じ受付番号の確認までを一続きにし、未確認で離れたときと別の利用者の閲覧では、本人確認の送信も監査記録も増えないことを検証する。
- 2026-12-21 AC-01 規則変更なし：運営あて一覧で未回答と確認待ちを区別し、回答送信中の二重クリックと、別の管理者による確定を受けたときの最新表示を検証する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 AC-02 規則変更なし：保存済みの回答確認状態を一覧に表示し、既存のタスク詳細へ進める。
- 2026-12-10 AC-01 規則変更なし：試験が観測する範囲を明記し、既存の業務画面の追試を受入条件に結び付ける。
- 2026-12-01 問い合わせの回答後に本人の確認を記録するため、既存の受付・回答・再送と併せて形式仕様で検証する。

- 2026-12-01 問い合わせの同時回答を形式仕様で再現し、初回の確定と同時に受付番号だけを判断の対象として監査に残す。

- 2026-12-01 再送の前後で本人が読み戻した回答本文とボードの列を照合する。

- 2026-11-25 #9・#37 の受付後の操作を管理者側の要件に追加した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 問い合わせの入口を画面に表示する名称に合わせた。
- 2026-11-28 運営が回答した後、受付番号と回答が利用者に表示された画面を追加した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 業務判定からHTTP応答への対応を実装再生で照合する。
- 2026-12-03 権限判定をCedarの共通境界に移し、この要件の公開操作と受入結果を照合する。
- 2026-12-05 新しい問い合わせをキャンセルして開き直すと本文が空になり、送信後は一覧で受付番号を確認できる。
- 2026-12-07 規則変更なし：test_private_inquiry_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="管理者は、部署やプロジェクトが不要になったとき、未使用の組織を削除できる.md",
        identifier="REQ-068",
        title="**管理者**は、**部署**や**プロジェクト**が不要になったとき、未使用の**組織**を削除できる",
        background=r"""**組織**が改編後に残る場合がある。""",
        purpose=r"""過去の記録の識別子を保ちながら、組織一覧を現状に合わせるため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""詳細から削除すると一覧から消える。子組織、所属者、接続設定、有効な利用権などが残る組織の削除は拒否する。廃止した識別子は再登録できない。""",
                (
                    Observation(
                        "Quint",
                        ("directory.transferTest",),
                        r"""子部署が残る削除を拒否し、同種の移管先に一度だけ引き継ぐ。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_unit_retirement",
                            "test_unit_retirement_actions_are_admin_only",
                            "test_in_use_department_requires_transfer",
                        ),
                        r"""未使用条件と廃止済み識別子を実際のDB参照で確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""管理者は削除を確定する前に、対象の組織、影響する記録の分類ごとの件数と既存の削除を妨げる理由を確認できる。現在の直接所属の全体を確認できなければ未確認とし、既存の削除判定が参照する内部記録の人数とは区別する。確認は読み取り専用で、取消では変更しない。確定時は既存の条件で再判定する。""",
                (
                    Observation(
                        "Quint",
                        ("portalaccess.adminTest",),
                        r"""廃止の事前確認は既存の管理者だけが読み取れる。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_workspace_preview_actions_stay_separated",
                            "test_workspace_lifecycle_preview_http",
                            "test_workspace_lifecycle_previews",
                            "test_deletion_keeps_internal_blocker_count_distinct_from_unknown_members",
                            "test_project_retirement_dialog_shows_only_the_current_delete_preview",
                            "test_admin_confirms_project_retirement",
                        ),
                        r"""削除前確認で接続設定・利用権等の内訳と拒否理由を照合し、現在の人数が未確認でも内部記録による削除判定の人数と混ぜない。閉じる操作・未使用組織の確認取消で削除や監査記録を追加しない。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/frontend/tests/test_workspace_lifecycle_handlers.py::test_lifecycle_requires_a_current_confirmed_dialog`
- 受入テスト `packages/frontend/tests/test_workspace_lifecycle_handlers.py::test_lifecycle_selection_change_and_failed_fetch_are_not_confirmation`
- 受入テスト `packages/frontend/tests/test_workspace_lifecycle_handlers.py::test_workspace_rejects_late_records_of_previous_page_and_viewer`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_unit`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_integration`
- 公開操作 `portal/workspaceLifecyclePreview` → `packages/backend/tests/test_workspace_lifecycle_preview.py::test_workspace_lifecycle_preview_http`
- 受入テスト `packages/backend/tests/test_workspace_lifecycle_preview.py::test_workspace_lifecycle_preview_http`
- 受入テスト `packages/frontend/tests/test_workspace_preview.py::test_deletion_keeps_internal_blocker_count_distinct_from_unknown_members`
- 受入テスト `packages/frontend/tests/test_workspace_preview.py::test_project_retirement_dialog_shows_only_the_current_delete_preview`
- 受入テスト `tests/e2e/browser/test_project_retirement_confirmation.py::test_admin_confirms_project_retirement` / `workspace-project-retirement-confirmation.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_workspace_preflight.py::test_workspace_preview_actions_stay_separated` / `workspace-preview-spacing.png`　必須条件 `department` `project`
- 受入テスト `tests/e2e/browser/test_workspace_preflight.py::test_workspace_lifecycle_previews` / `workspace-preview-delete-blocked.png` / `workspace-preview-delete-cancelled.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`

- 公開操作 `portal/delete_unit_api_workspace_units__key__delete` → `packages/backend/tests/test_unit_lifecycle.py::test_unit_retirement`
- 実装原本 `packages/backend/src/app/apis/organization/unit_lifecycle.py`

- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_retire_workspace_units` / `retired.png`
- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_unused_unit_retirement_and_blockers` / `unused-unit-retired.png` / `unused-project-retired.png` / `unit-retirement-blocked.png` / `unit-identifier-rejected.png`

- 受入テスト `packages/backend/tests/test_unit_lifecycle.py::test_unit_retirement`
- 受入テスト `packages/frontend/tests/test_workspace_screens.py::test_unit_retirement_actions_are_admin_only`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_retirement_history`
- 受入テスト `packages/backend/tests/test_required_workspace.py::test_in_use_department_requires_transfer`

### 変更履歴

- 2026-12-28 AC-02 規則変更なし：共通の認可モデルにログイン後の動画取得を追加した。portalaccess.adminTest で従来の操作権限を照合する。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-02 規則変更なし：部署とプロジェクトの詳細から移管・削除の事前確認を開き、阻害理由と確定操作を区別する。

- 2026-12-24 AC-01 規則変更なし：確定済みの廃止条件を変えず、対象の範囲別操作ルールの取得と削除先テーブルを実装上明示し、静的な書込先の照合と既存廃止試験の対応を保つ。

- 2026-12-23 規則変更なし：移管・廃止の確認対象、取得失敗、遅れた応答と現在の閲覧者の一致を照合する。

- 2026-12-23 規則変更なし：提供元への明示共有問い合わせの2画面と7操作を共有認可モデル portalaccess に登録する。管理者のみ割当を行い、他の既存経路の許可範囲は変更しない。

- 2026-12-23 規則変更なし：組織の廃止に関連する提供元担当の失効を検査し、従来の削除・プレビューの結果は維持する。

- 2026-12-23 AC-01 規則変更なし：移管結果と権限内の移管先復帰を含む共通導線の変更に対し、廃止の既存条件、確認中止、阻害理由と対象確認を維持する。

- 2026-12-23 規則変更なし：商品の環境別の自動承認で参照している部署は、既存の承認設定の依存として集計し、移管先なしでは廃止しない。

- 2026-12-23 AC-02 規則変更なし：高さ480pxでも、段落の行間を広げた状態で、対象・注意・両ボタンを同時に読めることを確認する。表示しきれない内訳だけをキーボードで先頭・末尾まで読み、削除条件は変えない。

- 2026-12-23 AC-02 規則変更なし：幅390pxでは高さ950pxと844pxで、対象・内訳・注意と両ボタンが同時に読めることを確認する。高さ480pxでは内訳領域をキーボードで先頭・末尾まで読めることを照合する。

- 2026-12-23 AC-01・02 規則変更なし：プロジェクト廃止の確認を同じ画面に表示する。表示直前の読み取り、未確認と0件の区別、取消で変更なし、確定で対象だけ削除、既存の依存による拒否を照合する。

- 2026-12-21 AC-02 規則変更なし：第18編25秒の未使用確認を6表示で試し、対象の所属・配下・利用権・商品・接続設定がいずれも0で、読み取り後も取消なら変更しないと照合する。確認ダイアログと整理完了は撮影済みにしない。

- 2026-12-21 AC-02 規則変更なし：320pxで事前確認と確定ボタンの間隔を共通基準どおり保ち、誤操作を防ぐ。

- 2026-12-21 AC-02 条件追加：管理者の読取専用の削除前確認に影響件数・阻害理由を追加し、既存の削除条件と確定時の判定を維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01 規則変更なし：削除成功・配下や所属等による拒否・廃止済み識別子の再登録拒否を操作ガイドと画面で照合する。

- 2026-11-25 #40 の移管と単純削除では成立条件が異なるため、削除を独立した要件にした。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 削除後に対象が消え、移管先が残った部署一覧を証跡に追加した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 業務判定からHTTP応答への対応を実装再生で照合する。
- 2026-11-29 組織削除・移管の実装変更だけでも、#40 で後追いになった両方の要件を照合する。
- 2026-11-29 組織の削除処理が呼ぶ管理者判定を共通英語名に合わせた。
- 2026-11-29 条件分岐と並列承認に含まれる組織も、廃止時の参照検査・移管の対象に加えた。
- 2026-12-03 組織操作の応答型を所属管理のモジュールへ移し、既存の成立条件と応答契約を照合した。
- 2026-12-03 組織の移管と廃止を実行できる管理者をルーターの共通認可で判定する。
- 2026-12-04 組織の廃止・移管をトップナビの「組織・管理」にまとめ、実装原本の参照先を更新した。
- 2026-12-07 規則変更なし：test_retirement_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-09 規則変更なし：部署を廃止するときの既存所属の照合を一括取得に変更した。
- 2026-12-27 AC-01 規則変更なし：移管と共用する主キー置換を版を保つ挿入に変更し、単純削除は利用中の組織を拒否して関連行を変更しないことを確認する。
- 2026-12-27 AC-02 規則変更なし：共有する権限判定の応答コードの検査式に識別子を付け、公開審査の判定の取り違えを区別する。""",
    ),
    RequirementSource(
        path="管理者は、部署やプロジェクトを管理するとき、一覧から対象の所属と設定を変更できる.md",
        identifier="REQ-069",
        title="**管理者**は、**部署**や**プロジェクト**を管理するとき、一覧から対象の**所属**と設定を変更できる",
        background=r"""部署とプロジェクトの名称や所属を日々更新する。対象が増えても、変更する組織とその階層を確認できるようにする。""",
        purpose=r"""一覧の上に編集フォームを表示すると、選んだ対象が画面外に出てしまい、どの組織を変更しているか確認しづらい。""",
        conditions=(
            Policy(
                "AC-01",
                r"""部署とプロジェクトはそれぞれ独立した表で10件ずつ表示する。名称を選ぶと詳細が開き、その対象の所属・役職・リーダーを設定できる。基本設定の編集と利用状況のモニタリングには専用画面を設ける。モニタリングには呼び出し総数、エラー総数、プロジェクト別・API別の呼び出し件数を表示する。部署とプロジェクトの作成時に識別子の形式が不正なら、その欄の直下に理由を表示してフォーカスを戻し、名称・識別子・親部署の入力を保持する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_workspace_key_console",),
                        r"""組織の編成、移管の競合時の原子性、表の項目を確認する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_workspace_directory_context",),
                        r"""表示のみ：部署とプロジェクトの編集取消では一覧の同じページと行へ戻り、一覧を経ない直接URLでは詳細に戻る。編集内容は保存しない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_unit_input_recovery",),
                        r"""表示のみ：390pxの明暗で部署とプロジェクトの名称・識別子のエラーを項目直下で区別し、入力を保持して修正後だけ選んだ親部署に保存する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""所属は名簿で有効と確認できた利用者に付与する。対象が存在しない場合は404を返し、所属を作成しない。""",
                (
                    Observation(
                        "Quint",
                        ("membership.membershipTest",),
                        r"""所属付与、管理者への変更、解除後の本人の所属一覧を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_unknown_cognito_member_cannot_be_assigned",),
                        r"""組織の編成、移管の競合時の原子性、表の項目を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""廃止する組織の所属と子組織は同種の移管先へ引き継ぐ。両方に同じ人の有効な所属がある場合は409で変更を取り消す。移管先の所属を解除して再試行すると、移管元の役職とリーダー設定を引き継ぐ。""",
                (
                    Observation(
                        "Quint",
                        ("directory.transferTest",),
                        r"""子部署が残る削除を拒否し、同種の移管先に一度だけ引き継ぐ。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_conflicting_transfer_keeps_both_projects",),
                        r"""組織の編成、移管の競合時の原子性、表の項目を確認する。""",
                    ),
                ),
            ),
            Policy(
                "AC-04",
                r"""詳細ではメールアドレス・名前・担当ロールを列でそろえ、管理者に編集・解除の操作を表示する。モニタリングの集計単位は選択した組織。所属メンバー表では役職・管理権限を確認できる。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_direct_members_have_aligned_table_columns",
                            "test_project_monitor_shows_members_as_a_table",
                            "test_project_roster_and_monitoring",
                            "test_workspace_monitor_uses_selected_unit",
                        ),
                        r"""直接名簿の氏名・メール・役割・管理操作の列と、選択した部署・プロジェクトの実績・役職・管理権限を照合する。総数、エラー、プロジェクト別とAPI別の内訳に別組織の呼び出しを混ぜない。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_workspace_directory_context",),
                        r"""表示のみ：所属追加前に選択者について閲覧できる部署階層、現在の所属・兼務と役割を示す。取得できていない所属を全件や0件と断定せず、同じフォームの入力を保つ。""",
                    ),
                ),
            ),
            Policy(
                "AC-05",
                r"""管理者の部署・プロジェクト一覧に、表示中の最大10件について、有効な直接所属の人数と既に参照できる指名リーダーを表示する。子組織の所属、同じ人の重複、解除済み所属を加えない。外部管理を含め確認できない値は未確認とする。管理者以外にはこの集計・指名一覧を渡さない。""",
                (
                    Observation(
                        "Quint",
                        ("portalaccess.adminTest",),
                        r"""一覧の直接所属人数と指名リーダーの取得は既存の管理者だけに許可する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_unit_summaries_uses_active_direct_memberships",
                            "test_unit_summaries_requires_complete_external_directory",
                            "test_workspace_summary_pages",
                        ),
                        r"""直接・配下・解除済みの所属、外部取得の完了と未確認、管理者だけの一覧、ページを切り替えたときの実画面と件数を照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/frontend/tests/test_workspace_lifecycle_handlers.py::test_workspace_admin_summaries_and_leader_metrics_fail_independently`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_unit`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_integration`
- 公開操作 `portal/workspaceUnitSummaries` → `packages/backend/tests/test_unit_summaries.py::test_unit_summaries_uses_active_direct_memberships`
- 受入テスト `packages/backend/tests/test_unit_summaries.py::test_unit_summaries_uses_active_direct_memberships`
- 受入テスト `packages/backend/tests/test_unit_summaries.py::test_unit_summaries_requires_complete_external_directory`
- 受入テスト `tests/e2e/browser/test_workspace_summary.py::test_workspace_summary_pages` / `workspace-summary-department.png` / `workspace-summary-project.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`

- 受入テスト `tests/e2e/browser/test_unit_input_recovery.py::test_unit_input_recovery` / `unit-invalid-light.png` / `unit-corrected-light.png` / `unit-invalid-dark.png` / `unit-corrected-dark.png`　必須条件 `department` `project`
- 受入テスト `tests/e2e/browser/test_workspace_directory_context.py::test_workspace_directory_context` / `departments-edit-return.png` / `projects-edit-return.png` / `departments-membership-preview.png` / `projects-membership-preview.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `packages/frontend/tests/test_workspace_affiliation_preview.py::test_workspace_affiliation_shows_only_visible_rows`
- 受入テスト `packages/frontend/tests/test_workspace_affiliation_preview.py::test_workspace_affiliation_empty_means_not_visible`
- 受入テスト `packages/backend/tests/test_required_member_directory.py::test_unknown_cognito_member_cannot_be_assigned`
- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_membership_uses_current_directory` / `membership-retired-user-rejected.png` / `membership-current-user-saved.png`

- 受入テスト `packages/backend/tests/test_required_workspace.py::test_conflicting_transfer_keeps_both_projects`
- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_department_transfer_preserves_roles_after_conflict` / `transfer-conflict-preserves-both.png` / `transferred-member-role.png` / `transferred-child-parent.png`

- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_workspace_key_console` / `directory.png`
- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_project_roster_and_monitoring` / `project-roster-columns.png` / `project-monitor-roster.png`
- 受入テスト `tests/e2e/browser/test_workspace_monitor_scope.py::test_workspace_monitor_uses_selected_unit` / `departments-scope-detail.png` / `departments-scope-monitor.png` / `projects-scope-detail.png` / `projects-scope-monitor.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_department_directory_layout` / `directory-320.png`
- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_department_directory_layout` / `directory-768.png`
- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_department_directory_layout` / `directory-1440.png`
- 受入テスト `packages/frontend/tests/test_workspace_screens.py::test_direct_members_have_aligned_table_columns`
- 受入テスト `packages/frontend/tests/test_workspace_screens.py::test_project_monitor_shows_members_as_a_table`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_membership_history`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_retirement_history`""",
        rejected=r"""部署とプロジェクトを同じ一覧に表示し、画面上部の共通フォームで編集する方式は、操作対象を見失いやすいため採用しない。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：共通の test_workspace_key_console で、部署の詳細から［メンバーを追加］を開く直前の操作も採取する。所属や権限の検証内容は従来どおり。
- 2026-12-28 AC-05 規則変更なし：共通の認可モデルにログイン後の動画取得を追加した。portalaccess.adminTest で従来の操作権限を照合する。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：部署の一覧に共通の組織タブを表示し、重複する操作説明を省いた後も、件数・作成操作とタブ・表の間隔を確認する。
- 2026-12-26 AC-01 規則変更なし：組織の詳細では対象と一覧を並べ、所属と設定を同じ位置から管理できるようにした。

- 2026-12-23 規則変更なし：管理者集計と担当組織の監視の部分失敗を個別に照合する。

- 2026-12-23 規則変更なし：提供元への明示共有問い合わせの2画面と7操作を共有認可モデル portalaccess に登録する。管理者のみ割当を行い、他の既存経路の許可範囲は変更しない。

- 2026-12-23 規則変更なし：提供元担当候補と共通の外部所属確認を利用しても、既存の集計対象は変わらない。

- 2026-12-21 AC-05 規則変更なし：第18編0・8秒の部署・プロジェクトの最初の一覧と現在の直接所属人数・リーダーを6表示で撮影し、別ページの分離も引き続き確認する。

- 2026-12-21 AC-05 条件追加：部署・プロジェクト一覧の一ページに、確かめられた直接所属人数とリーダーを管理者にだけ表示する。

- 2026-12-21 規則変更なし：既存受入テスト test_workspace_key_console は停止の確定時に理由を入力し、これまでの検証対象と代表画像を維持する。

- 2026-12-21 AC-01 規則変更なし：部署・プロジェクトの編集を取り消すと、起点があれば一覧の同じ位置に戻る。編集直リンクからの取消は詳細へ戻り、保存処理は変えない。
- 2026-12-21 AC-04 規則変更なし：部署・プロジェクトの所属追加では、既存の応答で確認できる選択者の所属・兼務と役割、閲覧できる部署階層を表示する。未取得は0件とせず、名簿の閲覧範囲や保存の契約は変えない。

- 2026-12-20 AC-04 規則変更なし：部署と配下プロジェクトを行き来し、所属ごとの役職と、選んだ組織だけの総数・エラー・両内訳を狭幅と通常幅の明暗で照合する。
- 2026-12-20 AC-04 規則変更なし：管理者の組織集計試験と共有する準備手順に、リーダー試験だけが使う子部署を追加した。管理者試験の組織配置・値・照合条件は変えない。

- 2026-12-15 AC-01 表示改善：作成時の識別子の形式エラーを該当欄の直下に表示し、名称・識別子・親部署を保持して修正できるようにする。APIの形式判定や保存規則は変更しない。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-12 規則変更なし：幅390pxで保存ボタンの最小高さ48pxと左内側余白24pxを照合する条件を保ち、変異検査でどちらが失敗したかを区別するため、test_workspace_key_console の失敗メッセージに識別タグだけを追加した。

- 2026-12-11 AC-02 規則変更なし：名簿から選んだ人の所属保存と、編集中に退会した人への付与の拒否を操作ガイドと画面で照合する。外部名簿の対象なしは既存の404試験を参照する。

- 2026-12-23 AC-03 規則変更なし：重複を解消して再移管した後の部署の完了表示だけを除く負例を、新しいプロジェクト移管と区別して照合する。移管操作と既存の観測点は維持する。

- 2026-12-11 AC-03 規則変更なし：移管の重複拒否、重複解除後の再試行、役職・リーダーと子部署の引き継ぎを操作ガイドと画面で確認する。

- 2026-12-11 AC-04 規則変更なし：同じプロジェクトで直接名簿の列、管理者操作、モニタリングの集計と所属ロールを実画面で照合する。

- 2026-12-07 規則変更なし：test_workspace_key_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-25 #41・#45 の表と実績の集計単位を明記した。
- 2026-11-25 重複所属の解除後に移管を再試行する条件と、名簿に存在しない人の扱いを明確にした。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 業務判定からHTTP応答への対応を実装再生で照合する。
- 2026-12-02 部署一覧の件数、作成操作、説明と表の間隔を三つの画面幅で実測し、配置の後戻りを検知する。
- 2026-12-02 AC-01 規則変更なし：画面幅に応じたナビゲーション配置の反映後に、部署一覧の配置を実測する。
- 2026-12-02 組織の管理者・リーダーの受入試験では発行済みの旧キーを用意し、統合した一覧で所有者と範囲を確認する。
- 2026-12-04 受入テスト「workspace_key_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「workspace_key_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_workspace_key_console の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-07 規則変更なし：test_membership_history、test_retirement_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-05 規則変更なし：共有する権限判定の応答コードの検査式に識別子を付け、公開審査の判定の取り違えを区別する。""",
    ),
    RequirementSource(
        path="管理者は、部署やプロジェクトを統合するとき、所属と利用設定を移管できる.md",
        identifier="REQ-070",
        title="**管理者**は、**部署**や**プロジェクト**を統合するとき、**所属**と利用設定を移管できる",
        background=r"""<!-- 形式モデル recovery/interleavings.qnt -->

組織改編に伴い、公開中の商品や承認済みの契約を後継組織へ引き継ぐ。""",
        purpose=r"""提供者の再出品や利用者の再申請を避けるため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""詳細の「移管・削除」で同じ種類の後継組織を選ぶ。子組織、所属、商品、承認経路、利用権と認証情報を引き継ぐ。プロジェクトの移管後も旧プロジェクトを含むURLで呼び出せる。自分自身や配下への移管、停止中の組織を含む移管、設定の重複は拒否する。""",
                (
                    Observation(
                        "Quint",
                        ("directory.transferTest",),
                        r"""子部署が残る削除を拒否し、同種の移管先に一度だけ引き継ぐ。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_project_transfer",
                            "test_project_transfer_keeps_usage_from_the_legacy_url",
                            "test_project_transfer_with_established_usage",
                            "test_unit_retirement_actions_are_admin_only",
                        ),
                        r"""実画面から移管して、再申請なしで承認済みの利用と旧・新URLの応答を確認する。引き継ぐ関連データはDB・APIの試験でも検証する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_unit_stop_and_transfer_references",),
                        r"""初回停止後に提供者、審査先、認証情報と担当者を移管し、承認時の版と承認根拠を保持する。""",
                    ),
                    Observation(
                        "実装検証",
                        ("test_delete_unit_restores_legacy_policy",),
                        r"""組織の廃止で不要になった追加制限だけを除き、移管元以外の従来の制限を維持する。""",
                    ),
                ),
            ),
            Policy(
                "AC-02",
                r"""管理者は移管確定前に対象と後継組織、確認できた現在の直接所属人数、子組織・商品・承認経路・申請・承認済み利用権・認証情報・設定への影響件数と阻害理由を確認できる。取得できない値は未確認とする。確定前には状態を変更せず、確定時は既存の条件で最新状態を再判定する。""",
                (
                    Observation(
                        "Quint",
                        ("portalaccess.adminTest",),
                        r"""移管の事前確認は既存の管理者だけが読み取れる。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_workspace_preview_actions_stay_separated",
                            "test_workspace_lifecycle_preview_http",
                            "test_workspace_lifecycle_preview_stopped_ancestor",
                            "test_workspace_lifecycle_preview_scoped_rule_collision",
                            "test_workspace_lifecycle_previews",
                        ),
                        r"""移管先を選んだときの正確な内訳、停止中と同時変更での既存拒否、読み取りの中止・再試行、移管後の旧・新API呼び出しを照合する。""",
                    ),
                ),
            ),
            Policy(
                "AC-03",
                r"""管理者は移管前に対象と移管先の内部で確認できる有効な直接所属の重複のない見込み人数を、外部所属の未確認と区別して表示できる。初回の実移管確定で更新した提供元、承認済み利用権、移管先の内部所属人数を同じ対象識別子に結び付ける。取消・再試行や失敗時に新しい確定票を返さない。別の空のプロジェクトを削除した後、引き続き閲覧権限があり同じ移管先が存続する場合は移管先へ戻る。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_project_transfer",
                            "test_workspace_lifecycle_previews",
                        ),
                        r"""表示のみ：移管前に書き込まず、対象を選び直した時の古い表示を破棄し、実コミットの件数を照合して再試行、無関係の廃止、権限拒否を確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/backend/tests/test_operation_effects.py::test_delete_unit_restores_legacy_policy`
- 受入テスト `packages/backend/tests/test_operation_effects.py::test_unit_stop_and_transfer_references`
- 受入テスト `tests/e2e/browser/test_workspace_preflight.py::test_workspace_lifecycle_previews` / `workspace-transfer-confirm.png` / `workspace-transfer-committed.png` / `workspace-transfer-recipient-return.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_unit`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_integration`
- 公開操作 `portal/workspaceLifecyclePreview` → `packages/backend/tests/test_workspace_lifecycle_preview.py::test_workspace_lifecycle_preview_http`
- 受入テスト `packages/backend/tests/test_workspace_lifecycle_preview.py::test_workspace_lifecycle_preview_http`
- 受入テスト `packages/backend/tests/test_workspace_lifecycle_preview.py::test_workspace_lifecycle_preview_stopped_ancestor`
- 受入テスト `packages/backend/tests/test_workspace_lifecycle_preview.py::test_workspace_lifecycle_preview_scoped_rule_collision`
- 受入テスト `tests/e2e/browser/test_workspace_preflight.py::test_workspace_preview_actions_stay_separated` / `workspace-preview-spacing.png`　必須条件 `department` `project`
- 受入テスト `tests/e2e/browser/test_workspace_preflight.py::test_workspace_lifecycle_previews` / `workspace-preview-stopped.png` / `workspace-preview-transfer.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`

- 公開操作 `portal/transfer_unit_api_workspace_units__key__transfer_post` → `packages/backend/tests/test_unit_lifecycle.py::test_project_transfer`
- 実装原本 `packages/backend/src/app/apis/organization/unit_lifecycle.py`

- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_project_transfer_keeps_usage_from_the_legacy_url` / `project-transfer-target.png` / `project-transfer-members.png`
- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_retire_workspace_units` / `transferred.png`

- 受入テスト `packages/backend/tests/test_required_products.py::test_project_transfer_with_established_usage`
- 受入テスト `packages/backend/tests/test_unit_lifecycle.py::test_project_transfer`
- 受入テスト `packages/frontend/tests/test_workspace_screens.py::test_unit_retirement_actions_are_admin_only`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_retirement_history`

### 変更履歴

- 2026-12-28 AC-02 規則変更なし：共通の認可モデルにログイン後の動画取得を追加した。portalaccess.adminTest で従来の操作権限を照合する。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-03 規則変更なし：移管元と移管先を並べ、現在の人数と有効な直接所属を重複なく数えた見込みを区別する。

- 2026-12-24 AC-02 規則変更なし：同じ商品・環境・本人の範囲別操作ルールの重複は事前確認と確定で拒否し、別環境のレコードは競合しない。実HTTPで読取専用と確定時の再判定を照合する。

- 2026-12-24 AC-01 規則変更なし：移管の開始条件と確定時のSQLを変えず、範囲別操作ルールの取得、置換先と既存レコードの削除が同じ対象であることを静的な書込先の照合で確認する。

- 2026-12-23 規則変更なし：提供元への明示共有問い合わせの2画面と7操作を共有認可モデル portalaccess に登録する。管理者のみ割当を行い、他の既存経路の許可範囲は変更しない。

- 2026-12-23 規則変更なし：組織の移管に関連する提供元担当の失効を検査し、従来の移管・プレビューの結果は維持する。

- 2026-12-23 AC-01・AC-03 規則変更なし：プロジェクト移管の既存の成功案内だけを除く負例を、部署移管や確定結果の表示と分けて照合する。既存の移管試験と観測点は維持する。

- 2026-12-23 AC-03 追加：移管前のユニーク内部所属の見込みと実移管の受領結果を区別する。

- 2026-12-23 AC-02 条件追加：管理者は移管の確定前に、内部記録の有効な直接所属を重複なく数えた見込みを外部所属の未確認と区別する。初回確定では対象ID・実際に更新した提供元と承認済み利用権・確定時の後継の内部所属を表示し、確認中止と再試行から新しい確定票を作らない。別の未使用プロジェクトを廃止しても、権限内で参照できる後継が残る場合は後継の詳細へ戻る。

- 2026-12-23 規則変更なし：環境別に設定した自動承認の部署を、対象件数と同じ移管先に付け替える。

- 2026-12-23 AC-02 規則変更なし：共用するブラウザー試験で、移管の読取・結果を維持し、移管後の別プロジェクトの廃止確認を画面内で取り消す。

- 2026-12-21 AC-02 規則変更なし：第18編12秒の対象と後継の選択、既存の影響内訳、確定前に書き込まないことを6表示で照合する。統合確認ダイアログと件数の結果画面は撮影済みにしない。

- 2026-12-21 AC-02 規則変更なし：320pxで事前確認と確定ボタンの間隔を共通基準どおり保ち、誤操作を防ぐ。

- 2026-12-21 AC-02 条件追加：移管の読み取り専用の事前確認に対象・件数・阻害理由を追加し、既存の確定条件と旧API URLを維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 規則変更なし：移管操作の案内と、承認済み申請・旧URLの利用継続を実画面で照合する。

- 2026-11-25 #40 で加わった移管の成立条件と既存契約の扱いを明記した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。

- 2026-11-28 実際のHTTP操作で確定した行を照合する受入テストを登録した。
- 2026-11-28 移管先が子部署の詳細に反映された画面を証跡に追加した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 業務判定からHTTP応答への対応を実装再生で照合する。
- 2026-11-29 組織削除・移管の実装変更だけでも、#40 で後追いになった両方の要件を照合する。
- 2026-11-29 組織の移管処理が呼ぶ管理者判定を共通英語名に合わせた。
- 2026-11-29 条件分岐と並列承認に含まれる組織も、廃止時の参照検査・移管の対象に加えた。
- 2026-12-03 組織操作の応答型を所属管理のモジュールへ移し、既存の成立条件と応答契約を照合した。
- 2026-12-03 組織の移管と廃止を実行できる管理者をルーターの共通認可で判定する。
- 2026-12-04 組織の廃止・移管をトップナビの「組織・管理」にまとめ、実装原本の参照先を更新した。
- 2026-12-07 規則変更なし：test_retirement_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-09 規則変更なし：移管先の所属を一括取得し、重複時の拒否条件を維持した。
- 2026-12-27 AC-01 規則変更なし：初回停止後に提供者、審査先、認証情報と担当者を移管し、承認時の版と承認根拠を保持する。
- 2026-12-27 AC-01 規則変更なし：組織の廃止で不要になった追加制限だけを除き、移管元以外の従来の制限を維持する。
- 2026-12-27 AC-01 規則変更なし：移管で主キーを置き換える際に新規作成時の初期版を使うと監査の承認版と異なるため、既存の版を引き継ぐ。
- 2026-12-27 AC-02 規則変更なし：共有する権限判定の応答コードの検査式に識別子を付け、公開審査の判定の取り違えを区別する。
- 2026-12-27 AC-01 規則変更なし：利用権の取消と組織移管を両順で再生し、旧版での上書きや取消済みの権限の復活を検出する。""",
    ),
    RequirementSource(
        path="管理者は、部署を編成するとき、所属を設定できる.md",
        identifier="REQ-071",
        title="**管理者**は、**部署**を編成するとき、**所属**を設定できる",
        background=r"""**部署**とプロジェクトは異なる。**所属**には役職とリーダー権限がある。""",
        purpose=r"""組織の階層や兼務の実態を公開範囲と申請判断に反映するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""部署の名称と深さを任意にし、上位部署への直接所属と複数所属を許す。所属ごとに役職・リーダーを、プロジェクトには任意の管轄部署を設定する。""",
                (
                    Observation(
                        "Quint",
                        ("membership.membershipTest",),
                        r"""所属付与、管理者への変更、解除後の本人の所属一覧を照合する。""",
                    ),
                    Observation(
                        "実装検証",
                        (
                            "test_workspace_key_console",
                            "test_direct_and_concurrent_memberships",
                            "test_workspace_summary_pages",
                        ),
                        r"""兼務・祖先部署と役割を実データで確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_workspace_key_console` / `hierarchy.png`
- 受入テスト `tests/e2e/browser/test_workspace_summary.py::test_workspace_summary_pages` / `workspace-child-affiliation-saved.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_membership_history`
- 受入テスト `packages/backend/tests/test_required_workspace.py::test_direct_and_concurrent_memberships`
- 公開操作 `portal/unit_api_workspace_units__key__put` → `packages/backend/tests/test_required_workspace.py::test_direct_and_concurrent_memberships`
- 公開操作 `portal/assign_api_workspace_memberships_put` → `packages/backend/tests/test_required_workspace.py::test_direct_and_concurrent_memberships`
- 公開操作 `portal/unassign_api_workspace_memberships_delete` → `packages/backend/tests/test_required_workspace.py::test_direct_and_concurrent_memberships`""",
        rejected=r"""固定階層や一人一部署に限る方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：共通の test_workspace_key_console で、部署の詳細から［メンバーを追加］を開く直前の操作も採取する。所属や権限の検証内容は従来どおり。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：test_workspace_key_console の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-23 規則変更なし：値の公開範囲を個別管理しても、組織と所属の作成・更新は既存の親子関係と同時変更の条件を維持する。test_direct_and_concurrent_memberships で照合する。

- 2026-12-21 AC-01 規則変更なし：第18編4秒は test_workspace_summary_pages で、上位所属を保つ同じ利用者を子部署に役職付きで追加し、確定前の入力と確定後の新旧の所属を6表示で照合する。

- 2026-12-21 規則変更なし：既存受入テスト test_workspace_key_console は停止の確定時に理由を入力し、これまでの検証対象と代表画像を維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-12 規則変更なし：幅390pxで保存ボタンの最小高さ48pxと左内側余白24pxを照合する条件を保ち、変異検査でどちらが失敗したかを区別するため、test_workspace_key_console の失敗メッセージに識別タグだけを追加した。

- 2026-12-09 規則変更なし：名簿クライアントと組織の照会を共通化し、所属設定の結果を照合する。

- 2026-12-07 規則変更なし：test_workspace_key_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 管理者判定の関数名を統一し、部署設定と所属付与・解除の公開操作を兼務の受入テストと対応付けた。
- 2026-12-02 組織の管理者・リーダーの受入試験では発行済みの旧キーを用意し、統合した一覧で所有者と範囲を確認する。
- 2026-12-03 権限判定をCedarの共通境界に移し、この要件の公開操作と受入結果を照合する。
- 2026-12-04 受入テスト「workspace_key_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「workspace_key_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_workspace_key_console の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-07 規則変更なし：test_membership_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。""",
    ),
    RequirementSource(
        path="管理者は、配備したリソースを棚卸しするとき、管理タグで所属を確認できる.md",
        identifier="REQ-072",
        title="**管理者**は、**配備**したリソースを棚卸しするとき、**管理タグ**で**所属**を確認できる",
        background=r"""**管理タグ**は費用と構成の確認に使う。""",
        purpose=r"""どの機能が費用を発生させ、どの定義を変更すべきかを追跡するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""スタックと対応リソースにApplication、ManagedBy、Componentを設定する。タグに対応しない型はテンプレートのMetadata.Tsugiteで識別する。
NameにはCDKの構成パスをハイフンでつないだ論理名を設定する。自動生成IDは含めず、タグ未対応の型にも同じ規則でMetadata.Tsugite.Nameを記録する。""",
                (
                    Observation(
                        "実装検証",
                        (
                            "test_every_resource_has_ownership",
                            "test_deployment_resource_names",
                            "test_deployed_resources",
                        ),
                        r"""表示のみ：棚卸しで表示する識別名と所属をテンプレートと配備リソースのタグで確認する。""",
                    ),
                ),
            ),
        ),
        acceptance=r"""- 受入テスト `packages/infra/tests/test_stack.py::test_every_resource_has_ownership`
- 受入テスト `packages/infra/tests/test_stack.py::test_deployment_resource_names`
- 受入テスト `tests/e2e/aws/test_resources.py::test_deployed_resources`""",
        rejected=r"""タグ未対応の型を所有情報の検証から一律に除外する方法は採用しない。

### 変更履歴

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 AC-01 棚卸しで用途を判別できるよう、自動生成IDを含まないNameの命名規則を追加した。
- 2026-11-29 サンプル提供元のGatewayとロググループを配備対象に追加し、既存の管理タグを引き続き確認する。
- 2026-11-29 AC-01 用途をメタデータに追加したため、管理タグの受入テストでは実際に付ける4つのタグと対応するメタデータを照合する。
- 2026-12-01 障害通知の運用資源の所属と、タグをサポートしないログ購読・SNS資源の管理情報を検証する。
- 2026-12-23 CDK共通試験で空の互換下限から合成し、従来の用途ごとのタグと名前を維持する。""",
    ),
    RequirementSource(
        path=r"""REQ-098.md""",
        identifier=r"""REQ-098""",
        title=r"""**利用者**は、作成を中止したとき、**ポータル**の元の一覧で作業を再開できる""",
        background=r"""一覧を見ている利用者が作成を始めた後で、入力を取りやめることがある。""",
        purpose=r"""未確定の招待や通知を相手に送らず、作成前の一覧で作業を再開するため。""",
        conditions=(
            Policy(
                "AC-01",
                r"""一覧から専用画面を開き、入力後にキャンセルすると元の一覧に戻る。作成要求を送らず、対象の保存状態と配信先の通知を維持する。""",
                (
                    Observation(
                        "実装検証",
                        ("test_cancel_creation",),
                        r"""表示のみ：一覧と専用画面間の遷移を実ブラウザーで操作し、送信の有無・操作前後のAPI応答も照合する。""",
                    ),
                ),
            ),
        ),
        acceptance=creation_requirements.acceptance_details(),
    ),
)
