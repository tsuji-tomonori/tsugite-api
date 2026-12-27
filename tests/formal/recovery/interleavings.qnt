/// 同じ業務対象への二接続の競合と、転送前の再認可
/// 段階は読取・判定・書込準備・確定・応答。初期版で二人が判断する。転送は最終認可後にDBと非原子的に実行する。
module interleavings {
  var kind: str
  var phase: int -> int
  var seen: int -> int
  var allowed: int -> bool
  var status: int -> int
  var committed: Set[int]
  var admins: Set[int]
  var audits: int
  var checkedAt: int
  var forwarded: int
  var failures: int

  pure val empty = Map(0 -> 0, 1 -> 0)
  pure val actors = Set(0, 1)
  pure val kinds = Set("role", "review", "move", "invoke")
  val version = committed.size()

  action init = all {
    kind' = "", phase' = empty, seen' = empty, allowed' = Map(0 -> false, 1 -> false),
    status' = empty, committed' = Set(), admins' = actors, audits' = 0,
    checkedAt' = -1, forwarded' = 0, failures' = 0
  }
  action chooseCase(name) = all {
    kind' = name, phase' = phase, seen' = seen, allowed' = allowed, status' = status,
    committed' = committed, admins' = admins, audits' = audits, checkedAt' = checkedAt,
    forwarded' = forwarded, failures' = failures
  }

  action advance(i) = {
    val p = phase.get(i)
    val call = kind == "invoke" and i == 0
    val valid = allowed.get(i) and seen.get(i) == version and version == 0
    val persist = p == 3 and not(call) and valid
    val outcome = if (call) (if (allowed.get(i)) 200 else 403) else (if (valid) 200 else 409)
    all {
      kind != "", p < 5,
      // 双方が初期状態を読んだ衝突を対象にする。直列の再送は別の試験で確認する。
      p != 3 or call or phase.get(1-i) > 0,
      kind' = kind, phase' = phase.set(i, p + 1),
      seen' = if (p == 0) seen.set(i, version) else seen,
      allowed' = if (p == 1) allowed.set(i, seen.get(i) == 0)
                 else if (call and p == 2) allowed.set(i, version == 0) else allowed,
      checkedAt' = if (call and p == 2) version else checkedAt,
      committed' = if (persist) committed.union(Set(i)) else committed,
      admins' = if (persist and kind == "role") admins.exclude(Set(i)) else admins,
      audits' = if (persist) audits + 1 else audits,
      status' = if (p == 3) status.set(i, outcome) else status,
      forwarded' = if (call and p == 4 and status.get(i) == 200) forwarded + 1 else forwarded,
      failures' = failures
    }
  }

  /// 予約の40001では送信も監査の確定もせず、再度の最終認可か、四回目の打切りへ進む。
  action rollback = all {
    kind == "invoke", phase.get(0) == 3, allowed.get(0), failures < 4,
    kind' = kind, phase' = phase.set(0, if (failures == 3) 4 else 2),
    status' = if (failures == 3) status.set(0, 429) else status,
    allowed' = allowed.set(0,false), seen' = seen, committed' = committed,
    admins' = admins, audits' = audits, checkedAt' = -1,
    forwarded' = forwarded, failures' = failures + 1
  }

  action step = any {
    nondet name = kinds.oneOf()
    all { kind == "", chooseCase(name) },
    nondet i = actors.oneOf()
    advance(i),
    rollback,
    all { phase == Map(0 -> 5, 1 -> 5), chooseCase(kind) }
  }

  /// 同じ版は一方だけ確定し監査を一度だけ残す。最後の管理者を保持し、取消済みの最終確認や打切りの後に送らない。
  val safe = all {
    version <= 1, audits == version, admins.size() > 0,
    kind != "role" or admins == actors.exclude(committed),
    actors.forall(i => committed.contains(i) implies status.get(i) == 200),
    actors.forall(i => (kind != "invoke" or i == 1) and status.get(i) == 200 implies committed.contains(i)),
    forwarded <= 1, forwarded == 0 or (checkedAt == 0 and status.get(0) == 200),
    failures <= 4, failures < 4 or (forwarded == 0 and status.get(0) == 429)
  }

  run demoteTest = init.then(chooseCase("role"))
    .then(advance(0)).then(advance(0)).then(advance(0)).then(advance(1))
    .then(advance(1)).then(advance(1)).then(advance(0)).then(advance(0))
    .then(advance(1)).then(advance(1))
    .expect(admins == Set(1) and status.get(1) == 409)
  run deleteTest = init.then(chooseCase("role"))
    .then(advance(0)).then(advance(0)).then(advance(0)).then(advance(1))
    .then(advance(1)).then(advance(1)).then(advance(1)).then(advance(1))
    .then(advance(0)).then(advance(0))
    .expect(admins == Set(0) and status.get(0) == 409)
  run approveTest = init.then(chooseCase("review"))
    .then(advance(0)).then(advance(0)).then(advance(0)).then(advance(1))
    .then(advance(1)).then(advance(1)).then(advance(0)).then(advance(0))
    .then(advance(1)).then(advance(1))
    .expect(committed == Set(0) and audits == 1)
  run transferTest = init.then(chooseCase("move"))
    .then(advance(0)).then(advance(0)).then(advance(0)).then(advance(1))
    .then(advance(1)).then(advance(1)).then(advance(1)).then(advance(1))
    .then(advance(0)).then(advance(0))
    .expect(committed == Set(1) and status.get(0) == 409)
  run revokeTest = init.then(chooseCase("move"))
    .then(advance(0)).then(advance(0)).then(advance(0)).then(advance(1))
    .then(advance(1)).then(advance(1)).then(advance(0)).then(advance(0))
    .then(advance(1)).then(advance(1))
    .expect(committed == Set(0) and status.get(1) == 409)
  run cancelTest = init.then(chooseCase("invoke"))
    .then(advance(0)).then(advance(0)).then(advance(1)).then(advance(1))
    .then(advance(1)).then(advance(1)).then(advance(1)).then(advance(0))
    .then(advance(0)).then(advance(0))
    .expect(status.get(0) == 403 and forwarded == 0)
  run sentTest = init.then(chooseCase("invoke"))
    .then(advance(0)).then(advance(0)).then(advance(0)).then(advance(0))
    .then(advance(1)).then(advance(1)).then(advance(1)).then(advance(1))
    .then(advance(1)).then(advance(0))
    .expect(forwarded == 1)
  run retryCancelTest = init.then(chooseCase("invoke"))
    .then(advance(0)).then(advance(0)).then(advance(0)).then(rollback)
    .then(advance(1)).then(advance(1)).then(advance(1)).then(advance(1))
    .then(advance(1)).then(advance(0)).then(advance(0)).then(advance(0))
    .expect(status.get(0) == 403 and forwarded == 0)
  run limitTest = init.then(chooseCase("invoke"))
    .then(advance(0)).then(advance(0)).then(advance(0)).then(rollback)
    .then(advance(0)).then(rollback).then(advance(0)).then(rollback)
    .then(advance(0)).then(rollback).then(advance(0))
    .expect(status.get(0) == 429 and forwarded == 0)
  run retryTest = init.then(chooseCase("invoke"))
    .then(advance(0)).then(advance(0)).then(advance(0)).then(rollback)
    .then(advance(0)).then(advance(0)).then(advance(0))
    .expect(forwarded == 1)
}
