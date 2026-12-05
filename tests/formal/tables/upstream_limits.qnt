module upstream_limits {
  pure val columns = ["asset_id|VARCHAR(32)|required", "environment|VARCHAR(16)|required",
    "rate|INTEGER|required", "burst|INTEGER|required", "scheduled_us|BIGINT|required"]
  pure val primaryKey = ["asset_id", "environment"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R", "U", "D")
  pure val createdAt = 19
  pure val additions: List[(int, str)] = []
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var clock: int
  var scheduled: int
  var calls: int
  var allowed: bool
  action begin = all { clock' = 0, scheduled' = 0, calls' = 0, allowed' = false }
  action reserve = {
    val ok = scheduled <= clock + 1
    all { clock' = clock, scheduled' = if (ok) (if (scheduled < clock) clock else scheduled) + 1 else scheduled,
      calls' = if (ok) calls + 1 else calls, allowed' = ok }
  }
  action advance = all { clock < 3, clock' = clock + 1, scheduled' = scheduled, calls' = calls, allowed' = false }
  action init = all { begin, ddl::init }
  action step = all { any {reserve, advance}, ddl::step }
  /// バースト2件・1秒1件の共有枠は、送信順序によらず経過秒数と初期枠の合計を超えない。
  val safe = calls <= clock + 2 and scheduled <= clock + 2 and ddl::safe
  run lifecycleTest = begin.then(reserve).then(reserve).then(reserve).expect(not(allowed))
    .then(advance).then(reserve).expect(allowed).then(reserve).expect(not(allowed))
}
