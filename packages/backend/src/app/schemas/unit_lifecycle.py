"""unit_lifecycle のAPIで扱う入出力モデルを定義する。"""

from app.schemas.base import Input


#: 組織の移管先
class Transfer(Input):
    #: 移管先の部署またはプロジェクトの識別子
    destination: str
    #: 初回の移管確定に限り確定内容を返す
    receipt: bool = False


#: 移管・廃止の対象になる記録の種類ごとの件数
class LifecycleImpacts(Input):
    #: 移管対象の所属記録、または既存の廃止判定が参照する内部記録上の有効な直接所属者
    memberships: int
    #: 直下の部署・プロジェクト
    child_units: int
    #: 提供元または公開・審査設定が変わるAPI商品
    products: int
    #: 移管元を参照する承認経路の設定
    review_routes: int
    #: 移管元の利用申請または移管元を参照する承認待ち申請
    pending_requests: int
    #: 移管元の承認済み利用権の記録
    approved_grants: int
    #: 移管元で未失効として登録された認証情報
    credentials: int
    #: 接続先として設定されたプロジェクトの有無（0または1）
    connection_settings: int
    #: 有効な監視設定
    monitoring_rules: int
    #: 組織のトークン上限設定
    credential_limits: int


#: 組織の移管・廃止の読み取り専用プレビュー
class LifecyclePreview(Input):
    #: 移管元または廃止対象の識別子
    source: str
    #: 移管先の識別子。廃止の確認では未指定
    destination: str | None
    #: 対象に直接所属する現在の人数。確認できない場合はnull
    source_member_count: int | None
    #: 移管先に直接所属する現在の人数。対象外または確認できない場合はnull
    destination_member_count: int | None
    #: 内部の有効な直接所属だけを集計した移管後見込み。阻害がある場合は未確認
    projected_internal_member_count: int | None = None
    #: 影響範囲の集計。無効な移管先では集計しない
    impacts: LifecycleImpacts | None
    #: 確定前の確認で見つかった阻害理由
    blockers: list[str]
