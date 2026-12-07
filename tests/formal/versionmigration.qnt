/// 商品APIの版別移行（設計仕様）
/// 商品・環境内の公開版、接続先、プロジェクト別利用権、旧版の終了予定と移行通知をモデル化する。
module versionmigration {
  pure val projects = Set("finance", "supply")
  pure val environments = Set("sandbox", "production")
  pure val versions = Set(1, 2)
  /// 商品・環境ごとの版は公開時の接続先と契約を固定し、従来URLは既存の版を指す。
  pure val releases = Map(1 -> {target: "old", contract: "spec1"}, 2 -> {target: "new", contract: "spec2"})
  pure val legacy = 1
  var now: int
  var sandboxDeadline: int
  var productionDeadline: int
  var notified: Set[(str, str)]
  var grants: Set[(str, int, str)]
  var approvals: Set[(str, int, str)]
  var last: {project: str, environment: str, requested: int, resolved: int, status: int, target: str}
  pure val emptyLog = {project: "", environment: "", requested: 0, resolved: 0, status: 0, target: ""}

  action init = all {
    now' = 0, sandboxDeadline' = 0, productionDeadline' = 0, notified' = Set(),
    grants' = Set(
      ("finance", 1, "sandbox"),
      ("finance", 1, "production"),
      ("supply", 1, "production"),
    ),
    approvals' = Set(), last' = emptyLog,
  }
  action approve(p: str, environment: str): bool = all {
    environments.contains(environment),
    grants' = grants.union(Set((p, 2, environment))),
    approvals' = approvals.union(Set((p, 2, environment))),
    now' = now, sandboxDeadline' = sandboxDeadline, productionDeadline' = productionDeadline,
    notified' = notified, last' = emptyLog,
  }
  action announce(environment: str, deadline: int): bool = all {
    environments.contains(environment), deadline > now,
    if (environment == "sandbox") sandboxDeadline == 0 else productionDeadline == 0,
    sandboxDeadline' = if (environment == "sandbox") deadline else sandboxDeadline,
    productionDeadline' = if (environment == "production") deadline else productionDeadline,
    notified' = notified.union(
      if (environment == "sandbox") Set(("finance", "sandbox"))
      else Set(("finance", "production"), ("supply", "production"))
    ),
    now' = now, grants' = grants, approvals' = approvals, last' = emptyLog,
  }
  action tick = all {
    now <= 4, now' = now + 1,
    sandboxDeadline' = sandboxDeadline, productionDeadline' = productionDeadline,
    notified' = notified, grants' = grants, approvals' = approvals, last' = emptyLog,
  }
  action invoke(p: str, environment: str, requested: int): bool = {
    val v = if (requested == 0) legacy else requested
    val deadline = if (environment == "sandbox") sandboxDeadline else productionDeadline
    val live = not(deadline > 0 and v == legacy and now >= deadline)
    val granted = grants.contains((p, v, environment))
    val allowed = live and granted
    all {
      last' = {
        project: p,
        environment: environment,
        requested: requested,
        resolved: v,
        status: if (not(granted)) 403 else if (live) 200 else 410,
        target: if (allowed) releases.get(v).target else "",
      },
      now' = now, sandboxDeadline' = sandboxDeadline, productionDeadline' = productionDeadline,
      notified' = notified, grants' = grants, approvals' = approvals,
    }
  }
  action step = any {
    tick,
    nondet p = projects.oneOf()
    nondet environment = environments.oneOf()
    any {
      approve(p, environment),
      nondet deadline = Set(1, 2, 3, 4).oneOf() announce(environment, deadline),
      nondet v = versions.union(Set(0)).oneOf() invoke(p, environment, v),
    },
  }
  /// 一方の環境の終了は他方の提供期限・利用権を変えず、通知・承認・転送を環境内に限定する。
  val safe = and {
    grants.filter(((p, v, environment)) => v == 2) == approvals,
    notified == (if (sandboxDeadline > 0) Set(("finance", "sandbox")) else Set())
      .union(if (productionDeadline > 0)
        Set(("finance", "production"), ("supply", "production")) else Set()),
    last.project == "" or
      (last.resolved == (if (last.requested == 0) legacy else last.requested) and
       (not(grants.contains((last.project, last.resolved, last.environment))) implies last.status == 403) and
       last.target ==
         (if (last.resolved == 2 and approvals.contains((last.project, 2, last.environment))) "new"
          else if (last.resolved == 1 and grants.contains((last.project, 1, last.environment)) and
            ((last.environment == "sandbox" and (sandboxDeadline == 0 or now < sandboxDeadline)) or
             (last.environment == "production" and (productionDeadline == 0 or now < productionDeadline)))) "old"
          else "")),
  }

  run migrateTest = init.then(announce("sandbox", 2)).then(tick)
    .then(invoke("finance", "sandbox", 0)).expect(last.target == "old")
    .then(invoke("finance", "production", 0)).expect(last.target == "old")
    .then(invoke("supply", "production", 1)).expect(last.target == "old")
    .then(invoke("supply", "sandbox", 1)).expect(last.status == 403 and last.target == "")
    .then(invoke("finance", "sandbox", 2)).expect(last.status == 403 and last.target == "")
    .then(approve("supply", "sandbox")).then(invoke("supply", "sandbox", 2)).expect(last.target == "new")
    .then(invoke("supply", "production", 2)).expect(last.status == 403 and last.target == "")
    .then(tick).then(invoke("finance", "sandbox", 0)).expect(last.status == 410 and last.target == "")
    .then(invoke("finance", "production", 0)).expect(last.target == "old")
    .then(invoke("supply", "sandbox", 2)).expect(last.target == "new")
    .then(announce("production", 4)).then(tick)
    .then(invoke("finance", "production", 0)).expect(last.target == "old")
    .then(tick).then(invoke("finance", "production", 1)).expect(last.status == 410 and last.target == "")
    .then(invoke("supply", "sandbox", 2)).expect(last.target == "new")
    .then(approve("finance", "sandbox")).then(invoke("finance", "sandbox", 2)).expect(last.target == "new")
}
