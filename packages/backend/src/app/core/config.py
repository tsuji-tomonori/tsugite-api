"""アプリケーションの実行時設定を読み込む。"""

import json
import os
import re
from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, Field, model_validator


def local_demo() -> bool:
    return os.getenv("TSUGITE_DEMO") == "1" and not os.getenv("AWS_LAMBDA_FUNCTION_NAME")


class Target(BaseModel):
    owner: str = Field(pattern=r"^[a-z][a-z0-9-]{0,62}$")
    environment: Literal[
        #: 検証環境
        "sandbox",
        #: 準本番環境
        "staging",
        #: 本番環境
        "production",
    ]
    kind: Literal["lambda", "https", "demo", "public_https"]
    address: str
    secret_arn: str = ""
    sign_gateway: bool = False

    @model_validator(mode="after")
    def valid_binding(self):
        from urllib.parse import urlsplit

        if self.kind == "https":
            url = urlsplit(self.address)
            if (
                url.scheme != "https"
                or not url.hostname
                or url.username
                or url.password
                or url.query
                or url.fragment
            ):
                raise ValueError("HTTPS接続先を確認してください")
        if self.kind == "public_https":
            from app.core.public_url import validate_public_url

            validate_public_url(self.address)
            if self.secret_arn or self.sign_gateway:
                raise ValueError("公開URLには接続先用の認証情報を設定できません")
        if self.sign_gateway:
            region = os.environ.get("AWS_REGION", "")
            host = urlsplit(self.address).netloc
            if (
                self.kind != "https"
                or self.secret_arn
                or not region
                or not re.fullmatch(
                    rf"[a-z0-9]+\.execute-api\.{re.escape(region)}\.amazonaws\.com", host
                )
            ):
                raise ValueError("IAM署名には同一リージョンのAPI GatewayのURLが必要です")
        if self.kind == "demo" and not local_demo():
            raise ValueError("デモ接続はローカル専用です")
        return self


@lru_cache
def settings() -> dict:
    if name := os.getenv("HUB_SETTINGS_PARAMETER"):
        import boto3

        #: 設定パラメータの保管（Systems Manager） / 設定パラメータを取得
        value = boto3.client("ssm").get_parameter(Name=name)["Parameter"]["Value"]
        return json.loads(value)
    if os.getenv("HUB_SETTINGS_FILE"):
        with open(os.environ["HUB_SETTINGS_FILE"], encoding="utf-8") as file:
            return json.load(file)
    if local_demo():
        return {
            "targets": {
                "sample-sandbox": {
                    "owner": "supply",
                    "environment": "sandbox",
                    "kind": "demo",
                    "address": "sample",
                },
                "sample-staging": {
                    "owner": "supply",
                    "environment": "staging",
                    "kind": "demo",
                    "address": "sample-staging",
                },
                "sample-production": {
                    "owner": "supply",
                    "environment": "production",
                    "kind": "demo",
                    "address": "sample",
                },
            }
        }
    return {}


def targets() -> dict[str, Target]:
    return {k: Target.model_validate(v) for k, v in settings().get("targets", {}).items()}
