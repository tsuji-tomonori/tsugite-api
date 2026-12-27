"""個々の実測を、仕様側から先に列挙した入力、境界、MC/DC、到達可能な遷移対に照合する。"""

from collections import deque
from dataclasses import asdict
from itertools import combinations, pairwise, product

from tests.support.business_examples import Outcome
from tests.support.decision_space import CALL, FINAL, FLAGS, OFFSETS, REVIEW, VERSION

AXES = {
    CALL: ("approved", "member", "personal", "audience", "stopped"),
    REVIEW: ("first", "second", "required", "reviewer", "applicant", "finished"),
}


def matrix(condition):
    for bits in product(FLAGS, repeat=len(AXES[condition])):
        if condition == CALL:
            approved, member, personal, audience, stopped = bits
            result = approved and (member or personal) and audience and not stopped
        else:
            first, second, required, reviewer, applicant, finished = bits
            if (second and not required) or (finished and not (first and (second or not required))):
                continue
            result = first and (second or not required) and reviewer and not applicant and not finished
        yield bits, result


def mcdc(condition, executed):
    """唯一の入力差と結果の反転が両方ある組だけを数える。"""
    expected = dict(matrix(condition))
    if missing := expected.keys() - executed.keys():
        raise ValueError(f"{condition} 未観測 {min(missing)}")
    if expected != executed:
        raise ValueError(f"{condition} 判定結果または入力範囲が異なります")
    pairs = {}
    for left, right in combinations(sorted(executed), 2):
        changed = [k for k, a, b in zip(AXES[condition], left, right, strict=True) if a != b]
        if len(changed) == 1 and executed[left] != executed[right]:
            pairs.setdefault(changed[0], [left, right])
    if set(pairs) != set(AXES[condition]):
        raise ValueError(f"{condition} 単独で結果を変えた対がありません")
    return pairs


# テストの実行履歴から導かず、権限の作成から取消までの一試行を対象にする。
EDGES = {
    "absent": {"apply": Outcome(201, "pending", 1)},
    "pending": {"approve": Outcome(200, "approved", 1), "invoke": Outcome(403, "pending", 0)},
    "approved": {
        "invoke": Outcome(200, "approved", 0, 1),
        "retryApproval": Outcome(409, "approved", 0),
        "upstreamFailure": Outcome(502, "approved", 0, 1),
        "revokeBeforeForward": Outcome(403, "revoked", 1),
        "revoke": Outcome(200, "revoked", 1),
    },
    "revoked": {"invoke": Outcome(403, "revoked", 0)},
}


def witnesses():
    """幅優先で各到達状態への最短接頭列を求め、そこから出る二操作を網羅する。"""
    result = {}
    queue = deque([("absent", ())])
    reached = set()
    while queue:
        state, path = queue.popleft()
        if state in reached:
            continue
        reached.add(state)
        for operation, outcome in EDGES[state].items():
            prefix = (*path, operation)
            queue.append((outcome.stored, prefix))
            for second in EDGES[outcome.stored]:
                result[state, operation, second] = (*prefix, second)
    if reached != EDGES.keys():
        raise ValueError("到達不能な行があります")
    return result


def sequences():
    ordered = sorted(set(witnesses().values()))
    return [p for p in ordered if not any(len(q) > len(p) and q[: len(p)] == p for q in ordered)]


def transition_pairs(runs):
    seen = set()
    for run in runs:
        state = "absent"
        history = []
        for step in run:
            name = step["operation"]
            want = EDGES[state][name]
            if asdict(want) != step["observed"]:
                raise ValueError(f"{FINAL} 実測不一致 {state} {name}")
            history.append((state, name))
            state = want.stored
        seen.update((old, op, following) for (old, op), (_, following) in pairwise(history))
    required = witnesses()
    if missing := required.keys() - seen:
        raise ValueError(
            f"{CALL} 未観測の遷移対 {min((required[k] for k in missing), key=lambda p: (len(p), p))}"
        )
    return [list(k) for k in sorted(seen)]


def boundaries(actual):
    expected = {
        (allowed, tick): (403 if not allowed else 410 if tick >= 0 else 200)
        for allowed, tick in product(FLAGS, OFFSETS)
    }
    if expected != actual:
        raise ValueError(f"{VERSION} 未観測または誤った時点 {sorted(expected.items() - actual.items())}")
    return [
        {"有効な利用権": grant, "終了日時との差（μs）": delta, "応答": response}
        for (grant, delta), response in sorted(actual.items())
    ]
