"""公開HTTPSの接続先を検証し、VPC内ではAPI Gatewayのエンドポイントだけに転送する。"""

import base64
import http.client
import ipaddress
import os
import socket
import ssl
from urllib.parse import urlsplit

from app.core.private_endpoint import private_host

MAX_BODY = 2_000_000


def exchange(address, method, path, query, body, headers, *, private=False, signed_sample=False):
    url = urlsplit(address)
    host = url.hostname or ""
    if url.scheme != "https" or not host or url.netloc != host:
        raise ValueError("HTTPS接続先のホスト名を確認してください")
    if private and not private_host(host):
        raise ValueError("プライベートAPIの接続先を確認してください")
    context = ssl.create_default_context()
    conn = http.client.HTTPSConnection(host, timeout=12, context=context)
    try:
        if not private:
            # 検査したIPに直接接続し、TLS証明書は元のホスト名で検証する。
            records = socket.getaddrinfo(host, 443, family=socket.AF_INET, type=socket.SOCK_STREAM)
            ips = [ipaddress.ip_address(record[4][0]) for record in records]
            if not ips or any(not ip.is_global or ip.is_multicast for ip in ips):
                raise ValueError("公開HTTPSにはグローバルアドレスを指定してください")
            sock = socket.create_connection((str(ips[0]), 443), timeout=12)
            try:
                conn.sock = context.wrap_socket(sock, server_hostname=host)
            except BaseException:
                sock.close()
                raise
        resource = url.path.rstrip("/") + (path or "/")
        resource += "?" + query if query else ""
        if (
            private
            and signed_sample
            and address.rstrip("/") == os.environ.get("SIGNED_SAMPLE_URL", "").rstrip("/")
        ):
            from botocore.auth import SigV4Auth
            from botocore.awsrequest import AWSRequest
            from botocore.session import get_session

            request = AWSRequest(
                method=method, url=f"https://{host}{resource}", data=body, headers=headers
            )
            signer = SigV4Auth(
                get_session().get_credentials().get_frozen_credentials(),
                "execute-api",
                os.environ["AWS_REGION"],
            )
            signer.add_auth(request)
            headers = dict(request.headers.items())
        conn.request(method, resource, body=body, headers=headers)
        reply = conn.getresponse()
        data = reply.read(MAX_BODY + 1)
        if len(data) > MAX_BODY:
            raise ValueError("応答サイズが上限を超えました")
        return reply.status, data, reply.getheader("content-type", "")
    finally:
        conn.close()


def private_handler(event, context):
    """バックエンドの要求をVPCエンドポイント経由で転送する。"""
    status, body, media = exchange(
        event["address"],
        event["method"],
        event["path"],
        event["query"],
        base64.b64decode(event["body"]),
        event["headers"],
        private=True,
        signed_sample=event.get("signed_sample", False),
    )
    return {"status": status, "body": base64.b64encode(body).decode(), "media": media}
