/// 呼び出し時点の監査証跡
/// 公開版・利用承認の状態が変わっても、転送時に記録した一件の証跡は変えない。転送前の拒否には記録を補わない。
module invocationevidence {
  var release: int
  var basis: str
  var calls: Set[(int, int, int, str)]
  var previous: Set[(int, int, int, str)]
  var operation: str
  var request: int
  var responseCode: int

  action init = all {
    release' = 1, basis' = "manual", calls' = Set(), previous' = Set(),
    operation' = "none", request' = 0, responseCode' = 0,
  }

  action republish(number: int, approval: str): bool = all {
    release' = number, basis' = approval, calls' = calls, previous' = calls,
    operation' = "publish", request' = 0, responseCode' = 0,
  }

  action invoke(id: int, status: int): bool = all {
    release' = release, basis' = basis, previous' = calls,
    operation' = "invoke", request' = id, responseCode' = status,
    calls' = if (calls.exists(row => row._1 == id)) calls else
      if (status == 403) calls.union(Set((id, status, 0, "unrecorded")))
      else calls.union(Set((id, status, release, basis))),
  }

  action step = any {
    {
      nondet number = Set(1, 2).oneOf()
      nondet approval = Set("manual", "automatic").oneOf()
      republish(number, approval)
    },
    {
      nondet id = Set(1, 2, 3).oneOf()
      nondet status = Set(200, 403, 502).oneOf()
      invoke(id, status)
    }
  }

  /// 一度保存したリクエストの状態は再公開や再観測で変わらず、未転送の拒否は公開版・承認根拠を持たない。
  val safe = all {
    previous.subseteq(calls),
    calls.map(row => row._1).size() == calls.size(),
    calls.forall(row => (row._2 == 403) == (row._3 == 0 and row._4 == "unrecorded")),
    calls.forall(row => row._2 != 403 implies row._3 > 0 and Set("manual", "automatic").contains(row._4)),
  }

  run invocationEvidenceTest = init.then(invoke(1, 200))
    .then(republish(2, "automatic"))
    .then(invoke(2, 502))
    .then(invoke(3, 403))
    .expect(calls == Set((1, 200, 1, "manual"), (2, 502, 2, "automatic"), (3, 403, 0, "unrecorded")))
}
