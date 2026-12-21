module stop_reasons {
  pure val columns = [
    "kind|VARCHAR(8)|required",
    "target|VARCHAR(64)|required",
    "request_id|VARCHAR(40)|required",
    "reason|VARCHAR(500)|nullable"
  ]
  pure val primaryKey = ["kind", "target", "request_id"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R")
  pure val createdAt = 22
  pure val additions: List[(int, str)] = []
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var rows: Set[(str, str, str, bool)]
  var found: bool
  var queried: (str, str, str)
  action begin = all { rows' = Set(), found' = false, queried' = ("", "", "") }
  action record(kind: str, target: str, id: str, hasReason: bool): bool = all {
    not(rows.exists(row => (row._1, row._2, row._3) == (kind, target, id))),
    rows' = rows.union(Set((kind, target, id, hasReason))),
    found' = false, queried' = ("", "", "")
  }
  action lookup(kind: str, target: str, id: str): bool = all {
    rows' = rows, queried' = (kind, target, id),
    found' = rows.contains((kind, target, id, true))
  }
  action operate = {
    // 基準行と、複合キーの各成分だけが異なる3行を独立に照合する。
    nondet key = Set(("asset", "a", "first"), ("asset", "a", "second"),
      ("asset", "b", "first"), ("unit", "a", "first")).oneOf()
    nondet hasReason = Set(false, true).oneOf()
    any { record(key._1, key._2, key._3, hasReason), lookup(key._1, key._2, key._3) }
  }
  /// 同一の対象種別・対象・停止について行は一つ。未記録や他対象の理由は返らない。
  val valid = rows.map(row => (row._1, row._2, row._3)).size() == rows.size() and
    (found implies rows.contains((queried._1, queried._2, queried._3, true)))
  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(record("asset", "a", "first", true))
    .then(record("unit", "a", "first", false))
    .then(lookup("unit", "a", "first")).expect(not(found))
    .then(lookup("asset", "b", "first")).expect(not(found))
    .then(lookup("asset", "a", "second")).expect(not(found))
    .then(lookup("asset", "a", "first")).expect(found)
}
