/// 商品APIの版別移行（設計仕様）
/// 商品・環境内の公開版、接続先、プロジェクト別利用権、旧版の終了予定と移行通知をモデル化する。
module versionmigration {
  pure val projects = Set("finance", "supply")
  pure val versions = Set(1, 2)
  /// 商品・環境ごとの版は公開時の接続先と契約を固定し、従来URLは既存の版を指す。
  pure val releases = Map(1 -> {target: "old", contract: "spec1"}, 2 -> {target: "new", contract: "spec2"})
  pure val legacy = 1
  pure val deadline = 2
  var now: int
  var announced: bool
  var notified: Set[str]
  var grants: Set[(str, int)]
  var approvals: Set[(str, int)]
  var last: {project: str, requested: int, resolved: int, status: int, target: str}
  pure val emptyLog = {project: "", requested: 0, resolved: 0, status: 0, target: ""}

  action init = all {
    now' = 0, announced' = false, notified' = Set(),
    grants' = Set(("finance", 1)), approvals' = Set(), last' = emptyLog,
  }
  action approve(p: str): bool = all {
    grants' = grants.union(Set((p, 2))), approvals' = approvals.union(Set((p, 2))),
    now' = now, announced' = announced, notified' = notified, last' = emptyLog,
  }
  action announce = all {
    not(announced), announced' = true,
    notified' = projects.filter(p => grants.contains((p, 1))),
    now' = now, grants' = grants, approvals' = approvals, last' = emptyLog,
  }
  action tick = all {
    now <= deadline, now' = now + 1, announced' = announced, notified' = notified,
    grants' = grants, approvals' = approvals, last' = emptyLog,
  }
  action invoke(p: str, requested: int): bool = {
    val v = if (requested == 0) legacy else requested
    val live = not(announced and v == legacy and now >= deadline)
    val granted = grants.contains((p, v))
    val allowed = live and granted
    all {
      last' = {project: p, requested: requested, resolved: v, status: if (not(granted)) 403 else if (live) 200 else 410, target: if (allowed) releases.get(v).target else ""},
      now' = now, announced' = announced, notified' = notified, grants' = grants, approvals' = approvals,
    }
  }
  action step = any {
    announce, tick,
    nondet p = projects.oneOf()
    any { approve(p), nondet v = versions.union(Set(0)).oneOf() invoke(p, v) },
  }
  /// 旧版の終了は新版の利用権を変更せず、明示承認されたプロジェクトだけに新版へ転送する。通知は旧版利用者だけに届く。
  val safe = and {
    grants.exclude(Set(("finance", 1))) == approvals,
    notified == (if (announced) Set("finance") else Set()),
    last.project == "" or
      (last.resolved == (if (last.requested == 0) legacy else last.requested) and
       (not(grants.contains((last.project, last.resolved))) implies last.status == 403) and
       last.target == (if (last.resolved == 2 and approvals.contains((last.project, 2))) "new"
         else if (last.resolved == 1 and last.project == "finance" and (not(announced) or now < deadline)) "old"
         else "")),
  }

  run migrateTest = init.then(announce).then(tick).then(invoke("finance", 0)).expect(last.target == "old")
    .then(invoke("supply", 1)).expect(last.target == "").then(invoke("finance", 2)).expect(last.target == "")
    .then(approve("supply")).then(invoke("supply", 2)).expect(last.target == "new")
    .then(tick).then(invoke("finance", 0)).expect(last.target == "")
    .then(invoke("finance", 1)).expect(last.status == 410).then(invoke("supply", 2)).expect(last.target == "new")
    .then(tick).then(invoke("finance", 0)).expect(last.status == 410)
    .then(approve("finance")).then(invoke("finance", 2)).expect(last.target == "new")
    .then(invoke("supply", 0)).expect(last.status == 403 and last.target == "")
}
