/// 利用申請の指名審査
/// 指名された利用者から提供プロジェクトのリーダーへ進む審査を扱う。
module usagereview {
  type Stage = NamedPerson | ProjectLeader | Provider | Finished
  var stage: Stage
  var caller: Stage
  var outcome: str
  var approved: bool
  action init = all { stage' = NamedPerson, caller' = Finished, outcome' = "idle", approved' = false }
  action decide(by: Stage): bool = {
    val allowed = (stage == NamedPerson and by == NamedPerson) or (stage == ProjectLeader and by == ProjectLeader)
    all { caller' = by, outcome' = if (allowed) "allowed" else if (approved and by != NamedPerson) "conflict" else "forbidden",
          stage' = if (not(allowed)) stage else if (stage == NamedPerson) ProjectLeader else Finished,
          approved' = (approved or (allowed and stage == ProjectLeader)) }
  }
  action step = { nondet by = Set(Provider, NamedPerson, ProjectLeader).oneOf()
                  decide(by) }
  /// 利用申請が承認済みであるのは、未完了の審査段階が残っていないときに限る。
  val safe = approved == (stage == Finished)
  run orderedTest = init.then(decide(Provider)).then(decide(ProjectLeader))
    .then(decide(NamedPerson)).then(decide(NamedPerson)).then(decide(ProjectLeader)).then(decide(Provider)).then(decide(NamedPerson))
}
