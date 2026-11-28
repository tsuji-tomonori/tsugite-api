module directory_tree {
  pure val columns = [
    "id|VARCHAR(12)|required",
    "units|TEXT|required",
    "revision|INTEGER|required"
  ]
  pure val primaryKey = ["id"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R", "U")
  pure val createdAt = 4
  pure val additions: List[(int, str)] = []
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var activeUnits: Set[str]
  var retiredTo: Set[(str, str)]
  action begin = all { activeUnits' = Set("a", "b", "c"), retiredTo' = Set() }
  action transfer(source: str, target: str): bool = all {
    activeUnits.contains(source), activeUnits.contains(target), source != target,
    activeUnits' = activeUnits.exclude(Set(source)),
    retiredTo' = retiredTo.map(row => (row._1, if (row._2 == source) target else row._2))
                          .union(Set((source, target)))
  }
  action lookup = all { activeUnits' = activeUnits, retiredTo' = retiredTo }
  action operate = {
    nondet source = Set("a", "b", "c").oneOf()
    nondet target = Set("a", "b", "c").oneOf()
    any { transfer(source, target), lookup }
  }
  /// 移管の連鎖を解消し、廃止済みの各識別子は有効な最終移管先を一つだけ指す。
  val valid = retiredTo.map(row => row._1).size() == retiredTo.size() and
    retiredTo.forall(row => not(activeUnits.contains(row._1)) and activeUnits.contains(row._2))

  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(transfer("a", "b")).then(transfer("b", "c"))
    .expect(activeUnits == Set("c") and retiredTo == Set(("a", "c"), ("b", "c")))
}
