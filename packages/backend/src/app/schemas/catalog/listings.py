"""商品の検索結果と詳細の応答型を定義する。"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

from app.schemas.base import DatabaseTime
from app.schemas.catalog.fields import Env
from app.schemas.catalog.tasks import TaskStage
from app.schemas.catalog.versions import Retirement
from app.schemas.product_contract import PublishedOffer, PublishedShape, ReleaseEntry
from app.schemas.review_flow import ReviewFlow


#: カタログ掲載APIの概要
class Listing(BaseModel):
    #: カタログ掲載APIの識別子
    id: str
    #: 呼び出しURLで使うAPI識別名
    slug: str | None = None
    #: 個人が責任を持つ場合の利用者識別子（未指定なら提供プロジェクト）
    responsible: str | None = Field(None, max_length=180)
    #: API名
    name: str
    #: 提供プロジェクトの識別子
    owner: str
    #: APIの用途・概要
    summary: str
    #: 商品を分類するタグ
    tags: list[str] = Field(default_factory=list[str])
    #: 利用できる提供環境
    environments: list[Env]
    #: 公開を待っている承認段階
    publication_stage: str | None = None
    #: 申請時の承認段階数
    publication_total: int | None = None
    #: 現在の承認段階（1始まり）
    publication_position: int | None = None
    #: カタログで公開中か
    published: bool
    #: 更新時の競合検出に使う版番号
    revision: int


#: 一覧で商品を比較するための公開情報
class CatalogItem(Listing):
    #: 登録、更新、公開のうち最後に記録された日時
    updated_at: DatabaseTime | None = None
    #: 同梱サンプルAPIを提供する商品か
    sample: bool = False


#: APIカタログの検索結果ページ
class CatalogPage(BaseModel):
    #: このページの商品に対する本人と所属プロジェクトの利用申請状態
    statuses: dict[str, list[str]] = Field(default_factory=dict)
    #: 検索条件に合う閲覧可能な商品に設定されたタグ候補
    available_tags: list[str] = Field(default_factory=list[str])
    #: このページの掲載API
    items: list[CatalogItem]
    #: ページ番号
    page: int
    #: 1ページの表示件数
    page_size: int
    #: 検索結果の総件数
    total: int


#: 閲覧者が審査できる公開申請
class ReviewListing(Listing):
    #: 公開申請を提出した利用者
    applicant: str | None = None
    #: 公開申請の受付日時
    submitted_at: str | None = None
    #: 現在の審査段階ごとの宛先と担当者
    tasks: list[TaskStage] = Field(default_factory=list[TaskStage])
    #: 公開審査中の各段階の担当と状態
    publication_nodes: list[dict[str, str]] = Field(default_factory=list[dict[str, str]])
    #: 現在の利用者が判断できる段階番号
    reviewable: list[int] = Field(default_factory=list[int])


#: 提供者が確認する環境別の版移行状況
class ProviderVersionStatus(BaseModel):
    """提供者に限定した版・環境単位の確定状況。"""

    #: UTCの集計時刻
    as_of: DatabaseTime
    #: 承認済み利用権レコード数
    approved_records: int
    #: 版の提供条件上有効な利用権レコード数
    effective_records: int | None
    #: 旧版の終了日時に到達したか
    deadline_reached: bool
    #: 掲載と対象環境が申請の条件を満たすか
    accepting_requests: bool
    #: 同じ提供者・商品の指定後継版識別子
    successor: str | None
    #: 指定後継版が同じ環境で公開・提供中か
    successor_published: bool | None


#: カタログ掲載APIの詳細
class Detail(ReviewListing):
    #: 並行提供する版の共通商品識別子
    version_root: str | None = None
    #: 環境ごとの公開版の終了予定と移行先
    retirements: dict[Env, Retirement] = Field(default_factory=dict[Env, Retirement])
    #: 編集・保存用のOpenAPI定義のYAML本文
    yaml_text: str
    #: 提供者に表示する環境・状態別の利用権と申請の件数
    access_counts: dict[str, dict[str, int]] = Field(default_factory=dict)
    #: 本商品提供者に限定する環境別の版移行状況
    provider_version_status: dict[Env, ProviderVersionStatus] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    #: 提供者に示す申請時点の承認順、または次回申請の予定順
    publication_steps: list[str] = Field(default_factory=list[str])
    #: 却下・取り下げ後に提供者へ示す次回の承認経路
    publication_next_flow: ReviewFlow | None = Field(default=None, exclude_if=lambda flow: flow is None)
    #: 未掲載の商品で直近の公開申請が終了した理由
    publication_outcome: Literal["rejected", "withdrawn"] | None = None
    #: 直近の公開申請を却下した理由
    publication_reason: str = ""
    #: 公開責任者または提供プロジェクトの表示名
    responsible_label: str = ""
    #: 公開申請時の提供ガイドライン
    publication_guidelines: str = ""
    #: 現在の利用者が公開判断できるか
    can_review_publication: bool = False
    #: 管理者が全環境の呼び出しを停止しているか
    suspended: bool = False
    #: 提供環境ごとの利用条件
    offers: Annotated[dict[str, Any], PublishedShape(dict[str, PublishedOffer])] = Field(
        default_factory=dict
    )
    #: API仕様の公開履歴
    releases: Annotated[list[dict[str, Any]], PublishedShape(list[ReleaseEntry])] = Field(
        default_factory=list[dict[str, Any]]
    )
    #: 公開版の変更説明
    release_note: str = ""
    #: 許可されたAPI操作
    allowed_operations: list[str] | None = None
    #: 本人が現在利用できる共有プロジェクト・環境に限った追加制限
    scoped_allowed_operations: list[dict[str, str | list[str]]] = Field(
        default_factory=list[dict[str, str | list[str]]]
    )
    #: 接続先APIの基底パス
    base_path: str = ""
    #: 環境別の接続先設定
    bindings: dict[str, str] = Field(default_factory=dict)
    #: 提供者が登録したOpenAPI仕様
    spec: dict[str, Any]
