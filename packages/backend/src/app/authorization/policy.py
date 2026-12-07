"""サーバーが取得した利用者属性でCedarのAPI・画面ポリシーを評価する。"""

from cedarpy import Schema, is_authorized, is_authorized_batch

from app.authorization.contract import PORTAL, bindings
from app.authorization.load import policies
from app.core.auth import Actor

SCHEMA_TEXT = (
    "entity User { owners: Set<String>, admin: Bool, provider: Bool, leader: Bool, auditor: Bool, interest: Bool };"
    "entity Portal; action "
    + ", ".join(f'"{action}"' for action in PORTAL)
    + " appliesTo { principal: User, resource: Portal, context: {owner: String, publication: Bool} };"
)
SCHEMA = Schema.from_str(SCHEMA_TEXT)
API_ACTIONS = bindings("apis")
SCREEN_ACTIONS = bindings("screens")


def principal(actor: Actor, interest: bool = False):
    return {
        "uid": {"type": "User", "id": actor.subject},
        "attrs": {
            "owners": sorted(actor.owners),
            "admin": actor.admin,
            "provider": bool(actor.owners),
            "leader": bool(actor.leads),
            "auditor": actor.auditor,
            "interest": interest,
        },
        "parents": [],
    }


def access_request(user, action, owner="", publication=False):
    return {
        "principal": user["uid"],
        "action": {"type": "Action", "id": action},
        "resource": {"type": "Portal", "id": "catalog"},
        "context": {"owner": owner, "publication": publication},
    }


def allowed(
    actor: Actor, action: str, owner: str = "", *, publication: bool = False, interest: bool = False
) -> bool:
    user = principal(actor, interest)
    result = is_authorized(
        access_request(user, action, owner, publication), policies("portal", SCHEMA), [user], SCHEMA
    )
    return result.allowed and not result.diagnostics.errors


def allowed_screens(actor: Actor, interest: bool) -> list[str]:
    user = principal(actor, interest)
    actions = sorted(set(SCREEN_ACTIONS.values()))
    requests = [access_request(user, action) for action in actions]
    results = is_authorized_batch(requests, policies("portal", SCHEMA), [user], SCHEMA)
    permitted = {
        action
        for action, result in zip(actions, results, strict=True)
        if result.allowed and not result.diagnostics.errors
    }
    return sorted(path for path, action in SCREEN_ACTIONS.items() if action in permitted)
