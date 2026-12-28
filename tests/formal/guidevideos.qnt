/// 操作動画の役割境界
/// 認証済みの本人が兼務していても、映像に登場する全ての役割を持つ版だけを返す。
module guidevideos {
  pure val roles = Set("provider", "leader", "auditor", "admin")
  var duties: Set[str]
  var files: Set[str]
  pure def permitted(r: Set[str]): Set[str] =
    Set("04")
      .union(if (r.contains("provider")) Set("09") else Set())
      .union(if (r.contains("leader")) Set("15") else Set())
      .union(if (r.contains("auditor")) Set("16") else Set())
      .union(if (r.contains("admin")) Set("17") else Set())
      .union(if (r.contains("provider")) {
        if (r.contains("admin")) Set("12") else Set("12-provider")
      } else Set())
      .union(if (r == roles) Set("all") else Set())

  action selectEdition(r: Set[str]): bool = all { duties' = r, files' = permitted(r) }
  action init = all { duties' = Set(), files' = permitted(Set()) }
  action step = { nondet r = roles.powerset().oneOf(); selectEdition(r) }

  /// 一つでも必要な役割を欠けば通し版を拒み、管理者の審査場面を提供者専用版に含めない。
  val safe = all {
    files.contains("04"),
    files.contains("09") == duties.contains("provider"),
    files.contains("12") == (duties.contains("provider") and duties.contains("admin")),
    files.contains("12-provider") == (duties.contains("provider") and not(duties.contains("admin"))),
    files.contains("15") == duties.contains("leader"),
    files.contains("16") == duties.contains("auditor"),
    files.contains("17") == duties.contains("admin"),
    files.contains("all") == (roles == duties),
  }

  run permittedEditionsTest = init
    .then(selectEdition(Set("provider")))
    .then(selectEdition(Set("admin")))
    .then(selectEdition(Set("leader", "auditor")))
    .then(selectEdition(Set("provider", "admin")))
    .then(selectEdition(roles))
    .then(selectEdition(Set()))
}
