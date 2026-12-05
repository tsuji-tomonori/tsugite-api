"""本人または所属プロジェクトに付与された利用権の条件を定義する。"""

from tsugite_db.models import Access


def own_grants(actor):
    return (Access.subject == actor.subject) | (
        Access.subject.is_(None) & Access.project.in_(actor.projects)
    )
