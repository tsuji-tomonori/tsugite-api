module audit_events {
  pure val columns = [
    "id|VARCHAR(32)|required",
    "at|DATETIME|required",
    "actor|VARCHAR(180)|required",
    "target_subject|VARCHAR(180)|nullable",
    "project|VARCHAR(64)|required",
    "owner|VARCHAR(64)|required",
    "asset_id|VARCHAR(32)|required",
    "environment|VARCHAR(16)|required",
    "action|VARCHAR(32)|required",
    "detail|TEXT|required",
    "request_id|VARCHAR(40)|required",
    "review_applicant|VARCHAR(180)|nullable",
    "review_purpose|TEXT|nullable",
    "review_scope|VARCHAR(16)|nullable",
    "review_next_stage|VARCHAR(80)|nullable"
  ]
  pure val secondaryIndexes = [["request_id"], ["asset_id", "at", "id"], ["at", "id"]]
  pure val primaryKey = ["id"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R")
  pure val createdAt = 1
  pure val additions: List[(int, str)] = [
    (12, "target_subject"),
    (25, "review_applicant"),
    (25, "review_purpose"),
    (25, "review_scope"),
    (25, "review_next_stage")
  ]
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var events: Set[(int, str)]
  var previous: Set[(int, str)]
  var visible: Set[int]
  var auditor: bool
  action begin = all { events' = Set(), previous' = Set(), visible' = Set(), auditor' = false }
  action appendEvent(id: int, operation: str): bool = all { previous' = events,
    events' = if (events.exists(row => row._1 == id)) events else events.union(Set((id, operation))),
    visible' = Set(), auditor' = false
  }
  action query(privileged: bool): bool = all { previous' = events, events' = events, auditor' = privileged,
    visible' = if (privileged) events.map(row => row._1) else Set() }
  action operate = {
    nondet id = Set(1, 2).oneOf()
    nondet operation = Set("register", "revoke").oneOf()
    any { appendEvent(id, operation), query(true), query(false) }
  }
  /// 操作履歴を上書きせず、監査権限のない一般利用者に監査画面の記録を開示しない。
  val valid = previous.subseteq(events) and events.map(row => row._1).size() == events.size() and
              (not(auditor) implies visible == Set())

  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(appendEvent(1, "register")).then(appendEvent(1, "revoke"))
    .then(query(false)).expect(visible == Set()).then(query(true))
    .expect(visible == Set(1) and events == Set((1, "register")))
}
