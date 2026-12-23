/// 途中承認の判断履歴
/// 途中の委任判断と履歴の保存を同じ確定に結び、別の閲覧者に開示しない。
module intermediatereview {
  var stage: str
  var saved: bool
  var previous: bool
  var shown: bool
  var granted: bool
  var operation: str
  var status: int

  action init = all {
    stage' = "department", saved' = false, previous' = false, shown' = false, granted' = false,
    operation' = "none", status' = 0,
  }
  action decide(kind: str, commit: bool): bool = all {
    stage' = if (commit and stage == "department") "provider" else stage,
    saved' = (saved or (commit and stage == "department")),
    previous' = saved, shown' = false, granted' = granted,
    operation' = kind, status' = if (stage != "department") 403 else if (commit) 200 else 409,
  }
  action inspect(owner: bool): bool = all {
    stage' = stage, saved' = saved, previous' = saved,
    shown' = (owner and saved), granted' = granted,
    operation' = if (owner) "owner" else "neighbor",
    status' = if (owner and saved) 200 else 404,
  }
  action finish = all {
    stage == "provider",
    stage' = "finished", saved' = saved, previous' = saved, shown' = false, granted' = true,
    operation' = "final", status' = 200,
  }
  action step = any { decide("fail", false), decide("approve", true), inspect(true), inspect(false), finish }
  /// 途中判断と記録の原子性、最終承認前の利用不可、判断者以外の履歴拒否を維持する。
  val safe = all {
    previous implies saved,
    saved == (stage != "department"),
    granted == (stage == "finished"),
    shown implies (operation == "owner" and saved),
  }
  run reviewSnapshotTest = init.then(decide("fail", false)).then(decide("approve", true))
    .then(decide("stale", true)).then(inspect(false)).then(inspect(true))
    .then(finish).then(inspect(true)).expect(saved and shown and granted)
}
