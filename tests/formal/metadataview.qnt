/// メタデータの関連所属による閲覧
/// 閲覧者と対象値に直接の所属・管理関係がない場合に、設定とメンバーの兼務を扱う。
module metadataview {
  var ruleActive: bool
  var groupLed: bool
  var memberLinked: bool
  var visible: bool
  action showRelated(rule: bool, leader: bool, sharedMember: bool): bool = all {
    ruleActive' = rule, groupLed' = leader, memberLinked' = sharedMember,
    visible' = (rule and leader and sharedMember)
  }
  action init = all { ruleActive' = false, groupLed' = false, memberLinked' = false, visible' = false }
  action step = {
    nondet rule = Bool.oneOf()
    nondet leader = Bool.oneOf()
    nondet sharedMember = Bool.oneOf()
    showRelated(rule, leader, sharedMember)
  }
  /// 関連所属から値が見えるには、設定が有効で、閲覧者が兼務者の所属先を管理している必要がある。
  val safe = visible == (ruleActive and groupLed and memberLinked)
  run supervisorTest = init.then(showRelated(false, true, true)).then(showRelated(true, true, true))
    .then(showRelated(true, true, false)).then(showRelated(true, false, true))
}
