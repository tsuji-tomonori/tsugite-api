"""提供元への問い合わせを作成する画面の登録。"""

from actions.provider_inquiries import load_provider_inquiry_form
from components.provider_inquiries import provider_inquiry_create
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "provider-inquiries/create/",
        "提供元への問い合わせを作成",
        provider_inquiry_create,
        load_provider_inquiry_form,
        parent="provider-inquiries",
        purpose="表示中の商品の提供元を確認し、共有を明示して問い合わせます。",
    ),
)
