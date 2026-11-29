/// 外部名簿からの連絡先同期
/// プレビュー、適用、識別子の不一致、無効化、退職を表す操作と、連絡先の更新状態を扱う。
module email {
  var previouslyUpdated: bool
  var updated: bool
  var operation: str
  var verified: bool
  action init = all { previouslyUpdated' = false, updated' = false, operation' = "init", verified' = false }
  action sync(op: str): bool = all {
    previouslyUpdated' = updated, updated' = (updated or op == "apply"), operation' = op,
    verified' = (not(updated) and Set("apply","mismatch","disabled").contains(op))
  }
  action step = any { sync("preview"), sync("apply"), sync("mismatch"), sync("disabled"), sync("retired") }
  /// 既存の連絡先はプレビュー・本人不一致・無効化・退職では変わらず、初回更新には本人確認を要する。
  val safe = (operation != "apply" implies updated == previouslyUpdated) and
    ((updated and not(previouslyUpdated)) implies verified)
  run contactTest = init.then(sync("preview")).then(sync("mismatch")).then(sync("disabled"))
    .then(sync("retired")).then(sync("apply")).then(sync("apply"))
}
