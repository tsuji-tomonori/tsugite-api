"""管理者が属性の種類を登録・編集するAPIを提供する。"""

import json
from typing import Annotated

from app.apis.organization.directory import audit
from app.core.metadata import BUILTIN_FIELDS, effective_field, protected_field
from app.core.product_tags import DICTIONARY_KEY, tag_dictionary
from app.core.scoped_release import require_scoped_write_release
from app.core.workspace import units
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
    responses={**domain_errors(403, 409, 503), 200: {"model": MetadataField}},
)
def save_field(
    #: メタデータ項目の識別子
    key: Annotated[str, Path(pattern=r"^[a-z][a-z0-9-]{0,62}$")],
    data: MetadataSettings,
    request: Request,
    actor: User,
    db: DB,
):
    builtin = BUILTIN_FIELDS.get(key)
    if builtin and data.label != builtin["label"]:
        raise HTTPException(409, "標準項目の名称は変更できません")
    row = db.get(DirectoryTree, "metadata")
    if row is None:
        row = DirectoryTree(id="metadata", units="{}")
        db.add(row)
    fields = json.loads(row.units)
    stored = fields.get(key, builtin or {})
    previous = effective_field(stored) if stored else {}
    if (data.value_id is None) != (data.value_scope is None):
        raise HTTPException(422, "属性値と公開範囲を両方指定してください")
    if data.value_id is not None:
        if not previous or builtin or units(db).get(data.value_id, {}).get("kind") != key:
            raise HTTPException(422, "任意項目の値を選択してください")
        if data.label != previous["label"]:
            raise HTTPException(409, "項目名を再読み込みしてください")
        scope = data.value_scope
        assert scope is not None
        if scope.startswith("leader:") and scope.removeprefix("leader:") not in (
            BUILTIN_FIELDS | fields
        ):
            raise HTTPException(422, "リーダーの所属項目を確認してください")
        require_scoped_write_release()
        overrides = dict(previous.get("value_scopes", {}))
        if scope == "inherit":
            overrides.pop(data.value_id, None)
        else:
            overrides[data.value_id] = scope
        fields[key] = {**previous, "value_scopes": overrides}
    else:
        leader_field = data.leader_field
        if "leader_field" not in data.model_fields_set and not data.public_values:
            leader_field = previous.get("leader_field", "")
        if leader_field and (data.public_values or leader_field not in (BUILTIN_FIELDS | fields)):
            raise HTTPException(422, "リーダーの所属項目と公開範囲を確認してください")
        fields[key] = {
            "key": key,
            **data.model_dump(exclude={"value_id", "value_scope"}),
            "leader_field": leader_field,
            "builtin": bool(builtin),
            **({"value_scopes": previous["value_scopes"]} if "value_scopes" in previous else {}),
        }
    result = fields[key]
    fields[key] = protected_field(result)
    row.units = json.dumps(fields, ensure_ascii=False)
    audit(
        db,
        actor,
        request,
        "metadata.save",
        "",
        key if data.value_id is None else key + ":" + data.value_id,
    )
    try:
        db.commit()
    except (IntegrityError, StaleDataError) as exc:
        db.rollback()
        raise HTTPException(409, "項目設定が変更されました。再読み込みしてください") from exc
    return result


#: 商品の公開時に使う分類タグと代表語を設定する
@router.put(
    "/workspace/product-tags", response_model=AssetTagDictionary, responses=domain_errors(403, 409)
)
def save_asset_tags(data: AssetTagDictionary, request: Request, actor: User, db: DB):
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
