"""チャットで商品と利用手順を探す画面を定義する。"""

from components import chat_views
from routing.screen_registry import Screen
from runtime.portal_ui import ctx, render

SCREENS = (
    Screen(
        "chat",
        "チャット",
        lambda: chat_views.home(ctx, render, path="chat"),
        group="APIを探す",
        order=20,
        purpose="チャットで質問し、目的に合ったAPIを探します。",
    ),
)
