"""承認担当、分岐条件と合流に必要な先行段階を検証する。"""

from typing import Annotated, Literal

from pydantic import AfterValidator, Field

from app.schemas.base import Input

ReviewStep = Annotated[
    str,
    Field(
        pattern=r"^(admin|project_leader|provider|department|(unit|member)/[a-z][a-z0-9-]{0,62}|person/[a-zA-Z0-9_.@+-]{1,180})$"
    ),
]


#: 申請を受け付けた時点で評価する分岐条件
class ReviewCondition(Input):
    #: 判定に用いる申請属性
    field: Literal["environment", "project", "department"]
    #: 属性と比較する値
    value: str = Field(min_length=1, max_length=63)
    #: 値を含む場合に段階を実行するか
    matches: bool = True


#: 承認フロー内の一つの段階
class ReviewNode(Input):
    #: 審査できる担当
    reviewer: ReviewStep
    #: すべて完了している必要がある先行段階の添字
    after: list[int] = Field(default_factory=list[int], max_length=32)
    #: この段階を実行する条件
    when: ReviewCondition | None = None


def validate_edges(nodes: list[ReviewNode]) -> list[ReviewNode]:
    for index, node in enumerate(nodes):
        if len(set(node.after)) != len(node.after) or any(i < 0 or i >= index for i in node.after):
            raise ValueError("先行段階は前にある段階から重複せずに選んでください")
        if (
            node.when
            and node.when.field == "environment"
            and node.when.value not in {"sandbox", "staging", "production"}
        ):
            raise ValueError("分岐条件の環境を確認してください")
    return nodes


ReviewFlow = Annotated[
    list[ReviewNode], Field(min_length=1, max_length=32), AfterValidator(validate_edges)
]
