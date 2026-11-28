/// 隣り合う移行版の間で既存の行、追加した列、作成した表の寿命を検証する。
module migration {
  const created: int
  const additions: List[(int, str)]
  const backfill: Set[str]

  var edge: int
  var columnName: str
  var upgraded: bool
  var original: str
  var cell: str
  var last: str
  var previousCell: str
  var previousRow: str

  val existed = edge > created
  val emptyCell = if (columnName == "") "absent" else if (backfill.contains(columnName)) "stamp" else "null"

  action init = {
    val changed = additions.indices().map(i => additions[i]._1)
    val edges = changed.union(Set(created, created + 1)).filter(rev => rev > 0)
    nondet boundary = edges.oneOf()
    val added = additions.indices().map(i => additions[i]).filter(pair => pair._1 == boundary)
    nondet name = Set("").union(added.map(pair => pair._2)).oneOf()
    all {
      edge' = boundary, columnName' = name, upgraded' = false, last' = "init",
      original' = if (boundary > created) "seed" else "missing", cell' = "absent",
      previousCell' = "absent", previousRow' = "missing",
    }
  }

  action change(newer: bool): bool = all {
    edge' = edge, columnName' = columnName, upgraded' = newer,
    previousCell' = cell, previousRow' = original,
    original' = if (not(newer) and not(existed)) "missing" else original,
    cell' = if (newer == upgraded) cell else if (newer) emptyCell else "absent",
    last' = if (newer == upgraded) "hold" else if (newer) "upgrade" else "downgrade",
  }

  action write = all {
    upgraded, edge >= created, edge' = edge, columnName' = columnName, upgraded' = true,
    previousCell' = cell, previousRow' = original,
    original' = if (original == "missing") "inserted" else original,
    cell' = if (columnName == "") "absent" else "edited", last' = "write",
  }
  action step = any { change(true), change(false), write }

  /// 両版にある行は残り、追加列を削除して再度追加すると初期値に戻る。
  val safe = and {
    existed implies original == "seed",
    last == "hold" implies (cell == previousCell and original == previousRow),
    (edge < created or (edge == created and not(upgraded))) implies original == "missing",
    (last == "upgrade" and edge == created) implies original == "missing",
    (not(upgraded) or columnName == "") implies cell == "absent",
    (upgraded and columnName != "") implies cell != "absent",
    last == "upgrade" and columnName != "" implies cell == (if (backfill.contains(columnName)) "stamp" else "null"),
  }
}
