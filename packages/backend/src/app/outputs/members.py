"""利用者とプロフィールの応答型を定義する。"""

from typing import NotRequired, TypedDict


#: 所属先で表示する利用者の情報
class PersonNames(TypedDict):
    #: メールアドレス
    email: str | None
    #: 氏名
    full_name: str | None
    #: 表示名
    display_name: str | None


#: 権限設定で選択する利用者
class MemberIdentity(TypedDict):
    #: 対象利用者の識別子
    subject: str
    #: ログイン名
    username: str


#: 権限設定の候補に表示する氏名
class NamedMember(MemberIdentity):
    #: 氏名
    full_name: str | None


#: 利用者の識別情報
class Person(MemberIdentity, PersonNames):
    pass


#: 編集用の利用者プロフィール
class MemberProfile(PersonNames):
    #: 利用者の識別子
    subject: str
    #: 更新時に照合する版番号
    revision: int


#: ポータル利用者
class Member(Person):
    #: 管理者権限を持つか
    admin: bool
    #: 所属プロジェクトの識別子
    project: NotRequired[str]
    #: 削除済みか
    deleted: NotRequired[bool]


#: 利用者一覧のページ
class MemberPage(TypedDict):
    #: このページの利用者
    items: list[Member]
    #: 次ページを取得するためのカーソル
    next: str
    #: 招待先に選べるプロジェクト
    projects: list[str]
