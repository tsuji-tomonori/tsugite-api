/// 利用申請の段階別承認
/// 環境別の利用条件、部署から提供者への承認順、申請者本人による判断を扱う。
module review {
  var status: str
  var stage: str
  var operation: str
  var outcome: str
  action result(op: str, code: str, grant: str, nextStage: str): bool = all {
    operation' = op, outcome' = code, status' = grant, stage' = nextStage
  }
  action init = all { operation' = "init", outcome' = "idle", stage' = "", status' = "absent" }
  action submit(op: str): bool =
    if (status == "pending" or status == "approved") result(op, "conflict", status, stage)
    else if (op == "staleTerms") result(op, "conflict", status, stage)
    else if (Set("noConsent", "wrongAnswer").contains(op)) result(op, "invalid", status, stage)

    else result(op, "created", "pending", "department")
  action reviewAs(role: str): bool =
    all { status == "pending", if (stage != role) result(role, "forbidden", status, stage)
    else if (role == "department") result(role, "allowed", "pending", "provider")
    else result(role, "allowed", "approved", "") }
  action call = result("invoke", if (status == "approved") "allowed" else "forbidden", status, stage)
  /// 承認済みの利用申請には、未完了の承認段階が残らない。
  val safe = status != "approved" or stage == ""
  action step = any { submit("submit"), submit("staleTerms"), submit("wrongAnswer"), submit("noConsent"),
                      reviewAs("department"), reviewAs("provider"), reviewAs("applicant"), call }
  run orderedTest = init.then(submit("submit")).then(reviewAs("provider")).then(reviewAs("applicant"))
    .then(call).then(reviewAs("department")).then(call).then(reviewAs("provider")).then(call)
  run termsTest = init.then(submit("staleTerms")).then(submit("noConsent")).then(submit("wrongAnswer"))
    .then(submit("submit"))
}
