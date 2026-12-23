"""提供一覧にある同じ商品の公開版だけを、内容を変えずに比較する。"""

import asyncio
from collections.abc import Mapping
from typing import Any

from apis import client, products
from content.openapi_fields import resolve
from content.portal_labels import LABEL
from puepy import t
from routing.inventory_selection import current_selection
from runtime.portal_ui import ctx, value, viewer

from components.controls import btn, field, link

METHODS = ("get", "head", "post", "put", "patch", "delete", "options", "trace")


def listed_candidates(old: dict[str, Any]) -> dict[str, str]:
    """現在取得した提供一覧から、別の公開商品だけを選択肢にする。"""
    selected = current_selection()
    if selected is None or not old.get("version_root") or not old.get("published"):
        return {}
    return {
        row["id"]: f"{row['name']}（{row.get('slug') or row['id']}）"
        for row in selected.listing.rows
        if row["id"] != old["id"] and row["owner"] == old["owner"] and row["published"]
    }


def compare_scope(old: Mapping[str, Any], new: Mapping[str, Any]) -> tuple[str, ...]:
    """比較対象が実在する同じ商品の公開済み提供版であることを確かめる。"""
    if (
        old["id"] == new["id"]
        or not old.get("version_root")
        or old["version_root"] != new.get("version_root")
        or old["owner"] != new["owner"]
        or not old["published"]
        or not new["published"]
        or new.get("suspended")
        or not old["releases"]
        or not new["releases"]
        or new["releases"][0]["published_at"] <= old["releases"][0]["published_at"]
        or new["releases"][0]["api_version"] == old["releases"][0]["api_version"]
    ):
        return ()
    return tuple(
        env
        for env in old["environments"]
        if env in new["environments"] and env not in new["retirements"] and env not in old["retirements"]
    )


def definitions(spec: dict[str, Any]) -> dict[str, Any]:
    """操作そのものとパス共通定義、再利用モデルを別々に照合する。"""
    items: dict[str, Any] = {}
    for path, raw in spec["paths"].items():
        if not isinstance(item := resolve(spec, raw), dict):
            continue
        common = {key: item[key] for key in ("parameters", "servers") if key in item}
        for method in METHODS:
            if method in item:
                items[f"{method.upper()} {path}"] = (common, item[method])
    return items


def changes(old: Mapping[str, Any], new: Mapping[str, Any]) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """既存と現在の仕様から追加・変更・削除の集合を求める。"""
    return (
        ("追加", tuple(sorted(new.keys() - old.keys()))),
        ("変更", tuple(sorted(name for name in old.keys() & new.keys() if old[name] != new[name]))),
        ("削除", tuple(sorted(old.keys() - new.keys()))),
    )


def render_changes(items: tuple[tuple[str, tuple[str, ...]], ...]) -> None:
    """版ごとの変更を種類別に表示する。"""
    if not any(values for _, values in items):
        t.p("差分なし")
    else:
        for label, values in items:
            if values:
                t.p(label + "：" + "、".join(values))


def compare_table(old: dict[str, Any], new: dict[str, Any], environments: tuple[str, ...]) -> None:
    """現在の公開版の情報と相互差分を一つの表に載せる。"""
    old_spec, new_spec = old["spec"], new["spec"]
    with t.section(id="published-version-comparison", aria_label="新旧の公開版の比較"):
        t.h3("新旧の公開版の比較")
        t.p("共通の提供環境　" + "・".join(LABEL[env] for env in environments))
        with t.div(classes="table-scroll", tabindex="0"), t.table(aria_label="公開版の変更履歴と差分"):
            with t.thead(), t.tr():
                for column in ("API版", "公開日", "OpenAPI", "提供者の変更理由"):
                    t.th(column, scope="col")
            with t.tbody():
                for row in (new["releases"][0], old["releases"][0]):
                    with t.tr():
                        t.th(row["api_version"], scope="row")
                        with t.td():
                            t.time(row["published_at"][:10], datetime=row["published_at"])
                        t.td(row["openapi"])
                        t.td(row["note"] or "記録なし")
        t.h4("操作の差分")
        render_changes(changes(definitions(old_spec), definitions(new_spec)))
        t.h4("モデルの差分")
        render_changes(
            changes(
                old_spec.get("components", {}).get("schemas", {}),
                new_spec.get("components", {}).get("schemas", {}),
            )
        )
        t.p("新版を利用するには、改めて利用申請と承認が必要です。")
        link("この旧版の終了を予約", "version-retirement/" + old["id"], button=True)


def version_compare(old: dict[str, Any]) -> None:
    """選択した提供一覧と同じ閲覧者に、比較の操作を追加する。"""
    candidates = listed_candidates(old)
    if not candidates:
        ctx.pop("published_version_comparison", None)
        return

    async def read_pair() -> None:
        key, subject = value("version-compare-new"), viewer()
        ctx.pop("published_version_comparison", None)
        if key not in listed_candidates(old) or not subject:
            raise client.InputError("提供一覧から比較する新版を選んでください。")
        fresh, new = await asyncio.gather(products.asset(old["id"]), products.asset(key))
        if ctx.get("detail") is not old or viewer() != subject or key not in listed_candidates(old):
            return
        if (
            fresh["id"] != old["id"]
            or fresh["revision"] != old["revision"]
            or fresh["published"] != old["published"]
            or fresh["retirements"] != old["retirements"]
        ):
            raise client.InputError("比較対象の版・掲載状態を再読み込みして確認してください。")
        if new["id"] != key or not compare_scope(fresh, new):
            raise client.InputError("同じ商品の、比較できる公開済みの新版を選んでください。")
        ctx["published_version_comparison"] = (old, subject, new)

    saved = ctx.get("published_version_comparison")
    result = (
        saved[2]
        if saved and saved[0] is old and saved[1] == viewer() and saved[2]["id"] in candidates
        else None
    )
    if result is None:
        ctx.pop("published_version_comparison", None)
    with t.details(classes="box", open=result is not None):
        t.summary("同じ商品の公開版を比較")
        field(
            "比較する新版",
            "version-compare-new",
            options=list(candidates.items()),
            text=result["id"] if result is not None else "",
        )
        btn("公開版を比較する", read_pair, intent="view")
        if result is not None and (environments := compare_scope(old, result)):
            compare_table(old, result, environments)
