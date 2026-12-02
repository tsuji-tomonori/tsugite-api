"""一覧画面のレイアウトを検証する。"""

from playwright.sync_api import Locator


def visible_table_ratio(table: Locator) -> float:
    """画面高に対して、実際に表示されている表の高さが占める割合を返す。"""
    return float(
        table.evaluate("""el => {
        const bounds = el.getBoundingClientRect();
        if (bounds.top < 0) return 0;
        const visible = Math.min(innerHeight, bounds.bottom) - Math.max(0, bounds.top);
        return Math.max(0, visible) / innerHeight;
    }""")
    )


def assert_table_fits_page(table: Locator) -> None:
    """詳細表の全行がページ内に収まり、どの親要素でも切れないことを検証する。"""
    assert table.evaluate("""table => {
        const bounds = table.getBoundingClientRect();
        if (!bounds.height || bounds.left < 0 || bounds.right > document.documentElement.clientWidth + 1)
            return false;
        for (let parent = table.parentElement; parent && parent !== document.scrollingElement;
             parent = parent.parentElement) {
            const style = getComputedStyle(parent);
            const rect = parent.getBoundingClientRect();
            if (style.overflowY !== 'visible' &&
                (bounds.top < rect.top - 1 || bounds.bottom > rect.bottom + 1)) return false;
            if (style.overflowX !== 'visible' &&
                (bounds.left < rect.left - 1 || bounds.right > rect.right + 1)) return false;
        }
        return bounds.bottom + scrollY <= document.scrollingElement.scrollHeight + 1 &&
            [...table.rows].every(row => [...row.cells].every(cell => cell.scrollWidth <= cell.clientWidth + 1));
    }""")
