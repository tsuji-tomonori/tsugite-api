/// アクセスログと監査
/// 本人画面と監査画面について、本人の呼び出しか、監査対象の範囲内か、現在の役割は何かによって応答を決める。
module audit {
  var role: str
  var view: str
  var own: bool
  var within: bool
  var priorReader: str
  var outcome: str
  action read(asRole: str, page: str, mine: bool, led: bool): bool = all {
    priorReader' = role, role' = asRole, view' = page, own' = mine, within' = led,
    outcome' = if (page == "personal") (if (mine) "allowed" else "absent")
                else if (asRole == "member") "forbidden"
                else if (asRole == "lead" and not(led)) "absent" else "allowed"
  }
  action init = all { priorReader' = "member", own' = true, outcome'  = "allowed", role' = "member", view' = "personal", within' = false }
  action step = {
    nondet r = Set("member", "lead", "admin", "auditor").oneOf()
    nondet p = Set("personal", "audit").oneOf()
    nondet mine = Bool.oneOf()
    nondet led = Bool.oneOf()
    read(r, p, mine, led)
  }
  /// 本人のアクセスログを取得できた場合、対象は本人の呼び出しに限る。管理者の後に一般利用者が監査画面を開いても権限を引き継がない。
  val safe = ((priorReader == "admin" and role == "member" and view == "audit") implies outcome == "forbidden")
    and ((view == "personal" and outcome == "allowed") implies own)
  run personalLogTest = init.then(read("member","personal",false,true))
    .then(read("admin","personal",false,true)).then(read("lead","personal",false,true))
  run auditLogTest = init.then(read("lead","audit",false,true)).then(read("lead","audit",false,false))
    .then(read("member","audit",false,true)).then(read("admin","audit",false,false))
    .then(read("auditor","audit",false,false))
}
