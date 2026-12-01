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
    editor = module.DefinitionEditor()
    field = SimpleNamespace(value="old", isConnected=True, setAttribute=Mock(), removeAttribute=Mock())
    upload = SimpleNamespace(files=SimpleNamespace(length=0), value="")
    status = SimpleNamespace(textContent="")
    elements = {"spec": field, "spec-file": upload, "spec-status": status}
    monkeypatch.setattr(module, "document", SimpleNamespace(getElementById=elements.__getitem__))
    response = {"yaml_text": "openapi: 3.1.0", "converted": True, "spec": {"openapi": "3.1.0"}}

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
        validation = AsyncMock(return_value=response)
        monkeypatch.setattr(module.products, "preview_definition", validation)
        await editor.preview(field, upload, status, editor.revision)
        assert field.value == response["yaml_text"] and "YAMLに変換" in status.textContent
        assert await editor.definition() == response["spec"]
        validation.assert_awaited_once_with("new", False)
        validation.side_effect = module.client.ResponseError("#/info：version が必要です", status=422)
        field.value = "broken"
        editor.changed(SimpleNamespace(target=SimpleNamespace(id="spec"), type="input"))
        await editor.preview(field, upload, status, editor.revision)
        assert "#/info" in status.textContent and field.value == "broken"
        field.setAttribute.assert_called_once_with("aria-invalid", "true")
        with pytest.raises(module.client.FieldError, match="#/info"):
            await editor.definition()

    asyncio.run(scenario())
