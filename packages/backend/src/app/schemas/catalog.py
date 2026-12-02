"""APIのリクエストとレスポンスの型を定義する。"""

import re
from typing import Annotated, Any, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_serializer,
    field_validator,
    model_validator,
)

from app.schemas.base import DatabaseTime, Input
from app.schemas.product_contract import (
    ApplicationEvidence,
    PublishedOffer,
    PublishedShape,
    ReleaseEntry,
)
from app.schemas.review_flow import ReviewFlow, ReviewStep

Env = Literal[
    #: 検証環境
    "sandbox",
    #: 準本番環境
    "staging",
    #: 本番環境
    "production",
]


AssetTag = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=40, pattern=r"^[^,、，\r\n]+$"),
]
FieldLabel = Annotated[str, Field(min_length=1, max_length=100)]
Answer = Annotated[str, Field(min_length=1, max_length=500)]
Route = Literal[
    #: 従来方式
    "legacy",
    #: 自動承認
    "auto",
    #: 提供者
    "provider",
    #: 部署
    "department",
    #: 部署承認後に提供者が承認
    "department_provider",
    #: 個別指定の承認経路
    "custom",
    #: 図で定義した承認経路
    "flow",
]


#: 商品編集画面から検証する定義
class DefinitionSource(BaseModel):
    model_config = ConfigDict(extra="forbid")
    #: YAMLまたはJSONの本文
    source: str = Field(max_length=500_000)
    #: JSONファイルとして選択されたか
    json_file: bool = False


#: 保存前に分類したい商品情報
class TagPreviewSource(DefinitionSource):
    #: 任意のOpenAPI本文
    source: str = Field(default="", max_length=500_000)
    #: 入力中のAPI名
    name: str = Field(default="", max_length=120)
    #: 入力中の用途・説明
    summary: str = Field(default="", max_length=1000)


#: 分類辞書に一致したタグ候補
class TagPreview(BaseModel):
    #: 関連度の高い順に並べた商品タグ
    tags: list[AssetTag]


#: 検証済みの商品定義
class DefinitionPreview(BaseModel):
    #: 商品に登録できる定義
    spec: dict[str, Any]
    #: 編集用のYAML本文
    yaml_text: str
    #: JSONから変換したか
    converted: bool


#: 利用申請の追加質問
class ApplicationField(Input):
    #: 申請画面の質問名
    label: FieldLabel
    #: 回答が必須か
    required: bool = True
    #: 申請で受理する回答の候補
    allowed_values: list[Answer] = Field(default_factory=list, max_length=100)


#: 管理者が設定する商品公開の条件
class PublicationPolicy(Input):
    #: 条件と先行段階を持つ承認フロー
    flow: ReviewFlow | None = None
    #: 提供ガイドラインの版（未設定は0）
    revision: int = Field(default=0, ge=0)
    #: 申請者と審査者が参照する提供指針
    guidelines: str = Field(default="", max_length=8000)
    #: 承認を必要とする順序
    steps: list[ReviewStep] = Field(default_factory=lambda: ["admin"], min_length=1, max_length=12)


#: 公開申請への判断
class PublicationDecision(Input):
    #: 判断するフロー内の段階番号（0始まり）
    node: int | None = Field(default=None, ge=0, lt=32)
    #: 承認する場合は真
    approved: bool
    #: 判断対象の商品版
    revision: int = Field(ge=1)
    #: 判断の理由
    reason: str = Field(min_length=1, max_length=1000)


#: 環境別の利用条件・承認設定
class Offer(Input):
    #: 条件と先行段階を持つ承認フロー
    flow: ReviewFlow | None = None
    #: 申請者に表示する案内
    instructions: str = Field("", max_length=4000)
    #: 利用規約の本文
    terms: str = Field("", max_length=8000)
    #: 申請の承認経路
    route: Route = "provider"
    #: 承認担当の順序
    steps: list[ReviewStep] = Field(default_factory=list[str], max_length=12)
    #: 追加の申請項目
    fields: list[ApplicationField] = Field(default_factory=list[ApplicationField], max_length=20)

    @model_validator(mode="after")
    def unique_labels(self) -> Self:
        if (self.route == "flow") != (self.flow is not None):
            raise ValueError("フローを使用する場合は承認経路を指定してください")
        if (self.route == "custom") != bool(self.steps):
            raise ValueError("カスタム承認には承認者を1段階以上設定してください")
        if len({f.label for f in self.fields}) != len(self.fields):
            raise ValueError("申請項目の名前が重複しています")
        return self


def reject_uuid_slug(value: str) -> str:
    if re.fullmatch(r"[0-9a-f]{32}", value):
        raise ValueError("UUIDと同じ形式のAPI識別名は指定できません")
    return value


ApiSlug = Annotated[
    str,
    Field(min_length=1, max_length=63, pattern=r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$"),
    AfterValidator(reject_uuid_slug),
]


#: APIのカタログ登録と編集に共通する項目
class ListingInput(Input):
    #: 提供プロジェクトの識別子
    owner: str = Field(min_length=1, max_length=63)
    #: 個人が責任を持つ場合の利用者識別子（未指定なら提供プロジェクト）
    responsible: str | None = Field(None, max_length=180)
    #: API名
    name: str = Field(min_length=1, max_length=120)
    #: APIの用途・概要
    summary: str = Field(min_length=1, max_length=1000)
    #: 商品を分類するタグ
    tags: list[AssetTag] = Field(default_factory=list[AssetTag], max_length=20)

    #: 環境別の接続先
    targets: dict[Env, str] = Field(min_length=1, max_length=3)
    #: 接続先APIの基底パス
    base_path: str = Field("", pattern=r"^(?:/[A-Za-z0-9_-]+)*$", max_length=300)
    #: 提供者が登録したOpenAPI仕様
    spec: dict[str, Any]
    #: 提供環境ごとの利用条件
    offers: dict[Env, Offer] | None = None
    #: 公開版の変更説明
    release_note: str = Field("", max_length=2000)

    @field_validator("tags")
    @classmethod
    def unique_tags(cls, tags: list[str]) -> list[str]:
        """入力順を保ち、同じタグを一件にまとめる。"""
        return list(dict.fromkeys(tags))


#: カタログに登録済みのAPIを編集する入力
class Register(ListingInput):
    #: 呼び出しURLで使うAPI識別名
    slug: ApiSlug | None = None


#: APIをカタログへ新規登録する入力
class NewListing(ListingInput):
    #: 呼び出しURLで使う一意なAPI識別名
    slug: ApiSlug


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


#: APIカタログの検索結果ページ
class CatalogPage(BaseModel):
    #: 検索条件に合う閲覧可能な商品に設定されたタグ候補
    available_tags: list[str] = Field(default_factory=list[str])
    #: このページの掲載API
    items: list[Listing]
    #: ページ番号
    page: int
    #: 1ページの表示件数
    page_size: int
    #: 検索結果の総件数
    total: int


#: 審査段階の宛先と実務担当
class TaskStage(BaseModel):
    #: チャットで共有できる段階固有のタスク識別子
    task_id: str = ""
    #: 段階番号
    node: int
    #: 承認先の指定
    reviewer: str
    #: 担当者を設定できるプロジェクト
    project: str
    #: 指名された所属者の識別子
    subject: str | None = None
    #: 指名された所属者の表示名
    label: str = ""


TaskKind = Literal[
    #: 利用審査
    "access",
    #: 公開審査
    "publication",
]


#: 審査段階の担当変更
class TaskAssignment(Input):
    #: 申請の種類
    kind: TaskKind
    #: 申請の識別子
    key: str = Field(min_length=1, max_length=180)
    #: 段階番号
    node: int = Field(ge=0, lt=32)
    #: 申請の版
    revision: int = Field(ge=1)
    #: 新しい担当者（解除時は空値）
    subject: str | None = Field(max_length=180)


#: 閲覧者が審査できる公開申請
class ReviewListing(Listing):
    #: 現在の審査段階ごとの宛先と担当者
    tasks: list[TaskStage] = Field(default_factory=list[TaskStage])
    #: 公開審査中の各段階の担当と状態
    publication_nodes: list[dict[str, str]] = Field(default_factory=list[dict[str, str]])
    #: 現在の利用者が判断できる段階番号
    reviewable: list[int] = Field(default_factory=list[int])


#: カタログ掲載APIの詳細
class Detail(ReviewListing):
    #: 編集・保存用のOpenAPI定義のYAML本文
    yaml_text: str
    #: 提供者に表示する環境・状態別の利用権と申請の件数
    access_counts: dict[str, dict[str, int]] = Field(default_factory=dict)
    #: 提供者に示す申請時点の承認順、または次回申請の予定順
    publication_steps: list[str] = Field(default_factory=list[str])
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
    #: 接続先APIの基底パス
    base_path: str = ""
    #: 環境別の接続先設定
    bindings: dict[str, str] = Field(default_factory=dict)
    #: 提供者が登録したOpenAPI仕様
    spec: dict[str, Any]


#: API利用申請の入力
class Apply(Input):
    #: 利用規約に同意したか
    terms_accepted: bool = False
    #: 申請者が確認した利用条件の版
    offer_version: str = ""
    #: 追加の申請項目に対する回答
    answers: dict[FieldLabel, Answer] = Field(default_factory=dict, max_length=20)
    #: 個人として申請するか
    personal: bool = False
    #: 利用を申請するプロジェクトの識別子
    project: str = Field(pattern=r"^[a-z][a-z0-9-]{0,62}$")
    #: 提供環境
    environment: Env
    #: 利用申請の理由
    reason: str = Field(min_length=1, max_length=1000)


#: 利用申請への処理指示
class Decision(Input):
    #: 判断するフロー内の段階番号（0始まり）
    node: int | None = Field(default=None, ge=0, lt=32)
    #: 申請への処理（承認・却下・取り下げ・取消）
    action: Literal[
        #: 承認
        "approve",
        #: 却下
        "reject",
        #: 取消
        "revoke",
        #: 取り下げ
        "withdraw",
    ]
    #: 更新時の競合検出に使う版番号
    revision: int = Field(ge=1)
    #: 審査・取り下げ・取消の理由
    reason: str = Field(min_length=1, max_length=1000)


#: API利用申請と審査状態
class Right(BaseModel):
    #: 現在の審査段階ごとの宛先と担当者
    tasks: list[TaskStage] = Field(default_factory=list[TaskStage])
    model_config = ConfigDict(from_attributes=True)
    #: 現在の利用者が判断できる段階番号
    reviewable: list[int] = Field(default_factory=list[int])
    #: 利用申請・利用権の識別子
    id: str
    #: カタログ掲載APIの識別子
    asset_id: str
    #: 利用プロジェクトの識別子
    project: str
    #: 提供環境
    environment: Env
    #: 利用申請の理由
    reason: str
    #: 対象利用者の識別子
    subject: str | None = None
    #: 申請者の識別子
    applicant: str | None = None
    #: カタログ掲載APIの名称
    asset_name: str = ""
    #: 審査・取消の理由
    decision_reason: str | None = None
    #: 申請時に保存した利用条件・回答・審査履歴
    application: Annotated[dict[str, Any], PublishedShape(ApplicationEvidence)] = Field(
        default_factory=dict
    )
    #: 現在の承認担当
    stage: str | None = None
    #: 利用申請の審査状態
    status: Literal[
        #: 審査待ち
        "pending",
        #: 承認済み
        "approved",
        #: 却下済み
        "rejected",
        #: 取消済み
        "revoked",
        #: 取り下げ済み
        "withdrawn",
    ]
    #: 更新時の競合検出に使う版番号
    revision: int

    @field_serializer("application")
    def public_application(self, evidence: dict[str, Any]) -> dict[str, Any]:
        return {key: value for key, value in evidence.items() if key != "assignments"}


#: 管理画面で取り消せる承認済みの利用権
class ManagedGrant(BaseModel):
    #: 利用権の識別子
    id: str
    #: 更新時の競合検出に使う版番号
    revision: int
    #: APIの商品名
    asset_name: str
    #: 利用プロジェクトの識別子
    project: str
    #: 利用プロジェクトの名称
    project_name: str
    #: 提供環境
    environment: Env
    #: 個人利用権を持つ利用者の識別子
    subject: str | None
    #: 個人利用権を持つ利用者の表示名
    holder_name: str | None


#: 監査履歴の明細
class Audit(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    #: 監査対象の操作日時
    at: DatabaseTime
    #: 操作した利用者・システムの識別子
    actor: str
    #: 操作の対象となった利用者の識別子
    target_subject: str | None = None
    #: 利用プロジェクトの識別子
    project: str
    #: 提供プロジェクトの識別子
    owner: str
    #: カタログ掲載APIの識別子
    asset_id: str
    #: 提供環境
    environment: str
    #: 操作種別
    action: str
    #: 監査記録の詳細
    detail: str
    #: リクエスト識別子
    request_id: str


#: 未保存のフローに適用する試行条件
class FlowTrial(Input):
    #: 試行する承認経路
    flow: ReviewFlow
    #: 公開申請の設定を試すか
    publication: bool
    #: 提供プロジェクト
    owner: str = Field(min_length=1, max_length=63)
    #: 想定する申請者
    applicant: str = Field(min_length=1, max_length=180)
    #: 申請元プロジェクト
    project: str = Field(min_length=1, max_length=63)
    #: 想定する所属部署
    department: str = Field(default="", max_length=63)
    #: 想定する対象環境
    environment: Env
