module notices {
  pure val columns = [
    "id|VARCHAR(32)|required",
    "at|DATETIME|required",
    "sender|VARCHAR(180)|required",
    "project|VARCHAR(64)|required",
    "asset_id|VARCHAR(32)|required",
    "title|VARCHAR(160)|required",
    "body|TEXT|required"
  ]
  pure val secondaryIndexes = [["project"], ["sender"]]
  pure val primaryKey = ["id"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R")
  pure val createdAt = 3
  pure val additions: List[(int, str)] = []
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var messages: Set[(int, str)]
  var previous: Set[(int, str)]
  var inbox: Set[int]
  var reader: str
  action begin = all { messages' = Set(), previous' = Set(), inbox' = Set(), reader' = "" }
  action send(id: int, recipient: str): bool = all {
    previous' = messages, messages' = if (messages.exists(row => row._1 == id)) messages
      else messages.union(Set((id, recipient))), inbox' = Set(), reader' = ""
  }
  action receive(who: str): bool = all { previous' = messages, messages' = messages, reader' = who,
    inbox' = messages.filter(row => row._2 == "*" or row._2 == who).map(row => row._1) }
  action operate = {
    nondet id = Set(1, 2).oneOf()
    nondet who = Set("a", "b").oneOf()
    any { send(id, who), send(id, "*"), receive(who) }
  }
  /// 配信内容を保持し、送信者以外の受信箱には全体通知とその宛先に届いた通知だけが並ぶ。
  val valid = previous.subseteq(messages) and messages.map(row => row._1).size() == messages.size() and
    inbox.forall(id => messages.contains((id, "*")) or messages.contains((id, reader)))

  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(send(1, "a")).then(send(2, "*")).then(receive("b")).expect(inbox == Set(2))
    .then(receive("a")).expect(inbox == Set(1, 2))
}
