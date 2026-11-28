module portal_member_profiles {
  pure val columns = [
    "subject|VARCHAR(180)|required",
    "full_name|VARCHAR(120)|nullable",
    "display_name|VARCHAR(80)|nullable",
    "email|VARCHAR(320)|nullable",
    "email_synced_at|DATETIME|nullable",
    "revision|INTEGER|required"
  ]
  pure val primaryKey = ["subject"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R", "U")
  pure val createdAt = 11
  pure val additions: List[(int, str)] = []
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var name: bool
  var email: bool
  var synced: bool
  var forgotten: bool
  action begin = all { name' = false, email' = false, synced' = false, forgotten' = false }
  action sync(hasEmail: bool): bool = all { not(forgotten), name' = name, email' = hasEmail,
                                           synced' = true, forgotten' = false }
  action edit = all { not(forgotten), name' = true, email' = email, synced' = synced, forgotten' = false }
  action forget = all { name' = false, email' = false, synced' = false, forgotten' = true }
  action operate = any { sync(true), sync(false), edit, forget }
  /// メールを同期すると確認時刻を保持し、アカウント削除では名前、メール、確認時刻をまとめて消去する。
  val valid = (email implies synced) and (forgotten implies not(name or email or synced))

  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(sync(true)).then(edit).expect(email and synced and name)
    .then(forget).expect(forgotten and not(email or synced or name))
}
