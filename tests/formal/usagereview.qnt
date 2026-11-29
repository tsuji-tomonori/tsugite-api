/// 利用申請の指名審査
/// 指名された利用者から提供プロジェクトのリーダーへ進む審査を扱う。
module usagereview {
  var stage: str
  var caller: str
  var outcome: str
  var approved: bool
  action init = all { stage' = "person/admin", caller' = "", outcome' = "idle", approved' = false }
  action decide(by: str): bool = {
    val allowed = stage == by and not(approved)
    all { caller' = by, outcome' = if (allowed) "allowed" else if (approved and by != "person/admin") "conflict" else "forbidden",
          stage' = if (not(allowed)) stage else if (stage == "person/admin") "project_leader" else "",
          approved' = (approved or (allowed and stage == "project_leader")) }
  }
  action step = { nondet by = Set("provider", "person/admin", "project_leader").oneOf()
                  decide(by) }
  /// 利用申請が承認済みであるのは、未完了の審査段階が残っていないときに限る。
  val safe = approved == (stage == "")
  run orderedTest = init.then(decide("provider")).then(decide("project_leader"))
    .then(decide("person/admin")).then(decide("person/admin")).then(decide("project_leader")).then(decide("provider"))
}
