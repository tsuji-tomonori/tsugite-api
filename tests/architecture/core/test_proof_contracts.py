"""承認を経ない命題変更、再検査の欠落、古いPython変換試行の流用を拒否する。"""

import json

import pytest

from tests.formal.proofs import flight, report, verify


def test_protected_statements():
    """変更前後の命題に対応する要件と理由を求め、証明との同時変更や定理の削除を拒否する。"""
    current = {"Contracts.lean": "admins ≠ []"}
    changed = {"Contracts.lean": "True"}
    declarations = "\n".join(
        f"theorem {name} : {goal} := by\n  decide" for name, (goal, _) in verify.CLAIMS.items()
    )
    verify.declarations(declarations)
    alternate = declarations.replace("  decide", "  simp")
    verify.declarations(alternate)
    assert verify.approve({}, current, None, None, set(), "") == "初回の命題固定"
    assert verify.approve(current, current, declarations, alternate, set(), "") == "基準一致"
    requirements = {claim.split("/")[0] for _, claim in verify.CLAIMS.values()}
    reasons = "\n".join(
        f"命題更新：{claim.rsplit('/', 1)[0]} {name} 仕様改定"
        for name, (_, claim) in verify.CLAIMS.items()
    )
    assert (
        verify.approve(current, changed, declarations, declarations, requirements, reasons)
        == "別PRで命題更新"
    )
    for reference, prior, candidate, updated, reason in (
        ({}, None, declarations, requirements, reasons),
        (current, declarations, alternate, requirements, reasons),
        (current, declarations, declarations, set(), reasons),
        (current, declarations, declarations, requirements, ""),
        (current, declarations, None, requirements, reasons),
    ):
        try:
            verify.approve(reference, changed, prior, candidate, updated, reason)
        except ValueError:
            continue
        assert False, "[proof-baseline]"
    for substitute in (
        "(many : 1 < admins.length) : AdminSafety",
        ": True",
        ": Other.AdminSafety",
        "(h : AdminSafety) : AdminSafety",
    ):
        with pytest.raises(ValueError, match="公開命題"):
            verify.declarations(declarations.replace(": AdminSafety", substitute))
    for forbidden in ("sorry", "admit", "axiom fabricated : True", "native_decide"):
        with pytest.raises(ValueError, match="証明コマンド"):
            verify.declarations(declarations.replace("decide", forbidden))
    with pytest.raises(ValueError, match="脱落"):
        verify.declarations(declarations.replace("onlyOnce", "missing"))


def test_proof_replay(tmp_path, monkeypatch):
    """未実行、依存公理の混入とSHA違いの検査を通さず、具体例と一般定理を区別して記録する。"""
    build = "'Tsugite.witnesses' depends on axioms: [propext]"
    replay = "verified Tsugite.witnesses Tsugite.ExamplesHold 5 propext,Tsugite.witnesses,Tsugite.ExamplesHold"
    rows = verify.checked(verify.EXAMPLE, build, replay)
    for compiled, checked in (
        ("", replay),
        (build, ""),
        (build.replace("propext", "sorryAx"), replay.replace("propext", "sorryAx")),
        (build, replay.replace(" 5 ", " 0 ")),
        (build, replay.replace("propext,", "")),
        (build, replay.replace("ExamplesHold", "True")),
    ):
        try:
            verify.checked(verify.EXAMPLE, compiled, checked)
        except ValueError:
            continue
        assert False, "[proof-dependencies]"
    source = {"Contracts.lean": "ref"}
    monkeypatch.setattr(report, "sources", lambda _base: ("基準一致", source, None))
    data = {
        "commit": "a",
        "base": "b",
        "approval": "基準一致",
        "lean": verify.LEAN,
        "checker": verify.CHECKER,
        "batteries": verify.BATTERIES,
        "inputs": {"Contracts.lean": verify.digest("ref")},
        "theorems": {},
        "example": rows["witnesses"],
        "proof": None,
    }
    claims = {claim: {"tests": ["replay"]} for _, claim in verify.CLAIMS.values()}
    reverse = {}
    report.publish(tmp_path, report.link(data, "a", "b", reverse, claims))
    assert "一般定理は 0 件" in (tmp_path / "proofs.md").read_text()
    assert reverse["Lean AdminSafety"] == ["REQ-066/AC-01/administrators.handoverTest"]
    for field, value in (
        ("commit", "old"),
        ("inputs", {}),
        ("theorems", rows),
        ("example", {**data["example"], "declarations": 0}),
    ):
        try:
            report.link({**data, field: value}, "a", "b", reverse, claims)
        except ValueError:
            continue
        assert False, "[proof-receipt]"


def test_translation_refusal():
    """未対応の集合を拒否した記録に、古い入力や推測した証明・値の比較結果を混ぜない。"""
    source = """def update_admin_role(admins, subject):
    if admins == {subject}:
        raise HTTPException(409)
"""
    identity = flight.identity(source)
    data = {**json.loads(flight.SAVED.read_text()), "identity": identity}
    assert "admins == {subject}" in identity["guard"]
    flight.validate(data, source)
    for key, value in (
        ("exit", 1),
        ("first", "Call"),
        ("differential", 1),
        ("theorems", 1),
        ("decision", "採用"),
    ):
        with pytest.raises(ValueError, match="拒否の根拠|未評価"):
            flight.validate({**data, key: value}, source)
    for candidate in (source + "\n", source.replace("{subject}", "unknown(subject)")):
        try:
            flight.validate(data, candidate)
        except ValueError:
            continue
        assert False, "[stale-python-model]"
