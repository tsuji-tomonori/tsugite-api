"""管理者が属性の種類を登録・編集するAPIを提供する。"""

import json
from typing import Annotated

from app.apis.governance.directory import audit
from app.apis.governance.members import require_admin
from app.core.metadata import BUILTIN_FIELDS
from app.core.product_tags import DICTIONARY_KEY, tag_dictionary
from app.dependencies import DB, User
from app.outputs.profile import MetadataField
from app.schemas.errors import domain_errors
from app.schemas.metadata import AssetTagDictionary, MetadataSettings
from fastapi import APIRouter, HTTPException, Path, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError
from tsugite_db.models import DirectoryTree

router = APIRouter()


#: メタデータ項目の表示名と選択肢の公開範囲を設定する
@router.put(
    "/workspace/metadata/{key}",
    responses={**domain_errors(403, 409), 200: {"model": MetadataField}},
)
def save_field(
    #: メタデータ項目の識別子
    key: Annotated[str, Path(pattern=r"^[a-z][a-z0-9-]{0,62}$")],
    data: MetadataSettings,
    request: Request,
    actor: User,
    db: DB,
):
    require_admin(actor)
    builtin = BUILTIN_FIELDS.get(key)
    if builtin and data.label != builtin["label"]:
        raise HTTPException(409, "標準項目の名称は変更できません")
    row = db.get(DirectoryTree, "metadata")
    if row is None:
        row = DirectoryTree(id="metadata", units="{}")
        db.add(row)
    fields = json.loads(row.units)
    previous = fields.get(key, builtin or {})
    leader_field = data.leader_field
    if "leader_field" not in data.model_fields_set and not data.public_values:
        leader_field = previous.get("leader_field", "")
    if leader_field and (data.public_values or leader_field not in (BUILTIN_FIELDS | fields)):
        raise HTTPException(422, "リーダーの所属項目と公開範囲を確認してください")
    fields[key] = {
        "key": key,
        **data.model_dump(),
        "leader_field": leader_field,
        "builtin": bool(builtin),
    }
    row.units = json.dumps(fields, ensure_ascii=False)
    audit(db, actor, request, "metadata.save", "", key)
    try:
        db.commit()
    except (IntegrityError, StaleDataError) as exc:
        db.rollback()
        raise HTTPException(409, "項目設定が変更されました。再読み込みしてください") from exc
    return fields[key]


#: 商品の公開時に使う分類タグと代表語を設定する
@router.put(
    "/workspace/product-tags", response_model=AssetTagDictionary, responses=domain_errors(403, 409)
)
def save_asset_tags(data: AssetTagDictionary, request: Request, actor: User, db: DB):
    require_admin(actor)
    row = db.get(DirectoryTree, DICTIONARY_KEY)
    if data.revision != (row.revision if row else 0):
        raise HTTPException(409, "商品タグの定義が変更されました。再読み込みしてください")
    if row is None:
        row = DirectoryTree(id=DICTIONARY_KEY)
        db.add(row)
    policy = data.model_dump(exclude={"revision"})
    if row.revision and "allow_custom" not in data.model_fields_set:
        policy["allow_custom"] = tag_dictionary(db).allow_custom
    row.units = json.dumps(policy, ensure_ascii=False)
    audit(db, actor, request, "product-tags.save", "", "商品タグの分類辞書を更新")
    try:
        db.commit()
    except (IntegrityError, StaleDataError) as exc:
        db.rollback()
        raise HTTPException(409, "商品タグの定義が変更されました。再読み込みしてください") from exc
    return tag_dictionary(db)
