"""組織の移管と廃止を確定せず、選択中の対象の影響を表示する。"""

from __future__ import annotations

from typing import Any

from apis import client
from apis import organization as organization_api
from js import document
from puepy import t
from runtime.portal_ui import ctx, route, value, viewer

from components.controls import btn

IMPACTS = (
    ("memberships", ""),
    ("child_units", "直下の組織"),
    ("products", "API商品"),
    ("review_routes", "承認経路"),
    ("pending_requests", "承認待ちの申請"),
    ("approved_grants", "承認済みの利用権"),
    ("credentials", "未失効の認証情報"),
    ("connection_settings", "接続設定がある組織"),
    ("monitoring_rules", "監視設定"),
    ("credential_limits", "組織のトークン上限設定"),
)


def member_count(count: Any) -> str:
    """不明な現在人数と、正規の0人を区別する。"""
    return f"{count}人" if type(count) is int and count >= 0 else "未確認"


def valid_impacts(data: Any) -> bool:
    """取得不足を件数ゼロで埋めず、完全な集計だけを描画する。"""
    return isinstance(data, dict) and all(
        type(count := data.get(key)) is int and count >= 0 for key, _ in IMPACTS
    )


class LifecyclePreview:
    """元画面、閲覧主体、組織と移管先が一致する事前確認のみを描画する。"""

    def __init__(
        self,
        key: str,
        paths: dict[str, str],
        candidates: list[tuple[str, str]],
    ) -> None:
        self.key, self.paths, self.candidates = key, paths, dict(candidates)
        self.context = (route(), viewer(), key)
        self.workspace = ctx.get("workspace")
        self.state: dict[str, Any] = ctx.get("workspace_lifecycle", {})
        if self.state.get("context") != self.context:
            self.state = {"context": self.context, "selection": ""}

    @property
    def open(self) -> bool:
        """読み取り結果またはエラーを展開中かを返す。"""
        return "result" in self.state

    @property
    def expanded(self) -> bool:
        """事前確認の後、結果を閉じても操作欄を保つ。"""
        return self.state.get("expanded") is True

    @property
    def destination(self) -> str:
        """現在選んでいる移管先を返す。"""
        selected = self.state.get("selection", "")
        return selected if selected in self.candidates else ""

    def change(self, event: Any) -> None:
        """移管先を変えると古い事前確認を閉じ、再表示に使わない。"""
        self.state = {
            "context": self.context,
            "selection": str(event.target.value),
            "expanded": True,
        }
        ctx["workspace_lifecycle"] = self.state
        if panel := document.getElementById("unit-lifecycle-result"):
            panel.hidden = True

    async def close(self) -> None:
        """結果を閉じ、選択は維持する。"""
        ctx["workspace_lifecycle"] = {
            "context": self.context,
            "selection": value("unit-destination"),
            "expanded": True,
        }

    async def inspect(self, transfer: bool) -> None:
        """ボタンの対象を読み取る。再試行でも確定はしない。"""
        selection = value("unit-destination")
        if transfer and selection not in self.candidates:
            raise client.InputError("移管先を選択してください")
        destination = selection if transfer else ""
        pending: dict[str, Any] = {
            "context": self.context,
            "selection": selection,
            "expanded": True,
        }

        def current() -> bool:
            return (
                (route(), viewer(), self.key) == self.context
                and ctx.get("workspace") is self.workspace
                and (self.workspace or {}).get("admin") is True
                and (ctx.get("me") or {}).get("admin") is True
                and ctx.get("workspace_lifecycle") is pending
            )

        ctx["workspace_lifecycle"] = pending
        if panel := document.getElementById("unit-lifecycle-result"):
            panel.hidden = True
        try:
            result = await organization_api.lifecycle_preview(self.key, destination)
        except client.ResponseError as exc:
            if current() and exc.status == 401:
                raise
            result = None
        if not current():
            return
        if not (
            isinstance(result, dict)
            and result.get("source") == self.key
            and "destination" in result
            and result["destination"] == (destination or None)
            and "impacts" in result
            and (result["impacts"] is None or valid_impacts(result["impacts"]))
            and isinstance(result.get("blockers"), list)
            and all(isinstance(reason, str) and reason for reason in result["blockers"])
        ):
            result = None
        pending.update(result=result, operation="移管" if transfer else "削除", destination=destination)

    def controls(self) -> None:
        """既存の確定ボタンから分離して事前確認を表示する。"""

        async def inspect(transfer: bool) -> None:
            await self.inspect(transfer)

        with t.section(classes="workspace-lifecycle-preview", aria_label="移管・廃止の事前確認"):
            with t.div(classes="btn-grouping"):
                btn("移管の影響を確認", inspect, True, intent="view")
                btn("削除できるか確認", inspect, False, intent="view")
            if not self.open:
                return
            with t.div(id="unit-lifecycle-result"):
                operation = self.state["operation"]
                source = self.paths[self.key]
                destination = self.state["destination"]
                t.p(f"{operation}対象：{source}", role="status")
                if destination:
                    t.p("移管先：" + self.candidates.get(destination, destination))
                if (result := self.state["result"]) is None:
                    t.p("影響を取得できませんでした。再度お試しください。", role="alert")
                else:
                    t.p("現在の直接所属：" + member_count(result.get("source_member_count")))
                    if destination:
                        t.p("移管先の直接所属：" + member_count(result.get("destination_member_count")))
                    t.p("確認時点の件数です。確定時は最新の状態で再判定します。")
                    if (impacts := result["impacts"]) is None:
                        t.p("影響件数：未確認")
                    else:
                        with t.dl():
                            for key, label in IMPACTS:
                                if key == "memberships":
                                    label = (
                                        "移管対象の所属記録（無効を含む）"
                                        if destination
                                        else "削除を妨げる直接所属者（内部記録による既存判定）"
                                    )
                                t.dt(label)
                                t.dd(f"{impacts[key]}件")
                    if result["blockers"]:
                        t.p(f"現時点では{operation}できません。")
                        with t.ul():
                            for reason in result["blockers"]:
                                t.li(reason)
                    else:
                        t.p("確認時点で阻害理由はありません。")
                btn("確認を閉じる", self.close, intent="view")
