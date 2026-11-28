/// メタデータの関連所属による閲覧
/// 閲覧者と対象値に直接の所属・管理関係がない場合に、設定とメンバーの兼務を扱う。
module metadataview {
  var enabled: bool
  var leads: bool
  var shares: bool
  var visible: bool
  action observe(rule: bool, leader: bool, sharedMember: bool): bool = all {
    enabled' = rule, leads' = leader, shares' = sharedMember,
    visible' = rule and leader and sharedMember
  }
  action init = observe(false, false, false)
  action step = {
    nondet rule = Bool.oneOf()
    nondet leader = Bool.oneOf()
    nondet sharedMember = Bool.oneOf()
    observe(rule, leader, sharedMember)
  }
  /// 関連所属から値が見えるには、設定が有効で、閲覧者が兼務者の所属先を管理している必要がある。
  val safe = visible == (enabled and leads and shares)
  run supervisorTest = init.then(observe(false, true, true)).then(observe(true, true, true))
    .then(observe(true, true, false)).then(observe(true, false, true))
}
