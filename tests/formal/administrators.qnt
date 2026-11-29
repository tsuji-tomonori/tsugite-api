/// 管理者権限の引き継ぎ
/// 初期担当者と個人ユーザー間の管理者権限の付与・剥奪を扱う。
module administrators {
  var project: str
  var first: bool
  var second: bool
  var caller: str
  var target: str
  var grant: bool
  var outcome: str
  action init = all { project' = "supply", first' = true, second' = false, caller' = "", target' = "", grant' = false, outcome' = "idle" }
  action change(by: str, who: str, enable: bool): bool = {
    val allowed = if (by == "first") first else second
    val other = if (who == "first") second else first
    val code = if (not(allowed)) "forbidden" else if (not(enable) and not(other)) "conflict" else "allowed"
    all { project' = project, caller' = by, target' = who, grant' = enable, outcome' = code,
          first' = if (code == "allowed" and who == "first") enable else first,
          second' = if (code == "allowed" and who == "second") enable else second }
  }
  action step = {
    nondet by = Set("first", "second").oneOf()
    nondet who = Set("first", "second").oneOf()
    nondet enable = Bool.oneOf()
    change(by, who, enable)
  }
  /// 権限の付与・剥奪を繰り返しても、少なくとも一人が管理者として残る。
  val safe = first or second
  run handoverTest = init.then(change("first", "first", false)).then(change("second", "second", true))
    .then(change("first", "second", true)).then(change("first", "second", true))
    .then(change("second", "first", false)).then(change("first", "second", false))
    .then(change("second", "second", false))
}
