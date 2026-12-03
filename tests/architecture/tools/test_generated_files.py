"""公開したAPI・DB設計書と商品仕様の全ファイルを、空の出力先で再生成して照合する。"""

from packages.tools.design import crypto_inventory, generate, sample_openapi

from ..core.project import ROOT


def differences(published, expected, roots):
    def files(directory):
        return {
            p.relative_to(directory): p
            for name in roots
            for root in [directory / name]
            for p in ([root] if root.is_file() else root.rglob("*"))
            if p.is_file() or p.is_symlink()
        }

    actual, fresh = files(published), files(expected)
    return sorted(
        path
        for path in actual.keys() | fresh.keys()
        if path not in actual
        or path not in fresh
        or actual[path].is_symlink()
        or actual[path].read_bytes() != fresh[path].read_bytes()
    )


def test_published_design_matches_clean_generation(tmp_path):
    """空の出力先から再生成したファイル名と内容を比較し、掲載版の混入・欠落・手編集を検出する。"""
    generate.generate(tmp_path)
    sample_openapi.generate(tmp_path / "sample-api")
    crypto_inventory.generate(tmp_path)
    errors = differences(
        ROOT / "docs/generated", tmp_path, ("README.md", "apis", "db", "sample-api", "security")
    )
    assert not errors, "生成結果との差分:\n" + "\n".join(map(str, errors))


def test_generation_rejects_extra_missing_and_edited_files(tmp_path):
    """同じ拡張子で混入した手書き文書、欠けた出力、本文だけを編集した出力を個別に報告する。"""
    actual, fresh = tmp_path / "published", tmp_path / "expected"
    for root, names in ((actual, ("extra", "edited", "equal")), (fresh, ("missing", "edited", "equal"))):
        (root / "apis").mkdir(parents=True)
        for name in names:
            (root / "apis" / f"{name}.md").write_text(root.name if name == "edited" else name)
    assert [p.stem for p in differences(actual, fresh, ("apis",))] == ["edited", "extra", "missing"]
