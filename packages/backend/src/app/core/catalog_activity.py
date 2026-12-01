"""認証済み利用者のポータル起動・商品詳細閲覧・検索結果を記録する。"""

import json
from datetime import UTC, datetime
from hashlib import sha256
from uuid import uuid4

from app.core.workspace import ancestry, units
from sqlalchemy.dialects.postgresql import insert
from tsugite_db.models import CatalogActivity


def capture(db, actor, kind, asset_ids=("",), *, question="", job=""):
    at = datetime.now(UTC)
    groups = ancestry(units(db), set(actor.projects).union(*actor.metadata.values(), actor.departments))
    membership = "|" + "|".join(sorted(groups)) + "|"
    key = at.date().isoformat() + membership if kind == "visit" else str(job or uuid4())
    records = [
        {
            "id": sha256(json.dumps([actor.subject, kind, key, asset]).encode()).hexdigest(),
            "at": at,
            "subject": actor.subject,
            "kind": kind,
            "asset_id": asset,
            "question": question,
            "projects": json.dumps(sorted(actor.projects)),
            "units": membership,
        }
        for asset in dict.fromkeys(asset_ids)
    ]
    if records:
        db.execute(insert(CatalogActivity).values(records).on_conflict_do_nothing(index_elements=["id"]))
        db.commit()


def interest_scopes(actor, tree):
    result = {"*": "全体"} if actor.admin else {}
    for key, unit in sorted(tree.items()):
        kind = unit["kind"]
        rule = unit.get("interest_access", "off")
        if kind == "project":
            allowed = key in actor.leads
        else:
            member = key in (actor.departments if kind == "department" else actor.metadata.get(kind, ()))
            allowed = (rule == "members" and member) or (
                rule in {"leaders", "members"} and key in actor.metadata_leads
            )
        if allowed or actor.admin:
            result[key] = unit["name"]
    return result
