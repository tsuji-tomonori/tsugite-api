/// 利用申請の自動承認
/// 商品共通の属性による承認と、環境別の自動承認経路における規約への同意を扱う。
module automatic {
  var previousApproved: bool
  var route: str
  var consent: bool
  var matches: bool
  var outcome: str
  var status: str
  action apply(mode: str, terms: bool, matched: bool): bool = all {
    previousApproved' = status == "approved", route' = mode, consent' = terms, matches' = matched,
    outcome' = if (mode == "auto" and not(terms)) "invalid" else "created",
    status' = if (mode == "auto" and not(terms)) "absent"
              else if (mode == "auto" or matched) "approved" else "pending"
  }
  action init = all { previousApproved' = false, consent' = true, matches' = false, outcome' = "created", route' = "legacy", status' = "pending" }
  action step = {
    nondet mode = Set("legacy","auto").oneOf()
    nondet t = Bool.oneOf()
    nondet m = Bool.oneOf()
    apply(mode,t,m)
  }
  /// 環境別の自動承認経路では、規約に同意していなければ申請は作成されない。
  val safe = ((route == "auto" and not(consent)) implies status == "absent")
    and ((previousApproved and route == "legacy" and not(matches)) implies status == "pending")
  run autoTest = init.then(apply("legacy",true,true)).then(apply("auto",false,true)).then(apply("auto",true,false)).then(apply("legacy",true,false))
}
