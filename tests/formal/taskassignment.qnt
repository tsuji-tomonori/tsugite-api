/// プロジェクト宛ての審査担当
/// 現在の段階に限って所属者を指名し、担当変更と判断の競合を検証する。
module taskassignment {
  var assignee: str
  var done: bool
  var operation: str
  var whom: str
  var stale: bool
  var code: int
  action init = all { assignee' = "", done' = false, operation' = "init", whom' = "", stale' = false, code' = 0 }
  action setPerson(who, old) = {
    val allowed = Set("", "first", "second").contains(who)
    all { not(done), operation' = "assign", whom' = who, stale' = old, done' = false,
    assignee' = if (allowed and not(old)) who else assignee,
    code' = if (old) 409 else if (allowed) 200 else 422 }
  }
  action decide(who) = {
    val allowed = Set("first", "second").contains(who) and (assignee == "" or assignee == who)
    all {
    not(done), operation' = "decide", whom' = who, stale' = false, assignee' = assignee,
    done' = allowed, code' = if (allowed) 200 else 403 }
  }
  action step = any {
    nondet who = Set("", "first", "second", "outside", "applicant").oneOf()
    any { setPerson(who, false), setPerson(who, true) },
    nondet who = Set("first", "second", "outside").oneOf()
    decide(who),
    all { done, assignee' = assignee, done' = done, operation' = operation, whom' = whom, stale' = stale, code' = code }
  }
  /// 所属者だけが指名され、指名された段階は担当者の判断でのみ終了する。
  val safe = Set("", "first", "second").contains(assignee)
    and (done implies (operation == "decide" and code == 200 and (assignee == "" or assignee == whom)))
  run handoffTest = init.then(setPerson("outside", false)).then(setPerson("applicant", false))
    .then(setPerson("first", false)).then(setPerson("second", true)).then(decide("second"))
    .then(setPerson("", false)).then(setPerson("second", false)).then(decide("first")).then(decide("second"))
}
