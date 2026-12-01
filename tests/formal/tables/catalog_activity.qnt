module catalog_activity {
  pure val columns = ["id|VARCHAR(64)|required", "at|DATETIME|required", "subject|VARCHAR(180)|required",
    "kind|VARCHAR(12)|required", "asset_id|VARCHAR(32)|required", "projects|TEXT|required",
    "units|TEXT|required", "question|TEXT|required"]
  pure val primaryKey = ["id"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val secondaryIndexes = [["at"]]
  pure val crud = Set("C", "R")
  pure val createdAt = 17
  pure val additions: List[(int, str)] = []
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"
  var hits: Set[int]
  var seen: Set[int]
  action begin = all { hits' = Set(), seen' = Set() }
  action record(key: int): bool = all { hits' = hits.union(Set(key)), seen' = hits }
  action init = all { begin, ddl::init }
  action step = all { nondet key = Set(1, 2).oneOf(); record(key), ddl::step }
  val safe = seen.subseteq(hits) and hits.size() <= 2 and ddl::safe
  run lifecycleTest = begin.then(record(1)).then(record(1)).expect(hits == Set(1))
}
