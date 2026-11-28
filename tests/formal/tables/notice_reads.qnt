module notice_reads {
  pure val columns = [
    "notice_id|VARCHAR(32)|required",
    "subject|VARCHAR(180)|required"
  ]
  pure val primaryKey = ["notice_id", "subject"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R")
  pure val createdAt = 3
  pure val additions: List[(int, str)] = []
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var seen: Set[(int, str)]
  var before: Set[(int, str)]
  pure def delivered(notice: int, subject: str): bool = notice == 1 or subject == "owner"
  action begin = all { seen' = Set(), before' = Set() }
  action mark(notice: int, subject: str): bool = all { before' = seen,
    seen' = if (delivered(notice, subject)) seen.union(Set((notice, subject))) else seen }
  action operate = {
    nondet id = Set(1, 2).oneOf()
    nondet who = Set("owner", "other").oneOf()
    mark(id, who)
  }
  /// 既読は通知と受信者の組ごとに保持され、宛先外の利用者は既読にできない。
  val valid = before.subseteq(seen) and seen.forall(row => delivered(row._1, row._2))

  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(mark(2, "other")).then(mark(1, "owner")).then(mark(1, "owner"))
    .expect(seen == Set((1, "owner")))
}
