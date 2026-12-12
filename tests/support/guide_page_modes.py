"""業務の受入試験が出力したガイド見本から、明示的な明暗の静的版を作る。"""

from pathlib import Path

from packages.frontend.src.web_app.content.guide_page_paths import page_filename


def write_mode_variants(folder: Path) -> None:
    """既存のマスク済み本文とCSPを変えず、文書ルートにだけ固定の表示モードを付ける。"""
    for source in sorted(folder.glob("*.html")):
        if source.stem.endswith(("-light", "-dark")):
            continue
        auto = source.read_text(encoding="utf-8")
        assert '<html lang="ja">' in auto, source.name
        for mode in ("light", "dark"):
            html = auto.replace('<html lang="ja">', f'<html lang="ja" data-mode="{mode}">', 1)
            (folder / page_filename(source.stem, mode)).write_text(html, encoding="utf-8", newline="\n")
