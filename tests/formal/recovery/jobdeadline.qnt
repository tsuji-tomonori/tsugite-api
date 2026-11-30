/// 回答期限をまたぐワーカー
/// 起動・期限到達・利用者の結果確認・結果保存を独立した順序で実行する。
module jobdeadline {
  var running: bool
  var expired: bool
  var result: str
  var sawFailure: bool
  action init = all { running' = false, expired' = false, result' = "pending", sawFailure' = false }
  action start = all { running' = (not(expired) and result == "pending"), expired' = expired, result' = result, sawFailure' = sawFailure }
  action tick = all { expired' = true, running' = running, result' = result, sawFailure' = sawFailure }
  action poll = all { running' = running, expired' = expired,
    result' = if (expired and result == "pending") "error" else result,
    sawFailure' = (sawFailure or (expired and result != "success")) }
  action finish = all { running' = false, expired' = expired, sawFailure' = sawFailure,
    result' = if (running and result == "pending") (if (expired) "error" else "success") else result }
  action step = any { start, tick, poll, finish }
  /// 一度利用者に返した期限切れの結果は後続のワーカーが成功へ変更できない。
  val safe = sawFailure implies result == "error"
  run lateTest = init.then(start).then(tick).then(poll).then(finish).then(poll).expect(sawFailure and result == "error")
  run unobservedTest = init.then(start).then(tick).then(finish).then(poll).expect(result == "error")
}
