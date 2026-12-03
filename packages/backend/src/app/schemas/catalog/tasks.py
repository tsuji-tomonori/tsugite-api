"""審査段階と実務担当の型を定義する。"""

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.base import Input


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
