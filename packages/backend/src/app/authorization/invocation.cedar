permit(principal is Caller, action == Action::"invoke", resource is Product) when { ((context.approved) && ((context.member) || (context.personal))) && ((context.audience) && (!(context.stopped))) };
