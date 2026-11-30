/// 仕様保存と商品登録
/// 同じ登録の再試行における仕様オブジェクト、商品と監査記録を扱う。
module specwrite {
  var objects: int
  var products: int
  var audits: int
  var writing: bool
  action init = all { objects' = 0, products' = 0, audits' = 0, writing' = false }
  action upload = all { products == 0, objects' = 1, writing' = true, products' = products, audits' = audits }
  action finish(ok) = all { writing, writing' = false, objects' = objects,
    products' = if (ok) 1 else products, audits' = if (ok) audits + 1 else audits }
  action step = any { upload, finish(true), finish(false), all { objects' = objects, products' = products, audits' = audits, writing' = writing } }
  /// DB確定前の仕様は再送で同じ場所を使用し、確定した商品・監査記録・仕様は一件ずつ対応する。
  val safe = objects <= 1 and products == audits and products <= objects
  run retryTest = init.then(upload).then(finish(false)).expect(products == 0 and objects == 1)
    .then(upload).then(finish(true)).expect(products == 1 and audits == 1)
}
