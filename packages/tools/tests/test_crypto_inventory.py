"""暗号技術台帳の再現性、根拠との対応、暗号設定の変更検知を検証する。"""

import tomllib

import pytest

from packages.tools.design import crypto_inventory as inventory


def test_crypto_inventory_matches_published_page(tmp_path):
    """空の出力先で生成した台帳が掲載版とバイト単位で一致する。"""
    inventory.generate(tmp_path)
    document = (tmp_path / inventory.PAGE).read_bytes()
    assert document == (inventory.ROOT / "docs/generated" / inventory.PAGE).read_bytes()
    assert b"X25519MLKEM768" in document and b"OriginSSLProtocols TLSv1.2" in document


def test_unreviewed_algorithm_requires_reassessment(tmp_path):
    """検証側だけの方式変更と評価から漏れた用途を個別に検出する。"""
    from shutil import copytree

    package = "packages/backend/src/app"
    copytree(inventory.ROOT / package, tmp_path / package)
    path = tmp_path / package / "core/access_token.py"
    path.write_text(path.read_text().replace('algorithms=["HS256"]', 'algorithms=["HS384"]'))
    catalog = tomllib.loads(inventory.CATALOG.read_text())
    facts = catalog["reviewed"] | inventory.authentication(tmp_path)
    with pytest.raises(ValueError, match="再照合.*core/access_token.resolve"):
        inventory.render(facts, catalog, inventory.ROOT)
    catalog["entry"].pop()
    with pytest.raises(ValueError, match="観測項目"):
        inventory.render(catalog["reviewed"], catalog, inventory.ROOT)
