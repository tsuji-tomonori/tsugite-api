"""入力項目の要件から表示テストを列挙し、Quintと配布用の分類を照合する。"""

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

FORMAL = Path(__file__).resolve().parent
MODEL = FORMAL / "compositions/inputlabels.qnt"
GROUPS = {
    "mandatory": (
        "retirement-env",
        "retirement-successor",
        "retirement-date",
        "alert-action",
        "alert-minutes",
        "alert-target",
        "alert-threshold",
        "application-field-name",
        "approval-target",
        "chat-question",
        "console-asset",
        "console-operation",
        "cred-actions",
        "cred-kind",
        "cred-mode",
        "cred-name",
        "cred-refresh",
        "cred-scope",
        "cred-ttl",
        "cred-user-scope",
        "credential-project",
        "decision-reason",
        "environment",
        "grant-kind",
        "inquiry-question",
        "inquiry-reply",
        "interest-days",
        "interest-scope",
        "listing-owner",
        "listing-targets",
        "login-code",
        "login-email",
        "login-password",
        "login-repeat",
        "login-user",
        "manual-method",
        "manual-url",
        "member-email",
        "member-full-name",
        "member-project",
        "metadata-key",
        "metric-month",
        "metric-environment",
        "metadata-label",
        "metadata-scope",
        "name",
        "notify-body",
        "notify-project",
        "notify-target",
        "notify-title",
        "offer-route",
        "op-person",
        "org-interest",
        "org-leader",
        "org-subject",
        "org-unit-id",
        "org-unit-name",
        "period-date",
        "period-time",
        "policy-visibility",
        "profile-full-name",
        "product-tag-policy",
        "project",
        "provider-inquiry-answer",
        "provider-inquiry-consent",
        "provider-inquiry-question",
        "provider-inquiry-title",
        "publication-mode",
        "publication-reason",
        "reason",
        "review-focus",
        "review-node",
        "review-operator",
        "spec",
        "stop-reason",
        "review-who",
        "terms-consent",
        "trial-binding",
        "unit-destination",
    ),
    "optional": (
        "access-id",
        "activity-filter",
        "application-required-toggle",
        "application-values",
        "audit-action",
        "audit-id",
        "base-path",
        "catalog-tags",
        "credential-check",
        "credential-project-filter",
        "dashboard-project",
        "f-hours",
        "f-measure",
        "f-minutes",
        "f-unit",
        "catalog-size",
        "filter-env",
        "filter-tag",
        "global-query",
        "guide-query",
        "guide-role",
        "guide-video-speed",
        "guide-video-steps",
        "guide-video-titles",
        "inherited-token-limit",
        "inquiry-scope",
        "inquiry-title",
        "manual-body",
        "manual-headers",
        "manual-key",
        "manual-save-inputs",
        "member-display-name",
        "metadata-value-id",
        "metadata-value-scope",
        "op-scope",
        "offer-auto-department",
        "offer-preview-project",
        "offer-instructions",
        "offer-target",
        "offer-terms",
        "org-parent",
        "org-title",
        "policy-metadata",
        "policy-titles",
        "policy-unit",
        "product-tag-dictionary",
        "profile-display-name",
        "provider-inquiry-assignee",
        "publication-guidelines",
        "release-note",
        "responsible",
        "review-attribute",
        "review-parents",
        "review-scope",
        "member-prefix",
        "member-scope",
        "task-assignee",
        "search",
        "spec-file",
        "summary",
        "theme",
        "trial-history",
        "version-compare-new",
    ),
    "conditional": (
        "api-slug",
        "application-answer",
        "approval-identifier",
        "public-base-url",
        "review-comparison",
        "trial-body",
        "trial-media",
    ),
    "parameters": ("trial-param",),
}


def input_cases() -> dict[str, list[bool]]:
    rows = {
        "mandatory": [True, True, True, True],
        "optional": [False, False, False, False],
        "conditional": [False, True, False, True],
        "parameters": [False, True, True, True],
    }
    return dict(sorted((key, rows[group].copy()) for group, names in GROUPS.items() for key in names))


def quint_groups() -> str:
    blocks = []
    for group, names in GROUPS.items():
        keys = ",\n".join(f"    {json.dumps(key)}" for key in names)
        blocks.append(f"  pure val {group} = [\n{keys}\n  ]\n")
    return "".join(blocks)


# 保存に必要な画面入力。表示実装とQuintの分類から独立して照合する。
LISTING = (
    "name",
    "spec",
    "listing-targets",
    *(
        f"offer-{env}-{field}"
        for env in ("sandbox", "staging", "production")
        for field in (
            "route",
            "focus",
            "who",
            "operator",
            "trial-applicant",
            "trial-project",
            "trial-env",
            "step-template/承認先",
            "template/申請項目名",
        )
    ),
)
EDITORS = {
    "register": (*LISTING, "api-slug", "listing-owner"),
    "edit/stock": (*LISTING, "url-production"),
    "edit/legacy": LISTING,
    "departments/edit/department": ("org-unit-name", "org-interest"),
    "projects/edit/project": ("org-unit-name",),
    "attributes/region/edit/region": ("org-unit-name", "org-interest"),
    "metadata/edit/region": ("metadata-label", "metadata-scope"),
    "metadata/edit/department": ("metadata-scope",),
    "profile": ("profile-full-name",),
    "member-profile/person": ("profile-full-name",),
    "departments/member/department/person": ("org-leader",),
    "projects/member/project/person": ("org-leader",),
    "attributes/region/member/region/person": ("org-leader",),
}


def evaluate(quint: str | Path, expression: str) -> Any:
    result = subprocess.run(
        [quint, "repl", "--backend=typescript", "--quiet", "--require", f"{MODEL}::inputlabels"],
        input=expression + "\n",
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


def check_report(report: Path, browser: bool = False) -> None:
    if browser:
        expected = {"test_required_label_colors", "test_save_public_destination"}
    else:
        expected = {f"test_model_input_label[{key}]" for key in input_cases()}
        expected.update(f"test_editor_required_labels[{path}]" for path in EDITORS)
    passed = {
        case.get("name", "")
        for case in ElementTree.parse(report).iter("testcase")
        if all(case.find(status) is None for status in ("skipped", "failure", "error"))
    }
    if missing := expected - passed:
        raise SystemExit(f"入力項目の検査が成功していません: {sorted(missing)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quint", default=FORMAL / "node_modules/.bin/quint")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--browser-report", type=Path)
    args = parser.parse_args()
    if args.browser_report:
        check_report(args.browser_report, browser=True)
        raise SystemExit(0)
    if args.report:
        check_report(args.report)
        raise SystemExit(0)
    source = MODEL.read_text(encoding="utf-8")
    start = source.index("  pure val mandatory = ")
    end = source.index("  pure val inputKeys = ", start)
    model = source[:start] + quint_groups() + source[end:]
    if args.write:
        MODEL.write_text(model, encoding="utf-8")
    elif model != source:
        raise SystemExit("入力項目のQuintモデルを --write で再生成してください")
    keys = evaluate(args.quint, "inputKeys")
    rows = dict(zip(keys, evaluate(args.quint, "examples"), strict=True))
    if len(keys) != len(rows) or rows != input_cases():
        raise SystemExit("入力項目の分類・必須条件がQuintの評価と一致しません")
    schema = ['"""Quintの入力項目仕様から生成した必須条件の分類。"""']
    for group in ("mandatory", "conditional", "parameters"):
        schema.extend(["", group.upper() + " = {"])
        schema.extend(f'    "{name}",' for name in sorted(GROUPS[group]))
        schema.append("}")
    frontend = FORMAL.parents[1] / "packages/frontend/src/web_app/content/input_schema.py"
    content = "\n".join(schema) + "\n"
    if args.write:
        frontend.write_text(content, encoding="utf-8")
    elif content != frontend.read_text(encoding="utf-8"):
        raise SystemExit(f"{frontend.name} を --write で再生成してください")
