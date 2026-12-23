module scoped_operation_rules {
  pure val columns = [
    "asset_id|VARCHAR(32)|required",
    "environment|VARCHAR(16)|required",
    "project|VARCHAR(64)|required",
    "subject|VARCHAR(180)|required",
    "ops|TEXT|required",
    "revision|INTEGER|required"
  ]
  pure val primaryKey = ["asset_id", "environment", "project", "subject"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val secondaryIndexes = [["asset_id", "subject"], ["project"]]
  pure val crud = Set("C", "R", "U", "D")
  pure val createdAt = 28
  pure val additions: List[(int, str)] = []
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var policies: Set[((str, str, str, str), bool)]
  var allowed: bool
  action begin = all { policies' = Set(), allowed' = false }
  action save(key: (str, str, str, str), selected: bool): bool = all {
    policies' = policies.filter(row => row._1 != key).union(Set((key, selected))), allowed' = false
  }
  action clear(key: (str, str, str, str)): bool = all {
    policies' = policies.filter(row => row._1 != key), allowed' = false
  }
  action verify(key: (str, str, str, str), baseAllowed: bool): bool = all {
    policies' = policies,
    allowed' = (baseAllowed and not(policies.contains((key, false))))
  }
  pure val selected = ("a", "sandbox", "p", "user")
  action operate = {
    nondet key = Set(selected, ("b", "sandbox", "p", "user"), ("a", "production", "p", "user"),
      ("a", "sandbox", "q", "user"), ("a", "sandbox", "p", "other")).oneOf()
    nondet choice = Set(true, false).oneOf()
    any { save(key, choice), clear(key), verify(key, choice) }
  }
  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = ddl::safe

  run lifecycleTest = begin.then(save(selected, false))
    .then(verify(selected, true)).expect(not(allowed))
    .then(verify(("a", "production", "p", "user"), true)).expect(allowed)
    .then(verify(("a", "sandbox", "q", "user"), true)).expect(allowed)
    .then(verify(("a", "sandbox", "p", "other"), true)).expect(allowed)
    .then(save(selected, true)).then(verify(selected, false)).expect(not(allowed))
    .then(clear(selected)).then(verify(selected, true)).expect(allowed)
}
