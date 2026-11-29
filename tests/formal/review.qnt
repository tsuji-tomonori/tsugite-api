/// 利用申請の段階別承認
/// 環境別の利用条件、部署から提供者への承認順、申請者本人による判断を扱う。
module review {
  type Reviewer = DepartmentLeader | Provider | Applicant | Finished
  var status: str
  var stage: Reviewer
  var operation: str
  var outcome: str
  action result(op: str, code: str, grant: str, nextStage: Reviewer): bool = all {
    operation' = op, outcome' = code, status' = grant, stage' = nextStage
  }
  action init = all { operation' = "init", outcome' = "idle", stage' = Finished, status' = "absent" }
  action submit(op: str): bool =
    if (status == "pending" or status == "approved") result(op, "conflict", status, stage)
    else if (op == "staleTerms") result(op, "conflict", status, stage)
    else if (Set("noConsent", "wrongAnswer").contains(op)) result(op, "invalid", status, stage)

    else result(op, "created", "pending", DepartmentLeader)
  pure def reviewerName(role: Reviewer): str = match role {
    | DepartmentLeader => "department" | Provider => "provider" | Applicant => "applicant" | Finished => ""
  }
  action reviewAs(role: Reviewer): bool =
    all { status == "pending", if (stage != role) result(reviewerName(role), "forbidden", status, stage)
    else if (role == DepartmentLeader) result(reviewerName(role), "allowed", "pending", Provider)
    else result(reviewerName(role), "allowed", "approved", Finished) }
  action call = result("invoke", if (status == "approved") "allowed" else "forbidden", status, stage)
  /// 承認済みの利用申請には、未完了の承認段階が残らない。
  val safe = status != "approved" or stage == Finished
  action step = any { submit("submit"), submit("staleTerms"), submit("wrongAnswer"), submit("noConsent"),
                      reviewAs(DepartmentLeader), reviewAs(Provider), reviewAs(Applicant), call }
  run orderedTest = init.then(submit("submit")).then(reviewAs(Provider)).then(reviewAs(Applicant))
    .then(call).then(reviewAs(DepartmentLeader)).then(call).then(reviewAs(Provider)).then(call)
  run termsTest = init.then(submit("staleTerms")).then(submit("noConsent")).then(submit("wrongAnswer"))
    .then(submit("submit"))
}
