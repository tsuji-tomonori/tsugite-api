"""業務上の操作と、画面ガイドの対象外になる受入条件を分類する。"""

from .guide_operations import FEATURE_CASES
from .requirement_model import REQUIREMENTS

# 同じ主操作を説明する要件を記事単位にまとめる。
ARTICLE_REQUIREMENTS = {
    "apply": (8, 14, 15, 16, 17, 22, 23, 24, 33, 34, 35, 36, 38, 93),
    "status": (29, 30, 49, 94, 98),
    "credential": (1, 6, 11, 13, 18, 37),
    "keys": (10,),
    "invoke": (7, 9, 27, 31, 107),
    "publish": (40, 42, 54, 115),
    "visibility": (44, 51, 55),
    "review": (2, 46, 47, 65, 106),
    "operations": (48,),
    "member": (20, 25, 26, 63, 66),
    "organization": (5, 19, 61, 64, 68, 69, 70, 71),
    "limits": (41,),
    "logs": (12, 39),
    "edit": (32, 50, 52, 53, 92),
    "notice": (62, 67),
    "metrics": (28,),
    "alerts": (43,),
    "rotate": (45,),
    "audit": (3, 21, 56, 57),
    "suspend": (4, 59),
}
OPERATIONS_ONLY = {58, 60, 72, 91}


def audit_rows(guides):
    """全受入条件の掲載先候補と、その条件自体が参照する画面試験を示す。"""
    import re

    from packages.frontend.src.web_app.content.guide_features import FEATURES

    articles = {n: article for article, ids in ARTICLE_REQUIREMENTS.items() for n in ids}
    assert set(articles.values()) <= {g.id for g in guides}
    rows = []
    for req in sorted(REQUIREMENTS, key=lambda r: r.identifier):
        n = int(req.identifier.removeprefix("REQ-"))
        browser = {
            node.split("::")[-1]: node
            for node in re.findall(r"`(tests/e2e/browser/[^`]+::[^`]+)`", req.acceptance)
        }
        for condition in req.conditions:
            key = f"{req.identifier}/{condition.key}"
            cases = {browser[t] for obs in condition.observations for t in obs.targets if t in browser}
            if key in FEATURES:
                feature = FEATURES[key]
                cases.add("tests/e2e/browser/" + FEATURE_CASES[key])
                placement = f"機能別手順　`#/guide/{feature.article}`"
            elif req.path.startswith("dev-rules/"):
                placement = "開発工程・配備"
            elif n in OPERATIONS_ONLY:
                placement = "運用・基盤"
            else:
                placement = f"掲載先候補　`#/guide/{articles[n]}`"
            rows.append((key, placement, tuple(sorted(cases))))
    return rows
