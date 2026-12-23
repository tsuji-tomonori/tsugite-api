"""商品所有の変更と問い合わせ担当の失効を同時に確定する。"""

from sqlalchemy import update
from tsugite_db.models import ProviderInquiry


def revoke_for_asset(db, asset):
    """古い担当者の返信と競合する版番号の更新を商品変更と一緒に記録する。"""
    db.execute(
        update(ProviderInquiry)
        .where(
            ProviderInquiry.asset_id == asset.id,
            ProviderInquiry.owner == asset.owner,
            ProviderInquiry.assignee.is_not(None),
        )
        .values(assignee=None, revision=ProviderInquiry.revision + 1)
    )
