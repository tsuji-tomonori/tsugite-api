"""承認の分岐と合流を図で編集し、画面上の段階とJSON定義を対応させる。"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable
from html import escape
from typing import Any
from urllib.parse import quote

from apis import client, products
from content.button_style import button_classes
from content.input_rules import input_rule
from js import document
from puepy import t
from runtime.portal_ui import ctx, value

from components.controls import btn, field

Node = dict[str, Any]
Point = tuple[float, float]

FIELDS = {
    "": "常に実行",
    "environment": "対象環境",
    "project": "対象プロジェクト",
    "department": "申請者の所属部署",
}
STATUS = {"ready": "承認待ち", "waiting": "未到達", "approved": "承認済み", "skipped": "条件対象外"}


def layout(nodes: list[Node]) -> tuple[int, int, list[Point]]:
    """依存する段階を上下に並べ、同じ深さの段階を横に配置する。"""
    depths: list[int] = []
    for node in nodes:
        depths.append(max((depths[i] + 1 for i in node["after"]), default=0))
    counts = Counter(depths)
    width = max(counts.values()) * 220
    used: Counter[int] = Counter()
    points: list[Point] = []
    for depth in depths:
        x = width * (used[depth] + 0.5) / counts[depth]
        points.append((x, depth * 100 + 70))
        used[depth] += 1
    return width, max(depths) * 100 + 168, points


def diagram(nodes: list[Node], names: dict[str, str], selected: int = -1) -> str:
    """承認経路と選択中の段階を示す図を生成する。"""
    width, height, points = layout(nodes)
    end = (width / 2, height - 16)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
        "<style>text{font-family:system-ui,sans-serif;font-weight:600;fill:#202c4d}"
        ".node{fill:#fff;stroke:#b0bed5}.focus{fill:#e8edff;stroke:#4d57d9}"
        ".terminal{fill:#edf1fb;stroke:#b0bed5}"
        "@media(prefers-color-scheme:dark){text{fill:#e5edff}.node,.terminal{fill:#202e44;stroke:#4d6081}"
        ".focus{fill:#313e64;stroke:#a6b6ff}}</style>",
    ]

    def edge(source: Point, dest: Point) -> None:
        x, y = source
        u, v = dest
        middle = (y + v) / 2
        parts.append(
            f'<path d="M{x} {y} C{x} {middle} {u} {middle} {u} {v}" fill="none" stroke="#8297ba" stroke-width="2"/>'
        )

    used = {i for node in nodes for i in node["after"]}
    for i, (x, y) in enumerate(points):
        parents = nodes[i]["after"]
        for source in [points[j] for j in parents] or [(width / 2, 10)]:
            edge(source, (x, y))
        if i not in used:
            edge((x, y), end)
    for point, title in [((width / 2, 15), "申請"), (end, "全承認で完了")]:
        x, y = point
        parts.append(
            f'<rect x="{x - 55}" y="{y - 12}" width="110" height="24" rx="12" class="terminal"/><text x="{x}" y="{y + 5}" text-anchor="middle" font-size="14">{title}</text>'
        )
    for i, (node, (x, y)) in enumerate(zip(nodes, points)):
        condition = node.get("when") or {}
        detail = FIELDS.get(condition.get("field", ""), "") + (
            (" ＝ " if condition.get("matches", True) else " ≠ ") + condition["value"]
            if condition
            else ""
        )
        name = names.get(node["reviewer"]) or str(node["reviewer"])
        style = "focus" if selected == i else "node"
        parts.append(
            f'<rect x="{x - 101}" y="{y - 24}" width="202" height="48" rx="10" class="{style}" stroke-width="{3 if i == selected else 1}"/>'
        )
        parts.append("<g><title>" + escape(name + "：" + detail) + "</title>")
        for dy, label in [(-3, f"{i + 1}. {name}"), (16, detail)]:
            parts.append(
                f'<text x="{x}" y="{y + dy}" text-anchor="middle" font-size="13">{escape(label[:15])}{"…" if len(label) > 15 else ""}</text>'
            )
        parts.append("</g>")
    return "data:image/svg+xml," + quote("".join(parts) + "</svg>")


def flow_preview(nodes: list[Node], names: dict[str, str], *, show_diagram: bool = True) -> None:
    """保存済みの経路を図と段階ごとの説明で示す。"""
    if show_diagram:
        with t.div(classes="flow-canvas"):
            t.img(src=diagram(nodes, names), alt="承認経路図")
    with t.ol():
        for node in nodes:
            parents = "・".join(str(i + 1) for i in node["after"]) or "申請"
            condition = node.get("when")
            label = names.get(node["reviewer"]) or str(node["reviewer"])
            if condition:
                label += (
                    "（"
                    + FIELDS[condition["field"]]
                    + (" ＝ " if condition.get("matches", True) else " ≠ ")
                    + condition["value"]
                    + "）"
                )
            t.li(parents + " → " + label)


def read_flow(prefix: str) -> list[Node]:
    """編集中の分岐条件を確認して保存する経路を取得する。"""
    root = document.getElementById(prefix + "-flow")
    nodes: list[Node] = json.loads(str(root.getAttribute("data-flow")))
    if any(n.get("when") and not n["when"]["value"] for n in nodes):
        raise client.InputError("分岐条件の比較値を入力してください")
    return nodes


def flow_editor(prefix: str, nodes: list[dict[str, Any]], options: list[tuple[str, str]]) -> None:
    """選択した段階の担当・分岐条件・先行段階を編集する。"""
    nodes = [{**n, "after": list(n["after"])} for n in nodes]
    names = dict(options)
    for node in nodes:
        names.setdefault(node["reviewer"], node["reviewer"])
    selected = 0

    def control(key: str) -> Any:
        return document.getElementById(prefix + "-" + key)

    def replace_options(element: Any, choices: list[tuple[int, str]], chosen: list[int]) -> None:
        element.replaceChildren()
        for key, label in choices:
            option = document.createElement("option")
            option.value = str(key)
            option.textContent = label
            option.selected = key in chosen
            element.appendChild(option)

    def refresh() -> None:
        node = nodes[selected]
        root = control("flow")
        if result := control("trial-result"):
            result.textContent = ""
        root.setAttribute("data-selected", str(selected))
        root.setAttribute("data-flow", json.dumps(nodes, ensure_ascii=False))
        control("diagram").src = diagram(nodes, names, selected)
        replace_options(
            control("focus"),
            [(i, f"{i + 1}. {names[n['reviewer']]}") for i, n in enumerate(nodes)],
            [selected],
        )
        replace_options(
            control("parents"),
            [(i, f"{i + 1}. {names[nodes[i]['reviewer']]}") for i in range(selected)],
            node["after"],
        )
        control("who").value = node["reviewer"]
        condition = node.get("when") or {}
        control("attribute").value = condition.get("field", "")
        control("operator").value = "eq" if condition.get("matches", True) else "ne"
        control("comparison").value = condition.get("value", "")
        control("predicate").hidden = not condition
        control("comparison").required = input_rule("review-comparison", bool(condition))
        control("remove").disabled = len(nodes) == 1
        for op in ("next", "parallel"):
            control(op).disabled = len(nodes) >= 32

    def change(event: Any) -> None:
        nonlocal selected
        target = event.target
        key = str(target.id).removeprefix(prefix + "-")
        node = nodes[selected]
        if key == "flow":
            nodes[:] = json.loads(str(target.getAttribute("data-flow")))
            selected = int(target.getAttribute("data-selected"))
        elif key == "focus":
            selected = int(target.value)
        elif key == "who":
            node["reviewer"] = str(target.value)
        elif key == "parents":
            choices = target.selectedOptions
            node["after"] = [int(choices.item(i).value) for i in range(choices.length)]
        elif key in ("attribute", "operator", "comparison"):
            attr = str(control("attribute").value)
            node["when"] = (
                {
                    "field": attr,
                    "value": str(control("comparison").value).strip(),
                    "matches": str(control("operator").value) == "eq",
                }
                if attr
                else None
            )
        else:
            return
        refresh()

    def click(event: Any) -> None:
        nonlocal selected
        key = str(event.target.id).removeprefix(prefix + "-")
        if key in ("next", "parallel") and len(nodes) < 32:
            parents = [selected] if key == "next" else nodes[selected]["after"].copy()
            nodes.append({"reviewer": "admin", "after": parents})
            selected = len(nodes) - 1
        elif key == "remove" and len(nodes) > 1:
            parents = nodes.pop(selected)["after"]
            for node in nodes:
                previous = {p for i in node["after"] for p in (parents if i == selected else [i])}
                node["after"] = sorted(i - (i > selected) for i in previous)
            selected = min(selected, len(nodes) - 1)
        elif key == "diagram":
            _, _, points = layout(nodes)
            for i, (x, y) in enumerate(points):
                if abs(float(event.offsetX) - x) <= 101 and abs(float(event.offsetY) - y) <= 24:
                    selected = i
                    break
        else:
            return
        if key in ("next", "parallel", "remove") and control("flow").closest("[data-editor]"):
            ctx["editor_dirty"] = True
        refresh()

    node = nodes[0]
    condition = node.get("when") or {}

    def menu(
        key: str,
        title: str,
        choices: Iterable[tuple[str | int, str]],
        current: str | int,
        *,
        required: bool | None = None,
    ) -> None:
        with t.label(classes="field"):
            t.span(title)
            with t.select(id=prefix + "-" + key, classes="form-select", required=required):
                for k, label in choices:
                    t.option(label, value=str(k), selected=k == current)

    with t.div(
        id=prefix + "-flow",
        classes="flow-editor",
        data_flow=json.dumps(nodes),
        on_change=change,
        on_click=click,
    ):
        with t.div(classes="flow-canvas"):
            t.img(
                id=prefix + "-diagram",
                src=diagram(nodes, names, 0),
                alt="承認経路図。段階を選んで編集できます",
            )
        with t.div(classes="flow-stage-settings"):
            menu(
                "focus",
                "編集する段階",
                [(i, f"{i + 1}. {names[n['reviewer']]}") for i, n in enumerate(nodes)],
                0,
                required=input_rule("review-focus"),
            )
            menu(
                "who",
                "この段階の承認担当",
                names.items(),
                node["reviewer"],
                required=input_rule("review-who"),
            )
            with t.label(classes="field"):
                t.span("先行段階（複数選択ですべての承認を待つ）")
                t.select(
                    id=prefix + "-parents",
                    classes="form-select",
                    multiple=True,
                    size=3,
                    required=input_rule("review-parents"),
                )
            menu(
                "attribute",
                "実行条件",
                FIELDS.items(),
                condition.get("field", ""),
                required=input_rule("review-attribute"),
            )
            with t.div(id=prefix + "-predicate", hidden=not condition):
                menu(
                    "operator",
                    "比較方法",
                    [("eq", "一致する"), ("ne", "一致しない")],
                    "eq" if condition.get("matches", True) else "ne",
                    required=input_rule("review-operator"),
                )
                with t.label(classes="field"):
                    t.span("比較値（環境は sandbox・staging・production、組織はID）")
                    t.input(
                        id=prefix + "-comparison",
                        classes="form-control",
                        value=condition.get("value", ""),
                        required=input_rule("review-comparison", bool(condition)),
                    )
            with t.div(classes="btn-grouping"):
                for key, label in [
                    ("next", "選択段階の次に追加"),
                    ("parallel", "選択段階と並列に追加"),
                    ("remove", "選択段階を削除"),
                ]:
                    t.button(
                        label,
                        type="button",
                        id=prefix + "-" + key,
                        classes=button_classes("view"),
                        disabled=(len(nodes) == 1 if key == "remove" else len(nodes) >= 32),
                    )

    flow_trial(prefix, names)


def flow_trial(prefix: str, names: dict[str, str]) -> None:
    """申請者・所属・環境を仮定し、編集している経路の担当者を確認する。"""
    directory = ctx.get("policy_directory", {})
    me = ctx.get("me") or {}
    publication = prefix == "publication"
    people = {u["subject"]: u.get("full_name") or u["username"] for u in directory.get("users", [])}
    if me.get("subject"):
        people.setdefault(me["subject"], me["subject"])
    projects = [(u["id"], u["name"]) for u in directory.get("units", []) if u["kind"] == "project"]
    departments = [(u["id"], u["name"]) for u in directory.get("units", []) if u["kind"] == "department"]
    root = prefix + "-trial-"

    def scenario() -> dict[str, Any]:
        owner = (
            value(root + "owner")
            if publication
            else (
                (ctx.get("detail") or {}).get("owner")
                if not document.getElementById("listing-owner")
                else value("listing-owner")
            )
            or next(iter(me.get("owners", [])), "")
        )
        return {
            "flow": read_flow(prefix),
            "publication": publication,
            "owner": owner,
            "applicant": value(root + "applicant"),
            "department": value(root + "department"),
            "project": owner if publication else value(root + "project"),
            "environment": value(root + "env"),
        }

    async def run_trial() -> None:
        data = scenario()
        panel = document.getElementById(root + "result")
        result = await products.trial_flow(data)
        if panel.isConnected and scenario() == data:
            lines = []
            for i, (node, stage) in enumerate(zip(data["flow"], result, strict=True), 1):
                when = node.get("when")
                reason = (
                    (
                        FIELDS[when["field"]]
                        + (" ＝ " if when.get("matches", True) else " ≠ ")
                        + when["value"]
                    )
                    if when
                    else "条件指定なし"
                )
                parents = "・".join(str(n + 1) for n in node["after"])
                if parents:
                    reason += "、先行段階 " + parents
                who = list(stage["recipients"])
                if stage["undisclosed"]:
                    who.append(f"閲覧範囲外の候補 {stage['undisclosed']}人")
                if stage["state"] != "skipped" and not who:
                    who.append("担当者がいません")
                label = names.get(node["reviewer"], node["reviewer"])
                lines.append(f"{i}. {label}（{STATUS[stage['state']]}） {reason}　" + "、".join(who))
            if all(stage["state"] == "skipped" for stage in result):
                lines.append("該当段階がなく、この条件では申請できません。")
            panel.textContent = "\n".join(lines)
        ctx["keep_form"] = True

    def clear_result(event: Any) -> None:
        document.getElementById(root + "result").textContent = ""

    with t.details(data_flow_trial="true", on_input=clear_result):
        t.summary("この承認フローを試す")
        field("申請者", root + "applicant", options=list(people.items()), rule="review-who")
        if publication:
            field("提供プロジェクト", root + "owner", options=projects, rule="project")
        else:
            field("申請元プロジェクト", root + "project", options=projects, rule="project")
        field(
            "想定する所属部署",
            root + "department",
            options=[("", "所属なし"), *departments],
            rule="review-attribute",
        )
        field(
            "対象環境",
            root + "env",
            options=[("sandbox", "検証"), ("staging", "準本番"), ("production", "本番")],
            text=prefix.removeprefix("offer-"),
            rule="environment",
        )
        btn("経路と担当者を確認", run_trial, intent="view")
        t.p(id=root + "result", classes="terms-text", role="status")
