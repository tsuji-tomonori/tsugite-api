"""配布元の公開ファイルを起動画面の参照とマニュアルの手順に照合する。"""

from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from tests.architecture.core.project import ROOT

from .test_guide_coverage import expected_guide_images


class EntryAssets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = {"index.html"}

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        for key in {"link": ("href",), "script": ("src", "config"), "img": ("src",)}.get(tag, ()):
            if value := attributes.get(key):
                url = urlsplit(urljoin("/", value))
                if url.path and not (url.scheme or url.netloc):
                    self.paths.add(url.path.lstrip("/"))


def test_public_files_match_portal_references():
    """起動画面が読む静的資材と全手順の画像を照合し、参照のないファイルと参照先の欠落を検出する。"""
    public = ROOT / "packages/frontend/public"
    entry = EntryAssets()
    entry.feed((public / "index.html").read_text(encoding="utf-8"))
    entry.close()
    generated = {"app.py", "pyscript.json", "cloudscape.css"}
    expected = {path for path in entry.paths - generated if not path.startswith("vendor/")}
    expected.update(f"guide-screens/{name}" for name in expected_guide_images())
    actual = {path.relative_to(public).as_posix() for path in public.rglob("*") if path.is_file()}
    assert actual == expected
