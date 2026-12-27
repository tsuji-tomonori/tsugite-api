/// 配備と切り戻しの版互換
/// 実行版、DB版、判断履歴と、旧列を読める期間・退避が必要な期間を分ける。
module releasepair {
  var migrated: bool
  var server: int
  var pending: bool
  var history: int
  var phase: int
  var verified: bool
  var saved: bool
  var oldReadable: bool

  action init = all { migrated' = false, server' = 0, pending' = true, history' = 0,
    phase' = 0, verified' = false, saved' = false, oldReadable' = true }
  action preserve = all { phase' = phase, saved' = saved, verified' = verified, oldReadable' = oldReadable }
  action deploy = all { preserve, migrated' = true, server' = 1, pending' = pending, history' = history }
  action rollBack = all { migrated, oldReadable, preserve,
    migrated' = migrated, server' = 0, pending' = pending, history' = history }
  action approve = all { migrated, preserve, migrated' = migrated, server' = server, pending' = false,
    history' = if (pending) history + 1 else history }

  // 0 旧構造、1 拡張、2 移送、3 照合、4 読取切替・退避、5 旧構造廃止。
  action keep = all { migrated' = migrated, pending' = pending, history' = history }
  action move = all { keep, migrated, server == 1, phase < 5, server' = server,
    phase' = phase + 1, verified' = phase >= 2, saved' = phase >= 3, oldReadable' = phase < 4,
    phase != 3 or verified, phase != 4 or (verified and saved) }
  action restore = all { phase == 5, saved, keep, phase' = 4, saved' = true, verified' = true,
    oldReadable' = true, server' = 0 }
  action step = any { deploy, rollBack, approve, move, restore }
  /// 一度の承認を保ち、照合と退避を終えてから旧列を廃止する。旧版で読めない期間には退避から復元する。
  val safe = all {
    (pending and history == 0) or (not(pending) and history == 1),
    server == 0 implies oldReadable,
    phase >= 4 implies (verified and saved),
    oldReadable == (phase < 5)
  }
  run redeployTest = init.then(deploy).then(rollBack).then(approve).then(approve).then(deploy)
    .then(approve).expect(server == 1 and migrated and history == 1 and not(pending))
  run retirementTest = init.then(deploy).then(move).then(move).then(move).then(move)
    .then(move).expect(not(oldReadable)).then(restore).expect(oldReadable and server == 0 and saved)
  run oldScreenTest = init.then(deploy).then(approve).expect(server == 1 and history == 1)
  run oldServerTest = init.then(deploy).then(rollBack).then(approve).expect(server == 0 and history == 1)
}
