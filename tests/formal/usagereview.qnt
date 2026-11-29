/// 利用申請の指名審査
/// 指名された利用者から提供プロジェクトのリーダーへ進む審査を扱う。
module usagereview {
  type Stage = NamedPerson | ProjectLeader | Finished
  var stage: Stage
  var caller: str
  var outcome: str
  var approved: bool
  action init = all { stage' = NamedPerson, caller' = "", outcome' = "idle", approved' = false }
  action decide(by: str): bool = {
    val allowed = (stage == NamedPerson and by == "person/admin") or (stage == ProjectLeader and by == "project_leader")
    all { caller' = by, outcome' = if (allowed) "allowed" else if (approved and by != "person/admin") "conflict" else "forbidden",
          stage' = if (not(allowed)) stage else if (stage == NamedPerson) ProjectLeader else Finished,
          approved' = (approved or (allowed and stage == ProjectLeader)) }
  }
  action step = { nondet by = Set("provider", "person/admin", "project_leader").oneOf()
                  decide(by) }
  /// 利用申請が承認済みであるのは、未完了の審査段階が残っていないときに限る。
  val safe = approved == (stage == Finished)
  run orderedTest = init.then(decide("provider")).then(decide("project_leader"))
    .then(decide("person/admin")).then(decide("person/admin")).then(decide("project_leader")).then(decide("provider")).then(decide("person/admin"))
}
