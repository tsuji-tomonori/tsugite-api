"""同一商品・環境の共有利用権に限り、取消対象と確定結果を照合する。"""

from collections.abc import Mapping
from dataclasses import dataclass

_ENVIRONMENTS = frozenset(("sandbox", "staging", "production"))


@dataclass(frozen=True)
class ProviderScope:
    """既存画面を利用する、管理者・リーダーを兼ねない提供者の範囲。"""

    subject: str
    owners: frozenset[str]
    screens: frozenset[str]


@dataclass(frozen=True)
class GroupKey:
    """対象一覧から確定できた商品識別子と環境。"""

    asset_id: str
    environment: str


@dataclass(frozen=True)
class SharedGrant:
    """管理できる承認済みの共有利用権のうち、表示と確認に必要な項目。"""

    id: str
    group: GroupKey
    project: str
    project_name: str
    asset_name: str
    revision: int


@dataclass(frozen=True)
class Revocation:
    """開いた確認と一つの表示セッションに紐づく送信対象。"""

    grant: SharedGrant
    generation: object


@dataclass(frozen=True)
class Receipt:
    """更新応答と再取得の両方で確かめた、この画面だけの取消結果。"""

    revoked: SharedGrant
    remaining: tuple[SharedGrant, ...]


def _nonempty(value: object) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _strings(value: object) -> frozenset[str] | None:
    if not isinstance(value, list) or any(not _nonempty(item) for item in value):
        return None
    return frozenset(value)


def provider_scope(user: Mapping[str, object]) -> ProviderScope | None:
    """旧画面の対象をそのまま残し、既存提供者の単独ビューのみ拡張する。"""
    subject = _nonempty(user.get("subject"))
    owners = _strings(user.get("owners"))
    screens = _strings(user.get("allowed_screens"))
    if (
        subject
        and owners
        and screens
        and "managed-grants" in screens
        and user.get("admin") is False
        and user.get("auditor") is False
        and user.get("leads") == []
    ):
        return ProviderScope(subject, owners, screens)
    return None


def _targets_by_id(targets: object) -> dict[str, tuple[GroupKey, str]] | None:
    if not isinstance(targets, list) or getattr(targets, "total", len(targets)) != len(targets):
        return None
    by_id: dict[str, tuple[GroupKey, str]] = {}
    for row in targets:
        if not isinstance(row, dict):
            return None
        right_id = _nonempty(row.get("id"))
        asset_id = _nonempty(row.get("asset_id"))
        project = _nonempty(row.get("project"))
        env = _nonempty(row.get("environment"))
        if not right_id or not asset_id or not project or not env or env not in _ENVIRONMENTS:
            return None
        target = (GroupKey(asset_id, env), project)
        if by_id.setdefault(right_id, target) != target:
            return None
    return by_id


def _shared(
    row: Mapping[str, object], targets: Mapping[str, tuple[GroupKey, str]]
) -> SharedGrant | None:
    right_id = _nonempty(row.get("id"))
    project = _nonempty(row.get("project"))
    project_name = _nonempty(row.get("project_name"))
    asset_name = _nonempty(row.get("asset_name"))
    revision = row.get("revision")
    target = targets.get(right_id) if right_id is not None else None
    if (
        right_id is None
        or project is None
        or project_name is None
        or asset_name is None
        or not isinstance(revision, int)
        or isinstance(revision, bool)
        or revision < 1
        or target is None
        or row.get("environment") != target[0].environment
        or project != target[1]
    ):
        return None
    return SharedGrant(right_id, target[0], project, project_name, asset_name, revision)


def paired_grants(rows: object, targets: object) -> tuple[SharedGrant, ...] | None:
    """共有行を既存対象と完全一致させ、不一致や不完全な応答なら旧一覧へ戻す。"""
    by_id = _targets_by_id(targets)
    if not isinstance(rows, list) or by_id is None:
        return None
    if getattr(rows, "total", len(rows)) != len(rows):
        return None
    grants: list[SharedGrant] = []
    ids: set[str] = set()
    projects: set[tuple[GroupKey, str]] = set()
    for row in rows:
        if not isinstance(row, dict) or "subject" not in row:
            return None
        if row["subject"] is not None:
            if not _nonempty(row["subject"]):
                return None
            continue
        grant = _shared(row, by_id)
        if grant is None or grant.id in ids or (grant.group, grant.project) in projects:
            return None
        ids.add(grant.id)
        projects.add((grant.group, grant.project))
        grants.append(grant)
    return tuple(grants)


def group_members(paired: tuple[SharedGrant, ...], key: GroupKey) -> tuple[SharedGrant, ...]:
    """表示名ではなく、取得済みの商品ID・環境が共通の行を返す。"""
    return tuple(grant for grant in paired if grant.group == key)


def confirmed_response(body: object, grant: SharedGrant) -> bool:
    """同じ対象・範囲の取消後の版をサーバーが返したことだけを判定する。"""
    if not isinstance(body, dict) or "subject" not in body:
        return False
    revision = body.get("revision")
    return (
        body.get("id") == grant.id
        and body.get("asset_id") == grant.group.asset_id
        and body.get("project") == grant.project
        and body.get("environment") == grant.group.environment
        and body["subject"] is None
        and body.get("status") == "revoked"
        and isinstance(revision, int)
        and not isinstance(revision, bool)
        and revision == grant.revision + 1
    )


class GrantReview:
    """このルートで取得した共有行と、未確定の確認を一つだけ保持する。"""

    def __init__(self, scope: ProviderScope, grants: tuple[SharedGrant, ...]) -> None:
        self.scope = scope
        self.grants = grants
        self.selected: SharedGrant | None = None
        self.receipt: Receipt | None = None
        self._generation = object()
        self._open: Revocation | None = None
        self._pending: Revocation | None = None

    def invalidate(self) -> None:
        """読み直し・ルート移動・セッション変更で前回の状態を破棄する。"""
        self._generation = object()
        self.grants = ()
        self.selected = None
        self.receipt = None
        self._open = None
        self._pending = None

    def select_grant(self, grant: SharedGrant) -> bool:
        """取得済みで同一商品・環境の複数の共有行がある場合だけ、対象を選ぶ。"""
        if self._pending or grant not in self.grants or len(group_members(self.grants, grant.group)) < 2:
            return False
        self.selected = grant
        self.receipt = None
        self._open = None
        return True

    def clear_selection(self) -> bool:
        """送信待ちでない場合は、選択と一時表示を保たずに元の一覧へ戻る。"""
        if self._pending:
            return False
        self.selected = None
        self.receipt = None
        self._open = None
        return True

    def open(self) -> Revocation | None:
        """選択した一つの行をダイアログの確定対象にする。"""
        if self._pending or self._open or self.selected is None:
            return None
        self._open = Revocation(self.selected, self._generation)
        return self._open

    def cancel(self, dialog: Revocation) -> bool:
        """送信前にだけ確認を閉じる。取消のPOSTは行わない。"""
        if self._open is not dialog or self._pending:
            return False
        self._open = None
        return True

    def begin(self, dialog: Revocation, scope: ProviderScope | None, reason: str) -> bool:
        """同じ確認と既存の理由条件で、一つの確定送信だけを開始する。"""
        if (
            self._open is not dialog
            or self._pending
            or scope != self.scope
            or dialog.generation is not self._generation
            or self.selected != dialog.grant
            or not 1 <= len(reason.strip()) <= 1000
        ):
            return False
        self._pending = dialog
        return True

    def waiting(self, dialog: Revocation, scope: ProviderScope | None) -> bool:
        """同じ表示セッションで送信結果を待っていることを判定する。"""
        return (
            self._pending is dialog
            and self._open is dialog
            and scope == self.scope
            and self.selected == dialog.grant
            and dialog.generation is self._generation
        )

    def finish(
        self,
        dialog: Revocation,
        scope: ProviderScope | None,
        response: object,
        fresh: tuple[SharedGrant, ...] | None,
    ) -> Receipt | None:
        """再承認・取得不能・不一致では取消済みの表示を作らない。"""
        if not self.waiting(dialog, scope):
            if self._pending is dialog and scope != self.scope:
                self.invalidate()
            return None
        self._pending = None
        self._open = None
        self.selected = None
        self.grants = fresh or ()
        if fresh is not None and confirmed_response(response, dialog.grant):
            grant = dialog.grant
            if not any(row.id == grant.id for row in fresh):
                self.receipt = Receipt(grant, group_members(fresh, grant.group))
        return self.receipt
