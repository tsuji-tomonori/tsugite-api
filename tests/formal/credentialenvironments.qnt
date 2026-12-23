/// 認証情報を承認済みの環境で使い分ける。
/// 同一商品でも、明示していない環境には利用権を広げない。
module credentialenvironments {
  var scope: str
  var target: str
  var outcome: str

  action access(selected: str, requested: str): bool = all {
    scope' = selected,
    target' = requested,
    outcome' = if (selected == "legacy" or selected == requested) "allowed" else "forbidden",
  }

  action init = all {
    scope' = "legacy", target' = "sandbox", outcome' = "allowed",
  }

  action step = {
    nondet selected = Set("legacy", "sandbox", "production").oneOf()
    nondet requested = Set("sandbox", "production").oneOf()
    access(selected, requested)
  }

  /// 環境指定なしの既存品は承認済みの環境を使え、指定ありでは対象だけを許可する。
  val safe = all {
    (scope == "legacy" or scope == target) implies (outcome == "allowed"),
    (scope != "legacy" and scope != target) implies (outcome == "forbidden"),
  }

  run environmentScopeTest = init
    .then(access("legacy", "production"))
    .then(access("sandbox", "sandbox"))
    .then(access("sandbox", "production"))
    .then(access("production", "sandbox"))
    .then(access("production", "production"))
}
