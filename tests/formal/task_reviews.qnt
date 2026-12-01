/// タスクボードの審査履歴
/// 本人の手動審査と他者・自動の履歴を区別し、二つのタブで同じ公開申請を判断する。
module task_reviews {
  var recorded: Set[(str, str)]
  var reader: str
  var visible: Set[(str, str)]
  var published: bool
  var audits: int
  var seen: int -> int
  var operation: str
  var tab: int
  var status: int
  pure val actors = Set("alice", "bob")
  pure val kinds = Set("approve", "auto", "notify", "step.approve")
  pure def key(actor, kind) = (actor, kind)
  pure def personal(rows, actor) = rows.intersect(Set(key(actor, "approve"), key(actor, "step.approve"), key(actor, "publication")))
  action board(op, i, code, saved, count, versions) = all {
    operation' = op, tab' = i, status' = code, published' = saved, audits' = count, seen' = versions
  }
  action init = all { recorded' = Set(), reader' = "alice", visible' = Set(),
    operation' = "init", tab' = 0, status' = 0, published' = false, audits' = 0, seen' = Map(0 -> -1, 1 -> -1) }
  action record(actor, kind) = all {
    val rows = recorded.union(Set(key(actor, kind)))
    all { recorded' = rows, reader' = reader, visible' = personal(rows, reader),
      board("record", tab, 0, published, audits, seen) }
  }
  action view(actor) = all { recorded' = recorded, reader' = actor,
    visible' = personal(recorded, actor), board("view", tab, 0, published, audits, seen) }
  action openCard(i) = all { not(published), recorded' = recorded, reader' = reader, visible' = visible,
    board("open", i, 200, published, audits, seen.set(i, audits)) }
  action decide(i, auditFails) = {
    val fresh = seen.get(i) == audits and not(published)
    val save = fresh and not(auditFails)
    val rows = if (save) recorded.union(Set(key("bob", "publication"))) else recorded
    all { seen.get(i) >= 0, recorded' = rows, reader' = reader, visible' = personal(rows, reader),
      board(if (auditFails) "fail" else "decide", i, if (save) 200 else 409,
        published or save, if (save) audits + 1 else audits, seen) }
  }
  action step = any {
    nondet a = actors.oneOf()
    nondet k = kinds.oneOf()
    any { record(a, k), view(a) },
    nondet i = Set(0,1).oneOf()
    any { openCard(i), decide(i, true), decide(i, false) }
  }
  /// 公開状態・本人の判断履歴・監査件数が一致し、競合・ロールバック・再送で履歴は増えない。
  val safe = visible == personal(recorded, reader) and audits == (if (published) 1 else 0)
    and published == recorded.contains(key("bob", "publication"))
  run personalReviewsTest = init.then(record("alice","approve")).then(record("bob","auto"))
    .then(record("bob","notify")).then(view("bob")).then(record("bob","approve")).then(view("alice"))
  run intermediateTest = init.then(record("alice","step.approve")).then(record("alice","approve"))
    .expect(visible == Set(key("alice","step.approve"), key("alice","approve")))
  run concurrentTabsTest = init.then(openCard(0)).then(openCard(1)).then(decide(0,true))
    .expect(status == 409 and not(published) and audits == 0).then(decide(0,false))
    .then(decide(1,false)).expect(status == 409).then(decide(0,false)).then(view("bob"))
    .expect(published and audits == 1 and visible == Set(key("bob","publication")))
}
