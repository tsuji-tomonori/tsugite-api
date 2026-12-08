/// 利用申請と利用権
/// 申請、承認、却下、取下げ、利用権の取消、商品の掲載停止による状態の変化と、APIへの転送可否を扱う。
module grants {
  var status: str
  var listed: bool
  var operation: str
  var outcome: str
  var sameProduct: bool
  var sameProject: bool
  var sameEnvironment: bool
  var cancelled: bool
  var forwarded: bool
  action init = all {
    sameProduct' = true, sameEnvironment' = true, sameProject' = true, cancelled' = false,
    status' = "absent", listed' = true, operation' = "init", outcome' = "idle", forwarded' = false
  }
  action observe(op: str, after: str, published: bool, code: str, send: bool,
                 product: bool, environment: bool, project: bool): bool = all {
    sameProduct' = product, sameEnvironment' = environment,
    sameProject' = project, cancelled' = if (after == "revoked" and status == "approved") true
      else if (op == "approve" and code == "allowed") false else cancelled,
    status' = after, listed' = published, operation' = op, outcome' = code, forwarded' = send
  }
  action move(op: str, after: str, published: bool, code: str, send: bool): bool =
    observe(op, after, published, code, send, true, true, true)
  val live = Set("pending", "approved").contains(status)
  action apply = if (listed and not(live)) move("apply", "pending", listed, "created", false)
                 else move("apply", status, listed, "conflict", false)
  action decide(op: str, before: str, after: str): bool =
    if (status == before) move(op, after, listed, "allowed", false)
    else move(op, status, listed, if (status == "absent") "absent" else "conflict", false)
  action approve = decide("approve", "pending", "approved")
  action reject = decide("reject", "pending", "rejected")
  action withdraw = decide("withdraw", "pending", "withdrawn")
  action revoke = decide("revoke", "approved", "revoked")
  action revokeBeforeForward = all {
    status == "approved",
    move("revokeBeforeForward", "revoked", listed, "forbidden", false)
  }
  action unpublish = move("unpublish", status, false, "allowed", false)
  action invokeFor(product: bool, environment: bool, project: bool): bool = {
    val op = if (not(product)) "otherProduct" else if (not(environment)) "otherEnvironment"
      else if (not(project)) "otherProject" else "invoke"
    val send = status == "approved" and product and environment and project
    observe(op, status, listed, if (send) "allowed" else "forbidden", send, product, environment, project)
  }
  action step = any { apply, approve, reject, withdraw, revoke, revokeBeforeForward, unpublish,
                      invokeFor(true,true,true), invokeFor(true,false,true), invokeFor(true,true,false),
                      invokeFor(false,true,true) }
  /// API呼び出しが転送されるのは、利用権が承認済みで、商品・環境・プロジェクトが利用権と一致する場合に限る。
  val safe = not(forwarded) or (status == "approved" and sameProduct and sameEnvironment and sameProject and not(cancelled))
  run handoffTest = init.then(apply).then(approve).then(revokeBeforeForward)
  run lifecycleTest = init.then(apply).then(invokeFor(true,true,true)).then(approve)
    .then(invokeFor(true,true,true)).then(unpublish).then(invokeFor(true,true,true)).then(revoke).then(invokeFor(true,true,true))
  run scopeTest = init.then(apply).then(approve).then(invokeFor(true,true,true))
    .then(invokeFor(true,false,true)).then(invokeFor(true,true,false)).then(invokeFor(false,true,true))
  run reapplyTest = init.then(apply).then(apply).then(reject).then(apply).then(withdraw)
    .then(apply).then(approve).then(approve).then(revoke).then(apply)
  run closedTest = init.then(apply).then(withdraw).then(unpublish).then(apply)
}
