/// 並列承認と合流
/// 条件で追加される並列の担当と必須の担当が審査を終えるまで最終段階を開かない。
module approvalflow {
  var required: bool
  var first: bool
  var second: bool
  var finished: bool
  var node: int
  action init = all { required' = true, first' = false, second' = false, finished' = false, node' = -1 }
  action submit(extra: bool): bool = all { required' = extra, first' = false, second' = false, finished' = false, node' = -1 }
  action approve(i: int): bool = all {
    required' = required, node' = i,
    first' = (first or i == 0), second' = (second or (i == 1 and required)),
    finished' = (finished or (i == 2 and first and (second or not(required))))
  }
  action step = any { submit(true), submit(false), approve(0), approve(1), approve(2) }
  /// 必須の並列段階と条件に合う追加段階の承認を得た場合に限って完了する。
  val safe = (finished implies (first and (not(required) or second))) and (second implies required)
  run joinTest = init.then(submit(true)).then(approve(1)).then(approve(2)).then(approve(0)).then(approve(2))
  run skipTest = init.then(submit(false)).then(approve(1)).then(approve(2)).then(approve(0)).then(approve(2))
}
