"""実際にLeanを起動し、定理の型・公理・三つのガードの欠陥が正しい理由で止まるか試す。"""

from tests.formal.proofs.verify import EXAMPLE, HERE, check_module, toolchain


def challenges():
    fixed = (HERE / "Contracts.lean").read_text()
    examples = (HERE / "Examples.lean").read_text()
    libraries = toolchain()
    body = "theorem witnesses : ExamplesHold := by unfold ExamplesHold; decide"
    protected = fixed + "\n" + examples
    alternative = protected.replace(
        body, "theorem witnesses : ExamplesHold := by unfold ExamplesHold; exact of_decide_eq_true rfl"
    )
    if (
        check_module(protected, EXAMPLE, libraries).keys()
        != check_module(alternative, EXAMPLE, libraries).keys()
    ):
        raise ValueError("命題を保った証明変更")
    changes = (
        ("最後の一人", "if rest = [] then (members, 409) else (rest, 200)", "(rest, 200)", "is false"),
        ("取消時点の逆転", "g.clock < t", "g.clock > t", "is false"),
        ("再送による二重確定", " ∧ version ∉ ledger.history.map Prod.fst", "", "is false"),
        (
            "前提追加",
            body,
            "theorem witnesses (_h : 1 < (2 : Nat)) : ExamplesHold := by unfold ExamplesHold; decide",
            "different proposition",
        ),
        ("結論の弱体化", body, "theorem witnesses : True := by trivial", "different proposition"),
        (
            "同名の述語",
            body,
            "def Foreign.ExamplesHold : Prop := True\ntheorem witnesses : Foreign.ExamplesHold := by trivial",
            "different proposition",
        ),
        (
            "依存先の公理",
            body,
            "axiom unsupported : ExamplesHold\nprivate theorem via : ExamplesHold := unsupported\ntheorem witnesses : ExamplesHold := via",
            "unexpected axiom",
        ),
        (
            "依存先の欠落",
            body,
            "theorem witnesses : ExamplesHold := missingDependency",
            "missingDependency",
        ),
        ("未完了", body, "theorem witnesses : ExamplesHold := by sorry", "sorry"),
        ("対象の削除", body, "", "Tsugite.witnesses"),
    )
    results = {}
    for label, old, new, wanted in changes:
        if protected.count(old) != 1:
            raise ValueError(f"変異箇所が不明 {label}")
        try:
            check_module(protected.replace(old, new), EXAMPLE, libraries)
        except ValueError as exc:
            if wanted not in str(exc):
                raise
            results[label] = wanted
        else:
            raise ValueError(f"検出できませんでした {label}")
    return results


if __name__ == "__main__":
    for name, result in challenges().items():
        print(name, result)
