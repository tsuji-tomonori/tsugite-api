/// 実行時の公開仕様バージョン
/// 実際の転送に選ばれた公開仕様の版を、当時の監査投影だけに保持する。
module invocationspec {
  var spec: str
  var recorded: Set[(int, int, str)]
  var prior: Set[(int, int, str)]
  var operation: str
  var id: int
  var status: int
  var visibleVersion: str

  action init = all {
    spec' = "1.0", recorded' = Set(), prior' = Set(),
    operation' = "none", id' = 0, status' = 0, visibleVersion' = "",
  }
  action replaceVersion(nextVersion: str): bool = all {
    spec' = nextVersion, recorded' = recorded, prior' = recorded,
    operation' = "publish", id' = 0, status' = 0, visibleVersion' = "",
  }
  action call(kind: str, target: int, code: int): bool = all {
    spec' = spec, prior' = recorded,
    operation' = kind, id' = target, status' = code, visibleVersion' = "",
    recorded' = if (recorded.exists(row => row._1 == target)) recorded else
      recorded.union(Set((target, code, if (kind == "legacy" or code == 403) "" else spec))),
  }
  action inspect(target: int, auditor: bool): bool = all {
    spec' = spec, prior' = recorded, recorded' = recorded, id' = target, status' = 0,
    operation' = if (auditor) "audit" else "personal",
    visibleVersion' = if (auditor and recorded.exists(row => row._1 == target))
      recorded.fold("", (value, row) => if (row._1 == target) row._3 else value) else "",
  }
  action step = any {
    replaceVersion("2.0"),
    {
      nondet target = Set(1, 2, 3, 4).oneOf()
      nondet code = Set(200, 403, 502).oneOf()
      any { call("invoke", target, code), call("legacy", target, 200),
        inspect(target, true), inspect(target, false) }
    },
  }
  /// 既存の確定記録は変更せず、転送前の拒否と本人画面への監査情報を区別する。
  val safe = all {
    prior.subseteq(recorded),
    recorded.map(row => row._1).size() == recorded.size(),
    recorded.forall(row => row._2 == 403 implies row._3 == ""),
    operation == "personal" implies visibleVersion == "",
  }
  run specHistoryTest = init.then(call("legacy", 1, 200)).then(call("invoke", 2, 200))
    .then(replaceVersion("2.0")).then(call("invoke", 3, 502)).then(call("invoke", 4, 403))
    .then(inspect(2, false)).expect(visibleVersion == "")
    .then(inspect(2, true)).expect(visibleVersion == "1.0")
}
