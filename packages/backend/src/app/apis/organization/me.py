"""ログイン中の利用者の情報を取得する。"""

from app.authorization.policy import allowed_screens
from app.core.catalog_activity import capture, interest_scopes
from app.core.metadata import metadata_fields, metadata_for_viewer
from app.core.scoped_release import scoped_write_available
from app.core.workspace import private_project, project_label, units, workspace_targets
from app.dependencies import DB, User
from app.outputs.profile import Profile
from app.schemas.errors import domain_errors
from fastapi import APIRouter

router = APIRouter()


#: ログイン中の利用者の所属と権限を確認する
@router.get("/me", operation_id="me", responses={**domain_errors(403), 200: {"model": Profile}})
def me(actor: User, db: DB):
    capture(db, actor, "visit")
    tree = units(db) if actor.admin else {}
    projects = [key for key, unit in tree.items() if unit["kind"] == "project"]
    can_view_interest = bool(interest_scopes(actor, units(db)))
    return {
        "scoped_write_available": scoped_write_available(),
        "allowed_screens": allowed_screens(actor, can_view_interest),
        "can_view_interest": can_view_interest,
        "metadata_fields": metadata_for_viewer(metadata_fields(db), actor.admin),
        "metadata": {key: sorted(values) for key, values in actor.metadata.items()},
        "known_projects": projects,
        "known_project_labels": {key: project_label(tree, key) for key in projects},
        "personal_project": private_project(actor.subject),
        "leads": sorted(actor.leads),
        "departments": sorted(actor.departments),
        "titles": sorted(actor.titles),
        "admin": actor.admin,
        "subject": actor.subject,
        "projects": sorted(actor.projects),
        "owners": sorted(actor.owners),
        "auditor": actor.auditor,
        "targets": {
            k: {"owner": v.owner, "environment": v.environment}
            for k, v in workspace_targets(db).items()
            if v.owner in actor.owners
        },
    }
