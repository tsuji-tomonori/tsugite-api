/// 利用権の取消範囲
/// 提供商品、担当プロジェクト、担当組織の個人専用権限について一覧と取消の条件を照合する。
module grantmanagement {
  var role: str
  var target: str
  var visible: bool
  var outcome: str
  action check(who: str, right: str): bool = {
    val allowed = who == "provider" or
      (Set("projectLeader", "departmentLeader").contains(who) and right != "outside")
    all {role' = who, target' = right, visible' = allowed,
         outcome' = if (allowed) "allowed" else "forbidden"}
  }
  action init = all { role' = "member", target' = "shared", visible' = false, outcome' = "forbidden" }
  action step = {
    nondet who = Set("provider","projectLeader","departmentLeader","member").oneOf()
    nondet right = Set("shared","personal","private","outside").oneOf()
    check(who, right)
  }
  /// 一覧に含む利用権だけを取り消せ、担当範囲外の利用権は提供者だけが取り消せる。
  val safe = (visible == (outcome == "allowed")) and
    ((target == "outside" and role != "provider") implies not(visible))
  run managedTest = init.then(check("provider","outside")).then(check("projectLeader","shared"))
    .then(check("projectLeader","personal")).then(check("projectLeader","private"))
    .then(check("projectLeader","outside")).then(check("departmentLeader","shared"))
    .then(check("departmentLeader","personal")).then(check("departmentLeader","private"))
    .then(check("departmentLeader","outside"))
}
