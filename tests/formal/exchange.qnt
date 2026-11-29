/// アプリ認証とシステム認証
/// 同じ認証情報を更新する前後で初期シークレットと現行シークレットを使い、交換時の本人資格を確認する。
module exchange {
  type Mode = App | System
  var mode: Mode
  var rotated: Set[Mode]
  var operation: str
  var identity: bool
  var original: bool
  var outcome: str
  action init = all { mode' = App, rotated' = Set(), operation' = "init",
    identity' = true, original' = true, outcome' = "idle" }
  action rotate(kind: Mode): bool = all { mode' = kind, rotated' = rotated.union(Set(kind)),
    operation' = "rotate", identity' = false, original' = false, outcome' = "idle" }
  action request(kind: Mode, user: bool, initial: bool): bool = all {
    mode' = kind, rotated' = rotated, operation' = "exchange", identity' = user, original' = initial,
    outcome' = if ((initial and rotated.contains(kind)) or (kind == App and not(user))) "unauthenticated"
                else if (kind == System and user) "invalidIdentity" else "allowed"
  }
  action step = {
    nondet kind = Set(App, System).oneOf()
    nondet user = Bool.oneOf()
    nondet initial = Bool.oneOf()
    any { rotate(kind), request(kind, user, initial) }
  }
  /// シークレット更新後は元の値でトークンを発行できず、成功する交換の本人資格は認証方式と一致する。
  val safe = outcome == "allowed" implies not(original and rotated.contains(mode)) and ((mode == App) == identity)
  run exchangeTest = init.then(request(App,true,true)).then(request(App,false,true)).then(rotate(App))
    .then(request(App,true,true)).then(request(App,true,false)).then(request(System,false,true))
    .then(request(System,true,true)).then(rotate(System)).then(request(System,false,true))
    .then(request(System,false,false))
}
