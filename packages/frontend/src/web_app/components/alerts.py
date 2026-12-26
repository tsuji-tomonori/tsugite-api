"""アラートの編集フォームと一覧を表示する。"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from actions.alerts import save_alert
from actions.management_targets import target_options
from content.portal_labels import LABEL
from puepy import t
from runtime.portal_ui import ctx

from components.catalog import asset_icon
from components.controls import btn, field, link
from components.list_layout import result_table


def rule_form(targets: Sequence[tuple[str, str]]) -> None:
    """件数としきい値のフォームを描画する。"""
    field("対象の利用申請", "alert-target", options=targets)
    field(
        "集計期間",
        "alert-minutes",
        options=[(str(n), str(n) + "分") for n in (1, 5, 15, 60, 1440)],
    )
    field("しきい値（件）", "alert-threshold", text="100")
    field(
        "到達時の動作",
        "alert-action",
        options=[
            ("notify", "通知する"),
            ("stop", "通知し、次の期間まで停止"),
            ("off", "ルールを無効にする"),
        ],
    )
    t.p(
        "UTCの固定区間で集計します。しきい値に達した呼び出しを通し、停止設定では次の呼び出しから429を返します。設定を保存するとカウンターをリセットします。"
    )
    btn("ルールを保存", save_alert, intent="execute")


def rule_window(rule: dict[str, Any]) -> None:
    """サーバーが評価した区間と、その個別上限だけの解除予定を表示する。"""
    t.div(f"{rule['minutes']}分")
    if not (stamp := rule.get("window_ends_at_utc")):
        return
    end = datetime.fromisoformat(stamp).astimezone(UTC)
    start = end - timedelta(minutes=rule["minutes"])
    pattern = "%Y-%m-%d %H:%M:%S UTC"
    boundary = end.strftime(pattern)
    t.div(f"{start.strftime(pattern)} ～ {boundary}")
    if rule["enabled"] and rule["stop"] and rule["calls"] >= rule["threshold"]:
        t.div(f"この個別上限による解除予定：{boundary}")


def rule_observation(rule: dict[str, Any]) -> None:
    """件数・通知・実応答と、予定に過ぎない解除を混同しない。"""
    if (observed := rule.get("observation")) is None:
        t.p("実行の観測：未記録")
        return
    if observed["threshold_notice_recorded"]:
        t.p("この期間の上限到達通知を記録しました。")
        status = observed["threshold_response_status"]
        t.p(
            f"到達時の呼び出しの実応答：HTTP {status}"
            if status is not None
            else "到達時の実応答：未記録"
        )
    if observed["project_period_rejection_observed"]:
        t.p("このプロジェクト別期間上限による HTTP 429 を確認しました。")


def alerts_view() -> None:
    """設定済みルールと編集欄を表示する。"""
    targets = target_options()
    manageable = {key for key, _ in targets if (ctx.get("me") or {}).get("owners")}
    admin = (ctx.get("me") or {}).get("admin")
    if targets:
        with t.div(classes="list-tools"):
            link("利用件数のアラートを設定", "alerts/create", button=True)
    if not ctx["rules"]:
        t.p("設定済みのルールはありません。", classes="empty")
        return
    t.p(
        "表示は取得時点のUTC集計期間です。個別上限が解除されても、"
        "商品・環境の共有送信枠など他の制限は残ります。最新の状態は画面を再読み込みして確認してください。"
    )
    with result_table(
        "設定済みのルール",
        ("API", "プロジェクト", "環境", "UTC集計期間", "しきい値", "取得時の件数", "到達時の動作"),
        stacked_rows="alert-rule-cards",
    ):
        for r in ctx["rules"]:
            with t.tr(role="row"):
                with t.th(scope="row", role="rowheader"):
                    asset_icon(r["name"])
                    t.span(r["name"])
                rule_cell("プロジェクト", r["project"])
                rule_cell("環境", LABEL[r["environment"]])
                with t.td(role="cell", classes="alert-rule-period"):
                    rule_label("UTC集計期間")
                    rule_window(r)
                rule_cell("しきい値", f"{r['threshold']}件", classes="alert-threshold")
                with t.td(role="cell", classes="alert-calls"):
                    rule_label("取得時の件数")
                    t.span(f"{r['calls']}件")
                    t.progress(
                        value=str(min(r["calls"], r["threshold"])),
                        max=str(r["threshold"]),
                        data_reached=str(r["calls"] >= r["threshold"] and r["enabled"]).lower(),
                        aria_hidden="true",
                    )
                action = "無効" if not r["enabled"] else "通知と停止" if r["stop"] else "通知"
                with t.td(role="cell", classes="alert-rule-action"):
                    rule_label("到達時の動作")
                    t.span(action)
                    key = "/".join((r["asset_id"], r["project"], r["environment"]))
                    if admin or key in manageable:
                        with t.div(classes="alert-rule-observation"):
                            rule_observation(r)


def rule_label(label: str) -> None:
    """カード内の表示ラベルは表の列見出しと重複して読み上げない。"""
    t.span(label, classes="alert-rule-label", aria_hidden="true")


def rule_cell(label: str, text: str, *, classes: str = "") -> None:
    """カード内の値の手前に対応するラベルを置く。"""
    with t.td(role="cell", classes=classes):
        rule_label(label)
        t.span(text)


def alert_create() -> None:
    """一覧へ戻るリンクと入力欄を表示する。"""
    link("キャンセル", "alerts", button=True)
    if targets := target_options():
        rule_form(targets)
    else:
        t.p("設定できる利用申請がありません。")
