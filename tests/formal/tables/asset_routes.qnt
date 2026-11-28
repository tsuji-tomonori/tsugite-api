module asset_routes {
  pure val columns = [
    "asset_id|VARCHAR(32)|required",
    "slug|VARCHAR(63)|required"
  ]
  pure val primaryKey = ["asset_id"]
  pure val uniqueKeys: Set[List[str]] = Set(["slug"])
  pure val crud = Set("C", "R")
  pure val createdAt = 10
  pure val additions: List[(int, str)] = []
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var routes: Set[(int, str)]
  var previous: Set[(int, str)]
  action begin = all { routes' = Set(), previous' = Set() }
  action assignSlug(asset: int, slug: str): bool = {
    val occupied = routes.exists(row => row._1 == asset or row._2 == slug)
    all { previous' = routes, routes' = if (occupied) routes else routes.union(Set((asset, slug))) }
  }
  action delist = all { previous' = routes, routes' = routes }
  action operate = {
    nondet asset = Set(1, 2).oneOf()
    nondet slug = Set("first", "second").oneOf()
    any { assignSlug(asset, slug), delist }
  }
  /// 登録済みの対応を保持し、商品と識別名のどちらにも別の割り当ては存在しない。
  val valid = previous.subseteq(routes) and routes.map(row => row._1).size() == routes.size() and
              routes.map(row => row._2).size() == routes.size()

  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(assignSlug(1, "first")).then(delist)
    .then(assignSlug(2, "first")).then(assignSlug(1, "second")).expect(routes == Set((1, "first")))
}
