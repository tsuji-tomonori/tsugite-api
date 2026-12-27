module directory_tree {
  pure val columns = [
    "id|VARCHAR(12)|required",
    "units|TEXT|required",
    "revision|INTEGER|required"
  ]
  pure val primaryKey = ["id"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud = Set("C", "R", "U")
  pure val createdAt = 4
  pure val additions: List[(int, str)] = []
  pure val backfilled: Set[str] = Set()
  import migration(created = createdAt, additions = additions, backfill = backfilled) as ddl from "./lib/migration"

  var activeUnits: Set[str]
  var retiredTo: Set[(str, str)]
  action begin = all { activeUnits' = Set("a", "b", "c"), retiredTo' = Set() }
  action transfer(source: str, target: str): bool = all {
    activeUnits.contains(source), activeUnits.contains(target), source != target,
    activeUnits' = activeUnits.exclude(Set(source)),
    retiredTo' = retiredTo.map(row => (row._1, if (row._2 == source) target else row._2))
                          .union(Set((source, target)))
  }
  action lookup = all { activeUnits' = activeUnits, retiredTo' = retiredTo }
  action operate = {
    nondet source = Set("a", "b", "c").oneOf()
    nondet target = Set("a", "b", "c").oneOf()
    any { transfer(source, target), lookup }
  }
  /// 移管の連鎖を解消し、廃止済みの各識別子は有効な最終移管先を一つだけ指す。
  val valid = retiredTo.map(row => row._1).size() == retiredTo.size() and
    retiredTo.forall(row => not(activeUnits.contains(row._1)) and activeUnits.contains(row._2))

  // 同じ表の別の業務キー admin_roles。未作成と JSON の null は外部名簿を参照する。
  var source: str
  var saved: Set[str]
  var deleted: Set[str]
  var expected: Set[str]
  var revisionChanged: bool
  var audited: bool
  pure val external = Set("first")
  val active = (if (source == "saved") saved else external).exclude(deleted)
  action resetRoles = all {
    source' = "absent", saved' = Set(), deleted' = Set(), expected' = external,
    revisionChanged' = false, audited' = false
  }
  action role(by: str, who: str, op: str): bool = {
    val removing = op == "delete"
    val proposed = if (op == "grant") active.union(Set(who)) else active.exclude(Set(who))
    val write = active.contains(by) and not(deleted.contains(who)) and
      (if (removing) who != by else proposed != active) and proposed.size() > 0
    val externalOnly = removing and source != "saved"
    all {
      source' = if (not(write)) source else if (externalOnly) "null" else "saved",
      saved' = if (write and not(externalOnly)) proposed else saved,
      deleted' = if (write and removing) deleted.union(Set(who)) else deleted,
      expected' = if (write) proposed else active,
      revisionChanged' = write,
      audited' = write
    }
  }
  action rosterStep = {
    nondet by = Set("first", "second").oneOf()
    nondet who = Set("first", "second").oneOf()
    nondet op = Set("grant", "revoke", "delete").oneOf()
    role(by, who, op)
  }
  /// 名簿の継承・権限変更・ユーザー削除後も有効管理者を残し、削除済みの人を復活させない。
  val rosterSafe = active == expected and active.size() > 0 and
    saved.intersect(deleted).size() == 0 and (revisionChanged == audited)
  action init = all { begin, resetRoles, ddl::init }
  action step = all { operate, rosterStep, ddl::step }
  val safe = valid and rosterSafe and ddl::safe

  run rosterTest = resetRoles.then(role("first", "first", "revoke"))
    .expect(active == Set("first") and not(audited))
    .then(role("first", "second", "grant")).then(role("second", "first", "delete"))
    .then(role("second", "first", "grant")).expect(saved == Set("second") and not(audited))
  run inheritTest = resetRoles.then(role("first", "second", "delete"))
    .expect(source == "null" and active == external and audited)

  run lifecycleTest = begin.then(transfer("a", "b")).then(transfer("b", "c"))
    .expect(activeUnits == Set("c") and retiredTo == Set(("a", "c"), ("b", "c")))
}
