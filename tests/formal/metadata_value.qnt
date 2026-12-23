/// 任意属性の値別公開
/// 項目既定と選択値の公開・名簿を独立に扱う。
module metadata_value {
  var defaultPublic: bool
  var selectedRule: str
  var groupLed: bool
  var memberLinked: bool
  var selectedVisible: bool
  var siblingVisible: bool
  var selectedRoster: bool
  var legacyPublic: bool
  pure val scopes = Set("inherit", "assigned", "all", "leader")
  action configure(defaultValue: bool, scope: str, leader: bool, sharedMember: bool): bool = all {
    defaultPublic' = defaultValue, selectedRule' = scope, groupLed' = leader,
    memberLinked' = sharedMember, siblingVisible' = defaultValue,
    selectedVisible' = if (scope == "inherit") defaultValue else if (scope == "all") true
                       else (scope == "leader" and leader and sharedMember),
    selectedRoster' = (scope == "leader" and leader and sharedMember),
    legacyPublic' = (defaultValue and scope == "inherit")
  }
  action init = all {
    defaultPublic' = true, selectedRule' = "inherit", groupLed' = false, memberLinked' = false,
    selectedVisible' = true, siblingVisible' = true, selectedRoster' = false, legacyPublic' = true
  }
  action step = {
    nondet d = Bool.oneOf()
    nondet s = scopes.oneOf()
    nondet l = Bool.oneOf()
    nondet m = Bool.oneOf()
    configure(d, s, l, m)
  }
  /// 選択した設定は別値に波及せず、関連名簿は担当範囲内だけに表示し、旧版は個別値を公開しない。
  val safe = and {
    siblingVisible == defaultPublic,
    selectedRoster == (selectedRule == "leader" and groupLed and memberLinked),
    selectedRoster implies selectedVisible,
    selectedRule == "assigned" implies not(selectedVisible),
    selectedRule == "all" implies selectedVisible,
    selectedRule == "inherit" implies selectedVisible == defaultPublic,
    legacyPublic implies (selectedRule == "inherit" and defaultPublic)
  }
  run independentValueTest = init
    .then(configure(true, "assigned", true, true))
    .expect(not(selectedVisible) and siblingVisible and not(selectedRoster) and not(legacyPublic))
    .then(configure(true, "leader", true, true))
    .expect(selectedVisible and selectedRoster and siblingVisible)
    .then(configure(true, "leader", false, true))
    .expect(not(selectedVisible) and not(selectedRoster))
    .then(configure(false, "all", false, false))
    .expect(selectedVisible and not(siblingVisible) and not(selectedRoster) and not(legacyPublic))
    .then(configure(false, "inherit", false, false))
    .expect(not(selectedVisible) and not(siblingVisible))
}
