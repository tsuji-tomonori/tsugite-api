/// 商品利用状況の所属別閲覧権限
/// 同じ部署に所属する利用者が、設定とリーダー権限の変更後に集計を読めるか検証する。
module interest {
  var mode: str
  var leader: bool
  var allowed: bool
  action configure(rule: str, led: bool): bool = all {
    mode' = rule, leader' = led,
    allowed' = (rule == "members" or (rule == "leaders" and led))
  }
  action init = all { mode' = "off", leader' = false, allowed' = false }
  action step = {
    nondet rule = Set("off", "members", "leaders").oneOf()
    nondet led = Bool.oneOf()
    configure(rule, led)
  }
  /// 無効な部署の情報は非公開で、所属者全員か、許可されたリーダーだけが閲覧できる。
  val safe = all { mode == "off" implies not(allowed),
    mode == "members" implies allowed, mode == "leaders" implies allowed == leader }
  run departmentTest = init.then(configure("members", false)).then(configure("leaders", false))
    .then(configure("leaders", true)).then(configure("off", true))
}
