"""掲載前のOpenAPI検証と修正箇所の表示を扱う。"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

from apis import client, products
from content.openapi_fields import definition_summary
from js import document

_SUMMARY_ERRORS = (TypeError, ValueError, AttributeError, KeyError, OverflowError, RecursionError)


class DefinitionEditor:
    """編集中の定義と検証結果を同じ入力に対応付ける。"""

    def __init__(self, show_summary: Callable[[str], None] | None = None) -> None:
        self.show_summary = show_summary
        self.revision = 0
        self.checked: str | None = None
        self.spec: dict[str, Any] = {}

    def changed(self, event: Any) -> None:
        """入力の更新で古い判定を無効にし、ファイル選択・編集確定時に検証する。"""
        self.revision += 1
        self.checked = None
        field = document.getElementById("spec")
        upload = document.getElementById("spec-file")
        status = document.getElementById("spec-status")
        if event.target.id == "spec":
            upload.value = ""
        status.textContent = ""
        if self.show_summary:
            self.show_summary("")
        if event.type == "change":
            for control in (field, upload):
                note = document.getElementById(str(control.id) + "-error")
                if note:
                    feedback = document.getElementById("action-feedback")
                    if feedback and feedback.textContent == note.textContent:
                        feedback.remove()
                    note.remove()
                control.removeAttribute("aria-invalid")
                control.setAttribute("aria-describedby", "spec-status")
            status.textContent = "OpenAPI定義を確認しています…"
            asyncio.ensure_future(self.preview(field, upload, status, self.revision))

    async def read(self, field: Any, upload: Any) -> tuple[str, bool]:
        """ファイルまたは貼り付け欄から検証対象の本文を取得する。"""
        if not upload.files.length:
            source = str(field.value)
            if len(source.encode()) > 500_000:
                raise client.FieldError({"spec": "定義は500KB以内にしてください。"})
            return source, False
        file = upload.files.item(0)
        if file.size > 500000:
            raise client.FieldError({"spec-file": "500KB以内のファイルを選んでください。"})
        try:
            return str(await file.text()), str(file.name).lower().endswith(".json")
        except Exception as exc:
            raise client.FieldError(
                {"spec-file": "ファイルを読み取れません。選び直してください。"}
            ) from exc

    async def preview(self, field: Any, upload: Any, status: Any, revision: int) -> None:
        """最新の入力だけにエラー箇所または変換済みYAMLを表示する。"""
        try:
            source, json_file = await self.read(field, upload)
            if revision != self.revision or not field.isConnected:
                return
            field.value = source
            filename = str(upload.files.item(0).name) if upload.files.length else ""
            result = await products.preview_definition(source, json_file)
            if revision != self.revision or not field.isConnected:
                return
            self.spec = result["spec"]
            name = document.getElementById("name")
            if name and not str(name.value).strip():
                name.value = self.spec["info"]["title"]
            field.value = self.checked = result["yaml_text"]
            upload.value = ""
            version = self.spec["openapi"]
            status.textContent = (
                "JSONをYAMLに変換しました。" if result["converted"] else ""
            ) + f"OpenAPI {version} の検証に成功しました。"
            if self.show_summary:
                try:
                    summary = definition_summary(self.spec, result["converted"], filename)
                except _SUMMARY_ERRORS:
                    summary = (
                        "操作と入力例の概要を表示できません。検証結果と編集用の定義は上にあります。"
                    )
                self.show_summary(summary)
        except (client.InputError, client.ResponseError) as exc:
            if revision == self.revision and field.isConnected:
                control = upload if upload.files.length else field
                control.setAttribute("aria-invalid", "true")
                status.textContent = str(exc)

    async def definition(self) -> dict[str, Any]:
        """保存時に現在の本文に対応する検証済み定義を返す。"""
        field = document.getElementById("spec")
        upload = document.getElementById("spec-file")
        if not upload.files.length and self.checked == field.value:
            return self.spec
        revision = self.revision
        source, json_file = await self.read(field, upload)
        try:
            result = await products.preview_definition(source, json_file)
        except (client.ResponseError, client.InputError) as exc:
            raise client.FieldError({"spec-file" if upload.files.length else "spec": str(exc)}) from exc
        if revision != self.revision:
            raise client.FieldError(
                {"spec": "定義が変更されました。最新の内容を確認して保存してください。"}
            )
        return dict(result["spec"])
