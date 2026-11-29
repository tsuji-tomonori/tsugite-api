"""配布した画面のフォームと操作要素をaxe-coreで検査する。"""

import shutil
import subprocess
from pathlib import Path

import pytest
from playwright.sync_api import Page


@pytest.fixture(scope="session")
def axe_script(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """固定版の検査スクリプトをブラウザーテスト用に一度だけ用意する。"""
    target = tmp_path_factory.mktemp("axe")
    source = Path(__file__).resolve().parents[1] / "e2e/accessibility"
    for name in ("package.json", "package-lock.json"):
        shutil.copyfile(source / name, target / name)
    npm = shutil.which("npm")
    assert npm, "ブラウザーのアクセシビリティ検査にはnpmが必要です"
    subprocess.run([npm, "ci", "--ignore-scripts", "--no-audit", "--no-fund"], cwd=target, check=True)
    return target / "node_modules/axe-core/axe.min.js"


def check_controls(page: Page, script: Path) -> None:
    """入力欄・ボタン・リンクの名前とARIA属性の参照先を実際のDOMで検査する。"""
    page.add_script_tag(path=str(script))
    result = page.evaluate("""async () => (await axe.run('#app', {
        runOnly: {type: 'rule', values: ['label', 'select-name', 'button-name', 'link-name',
            'aria-valid-attr', 'aria-valid-attr-value', 'aria-input-field-name', 'duplicate-id-aria']}
    })).violations.map(v => ({rule:v.id, elements:v.nodes.map(node => node.target)}))""")
    assert not result, result
