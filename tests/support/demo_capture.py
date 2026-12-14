"""隔離した架空の利用者の検証済み画面だけを、通信しない別タブで撮影する。"""

import hashlib
import json
import os
import re
import struct
import subprocess
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import Browser, Locator, Page, expect

from packages.tools.testing.evidence_mask import mask_text
from tests.support.demo_metadata import DemoFrame, DemoRun, DemoStep, manifest
from tests.support.guide_pages import MARKUP
from tests.support.portal_server import ROOT, serve_portal
from tests.support.screenshots import PRIVATE_CONTEXTS, SENSITIVE, source_sha

SCREENS = {
    "catalog": "APIカタログ",
    "api": "APIの詳細",
    "apply": "利用申請",
    "mine": "自分の申請",
}
VIEWPORT = {"width": 390, "height": 844}
DENIED = "デモ撮影の条件を満たしていません"

SNAPSHOT = (
    """async ([origin, digest, sensitive, target, operation]) => {
    const heading = document.querySelector("#app .content h1");
    const session = window.portalSession;
    const access = session?.getItem("access");
    if (location.origin !== origin || location.pathname !== "/" || location.search ||
        !access || session.getItem("portal_login") || !heading ||
        document.querySelector(sensitive)) return null;
    const hashRoute = location.hash.slice(2);
    // この隔離試作でのみ発生する二つの条件。未知の値や追記したパラメーターは禁止。
    const route = operation && [
        "catalog?q=" + encodeURIComponent("棚卸し"), "catalog?tag=" + encodeURIComponent("棚卸")
    ].includes(hashRoute) ? "catalog" : hashRoute;
    if (operation) {
        const fields = document.querySelectorAll("input:not([type=radio],[type=checkbox]), textarea");
        for (const field of fields) {
            if (!field.value || (field.id === "search" && field.value === "棚卸し") ||
                (field.id === "reason" && field.value === "倉庫の棚卸し")) continue;
            return null;
        }
    }
    if (route.startsWith("api/") && !document.querySelector(".doc-operation")) return null;
    if (!location.hash.startsWith("#/") ||
        !/^(catalog|mine|(api|apply)\\/[a-f0-9]{32})$/.test(route)) return null;
    const box = target?.getBoundingClientRect();
    const geometry = [Math.round(performance.now() * 1000), innerWidth, innerHeight,
        box ? [box.x, box.y, box.width, box.height] : null];
    const body = ("""
    + MARKUP
    + """)([target ?? heading]);
    const title = heading.innerText;
    const text = document.querySelector("#app").textContent;
    const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(access));
    if (new Uint8Array(hash).toHex() !== digest || !body) return null;
    return [route.split("/")[0], title, text, body, geometry];
}"""
)


def _snapshot(
    page: Page, origin: str, digest: str, target: Locator | None, *, operation: bool = False
) -> tuple[str, str, list]:
    """認証・描画状態と同じ時点の静的な写しを検査する。"""
    if page.context not in PRIVATE_CONTEXTS or not re.fullmatch(
        r"http://127[.]0[.]0[.]1:[0-9]+", origin
    ):
        raise ValueError(DENIED)
    if not page.url.startswith(origin + "/#/") or page.context.cookies():
        raise ValueError(DENIED)
    handle = target.element_handle() if target is not None else None
    result = page.evaluate(SNAPSHOT, [origin, digest, SENSITIVE, handle, operation])
    if not result:
        raise ValueError(DENIED)
    screen, title, text, body, geometry = result
    if screen not in SCREENS or (screen != "api" and title != SCREENS[screen]):
        raise ValueError(DENIED)
    for value in (text, body):
        if mask_text(value) != value or re.search(r"(?i:otpauth://)|[A-Z2-7]{16,}", value):
            raise ValueError(DENIED)
    return SCREENS[screen], body, geometry


def _styles() -> str:
    return "\n".join(
        (ROOT / "packages/frontend/dist" / name).read_text(encoding="utf-8")
        for name in ("cloudscape.css", "ui.css", "governance.css", "chat.css")
    )


class DemoCapture:
    """操作前後は静的複製だけを画像化し、従来の字幕用六場面と分離する。"""

    def __init__(self, page: Page, origin: str, digest: str, preview: Page | None):
        self.page, self.origin, self.digest = page, origin, digest
        self.preview = preview
        self.failed = False
        self.frames: list[tuple[str, str]] = []
        self.run = DemoRun(source_sha(), "consumer") if preview else None
        self.steps: list[DemoStep] = []
        self.images: list[bytes] = []
        self.styles = _styles() if preview else ""

    def __call__(self, target: Locator | None = None) -> None:
        try:
            title, body, _ = _snapshot(self.page, self.origin, self.digest, target)
            self.frames.append((title, body))
        except Exception:
            self.failed = True
            raise ValueError(DENIED) from None

    def _image(self, target: Locator | None) -> DemoFrame:
        preview = self.preview
        if preview is None or not self.run or preview.context not in PRIVATE_CONTEXTS:
            raise ValueError(DENIED)
        _, body, (at, width, height, live) = _snapshot(
            self.page, self.origin, self.digest, target, operation=True
        )
        preview.set_viewport_size({"width": width, "height": height})
        preview.set_content(f'<!doctype html><html lang="ja"><style>{self.styles}</style><body>{body}')
        rect = None
        if live is not None:
            rect = preview.locator("#guide-target").evaluate("""el => {
                el.scrollIntoView({block:"nearest", inline:"nearest"});
                const r = el.getBoundingClientRect();
                return [r.x, r.y, r.width, r.height];
            }""")
        png = preview.screenshot(animations="disabled")
        self.images.append(png)
        return DemoFrame(
            self.run,
            len(self.images),
            (width, height),
            struct.unpack(">II", png[16:24]),
            tuple(rect) if rect else None,
            at,
            tuple(live) if live else None,
            hashlib.sha256(png).hexdigest(),
        )

    @contextmanager
    def operation(self, step_id: str, action: str, target: Locator) -> Iterator[None]:
        """成功判定を含む実操作の前後を別々に検査し、失敗した実行は一括で破棄する。"""
        if self.run is None:
            yield
            return
        try:
            if target.page != self.page:
                raise ValueError(DENIED)
            target.scroll_into_view_if_needed()
            before = self._image(target)
            yield
            expect(self.page.locator("#app")).not_to_have_attribute("aria-busy", "true")
            after = self._image(target if target.is_visible() else None)
            self.steps.append(DemoStep(step_id, action, before, after, True))
        except Exception:
            self.failed = True
            raise ValueError(DENIED) from None

    def stage(self, folder: Path) -> None:
        """全検査通過時だけ隔離した実行別の領域に保存し、通常の証跡に混在させない。"""
        data = manifest(self.run, self.steps)
        if not data:
            return
        root = folder / data["run_id"]
        assets = root / "demo-media"
        assets.mkdir(parents=True)
        frames = [frame for step in self.steps for frame in (step.before, step.after)]
        for frame, image in zip(frames, self.images, strict=True):
            if hashlib.sha256(image).hexdigest() != frame.sha256:
                raise ValueError(DENIED)
            (assets / f"{frame.number}.png").write_bytes(image)
        (root / "manifest.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _render(browser: Browser, capture: DemoCapture, output: Path) -> None:
    """検証済みの写し以外を録画用コンテキストに渡さず、全素材を一括で確定する。"""
    frames = capture.frames
    styles = _styles()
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
        capture.stage(folder)
        folder.rename(output)


@contextmanager
def demo_recording(
    browser: Browser, directory: Path, *, operations: bool = False, scale: int = 1
) -> Iterator[tuple[Page, DemoCapture]]:
    """新しいデモDBと利用チーム専用のタブを用意し、正常終了した区間だけを残す。"""
    output = directory.resolve() / "demo-media"
    if type(scale) is not int or scale not in (1, 2):
        raise ValueError(DENIED)
    if output.exists() or any(output.is_relative_to(ROOT / name) for name in ("artifacts", "evidence")):
        raise ValueError(DENIED)
    with TemporaryDirectory() as temp:
        env = {
            "PATH": os.environ["PATH"],
            "TSUGITE_DEMO": "1",
            "DATABASE_URL": f"sqlite:///{temp}/demo.db",
        }
        with (
            ExitStack() as stack,
            serve_portal(env, log=subprocess.DEVNULL) as origin,
            browser.new_context(
                viewport=VIEWPORT, service_workers="block", device_scale_factor=scale
            ) as context,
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
            preview = None
            if operations:
                isolated = stack.enter_context(
                    browser.new_context(
                        offline=True,
                        java_script_enabled=False,
                        service_workers="block",
                        device_scale_factor=scale,
                    )
                )
                PRIVATE_CONTEXTS.add(isolated)
                preview = isolated.new_page()
            capture = DemoCapture(page, origin, digest, preview)
            try:
                yield page, capture
            except Exception:
                raise ValueError(DENIED) from None
    if capture.failed or not capture.frames:
        raise ValueError(DENIED)
    _render(browser, capture, output)
