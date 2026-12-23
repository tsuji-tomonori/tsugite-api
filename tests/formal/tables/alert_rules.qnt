module alert_rules {
  pure val columns = [
    "id|VARCHAR(140)|required",
    "asset_id|VARCHAR(32)|required",
    "project|VARCHAR(64)|required",
    "environment|VARCHAR(16)|required",
    "threshold|INTEGER|required",
    "minutes|INTEGER|required",
    "stop|BOOLEAN|required",
    "enabled|BOOLEAN|required",
    "window|INTEGER|required",
    "calls|INTEGER|required",
    "observation_generation|VARCHAR(32)|nullable",
    "trigger_request_id|VARCHAR(64)|nullable",
    "trigger_window|INTEGER|nullable"
  ]
  pure val primaryKey = ["id"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R", "U", "D")
  pure val createdAt = 3
  pure val additions: List[(int, str)] = [
    (29, "observation_generation"),
    (29, "trigger_request_id"),
    (29, "trigger_window")
  ]
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var threshold: int
  var window: int
  var calls: int
  var lastWindow: int
  var admitted: bool
  action configure(limit: int): bool = all { threshold' = limit, window' = -1, calls' = 0,
    lastWindow' = -1, admitted' = false }
  action begin = all { threshold' = 1, window' = -1, calls' = 0, lastWindow' = -1, admitted' = false }
  action reserve(period: int): bool = {
    val allowed = period != window or calls < threshold
    all { threshold' = threshold, window' = if (allowed) period else window,
      calls' = if (period != window) 1 else if (allowed) calls + 1 else calls,
      lastWindow' = window, admitted' = allowed }
  }
  action operate = any { configure(1), configure(2), reserve(0), reserve(1) }
  /// 停止ルールでは上限を超えて予約できず、新たな集計区間の最初の予約は1件になる。
  val valid = calls >= 0 and calls <= threshold and
    ((window == -1) == (calls == 0)) and ((admitted and window != lastWindow) implies calls == 1)

  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(configure(1)).then(reserve(0)).expect(admitted)
    .then(reserve(0)).expect(not(admitted)).then(reserve(1)).expect(admitted and calls == 1)
}
