/// 商品の公開・変更・削除
/// 管理者だけを承認段階に設定した商品の公開申請、掲載状態、環境別の利用権を扱い、文言変更と構造変更を区別する。
module products {
  var pendingReview: bool
  var catalogListed: bool
  var removed: bool
  var accessStatus: str
  var productOperation: str
  action result(op: str, visible: bool, gone: bool, right: str): bool = all {
    pendingReview' = op == "submitPublication", productOperation' = op, catalogListed' = visible, removed' = gone, accessStatus' = right
  }
  action init = all { pendingReview' = false, catalogListed' = false, productOperation' = "init", removed' = false, accessStatus' = "absent" }
  action listedProduct = all { pendingReview' = false, catalogListed' = true,
    productOperation' = "publish", removed' = false, accessStatus' = "absent" }
  action submitPublication = all { not(removed), not(catalogListed), not(pendingReview), result("submitPublication", false, false, accessStatus) }
  action publish = all { pendingReview, result("publish", true, false, accessStatus) }
  action apply = all { catalogListed, accessStatus == "absent", result("apply", true, false, "pending") }
  action approve = all { accessStatus == "pending", result("approve", catalogListed, false, "approved") }
  action unpublish = all { catalogListed, result("unpublish", false, false, accessStatus) }
  action rename = all { not(removed), result("rename", catalogListed, false, accessStatus) }
  val closed = if (accessStatus == "approved") "revoked" else if (accessStatus == "pending") "rejected" else accessStatus
  action structural = all { not(removed), result("structure", false, false, closed) }
  action remove = all { not(removed), result("delete", false, true, closed) }
  action step = any { submitPublication, publish, apply, approve, unpublish, rename, structural, remove, all { removed, result("deleted", false, true, closed) } }
  /// 構造変更の直後は掲載されない。削除済みの商品は掲載されず、承認待ちの申請も承認済みの利用権も残らない。
  val safe = (removed implies (not(catalogListed) and not(Set("pending","approved").contains(accessStatus)))) and
    (productOperation != "structure" or not(catalogListed)) and (pendingReview implies not(catalogListed) and not(removed))
  run editTest = init.then(submitPublication).then(rename).then(submitPublication).then(publish).then(apply).then(approve).then(rename).then(structural)
  run pendingEditTest = init.then(submitPublication).then(publish).then(apply).then(structural)
  run deleteTest = init.then(submitPublication).then(publish).then(apply).then(approve).then(remove)
}
