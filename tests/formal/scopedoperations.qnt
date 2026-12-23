/// 本人の範囲別操作制限
/// 同一商品・共有利用先・環境の本人に適用される操作を扱う。
module scopedoperations {
  var globalAllowed: bool
  var limited: bool
  var target: str
  var outcome: str

  action access(global: bool, applies: bool, env: str): bool = all {
    globalAllowed' = global, limited' = applies, target' = env,
    outcome' = if (global and not(applies and env == "sandbox")) "allowed" else "forbidden",
  }
  action init = all {
    globalAllowed' = true, limited' = false, target' = "sandbox", outcome' = "allowed",
  }
  action step = {
    nondet global = Bool.oneOf()
    nondet applies = Bool.oneOf()
    nondet env = Set("sandbox", "production").oneOf()
    access(global, applies, env)
  }

  /// 共有の利用許可は本人別の全体制限と対象環境の制限の両方を乗り越えない。
  val safe = all {
    not(globalAllowed) implies outcome == "forbidden",
    (limited and target == "sandbox") implies outcome == "forbidden",
    (globalAllowed and (not(limited) or target == "production")) implies outcome == "allowed",
  }

  run scopedOperationTest = init
    .then(access(true, true, "sandbox"))
    .then(access(true, true, "production"))
    .then(access(false, true, "production"))
    .then(access(false, false, "sandbox"))
    .then(access(true, false, "sandbox"))
}
