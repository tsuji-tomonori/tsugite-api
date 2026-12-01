/// 公開APIの接続先
/// 登録したベースURLと、公開確認後に接続先の名前解決が変わったときの転送可否を扱う。
module publictargets {
  var phase: str
  var operation: str
  var publicAddress: bool
  var forwarded: bool
  var outcome: str
  action state(p: str, op: str, address: bool, sent: bool, result: str): bool = all {
    phase' = p, operation' = op, publicAddress' = address, forwarded' = sent, outcome' = result
  }
  action init = all { phase' = "empty", operation' = "init", publicAddress' = false, forwarded' = false, outcome' = "idle" }
  action register(valid: bool): bool = all {
    phase == "empty", state(if (valid) "draft" else "empty", if (valid) "register" else "invalidUrl",
      false, false, if (valid) "created" else "invalid")
  }
  action publish = all { phase == "draft", state("published", "publish", true, false, "allowed") }
  action invoke(address: bool): bool = all { phase == "published",
    state(phase, "invoke", address, address, if (address) "allowed" else "unreachable") }
  action step = any { register(true), register(false), publish, invoke(true), invoke(false) }
  /// 公開済みで現在の名前解決が公開IPの場合にだけ業務操作が転送される。
  val safe = forwarded implies (phase == "published" and publicAddress and operation == "invoke")
  run destinationTest = init.then(register(false)).then(register(true)).then(publish).then(invoke(true)).then(invoke(false))
}
