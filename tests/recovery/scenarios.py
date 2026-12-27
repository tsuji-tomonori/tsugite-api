"""障害・再試行時に観測する状態を、実装から独立した操作順で定義する。"""

from copy import deepcopy

from tests.recovery.schedules import SCHEDULES, schedule


def history(initial, *changes):
    states = [initial]
    for change in changes:
        if unknown := change.keys() - initial.keys():
            raise ValueError(f"未定義の状態項目です　{unknown}")
        states.append(states[-1] | change)
    return deepcopy(states)


def inquiry_cases():
    def revisions(first, second):
        return {"#map": [[0, first], [1, second]]}

    initial = {
        "answer": "",
        "commits": 0,
        "done": {"#set": []},
        "first": "",
        "pending": {"#set": [1, 2]},
        "seen": revisions(0, 0),
        "status": 0,
    }
    read_first = {"seen": revisions(1, 0)}
    read_second = {"seen": revisions(1, 1)}
    save = {"answer": "先行回答", "first": "先行回答", "commits": 1, "status": 200}
    stale = {"status": 409}
    reread = {"seen": revisions(1, 2)}
    refresh = {"done": {"#set": [1]}, "pending": {"#set": [2]}}
    competing = initial, read_first, read_second, save, stale, reread
    return {
        "inquiryrace.differentTest": history(*competing, {"status": 409}, refresh),
        "inquiryrace.sameTest": history(*competing, {"status": 200}, refresh),
        "inquiryrace.snapshotTest": history(initial, {}, read_first, save, refresh),
    }


def recovery_cases():
    deadline = {"expired": False, "result": "pending", "running": False, "sawFailure": False}
    started = deadline, {"running": True}, {"expired": True}
    release = {
        "history": 0,
        "migrated": False,
        "pending": True,
        "server": 0,
        "phase": 0,
        "oldReadable": True,
        "saved": False,
        "verified": False,
    }
    deploy = {"migrated": True, "server": 1}
    decide = {"history": 1, "pending": False}
    return {
        **inquiry_cases(),
        **{f"interleavings.{name}Test": schedule(*case) for name, case in SCHEDULES.items()},
        "boarddelivery.lostTest": history(
            {"cardDone": False, "history": 0}, {"history": 1}, {}, {"cardDone": True}
        ),
        "jobdeadline.lateTest": history(
            *started, {"result": "error", "sawFailure": True}, {"running": False}, {}
        ),
        "jobdeadline.unobservedTest": history(
            *started, {"result": "error", "running": False}, {"sawFailure": True}
        ),
        "releasepair.retirementTest": history(
            release,
            deploy,
            {"phase": 1},
            {"phase": 2},
            {"phase": 3, "verified": True},
            {"phase": 4, "saved": True},
            {"phase": 5, "oldReadable": False},
            {"phase": 4, "oldReadable": True, "server": 0},
        ),
        "releasepair.redeployTest": history(release, deploy, {"server": 0}, decide, {}, deploy, {}),
        "releasepair.oldScreenTest": history(release, deploy, decide),
        "releasepair.oldServerTest": history(release, deploy, {"server": 0}, decide),
        "reviewrace.retryTest": history(
            {"conflict": False, "done": {"#set": []}, "history": 0, "joined": False},
            {"done": {"#set": [0]}, "history": 1},
            {"conflict": True},
            {"conflict": False, "done": {"#set": [0, 1]}, "history": 2},
            {"joined": True},
        ),
        "specwrite.retryTest": history(
            {"audits": 0, "objects": 0, "products": 0, "writing": False},
            {"objects": 1, "writing": True},
            {"writing": False},
            {"writing": True},
            {"audits": 1, "products": 1, "writing": False},
        ),
    }
