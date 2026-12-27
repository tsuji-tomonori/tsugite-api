"""競合する二つの要求の許容順序と、各確定点・応答で比較する状態を定義する。"""

from copy import deepcopy

# 0 は最初の要求、1 は別接続の要求、x は確定前の40001。各数字で一段階だけ進む。
SCHEDULES = {
    "demote": ("role", "0001110011"),
    "delete": ("role", "0001111100"),
    "approve": ("review", "0001110011"),
    "transfer": ("move", "0001111100"),
    "revoke": ("move", "0001110011"),
    "cancel": ("invoke", "0011111000"),
    "sent": ("invoke", "0000111110"),
    "retryCancel": ("invoke", "000x11111000"),
    "limit": ("invoke", "000x0x0x0x0"),
    "retry": ("invoke", "000x000"),
}
PHASES = ("読取", "判定", "書込準備", "確定", "応答")


def schedule(kind, order):
    """同じ初期版を使った競合で先に確定した変更だけが有効となる。"""
    phase, seen, allowed, status = [0, 0], [0, 0], [False, False], [0, 0]
    winners = []
    checked, sent, failures = -1, 0, 0

    def snapshot(name):
        def mapping(items):
            return {"#map": [[i, v] for i, v in enumerate(items)]}

        return {
            "kind": name,
            "phase": mapping(phase),
            "seen": mapping(seen),
            "allowed": mapping(allowed),
            "status": mapping(status),
            "committed": {"#set": winners.copy()},
            "admins": {"#set": [i for i in range(2) if name != "role" or i not in winners]},
            "audits": len(winners),
            "checkedAt": checked,
            "forwarded": sent,
            "failures": failures,
        }

    steps = [snapshot(""), snapshot(kind)]
    for token in order:
        if token == "x":
            assert phase[0] == 3 and allowed[0] and failures < 4
            failures += 1
            checked = -1
            allowed[0] = False
            phase[0] = 2 if failures < 4 else 4
            if failures == 4:
                status[0] = 429
        else:
            i = int(token)
            call = kind == "invoke" and i == 0
            action = PHASES[phase[i]]
            phase[i] += 1
            if action == "読取":
                seen[i] = len(winners)
            if action == "判定":
                allowed[i] = seen[i] == 0
            if action == "書込準備" and call:
                checked = len(winners)
                allowed[i] = checked == 0
            if action == "確定":
                if call:
                    status[i] = 200 if allowed[i] else 403
                elif not winners:
                    status[i] = 200
                    winners.append(i)
                else:
                    status[i] = 409
            if action == "応答" and call and status[i] == 200:
                sent += 1
        steps.append(snapshot(kind))
    return deepcopy(steps)


def outcomes(trace):
    return [v for _, v in trace[-1]["status"]["#map"]]
