"""標準属性と管理者が登録した属性を定義し、標準属性のキーを業務上の役割にも使う。"""

import json

from tsugite_db.models import DirectoryTree

PROJECT = "project"
DEPARTMENT = "department"
BUILTIN_FIELDS = {
    DEPARTMENT: {"key": DEPARTMENT, "label": "部署", "builtin": True, "public_values": True},
    PROJECT: {"key": PROJECT, "label": "プロジェクト", "builtin": True, "public_values": False},
}


def metadata_fields(db):
    row = db.get(DirectoryTree, "metadata")
    custom = json.loads(row.units) if row else {}
    return {key: effective_field(field) for key, field in (BUILTIN_FIELDS | custom).items()}


def effective_field(field):
    """個別値を導入した項目には新実装専用の既定値を復元する。"""
    result = {"leader_field": "", **field}
    default = result.pop("value_default", None)
    if default is not None:
        result["public_values"] = default.get("public_values") is True
        result["leader_field"] = default.get("leader_field", "") if not result["public_values"] else ""
    return result


def protected_field(field):
    """個別値設定を知らない旧版でも名称・関連名簿を広く開示しない形式で保存する。"""
    if not field.get("value_scopes"):
        return field
    return {
        **field,
        "value_default": {
            "public_values": field["public_values"],
            "leader_field": field["leader_field"],
        },
        "public_values": False,
        "leader_field": "",
    }


def metadata_for_viewer(fields, admin):
    """非管理者には値別設定の識別子を公開しない。"""
    return [
        {key: value for key, value in field.items() if admin or key != "value_scopes"}
        for field in fields.values()
    ]


def value_visibility(field, value_id):
    """項目の既存条件を基本とし、明示登録した値だけ上書きする。"""
    scope = field.get("value_scopes", {}).get(value_id)
    if scope == "all":
        return True, ""
    if scope == "assigned":
        return False, ""
    if isinstance(scope, str) and scope.startswith("leader:"):
        return False, scope.removeprefix("leader:")
    return field["public_values"], field.get("leader_field", "")


def parent_kind(kind):
    return DEPARTMENT if kind in BUILTIN_FIELDS else kind
