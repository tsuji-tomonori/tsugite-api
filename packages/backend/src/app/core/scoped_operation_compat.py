"""旧版の名前付き呼び出しを、追加制限に対応していない間も安全側に倒す。"""

from sqlalchemy import func, select
from sqlalchemy.orm import aliased
from tsugite_db.models import CredentialRule, ScopedOperationRule


def marker_keys(asset_id, subject):
    """従来の本人別制限と、その実値の保管場所を返す。"""
    suffix = asset_id + "/" + subject
    return "person/" + suffix, "person-shadow/" + suffix


def actual_global_rule(db, asset_id, subject):
    """新しい判定では互換マーカーではなく元の全体制限を参照する。"""
    original, shadow = marker_keys(asset_id, subject)
    return db.get(CredentialRule, shadow) or db.get(CredentialRule, original)


def has_global_restrictions(db, asset_id):
    """互換マーカーだけを除外し、明示した本人別の既存制限は維持する。"""
    legacy_prefix, shadow_prefix = marker_keys(asset_id, "")
    shadow = aliased(CredentialRule)
    shadow_for_row = (
        select(shadow.id)
        .where(shadow.id == "person-shadow/" + func.substr(CredentialRule.id, len("person/") + 1))
        .exists()
    )
    return (
        db.scalar(
            select(CredentialRule.id)
            .where(
                CredentialRule.ops.is_not(None),
                CredentialRule.id.startswith(shadow_prefix)
                | (CredentialRule.id.startswith(legacy_prefix) & ~shadow_for_row),
            )
            .limit(1)
        )
        is not None
    )


def update_legacy_guard(db, asset_id, subject):
    """対象本人の追加制限が一つでもあれば、旧版の本人判定用の拒否を維持する。"""
    original, shadow_key = marker_keys(asset_id, subject)
    marker = db.get(CredentialRule, original)
    shadow = db.get(CredentialRule, shadow_key)
    active = (
        db.scalar(
            select(ScopedOperationRule.asset_id)
            .where(
                ScopedOperationRule.asset_id == asset_id,
                ScopedOperationRule.subject == subject,
            )
            .limit(1)
        )
        is not None
    )
    if active:
        if shadow is None:
            shadow = CredentialRule(id=shadow_key, ops=marker.ops if marker else None)
            db.add(shadow)
        else:
            shadow.revision += 1
        if marker is None:
            marker = CredentialRule(id=original, ops="[]")
            db.add(marker)
        else:
            marker.revision += 1
            marker.ops = "[]"
    elif shadow is not None:
        if marker is None:
            marker = CredentialRule(id=original)
            db.add(marker)
        marker.ops = shadow.ops
        db.delete(shadow)
