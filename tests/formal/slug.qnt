/// 商品のAPI識別名
/// 一つの識別名について、商品の作成、改名、削除、再登録を扱う。
module slug {
  var lifecycle: str
  var operation: str
  var outcome: str
  action record(op: str, stage: str, code: str): bool = all {
    operation' = op, lifecycle' = stage, outcome' = code
  }
  action init = all { operation' = "init", lifecycle' = "available", outcome' = "idle" }
  action create = if (lifecycle == "available") record("create", "listed", "created")
                  else record("create", lifecycle, "conflict")
  action invalid = record("invalid", lifecycle, "invalid")
  action rename = all { lifecycle == "listed", record("rename", lifecycle, "conflict") }
  action remove = all { lifecycle == "listed", record("delete", "reserved", "allowed") }
  action step = any { create, invalid, rename, remove }
  /// 作成がHTTP 201で成功した識別名は使用中となり、商品を削除した後の識別名は予約済みとなる。
  val safe = (outcome == "created" implies lifecycle == "listed") and
             (operation == "delete" implies lifecycle == "reserved")
  run reservedTest = init.then(invalid).then(create).then(create).then(rename).then(remove).then(create)
}
