/// 配備と切り戻しの版互換
/// 開いたままの旧画面から新APIへ、または移行済みDBに戻した旧APIから判断を送る。
module releasepair {
  var migrated: bool
  var server: int
  var pending: bool
  var history: int
  action init = all { migrated' = false, server' = 0, pending' = true, history' = 0 }
  action deploy = all { migrated' = true, server' = 1, pending' = pending, history' = history }
  action rollBack = all { migrated, migrated' = migrated, server' = 0, pending' = pending, history' = history }
  action approve = all { migrated, migrated' = migrated, server' = server, pending' = false,
    history' = if (pending) history + 1 else history }
  action step = any { deploy, rollBack, approve }
  /// 配備と切り戻しは申請状態を維持し、どちらの版から判断しても確定は一度である。
  val safe = (pending and history == 0) or (not(pending) and history == 1)
  run oldScreenTest = init.then(deploy).then(approve).expect(server == 1 and history == 1)
  run oldServerTest = init.then(deploy).then(rollBack).then(approve).expect(server == 0 and history == 1)
}
