"""隔離した架空の利用者の検証済み画面だけを、通信しない別タブで撮影する。"""

import hashlib
import os
import re
import subprocess
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import Browser, Locator, Page

from packages.tools.testing.evidence_mask import mask_text
from tests.support.guide_pages import MARKUP
from tests.support.portal_server import ROOT, serve_portal
from tests.support.screenshots import PRIVATE_CONTEXTS, SENSITIVE

SCREENS = {
    "catalog": "APIカタログ",
    "api": "APIの詳細",
    "apply": "利用申請",
    "mine": "自分の申請",
}
VIEWPORT = {"width": 390, "height": 844}
DENIED = "デモ撮影の条件を満たしていません"

SNAPSHOT = (
    """async ([origin, digest, sensitive, target]) => {
    const heading = document.querySelector("#app .content h1");
    const session = window.portalSession;
    const access = session?.getItem("access");
    if (location.origin !== origin || location.pathname !== "/" || location.search ||
        !access || session.getItem("portal_login") || !heading ||
        document.querySelector(sensitive)) return null;
    const route = location.hash.slice(2);
    if (route.startsWith("api/") && !document.querySelector(".doc-operation")) return null;
    if (!location.hash.startsWith("#/") ||
        !/^(catalog|mine|(api|apply)\\/[a-f0-9]{32})$/.test(route)) return null;
    const body = ("""
    + MARKUP
    + """)([target ?? heading]);
    const title = heading.innerText;
    const text = document.querySelector("#app").textContent;
    const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(access));
    if (new Uint8Array(hash).toHex() !== digest || !body) return null;
    return [route.split("/")[0], title, text, body];
}"""
)


def _snapshot(page: Page, origin: str, digest: str, target: Locator | None) -> tuple[str, str]:
    """認証・描画状態と同じ時点の静的な写しを検査する。"""
    if not page.url.startswith(origin + "/#/") or page.context.cookies():
        raise ValueError(DENIED)
    handle = target.element_handle() if target is not None else None
    result = page.evaluate(SNAPSHOT, [origin, digest, SENSITIVE, handle])
    if not result:
        raise ValueError(DENIED)
    screen, title, text, body = result
    if screen not in SCREENS or (screen != "api" and title != SCREENS[screen]):
        raise ValueError(DENIED)
    for value in (text, body):
        if mask_text(value) != value or re.search(r"(?i:otpauth://)|[A-Z2-7]{16,}", value):
            raise ValueError(DENIED)
    return SCREENS[screen], body


def _render(browser: Browser, frames: list[tuple[str, str]], output: Path) -> None:
    """検証済みの写し以外を録画用コンテキストに渡さず、全素材を一括で確定する。"""
    styles = "\n".join(
        (ROOT / "packages/frontend/dist" / name).read_text(encoding="utf-8")
        for name in ("cloudscape.css", "ui.css", "governance.css", "chat.css")
    )
    styles += "#guide-target:not(h1){outline:3px solid #cf2638;outline-offset:2px}"
    with TemporaryDirectory(dir=output.parent) as staging:
        folder = Path(staging)
        with browser.new_context(
            offline=True,
            java_script_enabled=False,
            viewport=VIEWPORT,
            record_video_dir=folder,
            record_video_size=VIEWPORT,
        ) as context:
            preview = context.new_page()
            for number, (_, body) in enumerate(frames, 1):
                preview.set_content(
                    f'<!doctype html><html lang="ja"><style>{styles}</style><body>{body}'
                )
                target = preview.locator("#guide-target:not(h1)")
                if target.count():
                    target.evaluate("el => el.scrollIntoView({block:'center',inline:'nearest'})")
                preview.screenshot(path=folder / f"{number}.png", animations="disabled")
            video = preview.video
        if video is None or not video.path().stat().st_size:
            raise ValueError(DENIED)
        video.path().rename(folder / "preview.webm")
        (folder / "captions.txt").write_text(
            "".join(label + "\n" for label, _ in frames), encoding="utf-8"
        )
        folder.rename(output)


@contextmanager
def demo_recording(browser: Browser, directory: Path) -> Iterator[tuple[Page, Callable[..., None]]]:
    """新しいデモDBと利用チーム専用のタブを用意し、正常終了した区間だけを残す。"""
    output = directory.resolve() / "demo-media"
    if output.exists() or any(output.is_relative_to(ROOT / name) for name in ("artifacts", "evidence")):
        raise ValueError(DENIED)
    frames: list[tuple[str, str]] = []
    with TemporaryDirectory() as temp:
        env = {
            "PATH": os.environ["PATH"],
            "TSUGITE_DEMO": "1",
            "DATABASE_URL": f"sqlite:///{temp}/demo.db",
        }
        with (
            serve_portal(env, log=subprocess.DEVNULL) as origin,
            browser.new_context(viewport=VIEWPORT, service_workers="block") as context,
        ):
            PRIVATE_CONTEXTS.add(context)
            context.route(
                "**/*",
                lambda route: (
                    route.continue_() if route.request.url.startswith(origin + "/") else route.abort()
                ),
            )
            page = context.new_page()
            page.goto(origin)
            with page.expect_response(origin + "/api/demo/consumer") as login:
                page.get_by_role("button", name="利用チーム", exact=True).click()
            digest = hashlib.sha256(login.value.json()["access_token"].encode()).hexdigest()
            page.get_by_role("heading", name="ホーム", exact=True).wait_for()
            failed = False

            def capture(target: Locator | None = None) -> None:
                nonlocal failed
                try:
                    frames.append(_snapshot(page, origin, digest, target))
                except Exception:
                    failed = True
                    raise ValueError(DENIED) from None

            try:
                yield page, capture
            except Exception:
                raise ValueError(DENIED) from None
    if failed or not frames:
        raise ValueError(DENIED)
    _render(browser, frames, output)
