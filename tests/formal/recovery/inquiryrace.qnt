/// 問い合わせ回答の競合とボード取得
/// 二人が同じ受付番号の版を読み、回答の確定とボード再取得を交互に行う。
module inquiryrace {
  var seen: int -> int
  var answer: str
  var commits: int
  var first: str
  var status: int
  var pending: Set[int]
  var done: Set[int]
  pure val tickets = Set(1, 2)
  action init = all {
    seen' = Map(0 -> 0, 1 -> 0), answer' = "", first' = "", commits' = 0,
    status' = 0, pending' = tickets, done' = Set()
  }
  action read(i) = all {
    seen' = seen.set(i, commits + 1), answer' = answer, commits' = commits,
    first' = first, status' = status, pending' = pending, done' = done
  }
  action reply(i, value) = {
    val fresh = seen.get(i) == commits + 1
    val save = fresh and answer == ""
    all {
      seen.get(i) > 0, seen' = seen, answer' = if (save) value else answer,
      commits' = if (save) commits + 1 else commits,
      first' = if (first == "" and save) value else first,
      status' = if (fresh and (save or answer == value)) 200 else 409,
      pending' = pending, done' = done
    }
  }
  action snapshot = all {
    seen' = seen, answer' = answer, commits' = commits, first' = first, status' = status,
    pending' = if (answer == "") tickets else Set(2),
    done' = if (answer == "") Set() else Set(1)
  }
  action step = any {
    nondet i = Set(0, 1).oneOf()
    nondet value = Set("先行回答", "別の回答").oneOf()
    any { read(i), reply(i, value) }, snapshot
  }
  /// 回答は一度だけ確定し、各受付番号は取得時点の二列のどちらかに一度だけ現れる。
  val safe = commits == (if (answer == "") 0 else 1) and answer == first
    and pending.intersect(done) == Set() and pending.union(done) == tickets
  run differentTest = init.then(read(0)).then(read(1)).then(reply(0, "先行回答"))
    .then(reply(1, "別の回答")).expect(status == 409).then(read(1)).then(reply(1, "別の回答"))
    .expect(status == 409 and commits == 1).then(snapshot)
  run sameTest = init.then(read(0)).then(read(1)).then(reply(0, "先行回答"))
    .then(reply(1, "先行回答")).expect(status == 409).then(read(1)).then(reply(1, "先行回答"))
    .expect(status == 200 and commits == 1).then(snapshot)
  run snapshotTest = init.then(snapshot).then(read(0)).then(reply(0, "先行回答")).then(snapshot)
    .expect(done == Set(1) and pending == Set(2))
}
