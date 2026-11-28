module affiliations {
  pure val columns = [
    "subject|VARCHAR(180)|required",
    "unit_id|VARCHAR(64)|required",
    "title|VARCHAR(120)|required",
    "leader|BOOLEAN|required",
    "active|BOOLEAN|required"
  ]
  pure val primaryKey = ["subject", "unit_id"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R", "U", "D")
  pure val createdAt = 4
  pure val additions: List[(int, str)] = []
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var memberships: Set[(str, int)]
  var effectiveLead: bool
  var queried: str
  pure def withoutUnit(rows: Set[(str, int)], unit: str): Set[(str, int)] =
    rows.filter(row => row._1 != unit)
  action begin = all { memberships' = Set(), effectiveLead' = false, queried' = "" }
  action saveMembership(unit: str, rank: int): bool = all {
    memberships' = withoutUnit(memberships, unit).union(Set((unit, rank))),
    effectiveLead' = false, queried' = ""
  }
  action transfer = all {
    memberships.exists(row => row._1 == "source"),
    not(memberships.exists(row => row._1 == "target")),
    memberships' = memberships.map(row => ("target", row._2)),
    effectiveLead' = false, queried' = ""
  }
  action readUnit(unit: str): bool = all { memberships' = memberships, queried' = unit,
    effectiveLead' = memberships.contains((unit, 2)) }
  action operate = {
    nondet unit = Set("source", "target").oneOf()
    nondet rank = 0.to(2).oneOf()
    any { saveMembership(unit, rank), transfer, readUnit(unit) }
  }
  /// 1人の同じ所属先に有効・無効や役割の異なる行が並存せず、有効なリーダーだけが管理できる。
  val valid = memberships.map(row => row._1).size() == memberships.size() and
              (effectiveLead implies memberships.contains((queried, 2)))

  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(saveMembership("source", 2)).then(transfer)
    .then(readUnit("source")).expect(not(effectiveLead)).then(readUnit("target")).expect(effectiveLead)
    .then(saveMembership("target", 0)).then(readUnit("target")).expect(not(effectiveLead))
}
