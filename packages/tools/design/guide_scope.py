"""業務上の操作と、画面ガイドの対象外になる受入条件を分類する。"""

import re
from collections import defaultdict
from html import escape
from pathlib import Path

from packages.frontend.src.web_app.content.guide_content import GUIDES
from packages.frontend.src.web_app.content.guide_features import FEATURES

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
# 従来は要件全体の試験だけを追跡していた。個別追試と混同せず、追加・拡大は自動で許可しない。
BROWSER_FOLLOW_UP = {
    (requirement, condition)
    for requirement, conditions in {
        "REQ-001": ("AC-01", "AC-02", "AC-03"),
        "REQ-003": ("AC-01",),
        "REQ-007": ("AC-01", "AC-02"),
        "REQ-008": ("AC-02",),
        "REQ-009": ("AC-01", "AC-03", "AC-04"),
        "REQ-010": ("AC-02",),
        "REQ-014": ("AC-01",),
        "REQ-020": ("AC-01",),
        "REQ-025": ("AC-03",),
        "REQ-027": ("AC-01", "AC-11", "AC-12", "AC-13"),
        "REQ-028": ("AC-02", "AC-03", "AC-04"),
        "REQ-033": ("AC-01", "AC-02", "AC-04"),
        "REQ-034": ("AC-01", "AC-03"),
        "REQ-036": ("AC-01",),
        "REQ-040": ("AC-02",),
        "REQ-042": ("AC-03",),
        "REQ-047": ("AC-01",),
        "REQ-049": ("AC-01",),
        "REQ-050": ("AC-01", "AC-03"),
        "REQ-051": ("AC-01", "AC-02"),
        "REQ-053": ("AC-01",),
        "REQ-055": ("AC-01",),
        "REQ-056": ("AC-01",),
        "REQ-061": ("AC-01",),
        "REQ-062": ("AC-01", "AC-02"),
        "REQ-064": ("AC-01", "AC-02"),
        "REQ-065": ("AC-01", "AC-02", "AC-03", "AC-04"),
        "REQ-066": ("AC-02",),
        "REQ-068": ("AC-01",),
        "REQ-069": ("AC-02", "AC-03", "AC-04"),
        "REQ-070": ("AC-01",),
        "REQ-092": ("AC-03",),
        "REQ-094": ("AC-02", "AC-04", "AC-05", "AC-06"),
        "REQ-106": ("AC-01", "AC-03"),
    }.items()
    for condition in conditions
}

# 製品の画面で操作しない理由。要件ID全体を除外しない。
OPERATIONS_ONLY = {
    ("REQ-058", "AC-01"): "運用ログ分類の規約",
    ("REQ-058", "AC-02"): "CloudWatchと開発者コンソールの診断",
    ("REQ-058", "AC-03"): "運用ログの項目契約",
    ("REQ-058", "AC-04"): "運用ログとJSONLの分類契約",
    ("REQ-058", "AC-06"): "運用ログ定義の型と項目表",
    ("REQ-058", "AC-07"): "運用ログ一覧の自動生成",
    ("REQ-060", "AC-01"): "運用コマンドによる外部名簿の補完",
    ("REQ-072", "AC-01"): "配備資産のタグ付け",
    ("REQ-091", "AC-01"): "クラウド配備の資源制約",
    ("REQ-091", "AC-02"): "配備設定としてのログ保持期間",
    ("REQ-091", "AC-03"): "ポータル入口と配備先の信頼境界",
    ("REQ-091", "AC-04"): "配備時のデータベース保護設定",
    ("REQ-091", "AC-05"): "運用障害のメール配信",
    ("REQ-091", "AC-06"): "機微情報を除いた診断ログ",
    ("REQ-091", "AC-09"): "配備費用の算定",
    ("REQ-091", "AC-10"): "月次の運用実測と確定請求",
    ("REQ-091", "AC-11"): "隔離環境で実施する運用演習",
}


def guide_conditions(guides):
    """受入条件を操作ガイド・開発工程・運用基盤に分け、対応する実操作を取り出す。"""
    articles = {n: article for article, ids in ARTICLE_REQUIREMENTS.items() for n in ids}
    assert set(articles.values()) <= {g.id for g in guides}
    if len(articles) != sum(map(len, ARTICLE_REQUIREMENTS.values())):
        raise ValueError("同じ要件が複数の記事に割り当てられました")
    pending = set(BROWSER_FOLLOW_UP)
    for req in sorted(REQUIREMENTS, key=lambda r: r.identifier):
        n = int(req.identifier.removeprefix("REQ-"))
        browser = {
            node.split("::")[-1]: node
            for node in re.findall(r"`(tests/e2e/browser/[^`]+::[^`]+)`", req.acceptance)
        }
        for condition in req.conditions:
            key = f"{req.identifier}/{condition.key}"
            cases = {browser[t] for obs in condition.observations for t in obs.targets if t in browser}
            article = articles.get(n)
            if feature := FEATURES.get(key):
                article = feature.article
                cases.add("tests/e2e/browser/" + FEATURE_CASES[key])
            elif req.path.startswith("dev-rules/"):
                yield req, condition, None, "開発工程・配備", ()
                continue
            elif reason := OPERATIONS_ONLY.get((req.identifier, condition.key)):
                yield req, condition, None, f"操作ガイド対象外（{reason}）", ()
                continue
            if not article or not browser:
                raise ValueError(f"{key}: 掲載記事と業務画面試験が必要です")
            if cases:
                yield req, condition, article, "条件別", tuple(sorted(cases))
                continue
            identity = (req.identifier, condition.key)
            if identity not in BROWSER_FOLLOW_UP:
                raise ValueError(f"{key}: 条件別の業務画面試験が必要です")
            pending.discard(identity)
            yield req, condition, article, "個別未確認", tuple(sorted(browser.values()))
    if pending:
        raise ValueError(f"条件別の業務画面試験の追試待ちから除く項目があります: {sorted(pending)}")


def audit_rows(guides):
    """画面仕様書からガイドの掲載箇所と、試験が照合する粒度を追跡できるようにする。"""
    for req, condition, article, kind, cases in guide_conditions(guides):
        key = f"{req.identifier}/{condition.key}"
        placement = (
            f"`/guide-reference/{article}.html#{req.identifier}-{condition.key}`"
            + (
                "（条件別の追試は未確認、要件単位の試験のみ）"
                if kind == "個別未確認"
                else "（条件別の試験）"
            )
            if article
            else kind
        )
        yield key, placement, cases


def write_references(destination: Path):
    """ガイドから開く役割・操作条件・結果を、掲載対象のPython要件だけから生成する。"""
    sections = defaultdict(list)
    for req, condition, article, _, _ in guide_conditions(GUIDES):
        if article:
            sections[article].append((req, condition))
    destination.mkdir(parents=True, exist_ok=True)
    for guide in GUIDES:
        title = escape(guide.title)
        lines = [
            '<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
            f'<title>{title}の操作条件</title><link rel="stylesheet" href="/ui.css"><main class="guide-article">',
            f'<p><a href="/#/guide/{guide.id}">操作ガイドに戻る</a></p><h1>{title}</h1>',
        ]
        for req, condition in sections[guide.id]:
            feature = FEATURES.get(f"{req.identifier}/{condition.key}")
            heading = feature.title if feature else req.title.replace("**", "")
            lines.append(f'<section id="{req.identifier}-{condition.key}"><h2>{escape(heading)}</h2>')
            if feature:
                lines.extend(
                    f"<p>{escape(value)}</p>"
                    for value in (feature.role, feature.procedure, feature.result)
                )
            lines.extend(
                f"<p>{escape(line.replace('**', '').replace(chr(96), ''))}</p>"
                for line in condition.text.splitlines()
                if line.strip()
            )
            lines.append("</section>")
        lines.append("</main></html>")
        (destination / (guide.id + ".html")).write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    import sys

    write_references(Path(sys.argv[1]))
