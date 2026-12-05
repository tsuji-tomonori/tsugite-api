// admin: ポータル管理者が、利用者や組織、公開方針などを管理できます。
permit(principal is User, action == Action::"admin", resource is Portal) when { principal.admin };
// asset_owner: 対象APIの提供元プロジェクトを管理する利用者が、そのAPIの掲載内容や利用条件を管理できます。
permit(principal is User, action == Action::"asset_owner", resource is Portal) when { (principal.owners).contains(context.owner) };
// audit: 管理者、監査担当者、組織のリーダーが監査履歴を閲覧できます。
permit(principal is User, action == Action::"audit", resource is Portal) when { ((principal.admin) || (principal.auditor)) || (principal.leader) };
// interest: 商品利用状況を閲覧できる範囲を持つ利用者が、その範囲の閲覧数や検索内容を確認できます。
permit(principal is User, action == Action::"interest", resource is Portal) when { principal.interest };
// manage_grants: 提供元プロジェクトの管理者または組織のリーダーが、利用権限の管理画面を開けます。
permit(principal is User, action == Action::"manage_grants", resource is Portal) when { (principal.provider) || (principal.leader) };
// member: 認証済みのポータル利用者が、共通の画面とAPIを利用できます。
permit(principal is User, action == Action::"member", resource is Portal);
// provider: 提供元プロジェクトを持つ利用者が、APIの登録・編集画面と入力内容の検証を利用できます。
permit(principal is User, action == Action::"provider", resource is Portal) when { principal.provider };
// register: 登録先の提供元プロジェクトを管理する利用者が、そのプロジェクトのAPIを登録できます。
permit(principal is User, action == Action::"register", resource is Portal) when { (principal.owners).contains(context.owner) };
// review_trial: 公開申請の承認フローはポータル管理者が、利用申請の承認フローは指定した提供元の管理者が試行できます。
permit(principal is User, action == Action::"review_trial", resource is Portal) when { if (context.publication) then (principal.admin) else ((principal.owners).contains(context.owner)) };
