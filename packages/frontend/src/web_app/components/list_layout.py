"""一覧の検索条件と結果表に共通する部品を描画する。"""

from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from typing import Any

from content.button_style import button_classes
from puepy import t


@contextmanager
def disclosure(
    title: str, *, status: str = "", expanded: bool = False, resume: bool = False
) -> Iterator[None]:
    """条件を折りたためる入力欄を描画する。"""
    attrs = {"data-list-filters": "true"} if resume else {}
    with t.details(classes="list-disclosure", open=expanded, **attrs):
        with t.summary():
            t.span(title)
            if status:
                t.small(status, classes="muted")
        with t.div(classes="disclosure-body"):
            yield


@contextmanager
def result_table(
    label: str,
    headings: Sequence[str],
    *,
    body_id: str | None = None,
    comparison: bool = False,
    credential_cards: bool = False,
    stacked_rows: str = "",
    sort_first: tuple[bool, Callable[[Any], None]] | None = None,
) -> Iterator[None]:
    """一覧の見出しと表を描画し、比較表ではスクロールの案内を添える。"""
    classes = "resource-table result-table"
    attrs = {}
    if credential_cards:
        classes += " credential-directory"
    if stacked_rows:
        classes += " " + stacked_rows
    card_roles = bool(credential_cards or stacked_rows)
    if comparison:
        classes += " catalog-comparison"
        attrs["aria_describedby"] = "catalog-comparison-help"
    with t.div(classes=classes, tabindex="0", role="region", aria_label=label, **attrs):
        if comparison:
            t.p(
                "画面に収まらない列は横にスクロールできます。",
                id="catalog-comparison-help",
                hidden=True,
            )
        with t.table(aria_label=label, **({"role": "table"} if card_roles else {})):
            group_role = {"role": "rowgroup"} if card_roles else {}
            row_role = {"role": "row"} if card_roles else {}
            header_role = {"role": "columnheader"} if card_roles else {}
            with t.thead(**group_role), t.tr(**row_role):
                for index, heading in enumerate(headings):
                    if index == 0 and sort_first:
                        descending, change = sort_first
                        with t.th(scope="col", aria_sort="descending" if descending else "ascending"):
                            t.button(
                                heading + ("（降順）" if descending else "（昇順）"),
                                type="button",
                                classes=button_classes("view"),
                                on_click=change,
                            )
                    else:
                        t.th(heading, scope="col", **header_role)
            with t.tbody(**group_role, **({"id": body_id} if body_id else {})):
                yield


def download_button(label: str, on_click: Callable[..., Any]) -> None:
    """画面幅に合わせた保存ボタンを描画する。"""
    with t.button(
        type="button",
        classes=button_classes("execute"),
        aria_label=label + "して保存",
        title=label,
        on_click=on_click,
    ):
        t.span("ダウンロード", classes="download-label")
        t.span("保存", classes="download-short")
