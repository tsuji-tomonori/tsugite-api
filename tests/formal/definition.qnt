/// 商品定義の保存
/// 入力形式と入力例の適合性に応じて、最後に保存できた定義と今回の検証結果を追跡する。
module definition {
  var source: str
  var example: str
  var stored: str
  var accepted: bool
  action init = all { source' = "", example' = "", stored' = "", accepted' = false }
  action save(format, sample) = all {
    source' = format, example' = sample, accepted' = sample == "valid",
    stored' = if (sample == "valid") "yaml" else stored
  }
  action step = {
    nondet format = Set("json", "yaml").oneOf()
    nondet sample = Set("valid", "missing", "invalid").oneOf()
    save(format, sample)
  }
  /// 保存済みの定義はYAMLであり、例のない入力や制約に合わない入力を受理しない。
  val safe = Set("", "yaml").contains(stored) and (accepted implies (example == "valid" and stored == "yaml"))
  run saveTest = init.then(save("json", "missing")).then(save("json", "valid"))
    .then(save("yaml", "invalid")).then(save("yaml", "valid"))
}
