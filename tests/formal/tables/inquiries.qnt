module inquiries {
  pure val columns = [
    "id|VARCHAR(32)|required",
    "subject|VARCHAR(180)|required",
    "question|TEXT|required",
    "answer|TEXT|nullable",
    "at|DATETIME|required",
    "answered_at|DATETIME|nullable",
    "awaiting_confirmation|BOOLEAN|nullable",
    "revision|INTEGER|required",
    "title|VARCHAR(120)|nullable"
  ]
  pure val secondaryIndexes = [["subject", "awaiting_confirmation"], ["answered_at", "id"]]
  pure val primaryKey = ["id"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R", "U")
  pure val createdAt = 7
  pure val additions: List[(int, str)] = [(17, "awaiting_confirmation"), (26, "title")]
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var submitted: bool
  var answer: str
  var answeredAt: int
  var previousAnswer: str
  var title: str
  var previousTitle: str
  var wasSubmitted: bool
  action begin = all { submitted' = false, answer' = "", answeredAt' = 0, previousAnswer' = "",
                        title' = "", previousTitle' = "", wasSubmitted' = false }
  action submit(candidate: str): bool = all {
    submitted' = true, answer' = answer, answeredAt' = answeredAt, previousAnswer' = answer,
    title' = if (submitted) title else candidate, previousTitle' = title, wasSubmitted' = submitted,
  }
  action reply(text: str, stamp: int): bool = all {
    submitted, submitted' = true, previousAnswer' = answer,
    title' = title, previousTitle' = title, wasSubmitted' = submitted,
    answer' = if (answer == "") text else answer,
    answeredAt' = if (answer == "") stamp else answeredAt
  }
  action operate = any { submit(""), submit("件名"), submit("別件"), reply("first", 1), reply("different", 2) }
  /// 回答と回答日時を同時に記録し、同じ問い合わせへの再回答で既存の回答を上書きしない。
  val valid = ((answer == "") == (answeredAt == 0)) and
              (answer != "" implies submitted) and (previousAnswer != "" implies answer == previousAnswer) and
              (wasSubmitted implies title == previousTitle)

  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(submit("件名")).then(reply("first", 1))
    .then(submit("別件")).then(reply("different", 2))
    .expect(title == "件名" and answer == "first" and answeredAt == 1)
}
