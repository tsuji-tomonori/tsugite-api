"""OpenAPIの認可契約から、権限セットとその対象API・画面の一覧を生成する。"""

import json

from cedarpy import policies_from_json_str


def policy_text(action: str, rule: dict) -> str:
    single = {"templates": {}, "staticPolicies": {action: rule}, "templateLinks": []}
    return policies_from_json_str(json.dumps(single)).strip()


def permission_page(contract, routes):
    apis = contract["apiActions"]
    screens = contract["screenActions"]
    forwarded = contract["invocationActions"]
    policies = contract["policies"]
    lines = [
        "# Cedarの権限セットと対象API・画面",
        "",
        f"ポータルAPI {len(apis)}操作と画面 {len(screens)}件を、許可に必要なアクション別に掲載します。"
        f"商品APIへの転送 {len(forwarded)}操作には呼び出し専用のポリシーを適用します。",
        "",
        "メソッドとパスで検索すると、その操作の許可条件を確認できます。"
        "操作名からは個別のAPI設計書を開けます。",
        "",
        "`principal` は呼び出し元、`resource` は対象、`context` は判定に使う追加情報です。"
        "`when` がある場合はその条件も満たす必要があります。"
        "操作によっては、対象データや業務状態もハンドラーで確認します。",
        "",
        "[Pythonの認可定義](../../../packages/backend/src/app/authorization/contract.py)",
    ]

    def add_routes(targets):
        lines.extend(["", "| メソッド・パス | APIの操作名 |", "| --- | --- |"])
        lines.extend(f"| `{target}` | {routes[target]} |" for target in targets)

    for heading, rules, operations, pages in (
        ("ポータルAPIと画面", policies["portal"], apis, screens),
        ("商品API呼び出し", policies["invocation"], forwarded, {}),
    ):
        lines.extend(["", f"## {heading}"])
        for action, rule in sorted(rules.items()):
            lines.extend(["", f"### `{action}`", "", "```cedar", policy_text(action, rule), "```"])
            if paths := sorted(path for path, required in pages.items() if required == action):
                lines.extend(["", "対象画面　" + "、".join(f"`{path}`" for path in paths)])
            if targets := sorted(
                target for target, required in operations.items() if required == action
            ):
                add_routes(targets)

    lines.extend(
        [
            "",
            "## 専用の認証処理などを使う操作",
            "",
            "次の操作はポータルのCedarアクションの割り当て対象外です。公開範囲と認証方式は各操作の設計書を参照してください。",
        ]
    )
    add_routes(sorted(routes.keys() - apis.keys() - forwarded.keys()))
    return lines
