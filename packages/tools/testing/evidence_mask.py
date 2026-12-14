"""証跡の公開前に認証情報を伏せ、検証結果や照合用IDを残す。"""

import argparse
import json
import re
from pathlib import Path
from xml.etree import ElementTree

MASK = "[REDACTED]"
_TOKEN = re.compile(
    r"(?<![\w-])(?:key-[0-9a-fA-F]{32}|tsu_[\w-]{32}\.[\w-]{48}|tsc_[\w-]{64}"
    r"|__Host-tsugite-session=[0-9a-f]{64}|eyJ[\w-]+\.[\w-]+\.[\w-]+|(?:AKIA|ASIA)[A-Z0-9]{16}"
    r"|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})(?![\w-])"
)
_PEM = re.compile(r"-----BEGIN ([A-Z ]*PRIVATE KEY)-----.*?-----END \1-----", re.DOTALL)
_FIELDS = (
    r"(?:authorization|(?:set[-_])?cookie|x[-_]api[-_]key|api[-_]?key"
    r"|password|client[-_]?secret|private[-_]?key|secret[-_]?access[-_]?key"
    r"|(?:access|refresh|id|session)[-_]?token|secret)"
)
_FIELD = re.compile(_FIELDS, re.IGNORECASE)
_JSON_VALUE = re.compile(r'("' + _FIELDS + r'"\s*:\s*)"(?:[^"\\]|\\.)*"', re.IGNORECASE)
_HTML_VALUE = re.compile(
    r"(&quot;" + _FIELDS + r"&quot;\s*:\s*)&quot;(?:(?!&quot;)[^\r\n])*&quot;",
    re.IGNORECASE,
)
_HEADER = re.compile(r"(?im)^([ \t]*(?:Authorization|X-API-Key|Cookie|Set-Cookie):[ \t]*)[^\r\n]+")
_AUTH_VALUE = re.compile(r"(?i)(\b(?:Bearer|Basic|Refresh)[ \t]+)[a-z0-9._~+/=-]{12,}")


def mask_text(text: str) -> str:
    """保存候補の文面から資格情報のみを伏せる。"""
    text = _PEM.sub(MASK, text)
    text = _TOKEN.sub(MASK, text)
    text = _JSON_VALUE.sub(lambda match: match[1] + '"' + MASK + '"', text)
    text = _HTML_VALUE.sub(lambda match: match[1] + "&quot;" + MASK + "&quot;", text)
    text = _HEADER.sub(lambda match: match[1] + MASK, text)
    return _AUTH_VALUE.sub(lambda match: match[1] + MASK, text)


def mask_xml(root: ElementTree.Element) -> None:
    """XMLを壊さず値と本文に含まれる認証情報を伏せる。"""
    for node in root.iter():
        if node.tag == "property" and _FIELD.fullmatch(node.get("name", "")):
            if "value" in node.attrib:
                node.set("value", MASK)
            if node.text:
                node.text = MASK
        for key, value in node.attrib.items():
            if node.tag == "property" and node.get("name") == "http_exchange" and key == "value":
                try:
                    pair = json.loads(value)
                except ValueError:
                    pass
                else:
                    if isinstance(pair, list) and all(isinstance(item, str) for item in pair):
                        node.set(key, json.dumps([mask_text(item) for item in pair], ensure_ascii=False))
                        continue
            node.set(key, mask_text(value))
        if node.text:
            node.text = mask_text(node.text)
        if node.tail:
            node.tail = mask_text(node.tail)


def mask_tree(root: Path) -> None:
    """テキストを伏せ、通常の証跡にデモ素材や未検査の録画が混ざれば公開を止める。"""
    for path in sorted(root.rglob("*")):
        if path.name == "demo-media" or path.suffix.lower() in {".webm", ".mp4", ".mov", ".mkv"}:
            raise ValueError("デモ撮影素材は通常の証跡に含められません")
        if not path.is_file():
            continue
        if path.suffix == ".xml":
            tree = ElementTree.parse(path)
            mask_xml(tree.getroot())
            tree.write(path, encoding="utf-8", xml_declaration=True)
        elif path.suffix.lower() in {".md", ".json", ".txt", ".html", ".log", ".srt", ".vtt"}:
            source = path.read_text(encoding="utf-8")
            cleaned = mask_text(source)
            if cleaned != source:
                path.write_text(cleaned, encoding="utf-8", newline="\n")


def main() -> None:
    """成果物の処理に失敗したら終了コードを返して公開を止める。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    # テストや準備が異常終了し、成果物がまだない実行ではマスク対象もない。
    if args.directory.exists():
        if not args.directory.is_dir():
            parser.error("証跡ディレクトリではありません")
        mask_tree(args.directory)


if __name__ == "__main__":
    main()
