module portal_members {
  pure val columns = [
    "subject|VARCHAR(180)|required",
    "username|VARCHAR(180)|required",
    "project|VARCHAR(64)|required",
    "role|VARCHAR(16)|required",
    "deleted|BOOLEAN|required"
  ]
  pure val secondaryIndexes = [["username"]]
  pure val primaryKey = ["subject"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R", "U")
  pure val createdAt = 3
  pure val additions: List[(int, str)] = []
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var registered: bool
  var deleted: bool
  var allowed: bool
  var wasDeleted: bool
  action begin = all { registered' = false, deleted' = false, allowed' = false, wasDeleted' = false }
  action invite = all { not(registered), registered' = true, deleted' = false,
                        allowed' = false, wasDeleted' = deleted }
  action remove = all { registered' = true, deleted' = true, allowed' = false, wasDeleted' = deleted }
  action login = all { registered' = registered, deleted' = deleted, allowed' = not(deleted),
                       wasDeleted' = deleted }
  action operate = any { invite, remove, login }
  /// 削除済みの利用者は行を保持し、再度の認証でもアクセスを再開しない。
  val valid = (wasDeleted implies deleted) and (deleted implies (registered and not(allowed)))

  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(invite).then(login).expect(allowed)
    .then(remove).then(login).expect(registered and deleted and not(allowed))
}
