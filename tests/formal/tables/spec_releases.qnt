module spec_releases {
  pure val columns = [
    "asset_id|VARCHAR(32)|required",
    "number|INTEGER|required",
    "at|DATETIME|required",
    "digest|VARCHAR(64)|required",
    "manifest|TEXT|required",
    "summary|TEXT|required"
  ]
  pure val primaryKey = ["asset_id", "number"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R")
  pure val createdAt = 6
  pure val additions: List[(int, str)] = []
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var releases: List[(str, str)]
  var prior: List[(str, str)]
  action begin = all { releases' = [], prior' = [] }
  action publish(digest: str, note: str): bool = {
    val snapshot = (digest, note)
    val duplicate = if (releases.length() == 0) false else releases[releases.length() - 1] == snapshot
    all { prior' = releases, releases' = if (duplicate or releases.length() == 3) releases
                                         else releases.append(snapshot) }
  }
  action operate = {
    nondet digest = Set("a", "b").oneOf()
    nondet note = Set("", "revised").oneOf()
    publish(digest, note)
  }
  /// 1商品につき3版を上限に探索し、既存の版番号に対応する内容を保存し、同じ内容の連続公開を重複記録しない。
  val valid = releases.length() >= prior.length() and
    prior.indices().forall(i => releases[i] == prior[i]) and
    releases.indices().forall(i => if (i == 0) true else releases[i] != releases[i - 1])

  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(publish("a", "")).then(publish("a", "")).then(publish("a", "revised"))
    .expect(releases == [("a", ""), ("a", "revised")])
}
