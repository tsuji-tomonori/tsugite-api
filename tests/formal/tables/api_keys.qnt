module api_keys {
  pure val columns = [
    "id|VARCHAR(32)|required",
    "mode|VARCHAR(10)|nullable",
    "config|TEXT|nullable",
    "created|INTEGER|nullable",
    "digest|VARCHAR(64)|required",
    "project|VARCHAR(64)|required",
    "creator|VARCHAR(180)|required",
    "name|VARCHAR(120)|required",
    "kind|VARCHAR(12)|required",
    "scopes|TEXT|required",
    "revoked|BOOLEAN|required",
    "revision|INTEGER|required"
  ]
  pure val primaryKey = ["id"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R", "U")
  pure val createdAt = 4
  pure val additions: List[(int, str)] = [(5, "mode"), (5, "config"), (5, "created")]
  pure val backfilled: Set[str] = Set("created")
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var issued: bool
  var revoked: bool
  var mode: str
  var kind: str
  var token: bool
  action begin = all { issued' = false, revoked' = false, mode' = "", kind' = "", token' = false }
  action issue(m: str, k: str): bool = all {
    not(issued), m != "system" or k == "shared",
    issued' = true, revoked' = false, mode' = m, kind' = k, token' = false
  }
  action useKey(cancel: bool): bool = all {
    issued' = issued, mode' = mode, kind' = kind, revoked' = (revoked or (issued and cancel)),
    token' = (issued and not(revoked) and not(cancel))
  }
  action operate = {
    nondet m = Set("bearer", "system", "app").oneOf()
    nondet k = Set("shared", "personal").oneOf()
    any { issue(m, k), useKey(true), useKey(false) }
  }
  /// システム用認証情報は共有に限り、未発行または失効済みの認証情報からトークンは発行できない。
  val valid = (mode == "system" implies kind == "shared") and (token implies (issued and not(revoked)))

  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(issue("system", "shared")).then(useKey(false)).expect(token)
    .then(useKey(true)).then(useKey(false)).expect(revoked and not(token))
}
