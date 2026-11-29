/// 利用権の主体と呼び出し制限
/// 利用権の切り替えと、同時に有効になる停止・公開範囲・キー失効を扱う。
module entitlement {
  var scope: str
  var caller: str
  var gates: Set[str]
  var permitted: bool
  action init = all { caller' = "holder", gates' = Set(), permitted' = false, scope' = "absent" }
  action evaluate(right: str, who: str, blocked: Set[str]): bool = all {
    scope' = right, caller' = who, gates' = blocked,
    permitted' = (blocked == Set() and (right == "project" or (right == "personal" and who == "holder")))
  }
  action identity(right: str, who: str): bool = evaluate(right, who, gates)
  action limit(kind: str, enable: bool): bool =
    evaluate(scope, caller, if (enable) gates.union(Set(kind)) else gates.exclude(Set(kind)))
  action step = any {
    { nondet right = Set("absent","project","personal").oneOf()
      nondet who = Set("holder","colleague","machine","shared").oneOf()
      identity(right, who) },
    { nondet kind = Set("suspended","stopped","outside","revokedKey").oneOf()
      nondet enable = Bool.oneOf()
      limit(kind, enable) }
  }
  /// 制限を一つ解除しても他の制限が残る間は許可されず、個人の利用権は本人だけに有効である。
  val safe = (gates != Set() implies not(permitted))
    and (permitted implies scope == "project" or (scope == "personal" and caller == "holder"))
  run principalTest = init.then(identity("personal","holder")).then(identity("personal","colleague"))
    .then(identity("personal","shared")).then(identity("personal","machine"))
    .then(identity("project","colleague")).then(identity("project","machine"))
  run stopTest = init.then(identity("project","holder")).then(limit("suspended",true))
    .then(limit("stopped",true)).then(limit("suspended",false)).then(limit("outside",true))
    .then(limit("revokedKey",true)).then(limit("outside",false)).then(limit("stopped",false))
    .then(limit("revokedKey",false))
}
