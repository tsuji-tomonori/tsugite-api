"""商品に保存した接続先を提供プロジェクトと環境の範囲で解決する。"""

import re
from urllib.parse import urlsplit

from app.core.config import Target
from app.core.private_endpoint import private_host


def resolve_target(bindings, key, owner, environment):
    if not isinstance(key, str):
        return None
    if key in bindings:
        target = bindings[key]
        return target if (target.owner, target.environment) == (owner, environment) else None
    private = key.startswith("private+https://")
    address = key.removeprefix("private+") if private else key
    if not re.fullmatch(r"https://[a-z0-9.-]+(?:/[A-Za-z0-9_-]+)*/?", address):
        return None
    if private and not private_host(urlsplit(address).hostname or ""):
        return None
    for target in bindings.values():
        if (target.owner, target.environment, target.address.rstrip("/")) == (
            owner,
            environment,
            address.rstrip("/"),
        ) and (
            (private and target.kind == "private_https")
            or (not private and target.kind == "https" and target.sign_gateway)
        ):
            return target
    return Target(
        owner=owner,
        environment=environment,
        kind="private_https" if private else "public_https",
        address=address,
    )
