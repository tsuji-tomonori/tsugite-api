/// タスクボードの審査履歴
/// 本人の手動審査、他者の審査、自動承認、審査以外の操作を区別する。
module task_reviews {
  var recorded: Set[(str, str)]
  var reader: str
  var visible: Set[(str, str)]
  pure val actors = Set("alice", "bob")
  pure val kinds = Set("approve", "auto", "notify")
  pure def key(actor, kind) = (actor, kind)
  action init = all { recorded' = Set(), reader' = "alice", visible' = Set() }
  action record(actor, kind) = all {
    recorded' = recorded.union(Set(key(actor, kind))), reader' = reader,
    visible' = if (actor == reader and kind == "approve") visible.union(Set(key(actor, kind))) else visible
  }
  action view(actor) = all { recorded' = recorded, reader' = actor,
    visible' = recorded.intersect(Set(key(actor, "approve"))) }
  action step = any {
    nondet a = actors.oneOf()
    nondet k = kinds.oneOf()
    record(a, k),
    nondet a = actors.oneOf()
    view(a)
  }
  /// 操作者を切り替えても、完了欄に含む履歴は本人の手動審査だけである。
  val safe = visible == recorded.intersect(Set(key(reader, "approve")))
  run personalReviewsTest = init.then(record("alice","approve")).then(record("bob","auto"))
    .then(record("bob","notify")).then(view("bob")).then(record("bob","approve")).then(view("alice"))
}
