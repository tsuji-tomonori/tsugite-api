"""閲覧条件を保ったままページの総件数と履歴を取得する。"""

from sqlalchemy import func, select


def row_count(db, statement):
    return db.scalar(
        select(func.count()).select_from(statement.order_by(None).limit(None).offset(None).subquery())
    )


def include_total(db, response, statement, offset, limit, length):
    if length < limit and (length or not offset):
        total = offset + length
    else:
        total = row_count(db, statement)
    response.headers["X-Total-Count"] = str(total)


def history_page(db, response, statement, model, key, order, reverse, offset, limit, numbered):
    """深いページは識別子だけを読み飛ばし、末尾に近い場合は逆順に取得する。"""
    if not offset:
        rows = list(db.scalars(statement.order_by(*order).limit(limit)))
        if numbered:
            include_total(db, response, statement.with_only_columns(key), 0, limit, len(rows))
        return rows

    keys = statement.with_only_columns(key)
    if numbered:
        total = row_count(db, keys)
        response.headers["X-Total-Count"] = str(total)
        if offset >= total:
            return []
        limit = min(limit, total - offset)
        tail = total - offset - limit
        if tail < offset:
            offset, scan_order = tail, reverse
        else:
            scan_order = order
    else:
        scan_order = order
    page = keys.order_by(*scan_order).offset(offset).limit(limit).subquery()
    return list(db.scalars(select(model).join(page, key == page.c[key.key]).order_by(*order)))
