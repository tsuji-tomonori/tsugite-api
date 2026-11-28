module credential_leases {
  pure val columns = [
    "id|VARCHAR(64)|required",
    "issued|INTEGER|required",
    "expires|INTEGER|required",
    "refresh_at|INTEGER|required",
    "nonce|VARCHAR(32)|required",
    "generation|INTEGER|required",
    "revision|INTEGER|required"
  ]
  pure val primaryKey = ["id"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R", "U")
  pure val createdAt = 5
  pure val additions: List[(int, str)] = []
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var issued: int
  var expires: int
  var refreshAt: int
  var generation: int
  var reused: bool
  var requestedAt: int
  var priorGeneration: int
  action begin = all { issued' = -1, expires' = -1, refreshAt' = -1, generation' = 0,
                       reused' = false, requestedAt' = 0, priorGeneration' = 0 }
  action mint(now: int, keyRev: int, end: int): bool = {
    val reuse = generation == keyRev and now < refreshAt and now < expires
    all { now >= issued, now < end, issued' = if (reuse) issued else now,
      expires' = if (reuse) expires else end,
      refreshAt' = if (reuse) refreshAt else if (now + 2 < end) now + 2 else end,
      generation' = keyRev, reused' = reuse, requestedAt' = now, priorGeneration' = generation }
  }
  action operate = {
    nondet now = 0.to(2).oneOf()
    nondet rev = Set(1, 2).oneOf()
    nondet duration = Set(1, 3).oneOf()
    mint(now, rev, now + duration)
  }
  /// 更新時刻は有効期間内にあり、再利用は同一世代かつ更新時刻前に限る。
  val valid = (issued == -1 or (issued < refreshAt and refreshAt <= expires)) and
    (reused implies (requestedAt < refreshAt and generation == priorGeneration))

  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(mint(0, 1, 3)).then(mint(1, 1, 3)).expect(reused and issued == 0)
    .then(mint(1, 2, 3)).expect(not(reused) and issued == 1)
}
