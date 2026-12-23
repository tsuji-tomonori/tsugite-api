module invocation_logs {
  pure val columns = [
    "request_id|VARCHAR(64)|required",
    "at|DATETIME|required",
    "actor|VARCHAR(180)|required",
    "owner|VARCHAR(64)|required",
    "project|VARCHAR(64)|required",
    "asset_id|VARCHAR(32)|required",
    "environment|VARCHAR(16)|required",
    "key_id|VARCHAR(32)|nullable",
    "method|VARCHAR(16)|required",
    "operation|TEXT|required",
    "status|INTEGER|required",
    "duration_ms|INTEGER|required",
    "diagnostics|TEXT|nullable",
    "period_rejection_ref|VARCHAR(64)|nullable",
    "spec_release_number|INTEGER|nullable",
    "spec_api_version|TEXT|nullable",
    "approval_basis|VARCHAR(16)|nullable",
    "approval_request_id|VARCHAR(64)|nullable"
  ]
  pure val secondaryIndexes = [["at"], ["actor", "at", "request_id"], ["period_rejection_ref"]]
  pure val primaryKey = ["request_id"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R")
  pure val createdAt = 3
  pure val additions: List[(int, str)] = [
    (4, "key_id"),
    (8, "diagnostics"),
    (29, "period_rejection_ref"),
    (23, "spec_release_number"),
    (24, "spec_api_version"),
    (23, "approval_basis"),
    (23, "approval_request_id")
  ]
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var logs: Set[(int, int, int)]
  var previous: Set[(int, int, int)]
  action begin = all { logs' = Set(), previous' = Set() }
  action record(request: int, status: int, start: int, end: int): bool = all {
    end >= start, previous' = logs,
    logs' = if (logs.exists(row => row._1 == request)) logs
            else logs.union(Set((request, status, end - start)))
  }
  action operate = {
    nondet id = Set(1, 2).oneOf()
    nondet code = Set(200, 403, 503).oneOf()
    nondet end = 1.to(2).oneOf()
    record(id, code, 1, end)
  }
  /// リクエストごとに当時の応答と非負の所要時間を一度記録し、履歴を保持する。
  val valid = previous.subseteq(logs) and logs.map(row => row._1).size() == logs.size() and
              logs.forall(row => row._2 >= 100 and row._2 <= 599 and row._3 >= 0)

  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(record(1, 403, 1, 2)).then(record(1, 200, 1, 1))
    .expect(logs == Set((1, 403, 1)))
}
