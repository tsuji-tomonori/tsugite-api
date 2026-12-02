/// 商品タグの公開と検索
/// 最終承認で分類辞書を適用し、公開済みの検索結果と提供者が指定したタグを保つ。
module producttags {
  var phase: str
  var manual: bool
  var labels: Set[str]
  var dictionary: Set[str]
  var allowCustom: bool
  var op: str
  action init = all { phase' = "draft", manual' = false, labels' = Set(),
    dictionary' = Set("在庫", "配送"), allowCustom' = true, op' = "init" }
  action submit = all { phase == "draft", phase' = "pending", labels' = labels,
    manual' = manual, dictionary' = dictionary, allowCustom' = allowCustom, op' = "submit" }
  action approve = all { phase == "pending", phase' = "live", labels' = if (manual) labels else dictionary,
    manual' = manual, dictionary' = dictionary, allowCustom' = allowCustom, op' = "approve" }
  action withdraw = all { phase == "live", phase' = "draft", labels' = labels,
    manual' = manual, dictionary' = dictionary, allowCustom' = allowCustom, op' = "withdraw" }
  action configure = all { phase' = phase, labels' = labels, manual' = manual,
    dictionary' = Set("荷物"), allowCustom' = allowCustom, op' = "configure" }
  action edit = all { phase == "draft", allowCustom, phase' = phase, labels' = Set("手動"),
    manual' = true, dictionary' = dictionary, allowCustom' = allowCustom, op' = "edit" }
  action restrict = all { phase' = phase, labels' = labels, manual' = manual,
    dictionary' = dictionary, allowCustom' = false, op' = "restrict" }
  action refuse = all { phase == "draft", not(allowCustom), phase' = phase,
    labels' = labels, manual' = manual, dictionary' = dictionary, allowCustom' = false, op' = "refuse" }
  action preview = all { phase' = phase, labels' = labels, manual' = manual,
    dictionary' = dictionary, allowCustom' = allowCustom, op' = "preview" }
  action step = any { preview, submit, approve, withdraw, configure, edit, restrict, refuse }
  /// 手動指定は公開しても保持し、自動分類の確定時にはその時点の候補だけが付く。
  val safe = (manual implies labels == Set("手動")) and
    ((op == "approve" and not(manual)) implies labels == dictionary)
  run previewTest = init.then(preview).then(submit).then(approve).then(configure).then(preview)
  run restrictTest = init.then(edit).then(restrict).then(refuse)
  run classifyTest = init.then(submit).then(approve).then(configure).then(withdraw).then(submit)
    .then(approve).then(withdraw).then(edit).then(submit).then(approve)
}
