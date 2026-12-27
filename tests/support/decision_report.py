"""検証で再生した入力・最初の差分と独立な業務例を、受入条件別の証跡へ公開する。"""

import json

from packages.tools.design.obligation_trace import ADMIN, HANDOFF


def publish_decisions(path, graph):
    data = graph["decisions"]
    table = data["決定表"]
    trials = data["実装再生"]
    if data["業務上の矛盾"] or data["全条件"].keys() != {
        c["condition"] for c in graph["claims"].values()
    }:
        raise ValueError("受入条件の欠落または確定した矛盾があります")
    (path / "decisions.json").write_text(json.dumps(data, ensure_ascii=False, sort_keys=True) + "\n")
    lines = [
        "# 要件間の決定表と再生した業務例",
        "",
        f"実装 `{graph['commit']}`　[入力、出力、全条件の根拠](decisions.json)",
        "",
        "## 有限範囲と判断の前提",
        "",
        "認証情報と操作は有効。対象版・利用先・所属・本人専用・公開範囲・掲載・商品停止・所属停止の二値と、利用権の承認待ち・承認・取消、二環境、他環境の承認有無、提供終了時点との差を組み合わせる。",
        "最終確認の時点で取消が確定していれば転送しない。権限のない場合は期限にかかわらず403。権限があり提供終了に達した場合は410。掲載終了だけでは既存の利用権は失効しない。",
        "承認は独立した二段階と合流の計三段階まで。二番目を省く場合はその承認済み状態を除き、前提が揃わない完了状態も除外する。",
        "遷移対は一申請の作成から取消までの全到達状態から連続二操作を列挙。再申請以降の長い履歴と全並行順序は探索していない。最終確認後に確定した取消の原子性は保証範囲外。",
        "",
        f"呼出 {table['入力数']}入力。許容集合が空になる業務上の矛盾、未分類、必須判定の未決はいずれも0件。運用実績の判断は別に残す。",
        f"前提が重なる組 {len(table['重複'])}件、含意の候補 {len(table['前提の含意・冗長性のレビュー候補'])}件。判断が必要な候補は[要件レビュー]({data['未解決時の参照先']})に渡す。",
        "",
        "## 実装で観測した範囲",
        "",
        f"期限前後 {len(data['境界'])}例、遷移対 {len(data['到達した遷移対'])}組。各判定を単独で反転した入力の対を保存する。",
        *[
            f"- {key}　MC/DC {len(pairs)}条件　{'、'.join(pairs)}"
            for key, pairs in data["MC/DC"].items()
        ],
        "",
        "## 業務例とモデルの各段階",
        "",
        "業務表の変更件数に監査と呼出履歴は含めない。上流は合成した応答を返す。",
        "",
    ]
    for trace in trials.values():
        lines.extend(
            [
                f"### {trace['ケース']}",
                "",
                "| 操作 | HTTP 業務例 / モデル / 実測 | 保存状態 | 変更行 | 転送 |",
                "| --- | --- | --- | --- | --- |",
            ]
        )
        for entry in trace["段階"]:
            actual = entry["実測"]
            codes = " / ".join(str(entry[k]["http"]) for k in ("業務例", "モデル", "実測"))
            lines.append(
                f"| {entry['操作']} | {codes} | {actual['stored']} | {actual['changed']} | {actual['forwarded']} |"
            )
        lines.append("")
    lines.extend(
        ["## 意図的な欠陥と最初の違反", "", "ここに挙げる反例を実際の業務違反に集計しない。", ""]
    )
    for fault in data["検出力の反例"]:
        lines.append(f"- {fault['種類']}　`{fault['条件']}`")
    for claim in (ADMIN, HANDOFF):
        evidence = graph["traces"][claim.identifier]["差分検出"]
        for name in ("モデルのみ", "実装のみ", "同時"):
            case = evidence[name]
            first = case["操作列"][-1]
            lines.append(
                f"- {claim.identifier}　{name}　操作{first['位置']} {first['操作']}　{case['検査式']}　業務例 {first['業務例']['http']} / モデル {first['モデル']['http']} / 実測 {first['実測']['http']}"
            )
    generated = graph["traces"][HANDOFF.identifier]["差分検出"]["回帰試験"]
    # 公開ブランチには実行ファイルを置かず、試験の本文を掲載する。
    lines.extend(
        [
            "",
            "## 回帰試験",
            "",
            f"一操作ずつ不要な入力を除いた結果　{' → '.join(generated['最短化後'])}。",
            f"同じ実装版の `packages/backend/tests/{generated['ファイル']}` として保存し、`pytest` で再生できる。正常版で成功。最終確認を除いた版で `{generated['欠陥版']}` が失敗した。",
            "",
            "```python",
            generated["pytest"].rstrip(),
            "```",
            "",
        ]
    )
    (path / "decisions.md").write_text("\n".join(lines))
