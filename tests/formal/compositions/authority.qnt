/// 承認から利用権と提供終了まで
/// 提供元が並列二段の合流を判断する申請で、掲載の終了、利用停止、他環境の承認、取消と期限を組み合わせる。
module authority {
  import invocationaccess as invoke from "../invocationaccess"
  import approvalflow as flow from "../approvalflow"
  import portalaccess as portal from "../portalaccess"

  var state: { phase: str, first: bool, second: bool, listed: bool, stopped: bool, foreign: bool }
  var observed: int
  var reference: int
  action move(nextState: { phase: str, first: bool, second: bool, listed: bool, stopped: bool, foreign: bool },
              actual: int, expected: int): bool = all {
    state' = nextState, observed' = actual, reference' = expected
  }
  action init = all { state' = { phase: "absent", first: false, second: false, listed: true, stopped: false, foreign: false }, observed' = 0, reference' = 0 }
  action apply = all {
    state.listed, state.phase == "absent", move({ ...state, phase: "pending" }, 201, 201)
  }
  action approve(node: int, self: bool, owner: bool): bool = {
    val available = flow::available(true, state.first, state.second, false)
    val rights = portal::grants(if (owner) Set("targetOwner") else Set())
    val ok = available.contains(node) and not(self) and rights.contains("asset_owner")
    val ready = if (node == 0) not(state.first) else if (node == 1) not(state.second) else state.first and state.second
    all {
      state.phase == "pending",
      move({ ...state, first: state.first or (ok and node == 0), second: state.second or (ok and node == 1),
             phase: if (ok and node == 2) "approved" else state.phase },
        if (ok) 200 else 403, if (ready and not(self) and owner) 200 else 403)
    }
  }
  action delist = move({ ...state, listed: false }, 200, 200)
  action other = move({ ...state, foreign: not(state.foreign) }, 200, 200)
  action stop = move({ ...state, stopped: not(state.stopped) }, 200, 200)
  action revoke = all { state.phase == "approved", move({ ...state, phase: "revoked" }, 200, 200) }
  action use(local: bool, member: bool, offset: int): bool = {
    val flags = Set("audience")
      .union(if (member) Set("member") else Set())
      .union(if (state.stopped) Set("stopped") else Set())
      .union(if (local and state.phase == "approved") Set("approved") else Set())
    val status = if (not(invoke::forward(flags))) 403 else if (offset >= 0) 410 else 200
    val want = if (state.phase != "approved" or not(local) or not(member) or state.stopped) 403
      else if (offset < 0) 200 else 410
    move(state, status, want)
  }
  action step = any {
    apply, delist, other, stop, revoke,
    { nondet node = Set(0, 1, 2).oneOf(); nondet self = Bool.oneOf(); nondet owner = Bool.oneOf(); approve(node, self, owner) },
    { nondet local = Bool.oneOf(); nondet member = Bool.oneOf(); nondet offset = Set(-1, 0, 1).oneOf(); use(local, member, offset) }
  }
  /// 担当者以外や本人の承認、早い合流、別環境での代替、利用停止と取消後の転送を拒否し、権限のない人に期限を開示しない。
  val safe = observed == reference and (state.phase == "approved" implies (state.first and state.second))
  run permitTest = init.then(apply).then(approve(1, false, true)).then(approve(0, false, true)).then(approve(2, false, true)).then(delist).then(use(true, true, -1)).expect(observed == 200)
  run denyTest = init.then(apply).then(approve(1, false, true)).then(approve(0, false, true)).then(approve(2, false, true)).then(other).then(revoke).then(use(true, true, 0)).expect(observed == 403)
  run expiryTest = init.then(apply).then(approve(1, false, true)).then(approve(0, false, true)).then(approve(2, false, true)).then(use(true, true, 0)).expect(observed == 410).then(use(true, true, 1)).expect(observed == 410)
  run stopTest = init.then(apply).then(approve(1, false, true)).then(approve(0, false, true)).then(approve(2, false, true)).then(stop).then(use(true, true, -1)).expect(observed == 403)
  run pendingTest = init.then(apply).then(approve(2, false, true)).expect(observed == 403)
    .then(other).then(use(true, true, -1)).expect(observed == 403)
}
