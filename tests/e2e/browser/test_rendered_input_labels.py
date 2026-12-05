"""入力仕様から生成した状態を実ブラウザーで描画し、必須記号の位置と配色を検査する。"""

import json
import os
import shutil
from xml.etree import ElementTree

from playwright.sync_api import sync_playwright

from packages.frontend.tests.conftest import portal_module as portal_module
from packages.frontend.tests.test_components import render
from packages.tools.packaging.build_frontend import bundle_styles
from tests.formal.input_labels import EDITORS
from tests.support.editor_labels import editor_view
from tests.support.portal_server import ROOT
from tests.support.screenshots import capture_image


def test_required_label_colors(portal_module, request, tmp_path):
    """全項目の条件を表示部品に渡し、両配色でラベル先頭の赤い記号が必須時だけ見える。"""
    cases = json.loads((ROOT / "tests/formal/input_labels.json").read_text())
    field = portal_module("components.controls").field
    rule = portal_module("content.input_rules").input_rule
    expected = {}

    def controls():
        for key, row in cases.items():
            for i, wanted in enumerate(row):
                identifier = f"{key}-{i}"
                expected[identifier] = wanted
                field(key, identifier, required=rule(key, bool(i & 1), path=bool(i & 2)))

    css = tmp_path / "ui.css"
    shutil.copyfile(ROOT / "packages/frontend/public/ui.css", css)
    bundle_styles(ROOT / "packages/frontend/src/web_app", tmp_path)
    fixture = render(controls)[1]
    invite = render(portal_module("components.members").invite_form, ["finance"])[1]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page()
        page.set_content(fixture.toxml())
        page.add_style_tag(path=ROOT / "packages/frontend/public/ui.css")
        for mode, red in (("light", "rgb(180, 35, 24)"), ("dark", "rgb(255, 146, 138)")):
            page.evaluate("mode => document.documentElement.style.colorScheme = mode", mode)
            observed = page.locator("label").evaluate_all("""labels => labels.map(label => {
                const title = label.firstElementChild;
                const mark = getComputedStyle(title, '::before');
                return [label.control.id, label.control.required, title.tagName,
                        mark.content.split(' / ')[0], mark.color, mark.display, mark.visibility];
            })""")
            assert len(observed) == len(expected)
            for key, required, tag, content, color, display, visibility in observed:
                assert required is expected[key] and tag == "SPAN", key
                assert content == ('"*"' if required else "none"), key
                if required:
                    assert color == red and display != "none" and visibility == "visible", key
        for path, required in EDITORS.items():
            dom = render(editor_view(portal_module, path))[1]
            for element in dom.getElementsByTagName("*"):
                for name, value in element.attributes.items():
                    element.setAttribute(name, str(value))
            page.set_content(
                ElementTree.tostring(
                    ElementTree.fromstring(dom.toxml()), encoding="unicode", method="html"
                )
            )
            page.add_style_tag(path=css)
            for mode, red in (("light", "rgb(180, 35, 24)"), ("dark", "rgb(255, 146, 138)")):
                page.evaluate("mode => document.documentElement.style.colorScheme = mode", mode)
                observed = page.locator("input, select, textarea, fieldset > legend").evaluate_all(
                    """controls => controls.flatMap(control => {
                        const group = control.tagName === 'LEGEND';
                        const title = group ? control : control.labels[0]?.firstElementChild;
                        if (!title) return [];
                        let id = group ? control.parentElement.id : control.id;
                        if (id.startsWith('ppauto-')) {
                            const parent = title.parentElement.closest('[id]:not([id^="ppauto-"])');
                            id = parent?.id + '/' + title.textContent;
                        }
                        const mark = getComputedStyle(title, '::before');
                        return [[id, mark.content.split(' / ')[0], mark.color, mark.display, mark.visibility]];
                    })"""
                )
                marked = {key for key, content, *_ in observed if content == '"*"'}
                assert marked == set(required), (path, mode)
                for key, content, color, display, visibility in observed:
                    if content == '"*"':
                        assert color == red and display != "none" and visibility == "visible", (
                            path,
                            key,
                        )
        page.set_content(invite.toxml())
        page.add_style_tag(path=ROOT / "packages/frontend/public/ui.css")
        assert page.locator("form").is_visible()
        capture_image(
            request.node,
            "inputs",
            page.locator("form"),
            "required-input-labels",
            "ユーザー追加の氏名は必須、表示名は任意",
        )
        browser.close()
