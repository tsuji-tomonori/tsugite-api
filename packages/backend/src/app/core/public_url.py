"""外部APIの公開URLと接続可能なIPアドレスを判定する。"""

import re
from ipaddress import IPv4Address, IPv6Address, IPv6Network, ip_address
from typing import Literal
from urllib.parse import urlsplit

from app.core.config import Target
from pydantic import field_validator

GLOBAL_UNICAST = IPv6Network("2000::/3")


def public_ip(address: IPv4Address | IPv6Address) -> bool:
    if isinstance(address, IPv6Address):
        if address not in GLOBAL_UNICAST or address.sixtofour or address.teredo:
            return False
    return address.is_global and not address.is_multicast


def validate_public_url(address: str) -> None:
    if len(address) > 2048 or re.search(r"[\s\x00-\x1f\x7f\\?#]", address):
        raise ValueError("公開HTTPS URLには認証情報、クエリ、フラグメントを含められません")
    url = urlsplit(address)
    host = url.hostname or ""
    if url.scheme != "https" or not host or "@" in url.netloc or "%" in url.netloc or url.port == 0:
        raise ValueError("公開HTTPS URLを指定してください")
    if not re.fullmatch(r"(?:[A-Za-z0-9.-]+|\[[A-Fa-f0-9:]+\])(?::[0-9]+)?", url.netloc):
        raise ValueError("接続先のホスト名とポートを確認してください")
    try:
        literal = ip_address(host)
    except ValueError:
        if (
            "." not in host
            or not all(
                re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in host.split(".")
            )
            or host.endswith((".localhost", ".local", ".internal"))
        ):
            raise ValueError("公開ホスト名を指定してください") from None
    else:
        if not public_ip(literal):
            raise ValueError("公開IPアドレスを指定してください")


class PublicTarget(Target):
    """提供者が指定した公開HTTPS URLへの認証不要の接続を表す。"""

    kind: Literal["https"] = "https"
    secret_arn: Literal[""] = ""
    sign_gateway: Literal[False] = False

    @field_validator("address")
    @classmethod
    def public_address(cls, address: str) -> str:
        validate_public_url(address)
        return address
