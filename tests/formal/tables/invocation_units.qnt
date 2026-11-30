module invocation_units {
  pure val columns = [
    "request_id|VARCHAR(64)|required",
    "unit_id|VARCHAR(64)|required"
  ]
  pure val secondaryIndexes = [["unit_id", "request_id"]]
  pure val primaryKey = ["request_id", "unit_id"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R")
  pure val createdAt = 4
  pure val additions: List[(int, str)] = []
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var units: Set[(int, str)]
  var logged: Set[int]
  var previous: Set[(int, str)]
  action begin = all { units' = Set(), logged' = Set(), previous' = Set() }
  action attribute(request: int, project: str): bool = all {
    previous' = units, logged' = logged.union(Set(request)),
    units' = if (logged.contains(request)) units
      else units.union(Set((request, project), (request, "parent")))
  }
  action operate = {
    nondet id = Set(1, 2).oneOf()
    nondet project = Set("A", "B").oneOf()
    attribute(id, project)
  }
  /// 一度記録した呼び出しは当時のプロジェクトとその上位組織の両方で集計できる。
  val valid = previous.subseteq(units) and logged.forall(id =>
    units.contains((id, "parent")) and units.filter(row => row._1 == id).size() == 2)

  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(attribute(1, "A")).then(attribute(1, "B"))
    .expect(units == Set((1, "A"), (1, "parent")))
}
