/// 利用申請の自動承認
/// 商品共通の属性による承認と、環境別の自動承認経路における規約への同意を扱う。
module automatic {
  type Route = AttributeRule | ConsentRule
  var previousApproved: bool
  var route: Route
  var consent: bool
  var matches: bool
  var outcome: str
  var status: str
  action apply(mode: Route, terms: bool, matched: bool): bool = all {
    previousApproved' = status == "approved", route' = mode, consent' = terms, matches' = matched,
    outcome' = if (mode == ConsentRule and not(terms)) "invalid" else "created",
    status' = if (mode == ConsentRule and not(terms)) "absent"
              else if (mode == ConsentRule or matched) "approved" else "pending"
  }
  action init = all { previousApproved' = false, consent' = true, matches' = false, outcome' = "created", route' = AttributeRule, status' = "pending" }
  action step = {
    nondet mode = Set(AttributeRule,ConsentRule).oneOf()
    nondet t = Bool.oneOf()
    nondet m = Bool.oneOf()
    apply(mode,t,m)
  }
  /// 環境別の自動承認経路では、規約に同意していなければ申請は作成されない。
  val safe = ((route == ConsentRule and not(consent)) implies status == "absent")
    and ((previousApproved and route == AttributeRule and not(matches)) implies status == "pending")
  run autoTest = init.then(apply(AttributeRule,true,true)).then(apply(ConsentRule,false,true)).then(apply(ConsentRule,true,false)).then(apply(AttributeRule,true,false))
}
