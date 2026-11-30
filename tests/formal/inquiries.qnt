/// 問い合わせの受付と回答
/// 一つの受付番号に対する送信・再送と、管理者や第三者による回答操作を扱う。
module inquiries {
  var operation: str
  var submitted: bool
  var answer: str
  var requested: str
  var outcome: str
  action result(op, sent, value, input, code) = all {
    operation' = op, submitted' = sent, answer' = value, requested' = input, outcome' = code
  }
  action init = all { operation' = "init", submitted' = false, answer' = "", requested' = "", outcome' = "idle" }
  action submit = result("submit", true, answer, "", "created")
  action otherReply = all { submitted, result("otherReply", true, answer, "第三者の回答", "forbidden") }
  action adminReply(input) = all {
    submitted,
    result("adminReply", true, if (answer == "") input else answer, input,
      if (answer == "" or answer == input) "allowed" else "conflict")
  }
  action step = any { submit, otherReply, adminReply("確認しました"), adminReply("別の回答") }
  /// 回答済みの問い合わせは受付済みであり、競合を拒否したときは先に保存した回答を保持する。
  val safe = (answer != "" implies submitted) and (outcome == "conflict" implies answer != requested)
  run inquiryTest = init.then(submit).then(submit).then(otherReply).then(adminReply("確認しました"))
  run retryTest = inquiryTest.then(adminReply("確認しました")).then(adminReply("別の回答"))
    .expect(answer == "確認しました" and outcome == "conflict")
}
