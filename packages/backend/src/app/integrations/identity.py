"""利用者管理APIの接続設定を統一する。"""

import boto3
from botocore.config import Config


def identity_client():
    return boto3.client("cognito-idp", config=Config(connect_timeout=3, read_timeout=15))
