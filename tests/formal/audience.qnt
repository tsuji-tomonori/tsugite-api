/// カタログの公開範囲
/// 同じ商品に複数の所属条件を順に設定・解除したときの閲覧可否を扱う。
module audience {
  var sources: Set[str]
  var visible: bool
  pure val eligible = Set("public", "owner", "project", "ancestor", "directAttribute")
  action init = all { sources' = Set(), visible' = false }
  action change(kind: str, enable: bool): bool = {
    val conditions = if (enable) sources.union(Set(kind)) else sources.exclude(Set(kind))
    all { sources' = conditions, visible' = if (enable) (visible or eligible.contains(kind))
                                       else conditions.exists(x => eligible.contains(x)) }
  }
  action step = {
    nondet kind = eligible.union(Set("unrelated", "attributeParent")).oneOf()
    nondet enable = Bool.oneOf()
    change(kind, enable)
  }
  /// 無関係な所属や属性の親を追加・解除しても、有効な閲覧条件が一つでも残れば閲覧できる。
  val safe = visible == (sources.intersect(eligible) != Set())
  run visibilityTest = init.then(change("public",true)).then(change("public",false))
    .then(change("owner",true)).then(change("owner",false)).then(change("project",true))
    .then(change("attributeParent",true)).then(change("project",false)).then(change("ancestor",true))
    .then(change("unrelated",true)).then(change("directAttribute",true)).then(change("ancestor",false))
}
