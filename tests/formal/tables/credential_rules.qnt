module credential_rules {
  pure val columns = [
    "id|VARCHAR(255)|required",
    "limit_minutes|INTEGER|nullable",
    "ops|TEXT|nullable",
    "revision|INTEGER|required"
  ]
  pure val primaryKey = ["id"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R", "U", "D")
  pure val createdAt = 5
  pure val additions: List[(int, str)] = []
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var limits: Set[(str, int)]
  var cap: int
  action begin = all { limits' = Set(), cap' = 2 }
  action setLimit(unit: str, minutes: int): bool = all {
    cap' = cap, limits' = if (minutes < 1 or minutes > cap) limits
      else limits.filter(row => row._1 != unit).union(Set((unit, minutes)))
  }
  action inherit(unit: str): bool = all { cap' = cap, limits' = limits.filter(row => row._1 != unit) }
  action transfer = all { not(limits.exists(row => row._1 == "target")), cap' = cap,
                          limits' = limits.map(row => ("target", row._2)) }
  action operate = {
    nondet unit = Set("source", "target").oneOf()
    nondet minutes = 0.to(3).oneOf()
    any { setLimit(unit, minutes), inherit(unit), transfer }
  }
  /// 各組織に明示した有効期間は、一意かつ上位の上限以内に収まる。
  val valid = limits.map(row => row._1).size() == limits.size() and
              limits.forall(row => row._2 >= 1 and row._2 <= cap)

  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(setLimit("source", 1)).then(setLimit("source", 3))
    .then(transfer).expect(limits == Set(("target", 1))).then(inherit("target")).expect(limits == Set())
}
