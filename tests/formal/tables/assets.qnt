module assets {
  pure val columns = [
    "id|VARCHAR(32)|required",
    "owner|VARCHAR(64)|required",
    "name|VARCHAR(120)|required",
    "summary|TEXT|required",
    "tags|TEXT|nullable",
    "auto_classified|BOOLEAN|nullable",
    "base_path|VARCHAR(300)|nullable",
    "spec|TEXT|required",
    "offers|TEXT|nullable",
    "release_note|TEXT|nullable",
    "publication_request|TEXT|nullable",
    "responsible|VARCHAR(180)|nullable",
    "targets|TEXT|required",
    "policy|TEXT|nullable",
    "removed_at|DATETIME|nullable",
    "published|BOOLEAN|required",
    "suspended|BOOLEAN|nullable",
    "version_root|VARCHAR(32)|nullable",
    "retirements|TEXT|nullable",
    "revision|INTEGER|required"
  ]
  pure val secondaryIndexes = [["published", "removed_at"]]
  pure val primaryKey = ["id"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R", "U")
  pure val createdAt = 1
  pure val additions: List[(int, str)] = [
    (2, "base_path"),
    (3, "removed_at"),
    (4, "policy"),
    (6, "offers"),
    (6, "release_note"),
    (9, "suspended"),
    (13, "publication_request"),
    (13, "responsible"),
    (14, "tags"),
    (16, "auto_classified"),
    (21, "version_root"),
    (21, "retirements")
  ]
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var present: bool
  var published: bool
  var removed: bool
  var visible: bool
  action begin = all { present' = false, published' = false, removed' = false, visible' = false }
  action register = all { not(present), present' = true, published' = false, removed' = false, visible' = false }
  action edit(listed: bool, deleted: bool): bool = all {
    present, not(removed), present' = true, published' = (listed and not(deleted)),
    removed' = deleted, visible' = false
  }
  action query = all { present' = present, published' = published, removed' = removed,
                       visible' = (present and published and not(removed)) }
  action operate = any { register, edit(true, false), edit(false, false), edit(false, true), query }
  /// 削除は論理削除とし、行を保持しつつ掲載とカタログへの表示を停止する。
  val valid = (removed implies (present and not(published))) and (visible implies (published and not(removed)))

  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(register).then(edit(true, false)).then(query).expect(visible)
    .then(edit(false, true)).then(query).expect(present and removed and not(visible))
}
