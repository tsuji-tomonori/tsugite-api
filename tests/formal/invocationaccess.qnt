/// 商品呼び出しの認可
/// 利用権、プロジェクト所属、本人専用、公開範囲、停止の全組合せを検査する。
module invocationaccess {
  pure val weights = Map("approved" -> 1, "member" -> 2, "personal" -> 4, "audience" -> 8, "stopped" -> 16)
  pure val contexts = weights.keys().powerset()
  pure def code(s: Set[str]): int = s.fold(0, (n, key) => n + weights.get(key))
  pure def forward(s: Set[str]): bool = Set("approved", "audience").subseteq(s)
    and s.intersect(Set("member","personal")) != Set() and not(s.contains("stopped"))
  pure val supportedMethods = Set("GET", "POST", "PUT", "PATCH", "DELETE")
  var methods: Set[str]
  var axes: str -> int
  var permitted: Set[int]
  var evaluated: bool
  action init = all { methods' = supportedMethods, axes' = weights, permitted' = Set(), evaluated' = false }
  action step = all { methods' = supportedMethods, axes' = weights, permitted' = contexts.filter(forward).map(code), evaluated' = true }
  /// 承認と公開範囲に合い、停止していない所属先か本人専用プロジェクトだけに転送する。
  val safe = not(evaluated) or contexts.forall(s =>
    permitted.contains(code(s)) == (s.contains("approved") and s.contains("audience")
      and not(s.contains("stopped")) and (s.contains("member") or s.contains("personal"))))
  run invocationTest = init.then(step)
}
