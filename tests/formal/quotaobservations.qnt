/// 期間上限の実行観測
/// 同じルール世代・期間に記録された実応答と、そのルール自身の拒否を分ける。
module quotaobservations {
  var operation: str
  var observed: bool
  var status: int
  var rejected: bool

  action clear(actionName: str): bool = all {
    operation' = actionName, observed' = false, status' = 0, rejected' = false,
  }
  action init = all {
    operation' = "configure", observed' = false, status' = 0, rejected' = false,
  }
  action terminal(result: int): bool = all {
    operation' = "terminal", observed' = true, status' = result, rejected' = rejected,
  }
  action reject = all {
    operation' = "reject", observed' = observed, status' = status, rejected' = observed,
  }
  action unrelated = all {
    operation' = "unrelated", observed' = observed, status' = status, rejected' = rejected,
  }
  action step = any { terminal(200), unrelated, reject, clear("next"), clear("configure") }
  /// 対象規則の拒否には先行した実応答が必要で、実応答がない状態では応答コードを保持しない。
  val safe = all { rejected implies observed, not(observed) implies status == 0 }

  run quotaObservationTest = init.then(terminal(200)).then(unrelated).then(reject)
    .then(clear("next")).then(terminal(200)).then(clear("configure"))
}
