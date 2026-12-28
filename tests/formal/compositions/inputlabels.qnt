/// 入力項目と必須表示
/// 画面の入力項目を列挙し、条件の切替後も未入力を許さない項目だけに先頭記号が付くことを確認する。
module inputlabels {
  pure val mandatory = [
    "retirement-env",
    "retirement-successor",
    "retirement-date",
    "alert-action",
    "alert-minutes",
    "alert-target",
    "alert-threshold",
    "application-field-name",
    "approval-target",
    "chat-question",
    "console-asset",
    "console-operation",
    "cred-actions",
    "cred-kind",
    "cred-mode",
    "cred-name",
    "cred-refresh",
    "cred-scope",
    "cred-ttl",
    "cred-user-scope",
    "credential-project",
    "decision-reason",
    "environment",
    "grant-kind",
    "inquiry-question",
    "inquiry-reply",
    "interest-days",
    "interest-scope",
    "listing-owner",
    "listing-targets",
    "login-code",
    "login-email",
    "login-password",
    "login-repeat",
    "login-user",
    "manual-method",
    "manual-url",
    "member-email",
    "member-full-name",
    "member-project",
    "metadata-key",
    "metric-month",
    "metric-environment",
    "metadata-label",
    "metadata-scope",
    "name",
    "notify-body",
    "notify-project",
    "notify-target",
    "notify-title",
    "offer-route",
    "op-person",
    "org-interest",
    "org-leader",
    "org-subject",
    "org-unit-id",
    "org-unit-name",
    "period-date",
    "period-time",
    "policy-visibility",
    "profile-full-name",
    "product-tag-policy",
    "project",
    "provider-inquiry-answer",
    "provider-inquiry-consent",
    "provider-inquiry-question",
    "provider-inquiry-title",
    "publication-mode",
    "publication-reason",
    "reason",
    "review-focus",
    "review-node",
    "review-operator",
    "spec",
    "stop-reason",
    "review-who",
    "terms-consent",
    "trial-binding",
    "unit-destination"
  ]
  pure val optional = [
    "access-id",
    "activity-filter",
    "application-required-toggle",
    "application-values",
    "audit-action",
    "audit-id",
    "base-path",
    "catalog-tags",
    "credential-check",
    "credential-project-filter",
    "dashboard-project",
    "f-hours",
    "f-measure",
    "f-minutes",
    "f-unit",
    "catalog-size",
    "filter-env",
    "filter-tag",
    "global-query",
    "guide-query",
    "guide-role",
    "guide-video-speed",
    "guide-video-steps",
    "guide-video-titles",
    "inherited-token-limit",
    "inquiry-scope",
    "inquiry-title",
    "manual-body",
    "manual-headers",
    "manual-key",
    "manual-save-inputs",
    "member-display-name",
    "metadata-value-id",
    "metadata-value-scope",
    "op-scope",
    "offer-auto-department",
    "offer-preview-project",
    "offer-instructions",
    "offer-target",
    "offer-terms",
    "org-parent",
    "org-title",
    "policy-metadata",
    "policy-titles",
    "policy-unit",
    "product-tag-dictionary",
    "profile-display-name",
    "provider-inquiry-assignee",
    "publication-guidelines",
    "release-note",
    "responsible",
    "review-attribute",
    "review-parents",
    "review-scope",
    "member-prefix",
    "member-scope",
    "task-assignee",
    "search",
    "spec-file",
    "summary",
    "theme",
    "trial-history",
    "version-compare-new"
  ]
  pure val conditional = [
    "api-slug",
    "application-answer",
    "approval-identifier",
    "public-base-url",
    "review-comparison",
    "trial-body",
    "trial-media"
  ]
  pure val parameters = [
    "trial-param"
  ]
  pure val inputKeys = mandatory.concat(optional).concat(conditional).concat(parameters)
  pure def needsValue(key: str, declared: bool, path: bool): bool =
    mandatory.indices().exists(i => mandatory[i] == key) or
    (declared and conditional.indices().exists(i => conditional[i] == key)) or
    ((declared or path) and parameters.indices().exists(i => parameters[i] == key))
  var selectedKey: str
  var configured: bool
  var pathInput: bool
  var marker: bool
  action display(key: str, flag: bool, path: bool): bool = all {
    selectedKey' = key, configured' = flag, pathInput' = path, marker' = needsValue(key, flag, path)
  }
  action init = {
    nondet i = inputKeys.indices().oneOf()
    all { selectedKey' = inputKeys[i], configured' = false, pathInput' = false,
      marker' = needsValue(inputKeys[i], false, false) }
  }
  action step = {
    nondet flag = Bool.oneOf()
    nondet path = Bool.oneOf()
    display(selectedKey, flag, path)
  }
  /// 各項目は一つの分類に属し、任意項目を必須にせず、宣言された条件とパス入力の例外を満たす。
  val safe = and {
    inputKeys.indices().map(i => inputKeys[i]).size() == inputKeys.length(),
    mandatory.indices().forall(i => selectedKey == mandatory[i] implies marker),
    optional.indices().forall(i => selectedKey == optional[i] implies not(marker)),
    conditional.indices().forall(i => selectedKey == conditional[i] implies (marker == configured)),
    parameters.indices().forall(i => selectedKey == parameters[i] implies (marker == (configured or pathInput)))
  }
  pure val examples = inputKeys.foldl([], (rows, key) => rows.append([needsValue(key, false, false), needsValue(key, true, false),
    needsValue(key, false, true), needsValue(key, true, true)]))
}
