"""実SQLから命題への対応、DB別の測定結果、対象外の経路と回帰試験を公開する。"""

import json

from tests.formal.proofs.sql_input import TARGETS
from tests.formal.proofs.sql_replay import DEFECTS, FIXTURES


def publish(path, data):
    identity = data["identity"]
    (path / "sql-refinement.json").write_text(
        json.dumps(data, ensure_ascii=False, sort_keys=True) + "\n"
    )
    (path / "SqlBuild.lean").write_text(identity["source"])
    (path / "test_generated_sql.py").write_text(data["regression"])
    cases = sum(map(len, FIXTURES.values()))
    lines = [
        "# 発行SQLから行集合への対応",
        "",
        f"実装 `{identity['commit']}`　[SQL・引数位置・DDL・変換器・公理と実測](sql-refinement.json)　[生成した命題と証明](SqlBuild.lean)",
        "",
        f"任意の有限な行の列について再検査した命題 {len(data['proofs'])} 件。業務仕様と変換後の式、実DBを比較した合成入力は各DBで {cases} 件。実行時の値を保存せず、引数はコンパイル時の名前・位置・型のみ記録する。",
        "",
        "## 保証の範囲",
        "",
        "SELECT の射影、内部結合、AND、等値、1要素の IN、IS NULL と UPDATE の列代入を扱う。WHERE と ON は真だけを残す。NULL と値の比較は未知になるため、NULL 可能列は IS NULL と射影だけを受理する。結合は直積を絞り、同じ値も消さずに比較する。並び順と照合順序は差分試験で確認する。",
        "",
        "文字列は等値で比較し、整数はDBに格納できる範囲とする。利用権と名簿は id が主キー。操作制限は商品版・環境・プロジェクト・本人が主キー。列型・NULL許容・複合キーをDDLに記録する。処理対象は認可済みで、キーの組立、状態名、更新前の版、次版と名簿のJSONは呼出元が正しく与える。取消理由が変わらない経路で、状態と版だけを更新する。",
        "",
        "任意の行から業務上の選択結果を取り出し、更新は対象キー・件数・全列を含む更新後の行に写す。キーまたは版が一致する行がなければ全行が変化しない。権限拒否時のSQL未発行、書込失敗時のロールバックと再送は[操作別の観測](operations.md)と[競合試験](interleavings.md)で確認する。",
        "",
        "SQLAlchemyから採取したSQLiteの文を使用する。PostgreSQLでは位置引数の記号だけを変更する。構文解析、式生成、ドライバー、DBエンジン、トランザクションの分離とDSQLの挙動は証明対象外。入力ハッシュと変換した比較式を再生成し、不一致や未対応の変更は該当する主張とともに検査を止める。",
    ]
    for name, target in TARGETS.items():
        row = identity["inputs"][name]
        proof = data["proofs"]["sql" + name.title()]
        locations = "、".join(f"{i}/{j}" for i, j in row["records"])
        lines.extend(
            [
                "",
                f"## [{target.claim}]({target.claim[:7]}.md)　{name}",
                "",
                f"`{target.route}`　`{target.test}`　[実行番号/文番号](operations.json)　{locations}",
                "",
                "```sql",
                row["sql"],
                "```",
                "",
                f"`{proof['goal']}`　{proof['declarations']} 宣言。公理　{', '.join(proof['axioms']) or 'なし'}。",
                "",
                *[
                    f"- 引数 {i}　`{key}` → `{col}`　{kind}"
                    for i, ((key, kind), (col, _)) in enumerate(
                        zip(row["args"], row["plan"]["bindings"], strict=True), 1
                    )
                ],
            ]
        )
    lines.extend(["", "## 差分試験と反例", ""])
    for db in data["databases"].values():
        lines.append(
            f"- {db['database']} {db['version']}　正常 {cases} 件、縮小した回帰試験 {len(db['regressions'])} 件が成功し、欠陥版で各検査式の失敗を確認。"
        )
    lines.extend(["", "| 欠陥 | 主張 | 期待件数 | 変換後 | 実DB |", "| --- | --- | --- | --- | --- |"])
    for defect, (name, _, *_) in DEFECTS.items():
        row = data["databases"]["sqlite"]["results"][defect]
        lines.append(
            f"| {defect} | {TARGETS[name].claim} | {row['expected']['count']} | {row['model']['count']} | {row['observed']['count']} |"
        )
    lines.extend(
        [
            "",
            "translation は発行SQLを固定し、変換器だけが環境を落とした反例。ほかはSQLだけを変更した。両DBの結果を照合し、最初の相違を残す合成行を保存した。",
            "",
            "## 再現手順",
            "",
            "[生成したpytest](test_generated_sql.py) と [観測](operations.json) を同じ場所に取得し、リポジトリ直下で次を実行する。SQL_INJECT=1 で欠陥を再現する。SQL_DATABASE は試験用PostgreSQLの接続先。省略時はメモリ上のSQLiteを使用する。",
            "",
            "```sh",
            "SQL_OPERATIONS=evidence/obligations/operations.json uv run --locked --all-packages python -m pytest -q evidence/obligations/test_generated_sql.py",
            "```",
            "",
            "全検査はCIの table-contracts と同じく、LeanとLean4Leanの設定後、TABLE_TEST_POSTGRES_URL に試験用の接続先を指定して実行する。",
            "",
            "```sh",
            "uv run --locked --all-packages python -m tests.support.operation_sql /tmp/operations.json",
            "uv run --locked --all-packages python -m tests.formal.proofs.sql_check /tmp/operations.json",
            "```",
            "",
            "## 今回の証明対象外",
            "",
            "対象の呼出元・操作・ケースに一致しない発行と、別の実行基盤を使う見本操作。これらのCRUDは操作別の実測で確認する。",
            "",
            *[f"- `{route}`　{', '.join(ids)}" for route, ids in identity["excluded"].items()],
            *[f"- `{route}`　見本" for route in identity["samples"]],
        ]
    )
    (path / "sql-refinement.md").write_text("\n".join(lines) + "\n")
