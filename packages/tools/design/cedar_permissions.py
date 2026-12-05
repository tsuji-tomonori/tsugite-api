"""OpenAPIの認可契約から、権限セットとその対象API・画面の一覧を生成する。"""

from pathlib import Path

from .screens import screen_anchor, screen_roles

POLICY_DIR = Path(__file__).resolve().parents[2] / "backend/src/app/authorization"


def documented_rules(group):
    source = (POLICY_DIR / f"{group}.cedar").read_text(encoding="utf-8")
    rules = {}
    for block in source.removeprefix("// ").split("\n// "):
        header, detail = block.rstrip().split("\n", 1)
        action, description = header.split(": ", 1)
        if action in rules or not description.strip():
            raise ValueError(f"Cedarコメントの権限名と説明を確認してください: {action}")
        rules[action] = description, detail
    return rules


def permission_page(contract, routes):
    apis = contract["apiActions"]
    screens = contract["screenActions"]
    roles = screen_roles()
    if screens.keys() != roles.keys():
        raise ValueError("画面登録と認可定義が一致しません")
    forwarded = contract["invocationActions"]
    policies = contract["policies"]
    lines = [
        "# Cedarの権限セットと対象API・画面",
        "",
        f"ポータルAPI {len(apis)}操作と画面 {len(screens)}件を、許可に必要なアクション別に掲載します。"
        f"商品APIへの転送 {len(forwarded)}操作には呼び出し専用のポリシーを適用します。",
        "",
        "メソッドとパスで検索すると、その操作の許可条件を確認できます。"
        "操作名からは個別のAPI設計書を開けます。画面パスは画面仕様書の該当箇所にリンクしています。",
        "",
        "画面一覧は画面を開くための権限を示します。画面内で行う操作には各APIの権限が適用されます。"
        "パス末尾の `…` は対象を指定する可変部分です。",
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

    for heading, group, operations, pages in (
        ("ポータルAPIと画面", "portal", apis, screens),
        ("商品API呼び出し", "invocation", forwarded, {}),
    ):
        lines.extend(["", f"## {heading}"])
        if group == "invocation":
            lines.extend(
                [
                    "",
                    "Lambdaを転送先に登録した商品も、この呼び出し権限を通じて利用します。"
                    "[転送先のIAM設定](../../../packages/infra/src/components/bindings.py)",
                ]
            )
        rules = documented_rules(group)
        if rules.keys() != policies[group].keys():
            raise ValueError(f"CedarとOpenAPIの権限が一致しません: {group}")
        for action, (description, detail) in sorted(rules.items()):
            lines.extend(
                [
                    "",
                    f"### `{action}`",
                    "",
                    description,
                    "",
                    "#### 許可条件（Cedar）",
                    "",
                    "```cedar",
                    detail,
                    "```",
                    "",
                    "#### 画面一覧",
                    "",
                ]
            )
            paths = sorted(path for path, required in pages.items() if required == action)
            if paths:
                lines.extend(["| 画面パス（画面仕様書） | 画面の役割 |", "| --- | --- |"])
                for path in paths:
                    suffix = "…" if path.endswith("/") else ""
                    role = roles[path].replace("|", r"\|")
                    lines.append(
                        f"| [`#/{path}{suffix}`](../screens.md#{screen_anchor(path)}) | {role} |"
                    )
            else:
                lines.append("対象画面なし。")
            lines.extend(["", "#### API一覧"])
            targets = sorted(key for key, required in operations.items() if required == action)
            if targets:
                add_routes(targets)
            else:
                lines.extend(["", "対象APIなし。"])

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
