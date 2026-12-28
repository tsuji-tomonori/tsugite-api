"""ポータルのOpenAPIに載せる操作・画面の対応とCedarの許可条件を宣言する。"""

from dataclasses import dataclass
from typing import Literal

EXTENSION = "x-tsugite-authorization"


def principal(name: str) -> dict:
    return {".": {"left": {"Var": "principal"}, "attr": name}}


def context(name: str) -> dict:
    return {".": {"left": {"Var": "context"}, "attr": name}}


def either(left: dict, right: dict) -> dict:
    return {"||": {"left": left, "right": right}}


def both(left: dict, right: dict) -> dict:
    return {"&&": {"left": left, "right": right}}


OWNER = {"contains": {"left": principal("owners"), "right": context("owner")}}


@dataclass(frozen=True)
class Permission:
    description: str
    when: dict | None
    apis: tuple[str, ...] = ()
    screens: tuple[str, ...] = ()


PORTAL = {
    "admin": Permission(
        "ポータル管理者が、利用者や組織、公開方針などを管理できます。",
        principal("admin"),
        apis=(
            "DELETE /api/members/{subject}",
            "DELETE /api/workspace/memberships",
            "DELETE /api/workspace/units/{key}",
            "GET /api/members",
            "GET /api/members/{subject}/profile",
            "GET /api/provider-inquiries/{inquiry_id}/assignment",
            "GET /api/workspace/unit-summaries",
            "GET /api/workspace/units/{key}/lifecycle-preview",
            "PATCH /api/members/{subject}/profile",
            "POST /api/members",
            "POST /api/workspace/units/{key}/transfer",
            "PUT /api/apis/{key}/suspension",
            "PUT /api/inquiries/{inquiry_id}/reply",
            "PUT /api/members/{subject}/admin-role",
            "PUT /api/publication-policy",
            "PUT /api/provider-inquiries/{inquiry_id}/assignment",
            "PUT /api/workspace/memberships",
            "PUT /api/workspace/metadata/{key}",
            "PUT /api/workspace/product-tags",
            "PUT /api/workspace/units/{key}",
        ),
        screens=(
            "departments/create",
            "member-profile/",
            "members",
            "members/create",
            "members/manage/",
            "metadata/",
            "projects/create",
        ),
    ),
    "asset_owner": Permission(
        "対象APIの提供元プロジェクトを管理する利用者が、そのAPIの掲載内容や利用条件を管理できます。",
        OWNER,
        apis=(
            "DELETE /api/apis/{key}",
            "GET /api/apis/{key}/operation-policy",
            "GET /api/apis/{key}/policy",
            "GET /api/apis/{key}/traffic-limits",
            "POST /api/apis/{key}/change-preview",
            "PUT /api/apis/{key}",
            "PUT /api/apis/{key}/operation-policy",
            "PUT /api/apis/{key}/policy",
            "PUT /api/apis/{key}/publication",
            "PUT /api/apis/{key}/traffic-limits/{environment}",
            "PUT /api/apis/{key}/version-retirement/{environment}",
        ),
    ),
    "audit": Permission(
        "管理者、監査担当者、組織のリーダーが監査履歴を閲覧できます。",
        either(either(principal("admin"), principal("auditor")), principal("leader")),
        apis=("GET /api/audit/stop-reason",),
        screens=(
            "audit-logs",
            "audit-logs/",
        ),
    ),
    "interest": Permission(
        "商品利用状況を閲覧できる範囲を持つ利用者が、その範囲の閲覧数や検索内容を確認できます。",
        principal("interest"),
        apis=("GET /api/catalog-interest",),
        screens=("catalog-interest",),
    ),
    "manage_grants": Permission(
        "提供元プロジェクトの管理者または組織のリーダーが、利用権限の管理画面を開けます。",
        either(principal("provider"), principal("leader")),
        screens=("managed-grants",),
    ),
    "member": Permission(
        "認証済みのポータル利用者が、共通の画面とAPIを利用できます。",
        None,
        apis=(
            "DELETE /api/keys/{key}",
            "GET /api/access-logs",
            "GET /api/access-logs/detail",
            "GET /api/access-logs/dimensions",
            "GET /api/access-logs/download",
            "GET /api/alerts",
            "GET /api/apis",
            "GET /api/apis/{key}",
            "GET /api/audit",
            "GET /api/catalog-page",
            "GET /api/chat",
            "GET /api/credential-limits/{kind}/{key}",
            "GET /api/credentials/options",
            "GET /api/dashboard",
            "GET /api/dashboard/active-entitlements",
            "GET /api/guide-videos",
            "GET /api/guide-videos/{edition}",
            "GET /api/inquiries",
            "GET /api/inquiry-board",
            "GET /api/provider-inquiries",
            "GET /api/provider-inquiries/{inquiry_id}",
            "GET /api/key-assets",
            "GET /api/keys",
            "GET /api/managed-grants",
            "GET /api/management-targets",
            "GET /api/me",
            "GET /api/me/profile",
            "GET /api/metric-dimensions",
            "GET /api/metrics",
            "GET /api/metrics/monthly",
            "GET /api/notifications",
            "GET /api/notifications/count",
            "GET /api/publication-policy",
            "GET /api/publication-requests",
            "GET /api/requests",
            "GET /api/task-assignment",
            "GET /api/task-reviews",
            "GET /api/tasks/{task_key}",
            "GET /api/workspace",
            "GET /api/workspace/units/{key}/usage",
            "PATCH /api/me/profile",
            "POST /api/apis/{key}/publication-decisions",
            "POST /api/apis/{key}/requests",
            "POST /api/chat",
            "POST /api/credentials",
            "POST /api/credentials/{key_id}/rotate",
            "POST /api/credentials/{key_id}/token",
            "POST /api/inquiries",
            "POST /api/provider-inquiries",
            "POST /api/keys",
            "POST /api/notifications",
            "POST /api/requests/{key}/{project}/{environment}",
            "POST /api/requests/{key}/{project}/{environment}/{principal}",
            "PUT /api/alerts",
            "PUT /api/credential-limits/{kind}/{key}",
            "PUT /api/inquiries/{inquiry_id}/confirmation",
            "PUT /api/provider-inquiries/{inquiry_id}/confirmation",
            "PUT /api/provider-inquiries/{inquiry_id}/reply",
            "PUT /api/notifications/{key}/read",
            "PUT /api/task-assignment",
            "PUT /api/workspace/units/{key}/state",
        ),
        screens=(
            "alerts",
            "alerts/create",
            "api/",
            "apply/",
            "attributes/",
            "audit",
            "catalog",
            "chat",
            "console",
            "console-history",
            "console/",
            "dashboard",
            "departments",
            "departments/",
            "departments/edit/",
            "departments/member/",
            "departments/monitor/",
            "guide",
            "guide/",
            "home",
            "inbox",
            "inquiries",
            "inquiries/create",
            "provider-inquiries",
            "provider-inquiries/create/",
            "keys",
            "keys/create",
            "logs",
            "logs/",
            "metadata",
            "metrics",
            "mine",
            "notifications",
            "notifications/create",
            "profile",
            "projects",
            "projects/",
            "projects/edit/",
            "projects/member/",
            "projects/monitor/",
            "tasks",
            "tasks/",
            "workspace",
        ),
    ),
    "provider": Permission(
        "提供元プロジェクトを持つ利用者が、APIの登録・編集画面と入力内容の検証を利用できます。",
        principal("provider"),
        apis=(
            "POST /api/definition-preview",
            "POST /api/tag-preview",
        ),
        screens=(
            "edit/",
            "inventory",
            "register",
            "version-retirement/",
        ),
    ),
    "register": Permission(
        "登録先の提供元プロジェクトを管理する利用者が、そのプロジェクトのAPIを登録できます。",
        OWNER,
        apis=("POST /api/apis",),
    ),
    "review_trial": Permission(
        "公開申請の承認フローはポータル管理者が、利用申請の承認フローは指定した提供元の管理者が試行できます。",
        {"if-then-else": {"if": context("publication"), "then": principal("admin"), "else": OWNER}},
        apis=("POST /api/review-flow-trial",),
    ),
}

INVOKE_PATH = "/api/invoke/{key}/{environment}/{project}/{tail:path}"
INVOKE_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")

INVOCATION = {
    "invoke": Permission(
        "指定環境の利用が承認され、所属先または自分用のプロジェクトを使う呼び出し元が、公開範囲内で利用停止中でない場合に商品APIを呼び出せます。",
        both(
            both(context("approved"), either(context("member"), context("personal"))),
            both(context("audience"), {"!": {"arg": context("stopped")}}),
        ),
    )
}


def bindings(kind: Literal["apis", "screens"]) -> dict[str, str]:
    assigned = {}
    for action, permission in PORTAL.items():
        for target in permission.apis if kind == "apis" else permission.screens:
            if target in assigned:
                raise ValueError(f"認可定義が重複しています: {target}")
            assigned[target] = action
    return assigned


def permit_rules(permissions: dict[str, Permission], subject: str, resource: str) -> dict:
    return {
        action: {
            "effect": "permit",
            "principal": {"op": "is", "entity_type": subject},
            "action": {"op": "==", "entity": {"type": "Action", "id": action}},
            "resource": {"op": "is", "entity_type": resource},
            "conditions": [] if rule.when is None else [{"kind": "when", "body": rule.when}],
        }
        for action, rule in permissions.items()
    }


def authorization_contract() -> dict:
    return {
        "apiActions": bindings("apis"),
        "screenActions": bindings("screens"),
        "invocationActions": {f"{method} {INVOKE_PATH}": "invoke" for method in INVOKE_METHODS},
        "descriptions": {
            "portal": {key: p.description for key, p in PORTAL.items()},
            "invocation": {key: p.description for key, p in INVOCATION.items()},
        },
        "policies": {
            "portal": permit_rules(PORTAL, "User", "Portal"),
            "invocation": permit_rules(INVOCATION, "Caller", "Product"),
        },
    }
