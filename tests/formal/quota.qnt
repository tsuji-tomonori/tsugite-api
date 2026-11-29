/// 呼び出しの利用上限
/// 二人の呼び出し元が受け付けられた順序と異なる順で最後の枠を予約する場合、固定区間と設定変更を扱う。
module quota {
  var waiting: Set[str]
  var admitted: int
  var calls: int
  var alerted: bool
  var beforeWindow: int
  var notified: int
  var stop: bool
  var operation: str
  var worker: str
  var outcome: str
  action init = all { waiting' = Set(), admitted' = 0, calls' = 0, alerted' = false,
    beforeWindow' = 0, notified' = 0, stop' = true, operation' = "init", worker' = "", outcome' = "idle" }
  action start(w: str): bool = all { not(waiting.contains(w)), waiting' = waiting.union(Set(w)),
    admitted' = admitted, calls' = calls, alerted' = alerted, beforeWindow' = beforeWindow, notified' = notified,
    stop' = stop, operation' = "start", worker' = w, outcome' = "idle" }
  action reserve(w: str): bool = {
    val allow = not(stop) or calls < 2
    val alert = allow and calls == 1
    all { waiting.contains(w), calls < 3 or not(allow), waiting' = waiting.exclude(Set(w)),
      calls' = if (allow) calls + 1 else calls, admitted' = if (allow) admitted + 1 else admitted,
      alerted' = (alerted or alert), beforeWindow' = beforeWindow, notified' = if (alert) notified + 1 else notified,
      stop' = stop, operation' = "invoke", worker' = w, outcome' = if (allow) "allowed" else "limited" }
  }
  action reset(op: str, halt: bool): bool = all { notified < 2, waiting' = waiting, admitted' = 0,
    calls' = 0, alerted' = false, beforeWindow' = notified, notified' = notified, stop' = halt,
    operation' = op, worker' = "", outcome' = "idle" }
  action step = any {
    { nondet w = Set("a","b").oneOf() start(w) },
    { nondet w = Set("a","b").oneOf() reserve(w) },
    reset("nextWindow",stop), reset("configure",not(stop)),
    all { waiting == Set("a","b"), calls == 3, not(stop), notified >= 2,
      waiting' = waiting, admitted' = admitted, calls' = calls, alerted' = alerted, beforeWindow' = beforeWindow,
      notified' = notified, stop' = stop, operation' = "idle", worker' = "", outcome' = "idle" }
  }
  /// 停止モードでは同一区間に転送できる予約は2件までで、両モードとも2件目で通知する。
  val safe = calls == admitted and (stop implies admitted <= 2) and alerted == (admitted >= 2)
    and notified - beforeWindow == (if (admitted >= 2) 1 else 0)
  run thresholdTest = init.then(start("a")).then(reserve("a")).then(start("a")).then(start("b"))
    .then(reserve("b")).then(reserve("a")).then(reset("nextWindow",true)).then(start("a")).then(reserve("a"))
  run notifyTest = init.then(reset("configure",false)).then(start("a")).then(reserve("a"))
    .then(start("a")).then(start("b")).then(reserve("a")).then(reserve("b")).then(reset("configure",true))
    .then(start("a")).then(reserve("a"))
}
