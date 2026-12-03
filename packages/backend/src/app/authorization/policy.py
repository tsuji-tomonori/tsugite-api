"""サーバーが取得した利用者属性でCedarのAPI・画面ポリシーを評価する。"""

import tomllib
from pathlib import Path

from cedarpy import PolicySet, Schema, is_authorized, is_authorized_batch, validate_policies

from app.core.auth import Actor

DIRECTORY = Path(__file__).parent
BINDINGS = tomllib.loads((DIRECTORY / "bindings.toml").read_text())
POLICY_TEXT = (DIRECTORY / "portal.cedar").read_text()
SCHEMA = Schema.from_str(
    "entity User { owners: Set<String>, admin: Bool, provider: Bool, leader: Bool, auditor: Bool, interest: Bool };"
    "entity Portal; action "
    + ", ".join(f'"{action}"' for action in BINDINGS)
    + " appliesTo { principal: User, resource: Portal, context: {owner: String, publication: Bool} };"
)
if not validate_policies(POLICY_TEXT, SCHEMA).validation_passed:
    raise ValueError("Cedarポリシーがスキーマに適合しません")
POLICIES = PolicySet.from_str(POLICY_TEXT)


def bindings(kind: str) -> dict[str, str]:
    assigned = {}
    for action, targets in BINDINGS.items():
        for target in targets.get(kind, []):
            if target in assigned:
                raise ValueError(f"認可定義が重複しています: {target}")
            assigned[target] = action
    return assigned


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
    result = is_authorized(access_request(user, action, owner, publication), POLICIES, [user], SCHEMA)
    return result.allowed and not result.diagnostics.errors


def allowed_screens(actor: Actor, interest: bool) -> list[str]:
    user = principal(actor, interest)
    actions = sorted(set(SCREEN_ACTIONS.values()))
    requests = [access_request(user, action) for action in actions]
    results = is_authorized_batch(requests, POLICIES, [user], SCHEMA)
    permitted = {
        action
        for action, result in zip(actions, results, strict=True)
        if result.allowed and not result.diagnostics.errors
    }
    return sorted(path for path, action in SCREEN_ACTIONS.items() if action in permitted)
