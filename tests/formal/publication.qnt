/// 商品の二段階公開承認
/// 申請者、プロジェクトリーダー、管理者による公開審査と、最終承認時の接続確認を扱う。
module publication {
  type Reviewer = Administrator | ProjectLeader | Applicant | Nobody
  var stage: int
  var caller: Reviewer
  var connected: bool
  var outcome: str
  var listed: bool
  var releases: int
  action init = all { stage' = 0, caller' = Nobody, connected' = true, outcome' = "idle",
                      listed' = false, releases' = 0 }
  action review(by: Reviewer, reachable: bool): bool = {
    val first = stage == 0 and by == ProjectLeader
    val finalReview = stage == 1 and by == Administrator
    val publish = finalReview and reachable
    all { stage' = if (first or publish) stage + 1 else stage,
          outcome' = if (stage == 2) "conflict" else if (first or publish) "allowed" else if (finalReview) "unreachable" else "forbidden",
          caller' = by, connected' = reachable, listed' = (listed or publish),
          releases' = if (publish) releases + 1 else releases }
  }
  action step = {
    nondet by = Set(ProjectLeader, Administrator, Applicant).oneOf()
    nondet reachable = Bool.oneOf()
    review(by, reachable)
  }
  /// 二段階の承認完了時のみ一版を掲載し、接続確認に失敗した場合は版を発行せず最終承認を待つ。
  val safe = listed == (stage == 2) and releases == (if (listed) 1 else 0)
    and (outcome == "unreachable" implies (stage == 1 and not(connected)))
  run orderedTest = init.then(review(Administrator, true)).then(review(Applicant, true)).then(review(ProjectLeader, true))
    .then(review(ProjectLeader, true)).then(review(Administrator, true)).then(review(Administrator, true))
  run retryTest = init.then(review(ProjectLeader, true)).then(review(Administrator, false))
    .then(review(Administrator, true)).then(review(Administrator, true))
}
