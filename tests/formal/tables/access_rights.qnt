module access_rights {
  pure val columns = [
    "id|VARCHAR(140)|required",
    "asset_id|VARCHAR(32)|required",
    "project|VARCHAR(64)|required",
    "environment|VARCHAR(16)|required",
    "applicant|VARCHAR(180)|nullable",
    "subject|VARCHAR(180)|nullable",
    "decision_note|TEXT|nullable",
    "submission|TEXT|nullable",
    "stage|VARCHAR(80)|nullable",
    "reason|TEXT|required",
    "status|VARCHAR(16)|required",
    "revision|INTEGER|required",
    "approval_basis|VARCHAR(16)|nullable",
    "approval_request_id|VARCHAR(64)|nullable",
    "approval_revision|INTEGER|nullable"
  ]
  pure val secondaryIndexes = [["project", "status"], ["asset_id", "status"], ["status", "asset_id"]]
  pure val primaryKey = ["id"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R", "U", "D")
  pure val createdAt = 1
  pure val additions: List[(int, str)] = [
    (4, "applicant"),
    (4, "subject"),
    (4, "decision_note"),
    (6, "submission"),
    (6, "stage"),
    (23, "approval_basis"),
    (23, "approval_request_id"),
    (23, "approval_revision")
  ]
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var status: str
  var remaining: int
  var forwarded: bool
  action record(s: str, stages: int, allowed: bool): bool =
    all { status' = s, remaining' = stages, forwarded' = allowed }
  action begin = all { status' = "absent", remaining' = 0, forwarded' = false }
  action apply(stages: int): bool = all {
    not(Set("pending", "approved").contains(status)),
    record(if (stages == 0) "approved" else "pending", stages, false)
  }
  action approve = all { status == "pending",
    record(if (remaining == 1) "approved" else "pending", remaining - 1, false) }
  action decide(s: str): bool = all { status == "pending", record(s, 0, false) }
  action revoke = all { status == "approved", record("revoked", 0, false) }
  action readGrant = record(status, remaining, status == "approved")
  action operate = any { apply(0), apply(1), apply(2), approve, decide("rejected"),
                          decide("withdrawn"), revoke, readGrant }
  /// 多段階の審査中は残りの段階があり、承認済みの利用権だけで呼び出せる。
  val valid = all {
    Set("absent", "pending", "approved", "withdrawn", "rejected", "revoked").contains(status),
    remaining >= 0,
    (status == "pending") == (remaining > 0),
    forwarded implies status == "approved"
  }

  action init = all { begin, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe

  run lifecycleTest = begin.then(apply(2)).then(approve).expect(status == "pending")
    .then(approve).then(readGrant).expect(forwarded).then(revoke).then(readGrant).expect(not(forwarded))
}
