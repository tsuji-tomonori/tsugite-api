/// 環境別の申請とトークン期限
/// 指定された環境の部署条件と有効期間の判定を定義する。
module environmentoffers {
  var environment: str
  var consent: bool
  var matches: bool
  var status: str
  var elapsed: int
  var projectCap: int
  var productCap: int
  var sandboxCap: int
  var productionCap: int
  var allowed: bool

  pure def active(age: int, project: int, product: int, selected: int): bool =
    age < project * 60 and age < product * 60 and age < selected * 60

  action check(env: str, yes: bool, related: bool, seconds: int, project: int, product: int, sandbox: int, production: int): bool = all {
    environment' = env, consent' = yes, matches' = related,
    status' = if (not(yes)) "absent" else if (related) "approved" else "pending",
    elapsed' = seconds, projectCap' = project, productCap' = product,
    sandboxCap' = sandbox, productionCap' = production,
    allowed' = active(seconds, project, product, if (env == "sandbox") sandbox else production),
  }

  action init = all {
    environment' = "sandbox", consent' = true, matches' = false, status' = "pending",
    elapsed' = 0, projectCap' = 60, productCap' = 60, sandboxCap' = 60, productionCap' = 60,
    allowed' = true,
  }

  action step = {
    nondet env = Set("sandbox", "production").oneOf()
    nondet yes = Bool.oneOf()
    nondet related = Bool.oneOf()
    nondet age = Set(0, 59, 60, 119, 120, 3600).oneOf()
    nondet p = Set(1, 2, 60).oneOf()
    nondet a = Set(1, 2, 60).oneOf()
    nondet s = Set(1, 2, 60).oneOf()
    nondet r = Set(1, 2, 60).oneOf()
    check(env, yes, related, age, p, a, s, r)
  }

  /// 同意と部署がそろった場合だけ自動承認する。他環境の上限は呼び出し条件に入れない。
  val safe = all {
    status == "approved" iff (consent and matches),
    status == "absent" iff not(consent),
    allowed iff active(elapsed, projectCap, productCap, if (environment == "sandbox") sandboxCap else productionCap),
  }

  run environmentOfferTest = init
    .then(check("sandbox", false, true, 59, 2, 60, 1, 2))
    .then(check("sandbox", true, true, 60, 2, 60, 1, 2))
    .then(check("production", true, false, 60, 2, 60, 1, 2))
    .then(check("production", true, true, 120, 2, 60, 1, 2))
    .then(check("sandbox", true, false, 120, 60, 2, 60, 60))
}
