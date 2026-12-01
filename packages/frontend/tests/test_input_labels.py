"""形式モデルから列挙した項目と条件を、入力部品が生成したDOMに照合する。"""

import json
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from test_components import elements, render

CASES = Path(__file__).resolve().parents[3] / "tests/formal/input_labels.json"


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        pytest.param(
            key, row, id=key, marks=pytest.mark.case_detail(f"入力項目 {key} の全条件を照合する")
        )
        for key, row in json.loads(CASES.read_text()).items()
    ],
)
def test_model_input_label(
    portal_module: Callable[[str], ModuleType], key: str, expected: list[bool]
) -> None:
    """項目ごとの全条件でテキスト・選択・複数行入力の必須属性と先頭ラベルを照合する。"""
    rule = portal_module("content.input_rules").input_rule
    field = portal_module("components.controls").field
    assert len(expected) == 4
    for index, wanted in enumerate(expected):
        required = rule(key, bool(index & 1), path=bool(index & 2))

        def view() -> None:
            field("名称", "text", required=required)
            field("説明", "body", textarea=True, required=required)
            field("種別", "choice", options=[("a", "甲")], required=required)
            field("既定", key)

        dom = elements(render(view)[1])
        for name in ("text", "body", "choice", key):
            control = dom[name]
            assert control.hasAttribute("required") is (expected[0] if name == key else wanted)
            assert control.parentNode.tagName == "label"
            assert control.parentNode.firstChild is dom[name + "-label"]
            assert dom[name + "-label"].firstChild.data


def test_openapi_parameter_requirement(portal_module: Callable[[str], ModuleType]) -> None:
    """パスとクエリの必須指定を切り替え、列挙と自由入力の両方で実際の描画を確認する。"""
    view = portal_module("components.api_docs").input_param
    cases = json.loads(CASES.read_text())["trial-param"]
    for index, wanted in enumerate(cases):
        for schema in ({}, {"enum": ["x"]}):
            param: dict[str, Any] = {
                "name": "code",
                "in": "path" if index & 2 else "query",
                "required": bool(index & 1),
                "schema": schema,
            }
            control = elements(render(view, {}, param, "code")[1])["code"]
            assert control.hasAttribute("required") is wanted
            label = control.parentNode.firstChild
            assert label.tagName == "span" and label.firstChild.data.startswith("code")
