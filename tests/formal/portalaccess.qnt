/// ポータルの操作・画面別の認可
/// 認証済みの主体について提供元の一致、役割の兼務、閲覧範囲、公開審査を組み合わせる。
module portalaccess {
  pure val targets = Map(
    "admin" -> {apis: Set(
        "PUT /api/provider-inquiries/{inquiry_id}/assignment",
        "GET /api/provider-inquiries/{inquiry_id}/assignment",
        "DELETE /api/members/{subject}",
        "DELETE /api/workspace/memberships",
        "DELETE /api/workspace/units/{key}",
        "GET /api/members",
        "GET /api/members/{subject}/profile",
        "GET /api/workspace/unit-summaries",
        "GET /api/workspace/units/{key}/lifecycle-preview",
        "PATCH /api/members/{subject}/profile",
        "POST /api/members",
        "POST /api/workspace/units/{key}/transfer",
        "PUT /api/apis/{key}/suspension",
        "PUT /api/inquiries/{inquiry_id}/reply",
        "PUT /api/members/{subject}/admin-role",
        "PUT /api/publication-policy",
        "PUT /api/workspace/memberships",
        "PUT /api/workspace/metadata/{key}",
        "PUT /api/workspace/product-tags",
        "PUT /api/workspace/units/{key}"
      ), screens: Set(
        "departments/create",
        "member-profile/",
        "members",
        "members/create",
        "members/manage/",
        "metadata/",
        "projects/create"
      )},
    "asset_owner" -> {apis: Set(
        "DELETE /api/apis/{key}",
        "GET /api/apis/{key}/operation-policy",
        "GET /api/apis/{key}/policy",
        "GET /api/apis/{key}/traffic-limits",
        "POST /api/apis/{key}/change-preview",
        "PUT /api/apis/{key}",
        "PUT /api/apis/{key}/operation-policy",
        "PUT /api/apis/{key}/policy",
        "PUT /api/apis/{key}/traffic-limits/{environment}",
        "PUT /api/apis/{key}/version-retirement/{environment}",
        "PUT /api/apis/{key}/publication"
      ), screens: Set()},
    "audit" -> {apis: Set("GET /api/audit/stop-reason"), screens: Set("audit-logs", "audit-logs/")},
    "interest" -> {apis: Set("GET /api/catalog-interest"), screens: Set("catalog-interest")},
    "manage_grants" -> {apis: Set(), screens: Set("managed-grants")},
    "member" -> {apis: Set(
        "PUT /api/provider-inquiries/{inquiry_id}/reply",
        "PUT /api/provider-inquiries/{inquiry_id}/confirmation",
        "POST /api/provider-inquiries",
        "GET /api/provider-inquiries/{inquiry_id}",
        "GET /api/provider-inquiries",
        "DELETE /api/keys/{key}",
        "GET /api/access-logs",
        "GET /api/access-logs/detail",
        "GET /api/access-logs/dimensions",
        "GET /api/access-logs/download",
        "GET /api/alerts",
        "GET /api/apis",
        "GET /api/apis/{key}",
        "GET /api/audit",
        "GET /api/catalog-page",
        "GET /api/chat",
        "GET /api/credential-limits/{kind}/{key}",
        "GET /api/credentials/options",
        "GET /api/dashboard",
        "GET /api/dashboard/active-entitlements",
        "GET /api/guide-videos",
        "GET /api/guide-videos/{edition}",
        "GET /api/inquiries",
        "GET /api/inquiry-board",
        "GET /api/key-assets",
        "GET /api/keys",
        "GET /api/managed-grants",
        "GET /api/management-targets",
        "GET /api/me",
        "GET /api/me/profile",
        "GET /api/metric-dimensions",
        "GET /api/metrics",
        "GET /api/metrics/monthly",
        "GET /api/notifications",
        "GET /api/notifications/count",
        "GET /api/publication-policy",
        "GET /api/publication-requests",
        "GET /api/requests",
        "GET /api/task-assignment",
        "GET /api/task-reviews",
        "GET /api/tasks/{task_key}",
        "GET /api/workspace",
        "GET /api/workspace/units/{key}/usage",
        "PATCH /api/me/profile",
        "POST /api/apis/{key}/publication-decisions",
        "POST /api/apis/{key}/requests",
        "POST /api/chat",
        "POST /api/credentials",
        "POST /api/credentials/{key_id}/rotate",
        "POST /api/credentials/{key_id}/token",
        "POST /api/inquiries",
        "POST /api/keys",
        "POST /api/notifications",
        "POST /api/requests/{key}/{project}/{environment}",
        "POST /api/requests/{key}/{project}/{environment}/{principal}",
        "PUT /api/alerts",
        "PUT /api/credential-limits/{kind}/{key}",
        "PUT /api/inquiries/{inquiry_id}/confirmation",
        "PUT /api/notifications/{key}/read",
        "PUT /api/task-assignment",
        "PUT /api/workspace/units/{key}/state"
      ), screens: Set(
        "alerts",
        "alerts/create",
        "api/",
        "apply/",
        "attributes/",
        "audit",
        "catalog",
        "chat",
        "console",
        "console-history",
        "console/",
        "dashboard",
        "departments",
        "departments/",
        "departments/edit/",
        "departments/member/",
        "departments/monitor/",
        "guide",
        "guide/",
        "home",
        "inbox",
        "inquiries",
        "inquiries/create",
        "keys",
        "keys/create",
        "logs",
        "logs/",
        "metadata",
        "metrics",
        "mine",
        "notifications",
        "notifications/create",
        "profile",
        "projects",
        "projects/",
        "projects/edit/",
        "projects/member/",
        "projects/monitor/",
        "provider-inquiries",
        "provider-inquiries/create/",
        "tasks",
        "tasks/",
        "workspace"
      )},
    "provider" -> {apis: Set("POST /api/definition-preview", "POST /api/tag-preview"), screens: Set("edit/", "inventory", "register", "version-retirement/")},
    "register" -> {apis: Set("POST /api/apis"), screens: Set()},
    "review_trial" -> {apis: Set("POST /api/review-flow-trial"), screens: Set()}
  )
  pure val weights = Map("admin" -> 1, "auditor" -> 2, "leader" -> 4,
    "targetOwner" -> 8, "otherOwner" -> 16, "scope" -> 32, "publication" -> 64)
  pure val subjects = weights.keys().powerset()
  pure def code(flags: Set[str]): int = flags.fold(0, (n, flag) => n + weights.get(flag))
  pure def grants(flags: Set[str]): Set[str] = {
    val owner = flags.contains("targetOwner")
    val provider = owner or flags.contains("otherOwner")
    val admin = flags.contains("admin")
    val leader = flags.contains("leader")
    Set("member")
      .union(if (admin) Set("admin") else Set())
      .union(if (provider) Set("provider") else Set())
      .union(if (provider or leader) Set("manage_grants") else Set())
      .union(if (admin or leader or flags.contains("auditor")) Set("audit") else Set())
      .union(if (admin or flags.contains("scope")) Set("interest") else Set())
      .union(if (owner) Set("asset_owner", "register") else Set())
      .union(if (if (flags.contains("publication")) admin else owner) Set("review_trial") else Set())
  }
  var operation: str
  var apis: Set[str]
  var screens: Set[str]
  var axes: str -> int
  var permitted: Set[int]
  action selectOperation(op: str): bool = all {
    operation' = op, apis' = targets.get(op).apis, screens' = targets.get(op).screens,
    axes' = weights, permitted' = subjects.filter(s => grants(s).contains(op)).map(code)
  }
  action init = all { operation' = "", apis' = Set(), screens' = Set(), axes' = weights, permitted' = Set() }
  action step = { nondet op = targets.keys().oneOf(); selectOperation(op) }
  /// 各対象の割当ては一意で、提供元をまたぐ操作と管理者以外の公開審査を拒否し、兼務でも必要な許可を維持する。
  val safe = operation == "" or (
    targets.keys().exclude(Set(operation)).forall(other =>
      apis.intersect(targets.get(other).apis) == Set() and screens.intersect(targets.get(other).screens) == Set())
    and subjects.forall(s => {
      val requiresOwner = Set("register", "asset_owner").contains(operation)
        or (operation == "review_trial" and not(s.contains("publication")))
      val requiresAdmin = operation == "admin" or (operation == "review_trial" and s.contains("publication"))
      val allowed = permitted.contains(code(s))
      (requiresOwner implies (allowed == s.contains("targetOwner")))
        and (requiresAdmin implies (allowed == s.contains("admin")))
        and (operation == "member" implies allowed)
        and (operation == "interest" implies (allowed == (s.contains("admin") or s.contains("scope"))))
        and (operation == "audit" implies (allowed == (s.intersect(Set("admin","auditor","leader")) != Set())))
        and (operation == "provider" implies (allowed == (s.intersect(Set("targetOwner","otherOwner")) != Set())))
        and (operation == "manage_grants" implies (allowed == (s.intersect(Set("targetOwner","otherOwner","leader")) != Set())))
    }))
  run adminTest = init.then(selectOperation("admin"))
  run assetOwnerTest = init.then(selectOperation("asset_owner"))
  run auditTest = init.then(selectOperation("audit"))
  run interestTest = init.then(selectOperation("interest"))
  run manageGrantsTest = init.then(selectOperation("manage_grants"))
  run memberTest = init.then(selectOperation("member"))
  run providerTest = init.then(selectOperation("provider"))
  run registerTest = init.then(selectOperation("register"))
  run reviewTrialTest = init.then(selectOperation("review_trial"))
}
