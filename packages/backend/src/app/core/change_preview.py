"""商品更新と事前確認に共通する利用権の終了範囲と仕様差分を求める。"""

from app.core.diagnostics import asset_object
from app.core.offers import configured, normalize_offers, require_environment_lifetime_writes
from app.core.openapi_compatibility import compatibility_warnings
from app.core.releases import entries
from app.schemas.catalog.offers import Offer


def usage_terms(offer):
    """期限のみの変更では申請条件や提供中の利用権を取り消さない。"""
    return {key: value for key, value in offer.items() if key != "token_lifetime_minutes"}


def edit_scope(row, data):
    structural = (asset_object(row, "spec"), asset_object(row, "targets"), row.base_path or "") != (
        data.spec,
        data.targets,
        data.base_path,
    )
    previous = configured(row)
    offers = data.model_dump(exclude_none=True).get("offers")
    inherited = Offer.model_validate({"route": "legacy"}).model_dump(exclude_none=True)
    if offers is None:
        offers = {env: rule.copy() for env, rule in previous.items() if env in data.targets}
    else:
        for env in previous.keys() & data.targets.keys():
            submitted = data.offers.get(env)
            old = previous[env]
            for field in ("auto_department", "token_lifetime_minutes"):
                if field in old and (submitted is None or field not in submitted.model_fields_set):
                    offers.setdefault(env, inherited.copy())[field] = old[field]
    offers = normalize_offers(offers)
    require_environment_lifetime_writes(previous, offers, data.targets)
    changed = {
        env
        for env in previous.keys() | offers.keys()
        if usage_terms(previous.get(env, inherited)) != usage_terms(offers.get(env, inherited))
    }
    return structural, changed, offers


def definition_changes(before, after):
    old, new = entries(before), entries(after)
    for spec, manifest in ((before, old), (after, new)):
        manifest.update(
            {key: value for key, value in spec.items() if key not in ("paths", "components")}
        )
    return {
        "added": sorted(new.keys() - old.keys()),
        "removed": sorted(old.keys() - new.keys()),
        "changed": sorted(key for key in old.keys() & new.keys() if old[key] != new[key]),
        "warnings": compatibility_warnings(before, after),
        "definition_changed": before != after,
    }
