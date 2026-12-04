permit(principal is User, action == Action::"admin", resource is Portal) when { principal.admin };
permit(principal is User, action == Action::"asset_owner", resource is Portal) when { (principal.owners).contains(context.owner) };
permit(principal is User, action == Action::"audit", resource is Portal) when { ((principal.admin) || (principal.auditor)) || (principal.leader) };
permit(principal is User, action == Action::"interest", resource is Portal) when { principal.interest };
permit(principal is User, action == Action::"manage_grants", resource is Portal) when { (principal.provider) || (principal.leader) };
permit(principal is User, action == Action::"member", resource is Portal);
permit(principal is User, action == Action::"provider", resource is Portal) when { principal.provider };
permit(principal is User, action == Action::"register", resource is Portal) when { (principal.owners).contains(context.owner) };
permit(principal is User, action == Action::"review_trial", resource is Portal) when { if (context.publication) then (principal.admin) else ((principal.owners).contains(context.owner)) };
