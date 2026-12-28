"""隔離試験専用のpytestプラグイン。通信とスクリプトを無効にした検査済みの写しを撮影する。"""

import json
import os
import re
import struct
from hashlib import sha256
from html import unescape
from pathlib import Path
from urllib.parse import unquote, urlsplit

import httpx
import pytest
from playwright.sync_api import Locator, Page, expect

from packages.tools.testing.evidence_mask import mask_text
from tests.support.demo_capture import _styles
from tests.support.demo_metadata import DemoFrame, DemoRun
from tests.support.guide_pages import MARKUP
from tests.support.portal_server import DEMO_ORIGINS
from tests.support.screen_baseline import PHASES
from tests.support.screenshots import SENSITIVE, source_sha
from tests.support.video import RECORDER
from tests.support.video.plan import BASELINE, Shot, program

DENIED = "隔離デモの撮影条件に一致しません"
AUTH = {"sign-in": "signin", "password": "new_password", "mfa": "setup"}
# 操作中の入力は一律には複製しない。文面の理解に必要な合成データだけを許可する。
SAMPLES = (
    "在庫",
    "確認",
    "架空の倉庫を棚卸し",
    "利用目的を確認した",
    "棚卸し業務の在庫を照合する用途のため承認します。",
    "TS-01",
    "JP17",
    "directory-invite@example.test",
    "合成 在庫担当",
    "合成 倉庫改善の担当",
    "本番前確認",
    "旧版の説明だけを更新します",
    "在庫の差分確認",
    "棚卸しビューア（合成）",
)
SNAPSHOT = (
    """([target, origin, path, access, policy]) => {
    if (location.origin !== origin || location.pathname !== "/" || location.search ||
        location.hash !== path || window.portalSession?.getItem("access") !== access ||
        window.portalSession?.getItem("portal_login") || !target.isConnected) return null;
    const screen = document.querySelector("#app .content")?.dataset.screen;
    const rect = target.getBoundingClientRect();
    const body = ("""
    + MARKUP
    + """)([target], policy);
    return [screen, document.documentElement.dataset.mode || "auto", body,
            [innerWidth,innerHeight], [rect.x,rect.y,rect.width,rect.height],
            Math.round(performance.now()*1000)];
}"""
)
FOCUS = """target => {
    for (const el of document.querySelectorAll("[data-scroll-position]")) {
        const [x, y] = el.dataset.scrollPosition.split(",").map(Number);
        el.scrollTo(x, y);
    }
    if (target.closest("dialog[open]")) {
        const d = target.closest("dialog");
        d.close();
        d.showModal();
    }
    target.scrollIntoView({block:"center",inline:"nearest",behavior:"instant"});
    const r = target.getBoundingClientRect();
    const control = target.closest("button, a, input, textarea, summary, select, label");
    let kind = "result";
    if (control?.matches("button, a, summary, input[type=checkbox], input[type=radio], label")) kind="click";
    else if (control?.matches("input, textarea")) kind="input";
    else if (control?.matches("select")) kind="select";
    return [[r.x,r.y,r.width,r.height],kind];
}"""


def check_demo(env: dict[str, str], root: Path) -> None:
    """撮影専用の新規SQLiteと、試験自身が起動したローカルの接続先だけを許可する。"""
    db = Path(env["DATABASE_URL"].removeprefix("sqlite:///"))
    if (
        env.get("TSUGITE_DEMO") != "1"
        or env["DATABASE_URL"] != f"sqlite:///{db}"
        or not db.is_absolute()
        or db.exists()
        or db.is_symlink()
        or not db.resolve().is_relative_to(root.resolve() / "db")
        or any(
            env.get(k)
            for k in (
                "AWS_LAMBDA_FUNCTION_NAME",
                "HUB_SETTINGS_PARAMETER",
                "CHAT_WORKER",
                "FRONTEND_DIST",
            )
        )
    ):
        raise ValueError(DENIED)
    if settings := env.get("HUB_SETTINGS_FILE"):
        path = Path(settings)
        if not path.resolve().is_relative_to(db.parent.resolve()):
            raise ValueError(DENIED)
        config = json.loads(path.read_bytes())
        if set(config) != {"targets"} or not all(
            t["kind"] == "https"
            and re.fullmatch(r"https://127\.0\.0\.1:\d+", t["address"])
            and not t.get("secret_arn")
            for t in config["targets"].values()
        ):
            raise ValueError(DENIED)


def safe_text(text: str) -> bool:
    """テキスト・属性と、複数の要素に分かれた表示文字の両方を検査する。"""
    decoded = unescape(unquote(text))
    for value in (decoded, re.sub("<[^>]+>", "", decoded)):
        if mask_text(value) != value or re.search(
            r"(?i:otpauth://)|[A-Z2-7]{16,}|ts[actu]_[\w-]{24,}", value
        ):
            return False
    return True


def caption_matches_screen(caption: str, body: str) -> bool:
    """字幕の操作名を、この場面の表示要素だけで作った写しの本文・ラベルと照合する。"""
    labels = ["".join(label.split()) for label in re.findall("［([^］]+)］", caption)]
    if not labels:
        return True
    # タグで分かれた表示名は連結する。別の画面の名前がIDやクラスに含まれても数えない。
    text = re.sub(r"<[^>]+>", "", body)
    names = re.findall(r' (?:aria-label|placeholder)="([^"]*)"', body)
    screen = "".join(unescape(text).split())
    controls = {"".join(unescape(name).split()) for name in names}
    return all(label in screen or label in controls for label in labels)


def session(page: Page, shot: Shot) -> tuple[str, str | None]:
    """発行元のデモサーバーに本人の役割と画面権限を照会し、認証情報は書き出さない。"""
    url = urlsplit(page.url)
    origin = f"{url.scheme}://{url.netloc}"
    if (
        origin not in DEMO_ORIGINS
        or not re.fullmatch(r"http://127\.0\.0\.1:\d+", origin)
        or url.path != "/"
        or url.query
        or page.context.cookies()
        or (url.fragment and not url.fragment.startswith("/"))
    ):
        raise ValueError(DENIED)
    screen = url.fragment.split("?")[0][1:] if url.fragment else "home"
    if not (screen.startswith(shot.route) if shot.route.endswith("/") else screen == shot.route):
        raise ValueError("対象外の画面です")
    token = page.evaluate("window.portalSession.getItem('access')")
    if shot.key in AUTH:
        if (
            token is not None
            or shot.role != "preauth"
            or not page.get_by_role("heading", name=PHASES[AUTH[shot.key]], exact=True).is_visible()
        ):
            raise ValueError("ログイン画面の状態が異なります")
    else:
        if not token:
            raise ValueError(DENIED)
        result = httpx.get(
            origin + "/api/me", headers={"Authorization": "Bearer " + token}, trust_env=False
        )
        if result.status_code != 200:
            raise ValueError(DENIED)
        user = result.json()
        roles = {
            "consumer": True,
            "provider": bool(user["owners"]),
            "leader": bool(user["leads"]),
            "admin": user["admin"],
            "auditor": user["auditor"],
        }
        if not roles.get(shot.role) or shot.route not in user["allowed_screens"]:
            raise ValueError("対象外の役割です")
    return origin, token


def snapshot(target: Locator, shot: Shot) -> tuple:
    """実画面から許可した要素だけを同時に読み出し、入力や秘密を含む写しを拒否する。"""
    page = target.page
    expect(target).to_be_visible()
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    url = page.url
    origin, token = session(page, shot)
    policy = {"sensitive": SENSITIVE, "samples": SAMPLES}
    fragment = urlsplit(url).fragment
    data = page.evaluate(
        SNAPSHOT, [target.element_handle(), origin, "#" + fragment if fragment else "", token, policy]
    )
    if not data or not data[2]:
        raise ValueError(DENIED)
    screen, theme, body, viewport, source, at = data
    if shot.key not in AUTH and screen != shot.route:
        raise ValueError("表示中の画面が異なります")
    if theme not in ("light", "dark", "auto") or not safe_text(body):
        raise ValueError("写しを安全に作成できません")
    if not caption_matches_screen(shot.text, body):
        raise ValueError("字幕の操作名が撮影した画面にありません")
    return theme, body, viewport, source, at


def photograph(target: Locator, shot: Shot, run: DemoRun, number: int) -> tuple[dict, bytes]:
    """静的な写しで対象を表示領域の中央に寄せ、画像上の位置と操作の種類を測る。"""
    theme, body, viewport, source, at = snapshot(target, shot)
    browser = target.page.context.browser
    if not browser:
        raise ValueError(DENIED)
    with browser.new_context(
        offline=True,
        java_script_enabled=False,
        service_workers="block",
        viewport={"width": viewport[0], "height": viewport[1]},
    ) as private:
        copy = private.new_page()
        copy.set_content(
            f'<!doctype html><html lang="ja" data-mode="{theme}">'
            "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; img-src data:; style-src 'unsafe-inline'\">"
            f"<style>{_styles()}</style><body>{body}</body></html>"
        )
        focus = copy.locator("[data-film-focus]")
        expect(focus).to_be_visible()
        rect, kind = focus.evaluate(FOCUS)
        png = copy.screenshot(animations="disabled")
        pixels = struct.unpack(">II", png[16:24])
    frame = DemoFrame(
        run, number, tuple(viewport), pixels, tuple(rect), at, tuple(source), sha256(png).hexdigest()
    )
    metadata = frame.metadata()
    if not metadata["highlight"]:
        raise ValueError("対象が表示範囲から外れました")
    metadata.pop("image")
    return {**metadata, "kind": kind, "theme": theme}, png


def pytest_sessionstart():
    """並列撮影中の再読み込みではPyodideの初期化も待つ。通常の回帰試験には適用しない。"""
    expect.set_options(timeout=20_000)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_protocol(item):
    """同一試験の合格をJUnitで確定するまで、素材は実行ごとの非公開領域にのみ置く。"""
    root = Path(os.environ["TSUGITE_VIDEO_RUN"])
    keys = set(json.loads((root / "selection.json").read_bytes()))
    expected = {s.key: s for s in program() if s.node == item.nodeid and s.key in keys}
    run_id = root.name
    commit = source_sha()
    roles = {shot.role for shot in expected.values()}
    runs = {role: DemoRun(commit, role) for role in roles}
    captured = set()

    def take(source: str, target: Locator, *identity) -> None:
        key = BASELINE[identity[0]][identity[1]] if source == "scene" else identity[0]
        shot = expected.get(key)
        if shot is None or shot.source != source:
            return
        if source == "scene":
            page = target.page
            if (page.viewport_size or {})["width"] != shot.width or page.locator("html").get_attribute(
                "data-mode"
            ) != shot.theme:
                return
            if identity[2] != shot.role:
                raise ValueError(DENIED)
        if key in captured:
            raise ValueError("手順を二重に記録しました")
        run = runs[shot.role]
        try:
            meta, png = photograph(target, shot, run, len(captured) + 1)
        except Exception as error:
            # Locatorの失敗出力や認証応答をログに渡さない。
            reason = (
                str(error)
                if type(error) is ValueError
                and str(error)
                in (
                    "対象外の画面です",
                    "対象外の役割です",
                    "ログイン画面の状態が異なります",
                    "表示中の画面が異なります",
                    "写しを安全に作成できません",
                    "字幕の操作名が撮影した画面にありません",
                    "対象が表示範囲から外れました",
                )
                else type(error).__name__
            )
            item.user_properties.append(("video_failure", f"{key} {reason}"))
            raise ValueError(DENIED) from None
        captured.add(key)
        with (root / f"{key}.png").open("xb") as output:
            output.write(png)
        row = {
            **meta,
            "key": key,
            "commit": commit,
            "run": run_id,
            "session": run.run_id.hex,
            "route": shot.route,
            "role": shot.role,
            "source": shot.source,
        }
        item.user_properties.append(("video_shot", json.dumps(row)))

    recording = RECORDER.set(take)
    try:
        return (yield)
    finally:
        RECORDER.reset(recording)
