"""自分の申請画面の部品とルートを定義する。"""

from actions.requests import load_requests
from components.requests import personal_requests, rights_page
from content import guide_examples as example
from routing.screen_registry import Screen

REQUEST = {**example.REQUEST, "applicant": example.USER["subject"]}

SCREENS = (
    Screen(
        "mine",
        "自分の申請",
        personal_requests,
        load_requests,
        examples={
            "status": lambda: rights_page(False, [REQUEST], subject=example.USER["subject"]),
            "approved": lambda: rights_page(
                False, [{**REQUEST, "status": "approved"}], subject=example.USER["subject"]
            ),
        },
        group="タスク",
        order=20,
        description="利用申請のステータスと承認経路を確認できます。",
    ),
)
