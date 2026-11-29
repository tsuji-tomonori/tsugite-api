/// 掲載状態と既存の利用権
/// 掲載した商品への申請・承認・掲載停止・呼び出しを二つのモデルで同時に進める。
module listing {
  import products as p from "../products"
  import grants as g from "../grants"
  action init = all { p::result("publish", true, false, "absent"), g::init }
  action apply = all { p::apply, g::apply }
  action approve = all { p::approve, g::approve }
  action unpublish = all { p::unpublish, g::unpublish }
  action invoke = all { p::result("invoke", p::catalogListed, false, p::accessStatus), g::invokeFor(true,true,true) }
  action step = any { apply, approve, unpublish, invoke }
  /// 掲載を取り下げても両モデルの利用権は一致し、既存の承認済み利用権による呼び出しが通る。
  val safe = p::catalogListed == g::listed and p::accessStatus == g::status and
    (g::operation == "invoke" implies g::forwarded == (p::accessStatus == "approved"))
  run delistTest = init.then(apply).then(approve).then(unpublish).then(invoke).expect(g::forwarded)
}
