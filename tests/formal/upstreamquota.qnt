/// 商品・環境別の集中呼び出し制御
/// 同じ上流を使う2プロジェクトが2件の集中枠を共有し、1秒ごとに1件回復する。
module upstreamquota {
  var now: int
  var tat: int
  var forwarded: int
  var project: str
  var operation: str
  var outcome: str
  action init = all { now' = 0, tat' = 0, forwarded' = 0, project' = "", operation' = "init", outcome' = "idle" }
  action invoke(p: str): bool = {
    val ok = tat <= now + 1
    all { now' = now, tat' = if (ok) (if (tat < now) now else tat) + 1 else tat,
      forwarded' = if (ok) forwarded + 1 else forwarded, project' = p, operation' = "invoke",
      outcome' = if (ok) "allowed" else "limited" }
  }
  action tick = all { now < 2, now' = now + 1, tat' = tat, forwarded' = forwarded,
    project' = "", operation' = "tick", outcome' = "idle" }
  action step = any {invoke("finance"), invoke("personal"), tick}
  /// すべてのプロジェクトから転送した累計が初期の集中許容量と回復分の合計以下である。
  val safe = forwarded <= 2 + now and tat <= now + 2
  run sharedTest = init.then(invoke("finance")).then(invoke("personal")).then(invoke("finance"))
    .expect(outcome == "limited").then(tick).then(invoke("personal")).expect(outcome == "allowed")
}
