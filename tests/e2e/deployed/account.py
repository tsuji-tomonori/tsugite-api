"""実環境テスト専用の利用者と接続先を照合し、認証アプリと同じ時刻ベースの本人確認コードを生成する。"""

import base64
import hashlib
import hmac
import re
from collections.abc import Mapping
from typing import cast

from packages.infra.src.components.scope_compatibility import check_pins, parse_floors


def portal_origin(url: str) -> str:
    if not re.fullmatch(r"https://[a-z0-9]+\.cloudfront\.net/?", url):
        raise ValueError("E2E_PORTAL_URL にスタック出力 PortalUrl を指定してください")
    return url.rstrip("/")


def gateway_origin(url: str) -> str:
    if not re.fullmatch(r"https://[a-z0-9]+\.execute-api\.[a-z0-9-]+\.amazonaws\.com/?", url):
        raise ValueError("E2E_GATEWAY_ENDPOINT にスタック出力 GatewayEndpoint を指定してください")
    return url.rstrip("/")


def totp(seed: str, timestamp: int) -> str:
    encoded = seed.strip().upper()
    key = base64.b32decode(encoded + "=" * (-len(encoded) % 8))
    counter = (timestamp // 30).to_bytes(8, "big")
    digest = hmac.digest(key, counter, hashlib.sha1)
    offset = digest[-1] & 15
    number = int.from_bytes(digest[offset : offset + 4], "big") & 0x7FFFFFFF
    return f"{number % 1_000_000:06d}"


def is_test_consumer(profile: dict[str, object], subject: str) -> bool:
    return (
        bool(subject)
        and profile.get("subject") == subject
        and profile.get("admin") is False
        and profile.get("auditor") is False
        and isinstance(profile.get("projects"), list)
        and profile.get("owners") == profile["projects"]
        and profile.get("leads") == []
    )


def verify_scoped_write_status(
    profile: Mapping[str, object], floor_config: object, pin_config: object
) -> str:
    """本人照会の保存可否を配備設定と照合し、固定旧版を有効化の根拠にしない。"""
    floors = parse_floors(floor_config)
    if not isinstance(pin_config, dict) or len(pin_config) > 1:
        raise ValueError("切戻し設定が不正です")
    pins: dict[str, int] = {}
    for name, version in cast(dict[object, object], pin_config).items():
        if not isinstance(name, str) or type(version) is not int or version < 1:
            raise ValueError("切戻し設定が不正です")
        pins[name] = version
    check_pins(pins, floors)
    field = "scoped_write_available"
    value = profile.get(field)
    if "backend" not in pins:
        assert value is bool(floors), "通常版の範囲別設定の保存可否が配備設定と一致しません"
        return "有効" if floors else "無効"
    if not floors:
        assert field not in profile or value is False, "未有効化の固定版で新規保存を許可しています"
        return "固定版：旧応答項目なし" if field not in profile else "固定版：無効"
    # A compatible pinned reader may predate the activation or already have its own
    # activation environment. Its published number alone proves neither state.
    assert type(value) is bool, "互換下限以上の固定版に保存可否の真偽値がありません"
    return "固定版：可否確認のみ（有効化の証明対象外）"
