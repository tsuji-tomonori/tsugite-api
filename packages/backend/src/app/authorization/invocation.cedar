// invoke: 指定環境の利用が承認され、所属先または自分用のプロジェクトを使う呼び出し元が、公開範囲内で利用停止中でない場合に商品APIを呼び出せます。
permit(principal is Caller, action == Action::"invoke", resource is Product) when { ((context.approved) && ((context.member) || (context.personal))) && ((context.audience) && (!(context.stopped))) };
