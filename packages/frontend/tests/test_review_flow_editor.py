"""承認図の操作と、並列で到着した審査履歴を画面の表示に照合する。"""

from collections import defaultdict
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock
from urllib.parse import unquote

import pytest
from test_components import render
from test_required_product_views import FormEvents, Module, visible


def test_edit_restore_and_remove_review_node(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """図を選択して条件と依存を変更し、再認証後の復元と中間段階の削除で誤った合流を作らない。"""
    module = portal_module("components.review_flow")
    events = FormEvents()
    controls: defaultdict[str, Any] = defaultdict(Mock)
    data: dict[str, str] = {}
    controls["flow"].setAttribute.side_effect = data.__setitem__
    controls["flow"].getAttribute.side_effect = data.get
    controls["flow"].closest.return_value = True
    monkeypatch.setattr(module, "t", events)
    monkeypatch.setattr(
        module,
        "document",
        SimpleNamespace(
            getElementById=lambda key: controls[key.removeprefix("edit-")],
            createElement=lambda _: SimpleNamespace(),
        ),
    )
    render(
        lambda: module.flow_editor(
            "edit", [{"reviewer": "admin", "after": []}], [("admin", "管理者"), ("provider", "提供者")]
        )
    )

    def send(key: str, *, click: bool = False, value: str = "", x: int = 0, y: int = 0) -> None:
        target = controls[key]
        target.id = "edit-" + key
        target.value = value
        event = SimpleNamespace(target=target, offsetX=x, offsetY=y)
        (events.click if click else events.change)(event)

    def saved() -> list[dict[str, Any]]:
        return list(module.read_flow("edit"))

    send("parallel", click=True)
    send("who", value="provider")
    send("next", click=True)
    controls["parents"].selectedOptions = SimpleNamespace(
        length=2, item=lambda i: SimpleNamespace(value=str(i))
    )
    send("parents")
    assert saved()[2]["after"] == [0, 1]
    send("diagram", click=True, x=330, y=70)
    assert data["data-selected"] == "1"
    send("attribute", value="project")
    with pytest.raises(module.client.InputError, match="比較値"):
        saved()
    send("comparison", value="finance")
    send("operator", value="ne")
    assert saved()[1]["when"] == {"field": "project", "value": "finance", "matches": False}
    assert "finance" in unquote(controls["diagram"].src)
    assert "finance" in visible(render(lambda: module.flow_preview(saved(), {"admin": "管理者"}))[1])
    snapshot = data.copy()
    send("focus", value="0")
    send("remove", click=True)
    assert [n["after"] for n in saved()] == [[], [0]]
    data.update(snapshot)
    send("flow")
    assert controls["who"].value == "provider" and data["data-selected"] == "1"
    send("attribute", value="")
    assert saved()[1]["when"] is None
    send("next", click=True)
    send("next", click=True)
    send("focus", value="3")
    send("remove", click=True)
    assert saved()[-1]["after"] == [1]
    send("diagram", click=True, x=0, y=0)
    send("unrelated", click=True)
    send("unrelated")
    assert module.ctx["editor_dirty"]


def test_parallel_progress_labels(portal_module: Module) -> None:
    """先に終わった並列段階・条件対象外・却下理由を、申請時の担当に対応させて表示する。"""
    progress = portal_module("components.request_progress")
    product = portal_module("components.product_views")
    evidence: dict[str, Any] = {
        "flow": [{"reviewer": "admin"}, {"reviewer": "provider"}, {"reviewer": "admin"}],
        "states": ["ready", "approved", "skipped"],
        "decisions": [{"node": 1, "action": "approve", "actor": "田中", "reason": "確認済"}],
    }
    row = {"status": "pending", "application": evidence}
    text = visible(render(lambda: progress.request_progress(row))[1])
    assert all(label in text for label in ("承認待ち", "承認済み", "条件対象外", "田中　確認済"))
    assert "管理者" in visible(render(lambda: progress.request_status(row))[1])
    evidence["decisions"].append({"node": 0, "action": "reject", "actor": "山田", "reason": "要修正"})
    row["status"] = "rejected"
    assert "却下" in visible(render(lambda: progress.request_progress(row))[1])
    assert "承認待ち" not in visible(render(lambda: progress.request_status(row))[1])
    asset = {
        "published": False,
        "publication_nodes": [
            {"reviewer": "admin", "state": "ready"},
            {"reviewer": "provider", "state": "approved"},
        ],
    }
    assert product.publication_status(asset) == "公開承認待ち　管理者"
    assert "公開申請の進捗" in visible(render(lambda: product.publication_progress(asset))[1])


def test_next_publication_flow_renders_graph(portal_module: Module) -> None:
    """却下と取り下げの後に次回の分岐を図とテキストで示し、現在の進捗と分ける。"""
    product = portal_module("components.product_views")
    next_flow = [
        {"reviewer": "admin", "after": []},
        {
            "reviewer": "project_leader",
            "after": [0],
            "when": {"field": "environment", "value": "sandbox"},
        },
        {"reviewer": "provider", "after": [0]},
    ]
    for outcome, label in (("rejected", "却下されました"), ("withdrawn", "取り下げました")):
        asset = {
            "published": False,
            "publication_outcome": outcome,
            "publication_reason": "用途を確認してください",
            "publication_next_flow": next_flow,
        }
        page = render(lambda: product.publication_progress(asset))[1]
        text = visible(page)
        assert label in text and "次回の公開申請の承認経路" in text, "[next-flow-heading]"
        assert "1 → 提供プロジェクトのリーダー（対象環境 ＝ sandbox）" in text, "[next-flow-condition]"
        assert "1 → 提供プロジェクトのメンバー" in text and "公開申請の進捗" not in text
        assert page.getElementsByTagName("img")[0].getAttribute("alt") == "承認経路図"


def test_trial_result_respects_visibility_and_current_form(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """最新条件の結果だけを表示し、非公開の候補、担当者なし、対象外の段階を区別する。"""
    import asyncio
    from unittest.mock import AsyncMock

    module = portal_module("components.review_flow")
    panel = SimpleNamespace(isConnected=True, textContent="")
    module.ctx.update(me={"subject": "user", "owners": ["team"]}, policy_directory={})
    monkeypatch.setattr(module, "document", SimpleNamespace(getElementById=lambda key: panel))
    monkeypatch.setattr(module, "value", lambda key: "team" if key.endswith("-owner") else "sandbox")
    flow = [
        {"reviewer": "admin", "after": []},
        {"reviewer": "provider", "after": [0], "when": {"field": "project", "value": "team"}},
    ]
    monkeypatch.setattr(module, "read_flow", lambda prefix: flow)
    trigger = Mock()
    monkeypatch.setattr(module, "btn", trigger)
    render(lambda: module.flow_trial("publication", {"admin": "管理者", "provider": "提供者"}))
    run = trigger.call_args.args[1]
    result = AsyncMock(
        return_value=[
            {"state": "ready", "undisclosed": 1, "recipients": ["担当A"]},
            {"state": "waiting", "undisclosed": 0, "recipients": []},
        ]
    )
    monkeypatch.setattr(module.products, "trial_flow", result)
    asyncio.run(run())
    assert all(
        word in panel.textContent
        for word in (
            "管理者",
            "提供者",
            "担当A",
            "閲覧範囲外の候補 1人",
            "先行段階 1",
            "担当者がいません",
        )
    )
    result.return_value = [{"state": "skipped", "undisclosed": 0, "recipients": []}] * 2
    asyncio.run(run())
    assert "該当段階がなく、この条件では申請できません。" in panel.textContent
    assert "担当者がいません" not in panel.textContent
    panel.textContent = "編集中"
    panel.isConnected = False
    asyncio.run(run())
    assert panel.textContent == "編集中"
