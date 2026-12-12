"""使い方ガイドの全体表示を固定のパスと表示モードに対応付ける。"""

SUFFIX = {"auto": "", "light": "-light", "dark": "-dark"}


def page_filename(step: str, mode: str) -> str:
    """端末設定の従来URLを残し、明示モードは別々の静的ファイルを参照する。"""
    return f"{step}{SUFFIX.get(mode, '')}.html"


def preview_url(step: str, mode: str) -> str:
    """指定した手順で赤枠を付けた箇所を開く。"""
    return f"/guide-pages/{page_filename(step, mode)}#guide-target"
