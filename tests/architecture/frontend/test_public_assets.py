"""配布元の公開ファイルを起動画面の参照に照合する。"""

from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from tests.architecture.core.project import ROOT


class EntryAssets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = set()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        for key in {"a": ("href",), "link": ("href",), "script": ("src", "config"), "img": ("src",)}.get(
            tag, ()
        ):
            if value := attributes.get(key):
                url = urlsplit(urljoin("/", value))
                if url.path != "/" and url.path and not (url.scheme or url.netloc):
                    self.paths.add(url.path.lstrip("/"))


def test_public_files_match_portal_references():
    """起動画面が読む静的資材を照合し、参照のないファイルと参照先の欠落を検出する。"""
    public = ROOT / "packages/frontend/public"
    referenced = {"index.html"}
    pending = ["index.html"]
    while pending:
        entry = EntryAssets()
        entry.feed((public / pending.pop()).read_text(encoding="utf-8"))
        entry.close()
        pending.extend(path for path in entry.paths - referenced if path.endswith(".html"))
        referenced.update(entry.paths)
    generated = {"app.py", "pyscript.json", "cloudscape.css"}
    expected = {path for path in referenced - generated if not path.startswith("vendor/")}
    actual = {path.relative_to(public).as_posix() for path in public.rglob("*") if path.is_file()}
    assert actual == expected
