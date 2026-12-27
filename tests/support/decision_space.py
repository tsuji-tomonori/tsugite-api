"""独立な要求の許容集合を同じ入力上で交差し、合成した承認・呼出規則と突き合わせる。"""

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, replace
from itertools import combinations, product

from packages.tools.design.requirement_formalization import (
    ApprovalState,
    approval_allowed,
    approval_transition,
    formalizations,
    invocation_allowed,
    portal_allowed,
    reachable_approval_states,
)
from packages.tools.design.requirement_model import REQUIREMENTS

CALL = "REQ-027/AC-01"
VERSION = "REQ-032/AC-02"
REVOKE = "REQ-045/AC-01"
STOP = "REQ-059/AC-01"
FINAL = "REQ-047/AC-01"
REVIEW = "REQ-106/AC-01"
ENVIRONMENTS = ("sandbox", "production")
OFFSETS = (-1, 0, 1)
FLAGS = (False, True)


class Conflict(ValueError):
    def __init__(self, kind, conditions, example):
        super().__init__(kind, conditions, example)
        self.detail = {"種類": kind, "条件": conditions, "最初の反例": example}


@dataclass(frozen=True)
class Call:
    environment: str = "sandbox"
    foreign: bool = False
    status: str = "approved"
    listed: bool = True
    member: bool = True
    personal: bool = False
    audience: bool = True
    suspended: bool = False
    stopped: bool = False
    version: bool = True
    project: bool = True
    offset: int = -1


def calls():
    """他環境の状態は独立。商品版、プロジェクト、対象環境以外の認証情報と操作は有効とする。"""
    for env, foreign, state, flags, tick in product(
        ENVIRONMENTS, FLAGS, ("pending", "approved", "revoked"), product(FLAGS, repeat=8), OFFSETS
    ):
        yield Call(env, foreign, state, *flags, tick)


def decisions(row):
    """転送直前に各要件が制約する応答の集合。規則の重なりを先勝ちで隠さない。"""
    if not row.audience:
        yield "REQ-051/AC-01", {403}
    if not row.member and not row.personal:
        yield "REQ-027/AC-12", {403}
    if not row.version or not row.project:
        yield "REQ-027/AC-11", {403}
    if row.status == "pending":
        yield "REQ-046/AC-01", {403}
    if row.status == "revoked":
        yield REVOKE, {403}
    if row.stopped:
        yield "REQ-004/AC-01", {403}
    if row.suspended:
        yield STOP, {403}
    if row.status == "approved" and row.version and row.project:
        # 掲載終了だけを理由とする権限の失効はない。他の拒否理由と組み合わせる。
        if not row.listed:
            yield "REQ-053/AC-02", {200, 403, 410}
        if row.offset >= 0:
            yield VERSION, {403, 410}
        if (row.member or row.personal) and row.audience and not (row.suspended or row.stopped):
            yield CALL, {200} if row.offset < 0 else {410}
    else:
        yield VERSION, {403}


def intersect(rules, row):
    """許容集合を返し、空集合なら極小の矛盾核を求める。"""
    if not rules:
        raise Conflict("未分類入力", [CALL, STOP], asdict(row))
    result = set.intersection(*rules.values())
    if not result:
        core = dict(rules)
        for key in rules:
            rest = [v for k, v in core.items() if k != key]
            if rest and not set.intersection(*rest):
                del core[key]
        raise Conflict("矛盾", {k: sorted(v) for k, v in core.items()}, asdict(row))
    return result


def evaluate(row):
    """既存の呼出決定表へ承認終点・失効・版を接続する。"""
    active = row.status == "approved" and row.version and row.project
    if row.suspended or not invocation_allowed(
        approved=active,
        member=row.member,
        personal=row.personal,
        audience=row.audience,
        stopped=row.stopped,
        foreign_approved=row.foreign,
    ):
        return 403
    return 410 if row.offset >= 0 else 200


def compositions(rules=decisions, classifier=evaluate):
    count = 0
    cases = {}
    support = Counter()
    overlap = Counter()
    outcomes = Counter()
    samples = {}
    for row in calls():
        count += 1
        restrictions = {}
        for key, values in rules(row):
            # 同じACで複数の前提が同時に成立する場合も交差する。
            restrictions[key] = restrictions[key] & values if key in restrictions else values
            if key not in cases:
                cases[key] = asdict(row)
        permitted = intersect(restrictions, row)
        if len(permitted) > 1:
            raise Conflict("必須判定が未決", sorted(restrictions), asdict(row))
        support.update(restrictions.keys())
        overlap.update(combinations(sorted(restrictions), 2))
        result = classifier(row)
        if row.foreign and classifier(replace(row, foreign=False)) != result:
            raise Conflict("環境間干渉", [CALL, VERSION], asdict(row))
        if result not in permitted:
            raise Conflict(
                "参照規則不一致",
                sorted(restrictions),
                {**asdict(row), "許容": sorted(permitted), "判定": result},
            )
        outcomes[result] += 1
        samples.setdefault((row.environment, result), row)
    needed = {
        CALL,
        VERSION,
        STOP,
        REVOKE,
        "REQ-004/AC-01",
        "REQ-027/AC-11",
        "REQ-027/AC-12",
        "REQ-046/AC-01",
        "REQ-051/AC-01",
        "REQ-053/AC-02",
    }
    if missing := needed - support.keys():
        raise Conflict("前提充足例なし", sorted(missing), {})
    if missing := set(product(ENVIRONMENTS, (200, 403, 410))) - samples.keys():
        raise Conflict("空虚", [CALL], sorted(missing))
    implications = [
        [a, b] for pair, n in overlap.items() for a, b in (pair, pair[::-1]) if n == support[a]
    ]
    return {
        "入力数": count,
        "応答別件数": outcomes,
        "前提の充足例": cases,
        "重複": [{"組": pair, "件数": n} for pair, n in sorted(overlap.items())],
        "前提の含意・冗長性のレビュー候補": implications,
        "応答の到達例": [{"入力": asdict(row), "応答": code} for (_, code), row in samples.items()],
    }


def approvals(transition=approval_transition):
    """申請からの幅優先探索。担当プロジェクトのメンバーは提出時に固定する。"""
    results = []
    for required, env in product(FLAGS, ENVIRONMENTS):
        first = ApprovalState(required)
        paths = {first: []}
        queue = [first]
        while queue:
            state = queue.pop(0)
            for index, applicant, reviewer, foreign in product(range(3), FLAGS, FLAGS, FLAGS):
                next_state = (
                    transition(state, index, self_decision=applicant, foreign_completed=foreign)
                    if reviewer
                    else state
                )
                enabled = reviewer and approval_allowed(state, index, self_decision=applicant)
                complete = (
                    not state.finished and index == 2 and state.first and (state.second or not required)
                )
                if (next_state != state) != enabled or (next_state.finished and not state.finished) != (
                    complete and reviewer and not applicant
                ):
                    raise Conflict(
                        "承認遷移不一致",
                        [REVIEW, FINAL],
                        [env, *paths[state], [index, applicant, reviewer, foreign]],
                    )
                if next_state not in paths:
                    paths[next_state] = [*paths[state], index]
                    queue.append(next_state)
        if set(paths) != reachable_approval_states(required) or not any(s.finished for s in paths):
            raise Conflict("承認に到達不能", [REVIEW, FINAL], [env, required, list(paths.values())])
        for s, path in paths.items():
            for publication, admin, owner in product(FLAGS, repeat=3):
                can_preview = portal_allowed(
                    "review_trial",
                    publication=publication,
                    admin=admin,
                    target_owner=owner,
                    other_owner=False,
                    auditor=False,
                    scope=False,
                    leader=False,
                )
                if can_preview != (admin if publication else owner):
                    raise Conflict(
                        "承認経路の試行権限",
                        ["REQ-025/AC-03", "REQ-106/AC-03"],
                        [env, path, publication, admin, owner],
                    )
                # 試行は状態変更を伴わず、自動承認や呼出許可を意味しない。
                status = "approved" if s.finished else "pending"
                if evaluate(Call(env, status=status)) != (200 if s.finished else 403):
                    raise Conflict("承認の反映", [FINAL, CALL], [env, path])
            results.append({"環境": env, "初期状態からの操作": path, "状態": asdict(s)})
    return results


def defects():
    """業務上の矛盾と混同しない、検出力試験用の反例。"""

    def opposite(row):
        yield from decisions(row)
        if row == Call():
            yield REVOKE, {403}

    def omit(row):
        yield from ((k, v) for k, v in decisions(row) if k != STOP)

    def uncovered(row):
        yield from ((k, v) for k, v in decisions(row) if k != STOP or not row.listed)

    def foreign(row):
        return evaluate(replace(row, status="approved")) if row.foreign else evaluate(row)

    def missing_approval(state, node, **kwargs):
        return state if node == 2 else approval_transition(state, node, **kwargs)

    detected = []
    for expected, check in (
        ("矛盾", lambda: compositions(rules=opposite)),
        ("未分類入力", lambda: compositions(rules=uncovered)),
        ("必須判定が未決", lambda: compositions(rules=omit)),
        ("環境間干渉", lambda: compositions(classifier=foreign)),
        ("承認遷移不一致", lambda: approvals(missing_approval)),
    ):
        try:
            check()
        except Conflict as exc:
            if exc.detail["種類"] != expected:
                raise
            detected.append(exc.detail)
        else:
            raise ValueError(f"未検出 {expected}")
    return detected


def classification():
    items = {row.identifier: row for row in formalizations()}
    by_ac = defaultdict(list)
    for req in REQUIREMENTS:
        for policy in req.conditions:
            key = f"{req.identifier}/{policy.key}"
            item = items.pop(key)
            for observation in policy.observations:
                waiting = observation.expected.startswith("運用実測：")
                method = "有限状態モデル" if observation.method == "Quint" else "実装適合性"
                by_ac[key].append(
                    {
                        "区分": "運用判断待ち" if waiting else method,
                        "理由": observation.expected
                        if waiting
                        else item.reason
                        if observation.method == "Quint"
                        else observation.expected,
                        "主張": observation.targets,
                    }
                )
    if items or any(not value["理由"].strip() for group in by_ac.values() for value in group):
        raise ValueError("方針の区分または理由が不足しています")
    return dict(by_ac)
