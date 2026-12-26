"""運営への問い合わせを新規入力する画面を定義する。"""

from actions.inquiries import submit_inquiry
from components.inquiry_form import inquiry_form
from components.work_tabs import route_tabs
from routing.screen_registry import Screen
from runtime.portal_ui import action, ctx, route_params


def inquiry_create() -> None:
    """入力元を考慮してキャンセル先を表示する。"""
    origin = route_params().get("from")
    back = origin if origin in ("home", "chat") else "inquiries"
    route_tabs(
        "問い合わせの切り替え",
        "inquiries/create",
        (("inquiries", "自分の問い合わせ"), ("inquiries/create", "新しい問い合わせ")),
    )
    inquiry_form(ctx.setdefault("inquiry_form", {}), action(submit_inquiry), cancel_path=back)


SCREENS = (
    Screen(
        "inquiries/create",
        "新しい問い合わせ",
        inquiry_create,
        parent="inquiries",
        clear_on_load=("inquiry_form",),
        purpose="問い合わせの内容を入力して送信します。",
    ),
)
