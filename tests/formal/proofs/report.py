"""固定した命題と独立再検査の結果を主張ごとに検証し、適用範囲と仮定を公開する。"""

import json

from tests.formal.proofs import flight
from tests.formal.proofs.verify import (
    AXIOMS,
    BATTERIES,
    CHECKER,
    CLAIMS,
    EXAMPLE,
    HERE,
    LEAN,
    ROOT,
    digest,
    sources,
)

LIMITS = {
    "lastAdmin": "有効管理者の初回登録後に、権限を持つ人が登録済みの相手を追加・解除する。外部名簿の独立した変更を除く。",
    "noForward": "申請版と利用対象（商品・プロジェクト・環境）を固定し、同じ版の取消確定を最終確認で観測する。確認後の送信との原子性を含めない。",
    "onlyOnce": "申請版は一意で再利用しない。承認・却下の確定順で履歴を数える。DBと外部通知の同時確定を含めない。",
}


def link(data, commit, base, reverse, claims):
    """実行がなかった定理、別の基準版やリビジョンの証跡を再利用しない。"""
    if (data["commit"], data["base"], data["lean"], data["checker"], data["batteries"]) != (
        commit,
        base,
        LEAN,
        CHECKER,
        BATTERIES,
    ):
        raise ValueError("証明の対象SHA・比較元・依存版が一致しません")
    approval, inputs, proof = sources(base)
    goals = CLAIMS if proof is not None else {}
    if (
        data["inputs"] != {name: digest(text) for name, text in inputs.items()}
        or data["proof"] != (digest(proof) if proof else None)
        or approval != data["approval"]
    ):
        raise ValueError("命題または証明の変更後に再検査されていません")
    if set(data["theorems"]) != set(goals):
        raise ValueError("未検査の定理または定理の脱落")
    evidence = {"witnesses": data["example"], **data["theorems"]}
    for name, (goal, identifier) in (EXAMPLE | goals).items():
        row = evidence[name]
        deps = set(row["dependencies"])
        if (
            row["claim"] != identifier
            or row["goal"] != goal
            or row["declarations"] <= 0
            or not set(row["axioms"]) <= AXIOMS
            or not {f"Tsugite.{goal}", f"Tsugite.{name}", *row["axioms"]} <= deps
        ):
            raise ValueError(f"{name} 公理・依存・命題の不一致")
    for name, (goal, identifier) in CLAIMS.items():
        if not claims[identifier]["tests"]:
            raise ValueError(f"実装再生がありません {identifier}")
        refs = [
            f"Lean {goal}",
            f"Lean {name}",
            *(f"tests/formal/proofs/{path.name}" for path in HERE.glob("*.lean")),
        ]
        if name in goals:
            refs.extend(f"Lean {dep}" for dep in evidence[name]["dependencies"])
        for ref in refs:
            reverse[ref] = sorted(set(reverse.get(ref, ())) | {identifier})
    return data


def publish(path, data):
    (path / "proofs.json").write_text(json.dumps(data, ensure_ascii=False, sort_keys=True) + "\n")
    lines = [
        "# 命題と独立再検査",
        "",
        f"実装 `{data['commit']}`　比較元 `{data['base']}`　{data['approval']}",
        f"固定した具体例を確認。任意長の有限操作列について証明した一般定理は {len(data['theorems'])} 件。",
        "公開定理の型は基準の命題と同じ定数を参照する。Lean 4.30.0 の leanchecker を通し、別のプロセスでビルド結果から依存先をたどり、Lean4Lean の空の環境から再検査した。依存版、各命題と証明のハッシュ、宣言一覧は[検査記録](proofs.json)を参照。",
        "",
        "## 保証の範囲",
        "",
        "信頼するものは比較元の定義、LeanとLean4Leanの実装、オブジェクトの読取機能とCIの実行環境。許可する公理は propext、Quot.sound、Classical.choice。モデルは有限列の確定順を入力とする。実装、認証、直列化、実際の送信とDBの動作は実装再生と競合試験で確認する。",
        "",
    ]
    for name, (goal, claim) in CLAIMS.items():
        req = claim.split("/")[0]
        lines.extend([f"### [{claim}]({req}.md)　`{name} : {goal}`", "", LIMITS[name], ""])
        if row := data["theorems"].get(name):
            lines.append(
                f"型一致・再検査成功　{row['declarations']} 宣言。使用公理　{', '.join(row['axioms']) or 'なし'}。"
            )
        else:
            lines.append("命題の固定のみ。一般定理は未証明。")
        lines.append("")
    lines.extend(
        [
            "## 再現手順",
            "",
            "Ubuntu x86_64、Git、curl、zstd、Pythonを使う。",
            "",
            "```sh",
            f"BASE_SHA={data['base']} bash tests/formal/proofs/check.sh",
            "```",
            "",
            "仕様を変える場合は証明から分けて定義を提出し、影響する各要件と命題名をPRに「命題更新：REQ-066/AC-01 lastAdmin 理由」の書式で記す。共通ファイルを変更する場合は全命題を照合する。",
        ]
    )
    lines.extend(["", "## Python変換の試行", ""])
    trial = json.loads((ROOT / "docs/examples/last-admin-translation.json").read_text())
    try:
        flight.validate(trial, (flight.ROOT / flight.SOURCE).read_text())
    except ValueError:
        lines.append("実装か変換条件が変わったため再評価が必要。過去の結果は使わない。")
    else:
        (path / "translation.json").write_text(json.dumps(trial, ensure_ascii=False, indent=2) + "\n")
        lines.extend(
            [
                f"REQ-066 AC-01　[試行結果](translation.json)　{trial['decision']}　{trial['seconds']} 秒。"
                f"最初の拒否　`{trial['reason']}`。",
                "",
                trial["coverage"],
                trial["limit"],
                trial["cost"],
                "",
                "Lean 4.30.0を使い、リポジトリ直下で実行する。変換器は指定コミットの4ファイルだけを取得し、ハッシュを照合して一時ディレクトリで起動する。",
                "",
                "```sh",
                "uv python install 3.12.16",
                "uv run --locked --all-packages python -m tests.formal.proofs.flight",
                "```",
            ]
        )
    (path / "proofs.md").write_text("\n".join(lines) + "\n")
