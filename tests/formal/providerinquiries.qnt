/// 提供元宛て受付の明示共有と割当範囲
/// 依頼者の明示共有と担当者の割当・解除による問い合わせ閲覧範囲を扱う。
module providerinquiries {
  var operation: str
  var shared: bool
  var assigned: bool
  var viewer: str
  var outcome: str

  action seen(op: str, sent: bool, held: bool, reader: str, code: str): bool = all {
    operation' = op, shared' = sent, assigned' = held, viewer' = reader, outcome' = code,
  }
  action init = all { operation' = "init", shared' = false, assigned' = false, viewer' = "", outcome' = "idle" }
  action send(consent: bool): bool = all {
    not(shared),
    seen("submit", consent, false, "", if (consent) "created" else "invalid"),
  }
  action allocate(value: bool): bool = all {
    shared,
    seen(if (value) "allocate" else "revoke", true, value, "", "allowed"),
  }
  action read(reader: str): bool =
    seen("read", shared, assigned, reader, if (shared and assigned and reader == "assignee") "allowed" else "absent")
  action step = any { send(false), send(true), allocate(true), allocate(false), read("assignee"), read("other") }
  /// 明示共有と有効な割当がある担当者だけが閲覧できる。
  val safe = (assigned implies shared)
    and ((operation == "read" and outcome == "allowed") implies (shared and assigned and viewer == "assignee"))
  run assignmentTest = init.then(send(false)).then(send(true)).then(allocate(true))
    .then(read("other")).then(read("assignee")).then(allocate(false)).then(read("assignee"))
    .expect(safe and outcome == "absent")
}
