/// 問い合わせの受付と回答
/// 一つの受付番号に対する送信・再送と、同じ版を読んだ管理者の回答を扱う。
module inquiries {
  var operation: str
  var submitted: bool
  var title: str
  var adminSeesSender: bool
  var memberSeesSender: bool
  var confirmed: bool
  var answer: str
  var previousAnswer: str
  var requested: str
  var outcome: str
  var pendingVersion: int
  var audits: int
  action result(op, sent, value, input, code, pending, count) = all {
    confirmed' = (confirmed or (op == "confirm" and code == "allowed")),
    previousAnswer' = answer, operation' = op, submitted' = sent, answer' = value, requested' = input, outcome' = code,
    pendingVersion' = pending, audits' = count,
    title' = if (op == "submit" and not(submitted)) "状態確認の件名" else title,
    adminSeesSender' = sent, memberSeesSender' = false
  }
  action init = all { confirmed' = false, operation' = "init", submitted' = false, answer' = "", requested' = "",
    previousAnswer' = "", outcome' = "idle", pendingVersion' = 0, audits' = 0,
    title' = "", adminSeesSender' = false, memberSeesSender' = false }
  action submit = result("submit", true, answer, "", "created", pendingVersion, audits)
  action otherReply = all { submitted, result("otherReply", true, answer, "第三者の回答", "forbidden", pendingVersion, audits) }
  action adminReply(input) = all {
    submitted,
    result("adminReply", true, if (answer == "") input else answer, input,
      if (answer == "" or answer == input) "allowed" else "conflict",
      pendingVersion, if (answer == "") audits + 1 else audits)
  }
  action beginReply = all { submitted, answer == "", pendingVersion == 0,
    result("beginReply", true, answer, "別の回答", "idle", audits + 1, audits) }
  action finishReply = all {
    pendingVersion != 0,
    val fresh = pendingVersion == audits + 1
    result("finishReply", true, if (fresh) "別の回答" else answer, "別の回答",
      if (fresh) "allowed" else "conflict", 0, if (fresh) audits + 1 else audits)
  }
  action confirm(own) = all { submitted,
    result(if (own) "confirm" else "otherConfirm", true, answer, "",
      if (not(own)) "forbidden" else if (answer == "") "conflict" else "allowed", pendingVersion, audits)
  }
  action step = any { confirm(true), confirm(false), submit, otherReply, adminReply("確認しました"), adminReply("別の回答"), beginReply, finishReply }
  /// 回答と監査は一度だけ同時に確定し、競合や再送でも先に保存した回答が残る。
  val safe = (answer != "" implies submitted) and audits == (if (answer == "") 0 else 1)
    and (previousAnswer != "" implies answer == previousAnswer)
    and (confirmed implies answer != "")
    and (submitted implies title == "状態確認の件名")
    and (adminSeesSender == submitted and not(memberSeesSender))
    and (outcome == "conflict" and operation != "confirm" implies audits == 1)
  run inquiryTest = init.then(submit).then(submit).then(otherReply).then(adminReply("確認しました"))
  run confirmationTest = init.then(submit).then(confirm(true)).then(adminReply("確認しました"))
    .then(confirm(false)).expect(not(confirmed)).then(confirm(true)).then(confirm(true)).expect(confirmed)
  run retryTest = init.then(submit).then(beginReply).then(adminReply("確認しました")).then(finishReply)
    .expect(outcome == "conflict" and answer == "確認しました")
    .then(adminReply("確認しました")).expect(outcome == "allowed")
    .then(adminReply("別の回答")).expect(answer == "確認しました" and outcome == "conflict" and audits == 1)
}
