/// 商品の公開・変更・削除
/// 管理者だけを承認段階に設定した商品の公開申請、掲載状態、環境別の利用権を扱い、文言変更と構造変更を区別する。
module products {
  var pendingReview: bool
  var listed: bool
  var removed: bool
  var status: str
  var operation: str
  action result(op: str, visible: bool, gone: bool, right: str): bool = all {
    pendingReview' = op == "submitPublication", operation' = op, listed' = visible, removed' = gone, status' = right
  }
  action init = all { pendingReview' = false, listed' = false, operation' = "init", removed' = false, status' = "absent" }
  action submitPublication = all { not(removed), not(listed), not(pendingReview), result("submitPublication", false, false, status) }
  action publish = all { pendingReview, result("publish", true, false, status) }
  action apply = all { listed, status == "absent", result("apply", true, false, "pending") }
  action approve = all { status == "pending", result("approve", listed, false, "approved") }
  action unpublish = all { listed, result("unpublish", false, false, status) }
  action rename = all { not(removed), result("rename", listed, false, status) }
  val closed = if (status == "approved") "revoked" else if (status == "pending") "rejected" else status
  action structural = all { not(removed), result("structure", false, false, closed) }
  action remove = all { not(removed), result("delete", false, true, closed) }
  action step = any { submitPublication, publish, apply, approve, unpublish, rename, structural, remove, all { removed, result("deleted", false, true, closed) } }
  /// 構造変更の直後は掲載されない。削除済みの商品は掲載されず、承認待ちの申請も承認済みの利用権も残らない。
  val safe = (removed implies (not(listed) and not(Set("pending","approved").contains(status)))) and
    (operation != "structure" or not(listed)) and (pendingReview implies not(listed) and not(removed))
  run editTest = init.then(submitPublication).then(rename).then(submitPublication).then(publish).then(apply).then(approve).then(rename).then(structural)
  run pendingEditTest = init.then(submitPublication).then(publish).then(apply).then(structural)
  run deleteTest = init.then(submitPublication).then(publish).then(apply).then(approve).then(remove)
}
