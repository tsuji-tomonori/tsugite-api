module alembic_version {
  pure val columns = [
    "version_num|VARCHAR(32)|required"
  ]
  pure val primaryKey = ["version_num"]
  pure val uniqueKeys: Set[List[str]] = Set()
  pure val crud: Set[str] = Set()
  pure val createdAt = 0
  pure val additions: List[(int, str)] = []
  pure val backfilled: Set[str] = Set()

  pure val latest = 29
  var currentRev: int
  var versions: Set[int]
  action init = all { currentRev' = 0, versions' = Set() }
  action advance = all { currentRev < latest, currentRev' = currentRev + 1,
                         versions' = versions.exclude(Set(currentRev)).union(Set(currentRev + 1)) }
  action revert = all { currentRev > 0, currentRev' = currentRev - 1,
    versions' = if (currentRev == 1) versions.exclude(Set(currentRev))
                else versions.exclude(Set(currentRev)).union(Set(currentRev - 1)) }
  action inspect = all { currentRev' = currentRev, versions' = versions }
  action step = any { advance, revert, inspect }
  /// 分岐のない移行履歴では先端の版だけを保存し、baseまで戻すと版の行が消える。
  val safe = if (currentRev == 0) versions == Set() else versions == Set(currentRev)

  run latestTest = init.then(latest.reps(i => advance)).expect(versions == Set(latest))
    .then(revert).expect(versions == Set(latest - 1))
  run lifecycleTest = init.then(advance).then(advance).expect(versions == Set(2))
    .then(revert).expect(versions == Set(1)).then(revert).expect(versions == Set())
}
