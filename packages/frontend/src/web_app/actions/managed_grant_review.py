"""提供者の同一商品に絞った共有利用権の確認と確定結果を扱う。"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal
from urllib.parse import quote

from apis import access, activity, client, session
from components.managed_grant_group import (
    GrantReview,
    ProviderScope,
    Receipt,
    Revocation,
    SharedGrant,
    paired_grants,
    provider_scope,
)

OpenStatus = Literal["ready", "fallback", "stale"]
ReviewStatus = Literal["confirmed", "unverified", "refresh-required", "not-sent", "ignored", "stale"]


@dataclass(frozen=True)
class ReviewResult:
    """同一の表示範囲で実際に取得した一覧と、一時表示できる取消の結果。"""

    status: ReviewStatus
    rows: list[dict[str, Any]] | None = None
    receipt: Receipt | None = None


def _request_key(grant: SharedGrant) -> str | None:
    parts = (grant.group.asset_id, grant.project, grant.group.environment)
    if any(
        not part or part in (".", "..") or "/" in part or "\\" in part for part in parts
    ) or grant.id != "/".join(parts):
        return None
    return "/".join(quote(part, safe="") for part in parts)


async def _revoke(grant: SharedGrant, key: str, reason: str) -> object:
    # 既存の共有利用権の判断APIだけを使い、通常の全利用ルートの読取処理は変えない。
    return await client.request_object(
        "/requests/" + key, "POST", {"action": "revoke", "revision": grant.revision, "reason": reason}
    )


async def _available[T](read: Awaitable[T]) -> T | None:
    try:
        return await read
    except client.ResponseError as error:
        if error.status == 401:
            raise
        return None
    except client.FieldError:
        return None


def _ordinary_rows(value: object) -> list[dict[str, Any]] | None:
    if not isinstance(value, list) or getattr(value, "total", len(value)) != len(value):
        return None
    for row in value:
        if not isinstance(row, dict) or "subject" not in row:
            return None
        if any(not isinstance(row.get(key), str) for key in ("id", "asset_name", "project_name")):
            return None
        if row.get("environment") not in ("sandbox", "staging", "production"):
            return None
        revision = row.get("revision")
        if not isinstance(revision, int) or isinstance(revision, bool) or revision < 1:
            return None
        subject = row["subject"]
        if subject is not None and (
            not isinstance(subject, str) or not subject or not isinstance(row.get("holder_name"), str)
        ):
            return None
    return value


class ManagedGrantComparison:
    """一つの表示期間で開いた比較だけが通信結果を受け取る。"""

    def __init__(self, current_scope: Callable[[], ProviderScope | None]) -> None:
        self._current_scope = current_scope
        self._epoch = object()
        self.review: GrantReview | None = None

    def invalidate(self) -> None:
        """同じURLに戻った場合も、以前の選択や遅い通信結果を使わない。"""
        self._epoch = object()
        if self.review is not None:
            self.review.invalidate()
        self.review = None

    def _current(self, epoch: object, scope: ProviderScope) -> bool:
        return epoch is self._epoch and self._current_scope() == scope

    def _discard(self, epoch: object) -> None:
        if epoch is self._epoch:
            self.invalidate()

    async def open(self, ordinary_rows: object) -> OpenStatus:
        """既存一覧を変えず、単独提供者の完全照合ができたときだけ比較を開く。"""
        self.invalidate()
        epoch = self._epoch
        scope = self._current_scope()
        if scope is None:
            return "fallback"
        try:
            targets = await _available(activity.targets())
            if not self._current(epoch, scope):
                self._discard(epoch)
                return "stale"
            if targets is None:
                return "fallback"
            user = await _available(session.me())
        except client.ResponseError:
            current = self._current(epoch, scope)
            self._discard(epoch)
            if current:
                raise
            return "stale"
        if not self._current(epoch, scope) or (user is not None and provider_scope(user) != scope):
            self._discard(epoch)
            return "stale"
        if user is None:
            return "fallback"
        grants = paired_grants(ordinary_rows, targets)
        if (
            not grants
            or any(_request_key(grant) is None for grant in grants)
            or len({grant.group for grant in grants}) == len(grants)
        ):
            return "fallback"
        self.review = GrantReview(scope, grants)
        return "ready"

    async def confirm(self, dialog: Revocation, reason: str) -> ReviewResult:
        """一回だけ確定し、確認不能なら自動再送せず、結果を表示しない。"""
        view = self.review
        epoch = self._epoch
        scope = self._current_scope()
        normalized = reason.strip()
        if view is None or scope is None:
            self._discard(epoch)
            return ReviewResult("stale")
        key = _request_key(dialog.grant)
        if key is None or not view.begin(dialog, scope, normalized):
            return ReviewResult("ignored")
        try:
            user = await _available(session.me())
            if not self._current(epoch, scope) or (user is not None and provider_scope(user) != scope):
                self._discard(epoch)
                return ReviewResult("stale")
            if user is None:
                self._discard(epoch)
                return ReviewResult("not-sent")
            response = await _available(_revoke(dialog.grant, key, normalized))
            if not self._current(epoch, scope):
                self._discard(epoch)
                return ReviewResult("stale")
            return await self._refresh(epoch, view, dialog, response)
        except client.ResponseError:
            current = self._current(epoch, scope)
            self._discard(epoch)
            if current:
                raise
            return ReviewResult("stale")

    async def _refresh(
        self, epoch: object, view: GrantReview, dialog: Revocation, response: object
    ) -> ReviewResult:
        scope = view.scope
        latest = _ordinary_rows(await _available(access.managed_grants()))
        if not self._current(epoch, scope):
            self._discard(epoch)
            return ReviewResult("stale")
        targets = await _available(activity.targets()) if latest is not None else None
        if not self._current(epoch, scope):
            self._discard(epoch)
            return ReviewResult("stale")
        user = await _available(session.me())
        if not self._current(epoch, scope) or (user is not None and provider_scope(user) != scope):
            self._discard(epoch)
            return ReviewResult("stale")
        if user is None or latest is None:
            self._discard(epoch)
            return ReviewResult("refresh-required")
        fresh = paired_grants(latest, targets)
        if fresh is None or any(row["id"] == dialog.grant.id for row in latest):
            response = None
        receipt = view.finish(dialog, scope, response, fresh)
        if receipt is None:
            self._discard(epoch)
            return ReviewResult("unverified", rows=latest)
        return ReviewResult("confirmed", rows=latest, receipt=receipt)
