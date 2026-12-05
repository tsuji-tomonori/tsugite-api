"""現在地からの距離に応じたページ番号を共通表示する。"""

from collections.abc import Awaitable, Callable

from content.button_style import button_classes
from puepy import t
from runtime.portal_ui import action


def page_numbers(current: int, last: int) -> list[int]:
    """両端と前後3ページ、十進の各桁で前後に近い節目を返す。"""
    pages = {1, last, *range(max(1, current - 3), min(last, current + 3) + 1)}
    step = 10
    while step <= last:
        anchor = current // step * step
        for number in range(anchor - 2 * step, anchor + 4 * step, step):
            if 1 <= number <= last:
                pages.add(number)
        step *= 10
    return sorted(pages)


def page_limit(offset: int, size: int, more: bool, total: int | None) -> int:
    """総件数が未取得の場合は開けることが判明したページまでを返す。"""
    if total is None:
        return (offset + size - 1) // size + 1 + int(more)
    return max(1, (total + size - 1) // size)


def pagination(
    label: str,
    current: int,
    last: int,
    choose: Callable[[int], Awaitable[None]],
    *,
    status: str = "",
    href: Callable[[int], str] | None = None,
    previous: str = "前へ",
    following: str = "次へ",
) -> None:
    """キーボードで選べる番号と、現在ページを描画する。"""
    if max(current, last) <= 1 and not status:
        return

    def control(text: str, page: int) -> None:
        attrs = {"classes": button_classes("view"), "on_click": action(choose, page)}
        if href:
            t.a(text, href=href(page), **attrs)
        else:
            t.button(text, type="button", **attrs)

    with t.nav(classes="pager", aria_label=label):
        if status:
            t.span(status, role="status", classes="page-range")
        if current > 1:
            control(previous, min(current - 1, last))
        for number in page_numbers(min(current, last), last):
            if number == current:
                t.span(str(number), aria_current="page", classes="page-current")
            else:
                control(str(number), number)
        if current < last:
            control(following, current + 1)
