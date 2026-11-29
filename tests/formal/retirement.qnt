/// 退職後の個人トークン
/// 同じ個人トークンを発行済みの利用者について、削除前後の呼び出しと再試行を扱う。
module retirement {
  var retired: bool
  var operation: str
  var forwarded: bool
  var afterDeletion: bool
  action init = all { retired' = false, operation' = "init", forwarded' = false, afterDeletion' = false }
  action retire = all { not(retired), retired' = true, operation' = "retire",
                         forwarded' = false, afterDeletion' = true }
  action invoke = all { retired' = retired, operation' = "invoke", forwarded' = not(retired),
                         afterDeletion' = afterDeletion }
  action step = any { retire, invoke }
  /// 削除以降は同じトークンで繰り返し呼び出しても一度も転送されない。
  val safe = afterDeletion implies not(forwarded)
  run oldTokenTest = init.then(invoke).then(retire).then(invoke).then(invoke)
}
