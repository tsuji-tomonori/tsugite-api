/// 問い合わせの任意件名
/// 任意件名を本文と独立して確定し、再送・回答で改変しない。
module inquirytitle {
  var operation: str
  var oldCount: int
  var newCount: int
  var title: str
  var answer: str
  var outcome: str

  action record(op: str, prior: int, active: int, subject: str, reply: str, code: str): bool = all {
    operation' = op, oldCount' = prior, newCount' = active, title' = subject, answer' = reply, outcome' = code,
  }
  action init = all { operation' = "init", oldCount' = 0, newCount' = 0, title' = "", answer' = "", outcome' = "idle" }
  action oldInput = record("oldMissing", 1, newCount, title, answer, "created")
  action oldEmpty = all { oldCount == 1, record("oldEmpty", 1, newCount, title, answer, "created") }
  action named(input: str): bool = all {
    newCount == 0 or input == title,
    record("send", oldCount, 1, input, answer, "created"),
  }
  action different = all { newCount == 1, title != "別の件名",
    record("different", oldCount, newCount, title, answer, "conflict") }
  action invalid(kind: str): bool = record(kind, oldCount, newCount, title, answer, "invalid")
  action foreign = all { newCount == 1,
    record("foreign", oldCount, newCount, title, answer, "absent") }
  action foreignResend = all { newCount == 1,
    record("foreignResend", oldCount, newCount, title, answer, "conflict") }
  action reply = all { newCount == 1,
    record("reply", oldCount, newCount, title, "確認した回答", "allowed") }
  action step = any {
    oldInput, oldEmpty, named("合成の件名"), different, invalid("invalidLength"),
    invalid("invalidControl"), foreign, foreignResend, reply,
  }
  /// 同一受付の件名は変更されず、本人以外に開示しない。
  val safe = (newCount == 1 implies title == "合成の件名")
    and (answer != "" implies newCount == 1)
    and (oldCount >= 0 and oldCount <= 1 and newCount >= 0 and newCount <= 1)

  run optionalTitleTest = init.then(oldInput).then(oldEmpty).then(invalid("invalidLength"))
    .then(invalid("invalidControl")).then(named("合成の件名")).then(named("合成の件名"))
    .then(different).then(foreignResend).then(foreign).then(reply).then(foreign)
    .expect(safe and oldCount == 1 and newCount == 1 and answer == "確認した回答")
}
