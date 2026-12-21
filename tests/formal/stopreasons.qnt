/// 停止理由の確定と限定読取
/// 独立した対象ごとに、停止への遷移と現在の閲覧資格を照合する。
module stopreasons {
  var stopped: bool
  var records: int
  var priorRecords: int
  var priorStopped: bool
  var actionName: str
  var nextStopped: bool
  var supplied: bool
  var latestHasReason: bool
  var role: str
  var kind: str
  var manages: bool
  var dedicated: bool
  var visible: bool

  action init = all {
    stopped' = false, records' = 0, priorRecords' = 0, priorStopped' = false,
    actionName' = "none", nextStopped' = false, supplied' = false,
    latestHasReason' = false, role' = "member", kind' = "unit", manages' = false,
    dedicated' = false, visible' = false,
  }
  action transition(name: str, target: bool, reason: bool): bool = all {
    priorStopped' = stopped, priorRecords' = records,
    actionName' = name, nextStopped' = target, supplied' = reason,
    stopped' = if (name == "confirm") target else stopped,
    // Saturation gives the TLC state space a finite bound; each accepted transition is still checked.
    records' = if (name == "confirm" and not(stopped) and target and records < 2) records + 1 else records,
    latestHasReason' = if (name == "confirm" and not(stopped) and target) reason else latestHasReason,
    role' = role, kind' = kind, manages' = manages, dedicated' = false, visible' = false,
  }
  action read(asRole: str, asKind: str, assigned: bool, separate: bool): bool = all {
    priorStopped' = stopped, priorRecords' = records,
    actionName' = "read", nextStopped' = stopped, supplied' = false,
    stopped' = stopped, records' = records, latestHasReason' = latestHasReason,
    role' = asRole, kind' = asKind, manages' = assigned, dedicated' = separate,
    visible' = (separate and latestHasReason and
      (asRole == "admin" or asRole == "auditor" or
       (asRole == "leader" and asKind == "unit" and assigned))),
  }
  action step = any {
    {
      nondet name = Set("confirm", "cancel", "failure").oneOf()
      nondet target = Bool.oneOf()
      nondet reason = Bool.oneOf()
      transition(name, target, reason)
    },
    {
      nondet r = Set("admin", "auditor", "leader", "member").oneOf()
      nondet k = Set("asset", "unit").oneOf()
      nondet assigned = Bool.oneOf()
      nondet separate = Bool.oneOf()
      read(r, k, assigned, separate)
    },
  }
  /// 停止状態への確定遷移のみ記録し、専用読取だけで現在の資格と記録済み理由を照合する。
  val safe = all {
    (actionName != "confirm" implies stopped == priorStopped),
    (records > priorRecords implies actionName == "confirm" and not(priorStopped) and stopped),
    ((actionName == "confirm" and not(priorStopped) and stopped and priorRecords < 2)
        implies records == priorRecords + 1 and latestHasReason == supplied),
    (actionName == "read" implies (visible ==
      (dedicated and latestHasReason and
       (role == "admin" or role == "auditor" or (role == "leader" and kind == "unit" and manages))))),
    (visible implies dedicated and latestHasReason),
  }

  run stopReasonTest = init
    .then(transition("cancel", true, true))
    .then(transition("failure", true, true))
    .then(transition("confirm", true, true))
    .then(transition("confirm", true, false))
    .then(read("admin", "unit", false, false))
    .then(read("admin", "unit", false, true))
    .then(read("auditor", "unit", false, true))
    .then(read("leader", "unit", true, true))
    .then(read("leader", "unit", false, true))
    .then(read("member", "unit", false, true))
    .then(transition("confirm", false, false))
    .then(read("admin", "unit", false, true))
    .then(transition("confirm", true, false))
    .then(read("admin", "unit", false, true))
}
