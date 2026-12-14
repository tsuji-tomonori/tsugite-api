"""架空データで追試した業務画面から、操作と通信を行わない全体表示を作る。"""

import os
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

from playwright.sync_api import Locator, expect

from packages.tools.testing.evidence_mask import mask_text
from tests.support.portal_server import ROOT
from tests.support.screenshots import PRIVATE_CONTEXTS

MARKUP = """targets => {
    const root = document.querySelector("#app");
    const target = targets[0];
    if (targets.length !== 1 || !root || !root.contains(target) ||
        root.getAttribute("aria-busy") === "true" || !target.checkVisibility()) return null;
    const tags = new Set((
        "a article aside b br button caption code dd details div dl dt em fieldset figcaption figure " +
        "footer form h1 h2 h3 h4 header hr i input label legend li main nav ol option p pre section " +
        "select small span strong summary table tbody td textarea th thead tr ul"
    ).split(" "));
    function copy(node) {
        if (node.nodeType === Node.TEXT_NODE) return document.createTextNode(node.data);
        if (node.nodeType !== Node.ELEMENT_NODE || node.hidden ||
            ["script", "style", "template", "iframe", "object"].includes(node.localName)) return null;
        const name = node.localName;
        if (name !== "option" && !node.checkVisibility() && getComputedStyle(node).display !== "contents") return null;
        const element = document.createElement(tags.has(name) ? name : "span");
        for (const attr of ["class", "dir", "scope", "colspan", "rowspan", "aria-label", "data-nav"]) {
            if (node.hasAttribute(attr)) element.setAttribute(attr, node.getAttribute(attr));
        }
        if (node === target) { element.id = "guide-target"; element.dataset.guideTarget = ""; }
        if (name === "details") element.open = node.open;
        if (name === "input") {
            if (node.type === "hidden") return null;
            element.type = ["checkbox", "radio"].includes(node.type) ? node.type : "text";
            if (node.checked) element.setAttribute("checked", "");
        }
        if (name === "option" && node.selected) element.setAttribute("selected", "");
        if (["button", "input", "textarea", "select"].includes(name)) element.disabled = true;
        if (!["input", "textarea", "pre", "code"].includes(name)) {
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
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; font-src 'self'; base-uri 'none'; form-action 'none'">
<title>使い方ガイドの画面例 | 継手API</title>
<link rel="stylesheet" href="/cloudscape.css"><link rel="stylesheet" href="/ui.css">
<link rel="stylesheet" href="/governance.css"><link rel="stylesheet" href="/chat.css">
</head><body class="guide-whole">"""


def guide_page(target: Locator, *steps: str) -> None:
    """ローカルの業務画面を閲覧専用のHTMLにし、各手順のリンク先へ保存する。"""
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
