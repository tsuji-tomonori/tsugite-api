"""組織応答に含まれる所属だけで追加画面の参考情報を組み立てる。"""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from test_components import render
from test_required_people_support import Module, unit, workspace


def test_workspace_affiliation_shows_only_visible_rows(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """選択者の既知の部署とプロジェクトだけを表示し、見えない所属や他人の情報を混ぜない。"""
    view = portal_module("components.workspace_members")
    displayed = [
        unit("hq", "企画本部"),
        unit("section", "企画室", parent="hq"),
        unit("plan", "企画開発", kind="project", parent="section"),
        unit("skill", "分類情報", kind="skill"),
    ]
    records = [
        dict(subject="current", unit_id="section", leader=True, title="窓口"),
        dict(subject="current", unit_id="plan", leader=False),
        dict(subject="current", unit_id="hidden", leader=True, title="表示しない所属"),
        dict(subject="current", unit_id="skill", leader=False, title="追加と無関係な属性"),
        dict(subject="other", unit_id="section", leader=True, title="別の人の役職"),
    ]
    draw, change = view.affiliation_preview(workspace(displayed, records), "current")
    html = render(draw)[1].toxml()
    for item in (
        "部署：企画本部 / 企画室（リーダー・窓口）",
        "プロジェクト：企画本部 / 企画室 / 企画開発（メンバー）",
    ):
        assert item in html
    assert all(
        text not in html for text in ("表示しない所属", "分類情報", "追加と無関係な属性", "別の人の役職")
    )
    destination = Mock()
    document = Mock()
    document.createElement.side_effect = lambda tag: SimpleNamespace(tag=tag, textContent="")
    document.getElementById.return_value = destination
    monkeypatch.setattr(view, "document", document)
    change(SimpleNamespace(target=SimpleNamespace(value="other")))
    document.getElementById.assert_called_once_with("org-current-affiliations")
    only = destination.replaceChildren.call_args.args
    assert [item.textContent for item in only] == ["部署：企画本部 / 企画室（リーダー・別の人の役職）"]


def test_workspace_affiliation_empty_means_not_visible(portal_module: Module) -> None:
    """所属や階層の取得がない場合も0件と断定せず、選択前の案内と区別する。"""
    view = portal_module("components.workspace_members")
    data = workspace([unit("project", "企画開発", kind="project")])
    for response, selected, expected in (
        (data, "", "ユーザーを選ぶと、確認できる所属を表示します。"),
        (data, "current", "この画面で確認できる所属はありません。"),
        ({"memberships": []}, "current", "この画面で確認できる所属はありません。"),
    ):
        draw, _ = view.affiliation_preview(response, selected)
        html = render(draw)[1].toxml()
        assert expected in html
        assert "この画面で確認できる部署はありません。" in html
        assert "表示されない場合があります。" in html
        assert "0件" not in html
