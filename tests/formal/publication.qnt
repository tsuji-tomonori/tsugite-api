/// 商品の二段階公開承認
/// 申請者、プロジェクトリーダー、管理者による公開審査と、最終承認時の接続確認を扱う。
module publication {
  var stage: int
  var caller: str
  var connected: bool
  var outcome: str
  var listed: bool
  var releases: int
  action init = all { stage' = 0, caller' = "", connected' = true, outcome' = "idle",
                      listed' = false, releases' = 0 }
  action review(by: str, reachable: bool): bool = {
    val first = stage == 0 and by == "lead"
    val finalReview = stage == 1 and by == "admin"
    val publish = finalReview and reachable
    all { stage' = if (first or publish) stage + 1 else stage,
          outcome' = if (stage == 2) "conflict" else if (first or publish) "allowed" else if (finalReview) "unreachable" else "forbidden",
          caller' = by, connected' = reachable, listed' = (listed or publish),
          releases' = if (publish) releases + 1 else releases }
  }
  action step = {
    nondet by = Set("lead", "admin", "applicant").oneOf()
    nondet reachable = Bool.oneOf()
    review(by, reachable)
  }
  /// 二段階の承認完了時のみ一版を掲載し、接続確認に失敗した場合は版を発行せず最終承認を待つ。
  val safe = listed == (stage == 2) and releases == (if (listed) 1 else 0)
    and (outcome == "unreachable" implies (stage == 1 and not(connected)))
  run orderedTest = init.then(review("admin", true)).then(review("applicant", true)).then(review("lead", true))
    .then(review("lead", true)).then(review("admin", true)).then(review("admin", true))
  run retryTest = init.then(review("lead", true)).then(review("admin", false))
    .then(review("admin", true)).then(review("admin", true))
}
