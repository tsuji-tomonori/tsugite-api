/// アプリ認証とシステム認証
/// アプリ認証とシステム認証のトークン交換について、本人の認証情報の有無とシークレットの有効性を扱う。
module exchange {
  var mode: str
  var identity: bool
  var retiredModes: Set[str]
  var secretValid: bool
  var outcome: str
  action init = all { retiredModes' = Set(), mode' = "app", identity' = true, secretValid' = true, outcome' = "allowed" }
  action request(kind: str, user: bool, secret: bool): bool = all {
    retiredModes' = if (secret) retiredModes else retiredModes.union(Set(kind)),
    mode' = kind, identity' = user, secretValid' = (secret and not(retiredModes.contains(kind))),
    outcome' = if (not(secret) or retiredModes.contains(kind) or (kind == "app" and not(user))) "unauthenticated"
                else if (kind == "system" and user) "invalidIdentity" else "allowed"
  }
  action step = {
    nondet m = Set("app", "system").oneOf()
    nondet u = Bool.oneOf()
    nondet s = Bool.oneOf()
    request(m, u, s)
  }
  /// トークン交換が成功する場合、シークレットは有効で、アプリ認証では本人の認証情報があり、システム認証では本人の認証情報がない。
  val safe = outcome == "allowed" implies not(retiredModes.contains(mode)) and (secretValid and ((mode == "app") == identity))
  run exchangeTest = init.then(request("app",false,true)).then(request("app",true,false))
    .then(request("system",false,true)).then(request("system",true,true)).then(request("system",false,false))
}
