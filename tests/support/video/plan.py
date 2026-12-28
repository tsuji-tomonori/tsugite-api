"""手順IDから実画面の検証箇所を引き、ガイドの業務順で撮影と編集の対象を決める。"""

from dataclasses import dataclass
from functools import cache

from packages.frontend.src.web_app.content.guide_workflows import WORKFLOWS
from packages.tools.design.guide_operations import OPERATIONS
from tests.architecture.frontend.test_scene_coverage import validate_inventory
from tests.support.demo_metadata import STEPS
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES, JOURNEYS

# 初期デモ内の照合秒。出力の再生時刻は編集後の実尺から求める。
BASELINE = {
    435: {
        0: "sign-in",
        3: "password",
        6.5: "mfa",
        11: "profile",
        15: "preview-profile",
        19: "save-profile",
        22: "saved-profile",
    },
    436: {
        0: "global-search",
        4: "open-guide",
        9: "choose-tag",
        13: "compare",
        16.5: "mobile-search",
        19.5: "mobile-compare",
    },
    437: {
        0: "ask",
        4: "wait-reply",
        6: "candidates",
        11: "ask-operator",
        15: "ticket",
        18: "my-ticket",
        21: "new-ticket",
        25: "ticket-registered",
    },
    438: {0: "apply-1", 5.5: "apply-2", 10: "apply-4", 15.5: "apply-5", 22: "pending"},
    439: {0: "status-4", 4: "withdraw", 8: "reapply", 12: "revise", 16: "consent", 19: "resubmitted"},
    440: {
        0: "credential-3",
        4: "expires",
        8: "credential-4",
        11.5: "app-key",
        15.5: "scope-key",
        19.5: "issued-key",
    },
    441: {
        0: "expand-path",
        4: "parcel",
        8: "parcel-result",
        12: "handoff",
        16: "direct",
        19: "direct-key",
        23: "direct-result",
        27: "restore",
        31: "not-sent",
        35: "rerun",
    },
    442: {
        0: "my-projects",
        4: "usage",
        9: "logs-1",
        13: "logs-3",
        17: "log-question",
        21: "log-receipt",
    },
    443: {
        0: "task-board",
        3.5: "review-scope",
        8: "review-reason",
        13.5: "review-decision",
        17.5: "review-complete",
    },
    444: {
        0: "publish-1",
        3: "cancel-draft",
        6: "back-to-list",
        9: "fix-slug",
        13: "publish-2",
        17: "publish-3",
        22: "publish-5",
        27: "draft-saved",
    },
    445: {
        0: "visibility-1",
        4: "environment-policy",
        8: "auto-policy",
        13: "approval-order",
        17: "token-cap",
        21: "saved-policy",
    },
    446: {
        0: "publish-6",
        4: "publication-pending",
        8: "publication-review",
        12: "retry-publication",
        17: "publication-recovered",
        20: "published",
    },
    447: {
        0: "edit-description",
        4: "new-version",
        9: "compare-version",
        14: "plan-retirement",
        18: "announced",
        22: "closed",
        25.5: "retired",
        29.5: "delete-version",
        33.5: "deleted-version",
    },
    448: {
        0: "alerts-1",
        4: "cap-result",
        9: "operations-1",
        13: "operations-3",
        16.5: "select-grant",
        20.5: "revoke-grant",
        24.5: "revoked",
    },
    449: {
        0: "suspend-1",
        4: "delegate",
        9: "decision-history",
        12: "system",
        17: "system-issued",
        21: "team-audit",
        25: "suspend-2",
        28.5: "stop-project",
        32: "suspend-3",
        35.5: "resumed",
    },
    450: {
        0: "find-id",
        4: "audit-version",
        8: "audit-events",
        13: "audit-reason",
        18: "audit-3",
        21.5: "export-access",
        25.5: "audit-result",
    },
    451: {
        0: "invite",
        3: "member-1",
        7: "member-4",
        11: "admin-assigned",
        14: "attribute",
        18: "attribute-visibility",
        23: "retire-member",
        27: "confirm-retirement",
        31: "member-removed",
    },
    452: {
        0: "organization-1",
        4: "organization-4",
        8: "projects",
        12: "transfer",
        16: "confirm-transfer",
        20: "transferred",
        25: "unused",
        29: "confirm-unused",
        33: "removed-project",
    },
    453: {
        0: "flow-editor",
        3.5: "parallel",
        8.5: "join",
        12: "trial",
        17.5: "trial-results",
        22.5: "save-flow",
    },
    454: {
        0: "support",
        5: "answer",
        8: "received-answer",
        12: "stop-api",
        16.5: "stop-impact",
        21.5: "stopped",
        25.5: "notice-2",
        29.5: "published-notice",
        32.5: "received-notice",
        36.5: "read-notice",
    },
}

BROWSER = "tests/e2e/browser/"
# 非デモ認証で実接続を確かめる場面は元の受入試験を維持し、動画では同じ操作のデモ試験で結果を示す。
SUBSTITUTIONS = {
    "publication-recovered": (
        "test_publication_retry.py::test_retry_publication_check_from_task[wide-light]",
        "実接続後の受領通知は非デモ認証が必要なため、デモで再試行後の完了列と第1版の公開を照合",
    )
}
LINKED = "test_request_workflow_link.py::test_manual_request_links_submission_review_and_invocation[wide-light]"
INVITE = "test_member_profile_console.py::test_admin_invites_member_from_directory[wide-light]"
SUCCESSOR = (
    "test_chapter13_no_overwrite.py::test_chapter13_prepares_successor_without_overwrite[wide-light]"
)
# 既存の業務試験にある操作と結果を補う。同じ申請を追う箇所はすべて同じ試験の同じ実行。
DETAILS = {
    "catalog-start": (LINKED, "home", "consumer"),
    "check-terms": (LINKED, "api/", "consumer"),
    "review-start": (LINKED, "home", "provider"),
    "stock-reason": (LINKED, "tasks/", "provider"),
    "members-start": (INVITE, "home", "admin"),
    "check-operation": (LINKED, "api/", "consumer"),
    "apply-3": (LINKED, "api/", "consumer"),
    "apply-team": (LINKED, "apply/", "consumer"),
    "submit-request": (LINKED, "apply/", "consumer"),
    "auto-approved": (
        "test_product_publication.py::test_publish_and_apply_from_product_page",
        "mine",
        "consumer",
    ),
    "review-stock": (LINKED, "tasks", "provider"),
    "stock-scope": (LINKED, "tasks/", "provider"),
    "approve-stock": (LINKED, "tasks/", "provider"),
    "reviewed-stock": (LINKED, "tasks/", "provider"),
    "invoke-1": (LINKED, "mine", "consumer"),
    "invoke-2": (LINKED, "api/", "consumer"),
    "run-stock": (LINKED, "api/", "consumer"),
    "stock-result": (LINKED, "api/", "consumer"),
    "trial-result": ("test_portal.py::test_user_flow", "api/", "consumer"),
    "open-client": (
        "test_chapter07_console_path_handoff.py::test_console_hands_off_path_without_sending[wide-light]",
        "api/",
        "consumer",
    ),
    "start-successor": (SUCCESSOR, "api/", "provider"),
    "successor-form": (SUCCESSOR, "register", "provider"),
    "close-intake": (
        "test_version_migration.py::test_provider_edits_description_and_schedules_successor[wide-light]",
        "api/",
        "provider",
    ),
    "open-flow": ("test_review_flow.py::test_design_review_flow[wide-light]", "tasks", "admin"),
    "open-membership": (
        "test_workspace_console.py::test_workspace_key_console",
        "departments/",
        "admin",
    ),
    "member-2": (INVITE, "members/create", "admin"),
    "invited": (INVITE, "members", "admin"),
    "member-3": (INVITE, "members", "admin"),
}

# 既存の記事用の全体画面で対象が特定される箇所。試験名は OPERATIONS から解決する。
GUIDE_ROUTES = {
    "status-1": "mine",
    "status-2": "mine",
    "status-3": "mine",
    "credential-1": "keys/create",
    "credential-2": "keys/create",
    "keys-1": "keys",
    "keys-2": "keys",
    "keys-3": "keys",
    "rotate-1": "keys",
    "rotate-2": "keys",
    "rotate-3": "keys",
    "invoke-3": "api/",
    "invoke-4": "api/",
    "invoke-5": "api/",
    "metrics-1": "metrics",
    "metrics-2": "metrics",
    "logs-2": "logs",
    "review-1": "inbox",
    "review-2": "inbox",
    "review-3": "inbox",
    "publish-4": "register",
    "visibility-2": "api/",
    "visibility-3": "api/",
    "edit-1": "api/",
    "edit-2": "edit/",
    "edit-3": "api/",
    "alerts-2": "alerts/create",
    "alerts-3": "alerts/create",
    "operations-2": "api/",
    "limits-1": "projects/",
    "limits-2": "projects/",
    "limits-3": "projects/",
    "audit-1": "audit",
    "audit-2": "audit",
    "organization-2": "departments/create",
    "organization-3": "departments/member/",
    "notice-1": "notifications",
}
ARTICLE_CASES = {
    "invoke-3": "test_user_flow",
    "invoke-4": "test_person_operation_console",
    "review-1": "test_ordered_review",
    "review-2": "test_ordered_review",
    "audit-1": "test_governance_console",
    "audit-2": "test_governance_console",
}
IN_FRAME = {"audit": "consumer", "metrics": "consumer", "limits": "leader", "notice": "admin"}


@dataclass(frozen=True)
class Shot:
    key: str
    chapter: int
    text: str
    node: str
    route: str
    role: str
    source: str
    seconds: float | None = None
    width: int | None = None
    theme: str | None = None


@cache
def program() -> tuple[Shot, ...]:
    """基準の全場面と全記事の手順を一度ずつ照合し、未分類・重複や役割の取り違えを拒否する。"""
    cases = validate_inventory()
    if set(BASELINE) != {j.issue for j in JOURNEYS}:
        raise ValueError("業務とデモの対応がありません")
    shots = []
    for n, (w, j) in enumerate(zip(WORKFLOWS, JOURNEYS, strict=True), 1):
        points = BASELINE[j.issue]
        sources = {points[s.seconds]: s for s in j.scenes}
        if (
            w.title != j.title
            or set(points) != {s.seconds for s in j.scenes}
            or len(sources) != len(j.scenes)
            or not sources.keys() <= dict(w.points).keys()
        ):
            raise ValueError("基準場面が欠落または重複しています")
        for key, text in w.points:
            if scene := sources.get(key):
                width = 390 if key in ("mobile-search", "mobile-compare") else 1440
                theme = "dark" if width == 390 or j.issue == 439 else "light"
                (variant,) = (
                    v
                    for v, x, y in scene.capture_cases or DEFAULT_CAPTURE_CASES
                    if (x, y) == (width, theme)
                )
                node = cases[scene.case] + (f"[{variant}]" if variant else "")
                source = "scene"
                if key in SUBSTITUTIONS:
                    node = BROWSER + SUBSTITUTIONS[key][0]
                    source = "detail"
                shots.append(
                    Shot(
                        key,
                        n,
                        text,
                        node,
                        scene.capture_route,
                        scene.capture_role,
                        source,
                        scene.seconds,
                        width,
                        theme,
                    )
                )
            elif key in DETAILS:
                test, route, role = DETAILS[key]
                shots.append(Shot(key, n, text, BROWSER + test, route, role, "detail"))
            elif key in GUIDE_ROUTES:
                article, number = key.split("-")
                (test,) = (
                    test
                    for test, refs in OPERATIONS.items()
                    if int(number) in refs.get(article, ())
                    and (key not in ARTICLE_CASES or test.endswith("::" + ARTICLE_CASES[key]))
                )
                shots.append(
                    Shot(
                        key,
                        n,
                        text,
                        BROWSER + test,
                        GUIDE_ROUTES[key],
                        IN_FRAME.get(article, w.role),
                        "guide",
                    )
                )
            else:
                raise ValueError(f"撮影元のない手順です {key}")
    ids = {shot.key for shot in shots}
    if (
        len(ids) != len(shots)
        or not STEPS.keys() <= ids
        or {shot.key for shot in shots if shot.source == "detail"}
        != DETAILS.keys() | SUBSTITUTIONS.keys()
        or {shot.key for shot in shots if shot.source == "guide"} != GUIDE_ROUTES.keys()
    ):
        raise ValueError("手順の欠落・重複があります")
    return tuple(shots)
