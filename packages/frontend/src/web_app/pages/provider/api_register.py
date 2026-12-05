"""APIを登録画面の部品とルートを定義する。"""

from actions.listing_editor import load_directory
from components.listing_editor import editor, inventory_form, listing_identity
from content import guide_examples as example
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "register",
        "APIを登録",
        editor,
        load_directory,
        parent="inventory",
        examples={
            "publish": lambda: listing_identity({}),
            "editor": lambda: inventory_form(state=example.EDITOR),
            "edit-form": lambda: inventory_form(example.ASSET, state=example.EDITOR),
        },
        purpose="提供するAPIの基本情報と仕様を登録します。",
    ),
)
