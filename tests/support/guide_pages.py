"""架空データで追試した業務画面から、操作と通信を行わない全体表示を作る。"""

import os
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

from playwright.sync_api import Locator, expect

from packages.tools.testing.evidence_mask import mask_text
from tests.support.portal_server import ROOT
from tests.support.screenshots import PRIVATE_CONTEXTS
from tests.support.video import RECORDER

MARKUP = r"""(targets, film = null) => {
    const root = document.querySelector("#app");
    const target = targets[0];
    if (targets.length !== 1 || !root || !root.contains(target) ||
        (!film && target.closest('[inert], .guide-preview, [data-screen^="guide"]')) ||
        root.getAttribute("aria-busy") === "true" || !target.checkVisibility()) return null;
    const tags = new Set((
        "a article aside b br button caption code dd details div dl dt em fieldset figcaption figure " +
        "footer form h1 h2 h3 h4 header hr i input kbd label legend li main nav ol option p pre section " +
        "select small span strong summary table tbody td textarea th thead tr ul time progress mark dialog"
    ).split(" "));
    // 閲覧用HTMLでは画面幅を変えられるよう、同じ選択肢を表すタブと選択欄を組で残す。
    // 映像と非表示のままの項目には適用しない。
    const responsive = new Set();
    if (!film) {
        for (const tabs of root.querySelectorAll(".choice-tabs")) {
            const field = tabs.nextElementSibling;
            const select = field?.matches("select") ? field : field?.querySelector(":scope > select");
            if (!select || tabs.dataset.choiceFor !== select.id ||
                !["cred-mode", "grant-kind", "inquiry-scope"].includes(select.id) ||
                !(tabs.checkVisibility() || select.checkVisibility())) continue;
            for (const part of [tabs, field, select, ...tabs.querySelectorAll(":scope > button"),
                                 ...field.querySelectorAll(":scope > span")]) responsive.add(part);
        }
    }
    function copy(node) {
        if (node.nodeType === Node.TEXT_NODE) return document.createTextNode(node.data);
        if (node.nodeType !== Node.ELEMENT_NODE || node.hidden ||
            ["script", "style", "template", "iframe", "object"].includes(node.localName)) return null;
        if (film && node.matches(film.sensitive) && node.localName !== "input") return null;
        const name = node.localName;
        if (film && name === "option" && !node.selected) return null;
        if (name !== "option" && !responsive.has(node) && !node.checkVisibility() &&
            getComputedStyle(node).display !== "contents") return null;
        const diagram = film && node.matches("img#publication-diagram") &&
            node.closest("#publication-flow") && node.src.startsWith("data:image/svg+xml,");
        const element = document.createElement(diagram || tags.has(name) ? name : "span");
        if (diagram) {
            const svg = decodeURIComponent(node.src.slice("data:image/svg+xml,".length));
            const drawing = new DOMParser().parseFromString(svg, "image/svg+xml");
            if (drawing.documentElement.localName !== "svg" || /url\s*\(|@import/i.test(svg) ||
                [...drawing.querySelectorAll("*")].some(el =>
                    !["svg","style","rect","path","text","g","title"].includes(el.localName) ||
                    [...el.attributes].some(a => /^on|href|src/i.test(a.name)))) return null;
            element.src = node.src;
        }
        for (const attr of ["class", "dir", "scope", "colspan", "rowspan", "role", "aria-label",
            "aria-current", "aria-pressed", "aria-expanded", "aria-selected", "aria-disabled",
            "data-nav", "data-screen", "data-icon", "data-reached", "placeholder"]) {
            if (node.hasAttribute(attr)) element.setAttribute(attr, node.getAttribute(attr));
        }
        if (node === root || (film && node.id)) element.id = node.id;
        if (node === target) {
            if (film) element.dataset.filmFocus = "";
            else { element.id = "guide-target"; element.dataset.guideTarget = ""; }
        }
        if (film && (node.scrollLeft || node.scrollTop))
            element.dataset.scrollPosition = [node.scrollLeft, node.scrollTop].join(",");
        if (name === "details" || name === "dialog") element.open = node.open;
        if (name === "progress") { element.max = node.max; element.value = node.value; }
        if (name === "input") {
            if (node.type === "hidden") return null;
            element.type = ["checkbox", "radio"].includes(node.type) ? node.type : "text";
            if (node.checked) element.setAttribute("checked", "");
        }
        if (name === "option" && node.selected) element.setAttribute("selected", "");
        if (["button", "input", "textarea", "select"].includes(name))
            element.disabled = !film || node.disabled;
        if (film && ["input", "textarea"].includes(name) && !node.matches(film.sensitive)
            && film.samples.includes(node.value)) {
            if (name === "input") element.setAttribute("value", node.value);
            else element.textContent = node.value;
        }
        if (!["input", "textarea"].includes(name) && (film || !["pre", "code"].includes(name))) {
            for (const child of node.childNodes) {
                const clean = copy(child);
                if (clean) element.append(clean);
            }
        }
        return element;
    }
    return copy(root).outerHTML;
}"""

HEAD = """<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; font-src 'self'; img-src data:; base-uri 'none'; form-action 'none'">
<title>使い方ガイドの画面例 | 継手API</title>
<link rel="stylesheet" href="/vendor/cloudscape-fonts/fonts.css">
<link rel="stylesheet" href="/cloudscape.css"><link rel="stylesheet" href="/ui.css">
<link rel="stylesheet" href="/governance.css"><link rel="stylesheet" href="/chat.css">
</head><body class="guide-whole">"""


def guide_page(target: Locator, *steps: str) -> None:
    """ローカルの業務画面を閲覧専用のHTMLにし、各手順のリンク先へ保存する。"""
    if recorder := RECORDER.get():
        for step in steps:
            recorder("guide", target, step)
        return
    page = target.page
    if page.context in PRIVATE_CONTEXTS or urlsplit(page.url).hostname != "127.0.0.1":
        return
    deadline = monotonic() + 5
    while True:
        expect(target).to_be_visible(timeout=max(1, int(1000 * (deadline - monotonic()))))
        body = target.evaluate_all(MARKUP)
        if body is not None:
            break
        if monotonic() >= deadline:
            raise AssertionError(f"描画完了後に手順の操作箇所を特定できません: {steps}")
        page.evaluate("() => new Promise(resolve => requestAnimationFrame(resolve))")
    assert "data-guide-target=" in body
    folder = Path(os.environ.get("TSUGITE_GUIDE_PAGES", ROOT / "artifacts/guide-pages"))
    folder.mkdir(parents=True, exist_ok=True)
    for step in steps:
        (folder / f"{step}.html").write_text(
            HEAD + mask_text(body) + "</body></html>\n", encoding="utf-8", newline="\n"
        )
