/// 並列承認と合流
/// 公開・利用申請で、担当者と同じ所属の申請者、並列段階、条件による省略と合流を扱う。
module approvalflow {
  var required: bool
  var first: bool
  var second: bool
  var finished: bool
  var node: int
  var applicant: bool
  var outcome: str
  pure def available(extra: bool, a: bool, b: bool, done: bool): Set[int] =
    (if (a) Set() else Set(0))
      .union(if (extra and not(b)) Set(1) else Set())
      .union(if (a and (b or not(extra)) and not(done)) Set(2) else Set())
  action submit(extra: bool): bool = all { required' = extra, first' = false, second' = false,
    finished' = false, node' = -1, applicant' = false, outcome' = "idle" }
  action init = all { required' = true, first' = false, second' = false, finished' = false,
    node' = -1, applicant' = false, outcome' = "idle" }
  action approve(i: int, self: bool): bool = {
    val allowed = not(self) and available(required, first, second, finished).contains(i)
    all { not(finished), required' = required, node' = i, applicant' = self,
      outcome' = if (allowed) "allowed" else "forbidden",
      first' = (first or (allowed and i == 0)), second' = (second or (allowed and i == 1)),
      finished' = (finished or (allowed and i == 2)) }
  }
  action step = any { submit(true), submit(false),
    { nondet i = Set(0, 1, 2).oneOf(); nondet self = Bool.oneOf(); approve(i, self) } }
  /// 本人の判断は拒否し、必要な先行段階の全承認後にのみ完了する。
  val safe = (applicant implies outcome == "forbidden")
    and (finished implies (first and (not(required) or second))) and (second implies required)
  run joinTest = init.then(submit(true)).then(approve(1, true)).then(approve(1, false))
    .then(approve(1, false)).then(approve(2, false)).then(approve(0, false)).then(approve(2, false))
  run skipTest = init.then(submit(false)).then(approve(1, false)).then(approve(0, false)).then(approve(2, false))
  run firstThenJoinTest = init.then(submit(true)).then(approve(0, false)).then(approve(2, false))
    .then(approve(1, false)).then(approve(2, false))
}
