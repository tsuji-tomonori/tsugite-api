"""承認したタスクで初回掲載を確認したときだけ、その場で読める受領メッセージを作る。"""

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

from apis import client, products
from js import window
from runtime.portal_ui import ctx, route


@dataclass(frozen=True)
class PublicationReview:
    location: str
    access: Any = field(repr=False)
    person: dict[str, Any]
    source: dict[str, Any]
    board: dict[str, Any] = field(repr=False)
    generation: object | None


@dataclass(frozen=True)
class PublicationNotice:
    access: Any = field(repr=False)
    person: dict[str, Any]
    text: str


def queue_publication_notice(review: PublicationReview, text: str) -> None:
    """一覧に戻った同じセッションだけが読める、未表示の一時結果を用意する。"""
    if text and same_review(review) and (board := ctx.get("board")):
        board["publication_notice"] = PublicationNotice(review.access, review.person, text)


def show_publication_notice(board: dict[str, Any]) -> None:
    """権限を再取得した一覧で、本人の受領票を一度だけ表示する。"""
    notice = board.pop("publication_notice", None)
    if (
        isinstance(notice, PublicationNotice)
        and client.store.getItem("access") == notice.access
        and ctx.get("me") == notice.person
    ):
        ctx.update(message=notice.text, error=False)


def asset_identity(row: dict[str, Any]) -> tuple[Any, ...]:
    """同じ商品・提供者・掲載対象かを照合する。"""
    return tuple(row.get(k) for k in ("id", "owner", "name", "environments"))


def first_publication(asset: dict[str, Any], approved: bool, field_id: str) -> PublicationReview | None:
    """デモではない一覧内の公開審査から、初回掲載の確認に使う資料を控える。"""
    board = ctx.get("board") or {}
    source = board.get("review_asset") or {}
    if not (
        approved
        and field_id.startswith("reason-publication-")
        and (ctx.get("config") or {}).get("demo") is False
        and route().startswith("tasks/")
        and board.get("anchor")
        and board.get("selected")
        and asset_identity(source) == asset_identity(asset)
        and type(asset.get("revision")) is int
        and source.get("revision") == asset["revision"]
        and source.get("published") is False
        and source.get("releases") == []
    ):
        return None
    access, person = client.store.getItem("access"), ctx.get("me") or {}
    if not access or not person.get("subject"):
        return None
    return PublicationReview(
        str(window.location.hash),
        access,
        deepcopy(person),
        deepcopy(source),
        board,
        ctx.get("navigation_read_generation"),
    )


def same_review(review: PublicationReview) -> bool:
    """画面・セッション・閲覧範囲が変わったら結果を渡さない。"""
    return (
        str(window.location.hash) == review.location
        and client.store.getItem("access") == review.access
        and ctx.get("me") == review.person
    )


def open_review(review: PublicationReview) -> bool:
    """待機中に別のタスクを開いたり、同じ画面を取得し直したりしていないか確かめる。"""
    return (
        same_review(review)
        and ctx.get("board") is review.board
        and ctx.get("navigation_read_generation") is review.generation
    )


def first_release_version(
    review: PublicationReview, decision: dict[str, Any], readback: dict[str, Any]
) -> str:
    """同じ改訂を読み戻せた場合だけ、登録済みの仕様と第1版の版名を照合する。"""
    if not (
        asset_identity(readback) == asset_identity(decision)
        and readback.get("published") is True
        and readback.get("revision") == decision["revision"]
        and readback.get("spec") == review.source.get("spec")
    ):
        return ""
    releases = readback.get("releases") or []
    if len(releases) != 1 or releases[0].get("number") != 1:
        return ""
    release = releases[0]
    spec = readback.get("spec") or {}
    version = spec.get("info", {}).get("version")
    if (
        isinstance(version, str)
        and version
        and release.get("api_version") == version
        and release.get("openapi") == spec.get("openapi")
    ):
        return version
    return ""


async def publication_message(
    review: PublicationReview, response: tuple[dict[str, Any], str], reason: str
) -> str:
    """実接続を通った最終承認と同じ版から、一度だけ表示する受領メッセージを作る。"""
    decision, request_id = response
    revision = decision.get("revision")
    if not (
        decision.get("published") is True
        and decision.get("publication_stage") is None
        and request_id
        and type(revision) is int
        and revision > review.source["revision"]
        and asset_identity(decision) == asset_identity(review.source)
        and open_review(review)
    ):
        return ""
    try:
        readback = await products.asset(decision["id"])
    except client.ResponseError:
        return ""
    if not open_review(review):
        return ""
    if version := first_release_version(review, decision, readback):
        return (
            f"{decision['name']}：公開版 {version}（第1版）を掲載しました。"
            f"公開時の接続確認：成功。判断理由：{reason}。リクエストID：{request_id}"
        )
    return ""
