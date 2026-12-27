"""APIの詳細画面の部品とルートを定義する。"""

from actions.listing_data import load_listing
from components import api_docs, operation_views
from components.controls import btn, field
from components.listing_detail import detail_page, docs_actions, policy_form, publication_actions
from content import guide_examples as example
from routing.portal_navigation import load
from routing.screen_registry import Screen
from runtime.portal_ui import ctx


def invocation_example(*, issued: bool) -> None:
    """承認済みの環境で初回と発行済みの実行欄を表示する。"""
    api_docs.view(
        example.ASSET,
        [{**example.REQUEST, "status": "approved"}],
        [example.CREDENTIAL] if issued else [],
        subject=example.USER["subject"],
        personal_project=example.USER["personal_project"],
    )


SCREENS = (
    Screen(
        "api/",
        "APIの詳細",
        detail_page,
        load_listing,
        parent="catalog",
        heading=lambda: (ctx.get("detail") or {}).get("name", "APIの詳細"),
        examples={
            "draft": lambda: publication_actions({**example.ASSET, "published": False}),
            "edit": lambda: publication_actions(example.ASSET),
            "visibility": lambda: policy_form(example.ASSET, example.POLICY, [example.PROJECT]),
            "operations": lambda: operation_views.provider_view(
                example.ASSET, example.OPERATIONS, field, btn, load
            ),
            "apply-link": lambda: docs_actions(example.ASSET, example.USER, []),
            "invoke": lambda: invocation_example(issued=True),
            "trial": lambda: invocation_example(issued=False),
        },
        primary_action="利用対象ごとに、未申請は利用申請、承認待ちは審査状況、承認済みは試行、却下後は再申請へ進む。複数の対象で権限・状態が異なる場合は対象ごとに案内する。提供一覧から来た担当者は商品の編集または公開申請に進む。",
        purpose="APIの仕様、利用条件、操作ごとの呼び出し方法を確認します。",
    ),
)
