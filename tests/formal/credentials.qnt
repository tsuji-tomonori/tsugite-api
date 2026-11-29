/// 認証情報の期限と操作範囲
/// 発行後の経過秒数、プロジェクトとAPIの有効期間、利用者と認証情報の操作権限、認証情報の世代を扱う。
module credentials {
  var age: int
  var projectMinutes: int
  var apiMinutes: int
  var keyAllows: bool
  var userAllows: bool
  var currentGeneration: bool
  var outcome: str
  action check(seconds: int, projectCap: int, apiCap: int, keyOK: bool, userOK: bool, current: bool): bool =
    all { seconds >= age, age' = seconds, projectMinutes' = projectCap, apiMinutes' = apiCap,
          keyAllows' = keyOK, userAllows' = userOK, currentGeneration' = (currentGeneration and current),
          outcome' = if (seconds >= projectCap * 60 or seconds >= apiCap * 60 or not(currentGeneration and current)) "unauthenticated"
                      else if (keyOK and userOK) "allowed" else "forbidden" }
  action init = all { age' = 0, apiMinutes' = 60, currentGeneration' = true, keyAllows' = true, projectMinutes' = 60, outcome' = "allowed", userAllows' = true }
  action step = {
    nondet seconds = Set(0, 59, 60, 119, 120, 3600).filter(t => t >= age).oneOf()
    nondet projectCap = Set(1, 2, 60).oneOf()
    nondet apiCap = Set(1, 2, 60).oneOf()
    nondet keyOK = Bool.oneOf()
    nondet userOK = Bool.oneOf()
    nondet current = Bool.oneOf()
    check(seconds, projectCap, apiCap, keyOK, userOK, current)
  }
  /// 呼び出しが成功するには、利用者と認証情報の双方が操作を許可し、現行世代の認証情報を使い、プロジェクトとAPIの両方の有効期限に達していないことが必要である。
  val safe = outcome != "allowed" or (keyAllows and userAllows and currentGeneration
    and age < projectMinutes * 60 and age < apiMinutes * 60)
  run lifetimeTest = init.then(check(59, 2, 1, true, true, true)).then(check(60, 2, 1, true, true, true))
    .then(check(119, 2, 60, true, true, true)).then(check(120, 2, 60, true, true, true))
    .then(check(3600, 60, 60, true, true, true))
  run operationsTest = init.then(check(0, 60, 60, true, false, true))
    .then(check(0, 60, 60, false, true, true)).then(check(0, 60, 60, false, false, true))
  run rotatedTest = init.then(check(0, 60, 60, true, true, false)).then(check(0, 60, 60, true, true, true))
}
