module provider_inquiries {
  pure val columns = [
    "id|VARCHAR(32)|required",
    "requester|VARCHAR(180)|required",
    "asset_id|VARCHAR(32)|required",
    "owner|VARCHAR(64)|required",
    "asset_name|VARCHAR(120)|required",
    "title|VARCHAR(120)|required",
    "question|TEXT|required",
    "assignee|VARCHAR(180)|nullable",
    "answer|TEXT|nullable",
    "at|DATETIME|required",
    "answered_at|DATETIME|nullable",
    "confirmed|BOOLEAN|required",
    "revision|INTEGER|required"
  ]
  pure val secondaryIndexes = [["requester", "at", "id"], ["assignee", "at", "id"], ["asset_id", "owner"], ["at", "id"]]
  pure val primaryKey = ["id"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R", "U")
  pure val createdAt = 27
  pure val additions: List[(int, str)] = []
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var shared: bool
  var assigned: bool
  var ownerActive: bool
  var answered: bool
  var confirmed: bool
  action state(consent: bool, assignedNow: bool, active: bool, replied: bool, closed: bool): bool = all {
    shared' = consent, assigned' = assignedNow, ownerActive' = active, answered' = replied, confirmed' = closed,
  }
  action initialize = all { shared' = false, assigned' = false, ownerActive' = true, answered' = false, confirmed' = false }
  action send = all { not(shared), state(true, false, ownerActive, false, false) }
  action allocate = all { shared, ownerActive, not(answered), state(true, true, true, false, false) }
  action remove = state(shared, false, ownerActive, answered, confirmed)
  action retire = state(shared, false, false, answered, confirmed)
  action reply = all { shared, assigned, ownerActive, not(answered), state(true, true, true, true, false) }
  action confirm = all { shared, answered, state(true, assigned, ownerActive, true, true) }
  action operate = any { send, allocate, remove, retire, reply, confirm }
  val valid = (assigned implies (shared and ownerActive)) and (answered implies shared) and (confirmed implies answered)
  action init = all { initialize, ddl::init }
  action step = all { operate, ddl::step }
  val safe = valid and ddl::safe
  run lifecycleTest = initialize.then(send).then(allocate).then(reply).then(remove).then(confirm)
    .expect(shared and not(assigned) and confirmed)
}
