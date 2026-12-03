"""組織ごとのAPI利用実績の応答型を定義する。"""

from typing import TypedDict

from app.outputs.workspace import Affiliation


#: プロジェクト別の呼び出し件数
class ByProject(TypedDict):
    #: 利用プロジェクトの識別子
    project: str
    #: 呼び出し件数
    calls: int


#: API別の呼び出し件数
class ByAPI(TypedDict):
    #: カタログ掲載APIの識別子
    asset_id: str
    #: API名
    name: str
    #: 呼び出し件数
    calls: int


#: 組織のAPI利用実績
class Usage(TypedDict):
    #: 部署・プロジェクトの識別子
    unit_id: str
    #: 対象組織に所属する利用者
    members: list[Affiliation]
    #: 呼び出し件数
    calls: int
    #: エラー応答件数
    errors: int
    #: プロジェクト別の利用実績
    by_project: list[ByProject]
    #: API別の利用実績
    by_api: list[ByAPI]
