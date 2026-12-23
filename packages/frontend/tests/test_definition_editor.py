"""ファイル選択時の検証結果と編集中の定義を照合する。"""

import asyncio
from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest


def test_definition_editor_uses_latest_input(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """新しい入力を古い応答が上書きせず、検証済みのYAMLだけを対応する商品定義として再利用する。"""
    module = portal_module("actions.definition_preview")
    show = Mock()
    editor = module.DefinitionEditor(show)
    field = SimpleNamespace(value="old", isConnected=True, setAttribute=Mock(), removeAttribute=Mock())
    upload = SimpleNamespace(files=SimpleNamespace(length=0), value="")
    status = SimpleNamespace(textContent="")
    name = SimpleNamespace(value="")
    elements = {"name": name, "spec": field, "spec-file": upload, "spec-status": status}
    monkeypatch.setattr(module, "document", SimpleNamespace(getElementById=elements.__getitem__))
    response = {
        "yaml_text": "openapi: 3.1.0",
        "converted": True,
        "spec": {"openapi": "3.1.0", "info": {"title": "在庫"}},
    }

    async def scenario() -> None:
        pending: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()

        async def delayed(source: str, json_file: bool) -> dict[str, Any]:
            return await pending

        monkeypatch.setattr(module.products, "preview_definition", delayed)
        old = asyncio.create_task(editor.preview(field, upload, status, editor.revision))
        await asyncio.sleep(0)
        field.value = "new"
        editor.changed(SimpleNamespace(target=SimpleNamespace(id="spec"), type="input"))
        pending.set_result(response)
        await old
        assert field.value == "new" and status.textContent == "" and editor.checked is None
        show.assert_called_once_with("")
        validation = AsyncMock(return_value=response)
        monkeypatch.setattr(module.products, "preview_definition", validation)
        await editor.preview(field, upload, status, editor.revision)
        assert field.value == response["yaml_text"] and "YAMLに変換" in status.textContent
        assert name.value == "在庫"
        assert "OpenAPI 3.1.0" in show.call_args.args[0]
        assert await editor.definition() == response["spec"]
        validation.assert_awaited_once_with("new", False)
        validation.side_effect = module.client.ResponseError("#/info：version が必要です", status=422)
        field.value = "broken"
        editor.changed(SimpleNamespace(target=SimpleNamespace(id="spec"), type="input"))
        await editor.preview(field, upload, status, editor.revision)
        assert "#/info" in status.textContent and field.value == "broken"
        assert show.call_args.args == ("",)
        field.setAttribute.assert_called_once_with("aria-invalid", "true")
        with pytest.raises(module.client.FieldError, match="#/info"):
            await editor.definition()

    asyncio.run(scenario())


def test_reselect_yaml_replaces_invalid_upload(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """選び直したYAMLの読込中は進捗を示し、過去のエラーを片付けて検証済みの本文を表示する。"""
    module = portal_module("actions.definition_preview")
    editor = module.DefinitionEditor()
    field, upload = Mock(id="spec", value="", isConnected=True), Mock(id="spec-file")
    status = SimpleNamespace(textContent="")
    note = Mock(textContent="前の定義のエラー")
    feedback = Mock(textContent=note.textContent)
    elements = {
        "spec": field,
        "spec-file": upload,
        "spec-status": status,
        "spec-file-error": note,
        "action-feedback": feedback,
    }
    monkeypatch.setattr(module, "document", SimpleNamespace(getElementById=elements.get))
    source = "openapi: 3.1.0"
    upload.files.length = 1
    file = SimpleNamespace(name="定義.yaml", size=20, text=AsyncMock(return_value=source))
    upload.files.item.return_value = file
    validate = AsyncMock(
        return_value={"spec": {"openapi": "3.1.0"}, "yaml_text": source, "converted": False}
    )
    monkeypatch.setattr(module.products, "preview_definition", validate)

    async def scenario() -> None:
        editor.changed(SimpleNamespace(target=upload, type="change"))
        assert "確認しています" in status.textContent
        await asyncio.sleep(0)
        validate.assert_awaited_once_with(source, False)
        note.remove.assert_called_once()
        feedback.remove.assert_called_once()
        assert field.value == source and upload.value == ""
        assert status.textContent == "OpenAPI 3.1.0 の検証に成功しました。"
        feedback.textContent = "ほかの項目のエラー"
        file.text.side_effect = OSError("読込失敗")
        editor.changed(SimpleNamespace(target=upload, type="change"))
        await asyncio.sleep(0)
        assert "選び直してください" in status.textContent
        feedback.remove.assert_called_once()
        validate.assert_awaited_once()
        assert editor.checked is None
        field.isConnected = False
        await editor.preview(field, upload, status, editor.revision)
        assert "選び直してください" in status.textContent
        file.text.side_effect = None
        await editor.preview(field, upload, status, editor.revision)
        validate.assert_awaited_once()

    asyncio.run(scenario())


def test_save_rechecks_changed_or_oversized_definition(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """上限を超える貼り付けと保存直前の再編集を拒否し、別の内容の検証結果を登録に渡さない。"""
    module = portal_module("actions.definition_preview")
    editor = module.DefinitionEditor()
    field = SimpleNamespace(value="在" * 166667)
    upload = SimpleNamespace(files=SimpleNamespace(length=0))
    elements = {"spec": field, "spec-file": upload}
    monkeypatch.setattr(module, "document", SimpleNamespace(getElementById=elements.__getitem__))

    async def changed_during_save(source: str, json_file: bool) -> dict[str, Any]:
        field.value = "修正後の定義"
        editor.revision += 1
        return {"spec": {"openapi": "3.1.0"}}

    validate = AsyncMock(side_effect=changed_during_save)
    monkeypatch.setattr(module.products, "preview_definition", validate)
    with pytest.raises(module.client.FieldError, match="500KB"):
        asyncio.run(editor.definition())
    validate.assert_not_awaited()
    field.value = "openapi: 3.1.0"
    with pytest.raises(module.client.FieldError, match="定義が変更されました"):
        asyncio.run(editor.definition())
    validate.assert_awaited_once_with("openapi: 3.1.0", False)


def test_definition_summary_only_shows_explicit_current_examples(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """根拠のある入力例を表示し、既定値・拡張属性・外部参照を操作や例に数えない。"""
    fields = portal_module("content.openapi_fields")
    query = {"name": "warehouse", "in": "query"}
    operation = {
        "parameters": [
            {**query, "examples": {"ref": {"$ref": "#/components/examples/stock"}}},
            {"name": "old", "in": "query", "schema": {"default": "guessed"}},
            {"name": "flag", "in": "query", "schema": {"examples": [False]}},
            {"name": "private-header", "in": "header", "example": "not-in-preview"},
        ]
    }
    spec = {
        "openapi": "3.1.0",
        "paths": {
            "/current": {
                "parameters": [{**query, "example": "overridden"}],
                "get": operation,
                "x-info": {},
            },
            "/external": {"$ref": "https://example.test/spec"},
            "x-info": {"get": {}},
        },
        "components": {"examples": {"stock": {"value": "east-01"}}},
    }
    summary = fields.definition_summary(spec, True, "stock.json")
    for value in (
        "stock.json",
        "OpenAPI 3.1.0",
        "操作 1 件",
        "編集用YAML",
        "GET /current",
        '"east-01"',
        "false",
    ):
        assert value in summary
    for value in ("overridden", "guessed", "private-header", "not-in-preview", "/external", "x-info"):
        assert value not in summary
    no_paths = fields.definition_summary({"openapi": "3.0.3"}, False, "")
    assert no_paths == "OpenAPI 3.0.3\n操作 0 件"

    many = {"openapi": "3.1.0", "paths": {f"/path-{n:02d}": {"get": {}} for n in range(21)}}
    limited = fields.definition_summary(many, False, "")
    assert "操作 21 件（先頭 20 件を表示）" in limited
    assert limited.count("GET ") == 20 and "GET /path-20" not in limited


def test_definition_summary_error_does_not_change_success_or_save(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """表示用の概要を作れなくても正規の検証成功・YAML・保存用仕様は保持する。"""
    module = portal_module("actions.definition_preview")
    display = Mock()
    editor = module.DefinitionEditor(display)
    field = SimpleNamespace(value="OpenAPI", isConnected=True)
    upload = SimpleNamespace(files=SimpleNamespace(length=0), value="")
    status = SimpleNamespace(textContent="")
    elements = {"name": SimpleNamespace(value="既存値"), "spec": field, "spec-file": upload}
    monkeypatch.setattr(module, "document", SimpleNamespace(getElementById=elements.__getitem__))
    spec = {"openapi": "3.1.0", "info": {"title": "在庫"}}
    validate = AsyncMock(return_value={"spec": spec, "converted": True, "yaml_text": "validated"})
    monkeypatch.setattr(module.products, "preview_definition", validate)
    monkeypatch.setattr(module, "definition_summary", Mock(side_effect=TypeError("表示形式")))
    asyncio.run(editor.preview(field, upload, status, editor.revision))
    assert "検証に成功" in status.textContent and field.value == "validated"
    assert asyncio.run(editor.definition()) == spec
    assert "概要を表示できません" in display.call_args.args[0]
    validate.assert_awaited_once()
