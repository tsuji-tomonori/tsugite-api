/// 同じ版に対する並列承認
/// 二人が同じ版を読んで別の段階を承認し、競合した担当者が最新の版で再試行する。
module reviewrace {
  var done: Set[int]
  var history: int
  var conflict: bool
  var joined: bool
  action init = all { done' = Set(), history' = 0, conflict' = false, joined' = false }
  action decide(i, version) = {
    val ok = version == history and not(done.contains(i)) and not(joined)
    all { done' = if (ok) done.union(Set(i)) else done,
          history' = if (ok) history + 1 else history, conflict' = not(ok), joined' = joined }
  }
  action join = all { done' = done, history' = history, conflict' = false, joined' = done.size() == 2 }
  action step = any { nondet i = Set(0,1).oneOf()
                      nondet v = Set(0,1,2).oneOf()
                      decide(i,v), join }
  /// 成功した枝の件数と履歴件数が一致し、両方の承認が揃った場合だけ合流できる。
  val safe = history == done.size() and (joined implies done == Set(0,1))
  run retryTest = init.then(decide(0,0)).then(decide(1,0)).expect(conflict)
    .then(decide(1,1)).then(join).expect(joined and history == 2)
}
