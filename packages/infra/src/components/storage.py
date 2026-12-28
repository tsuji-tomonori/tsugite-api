"""継手APIが所有するS3バケットの公開防止、通信保護、保存時暗号化を統一する。"""

from collections.abc import Sequence

from aws_cdk import aws_iam as iam
from aws_cdk import aws_s3 as s3
from constructs import Construct


def private_bucket(
    scope: Construct,
    key: str,
    *,
    notifications_handler_role: iam.IRole | None = None,
    versioned: bool | None = None,
    lifecycle_rules: Sequence[s3.LifecycleRule] | None = None,
    access_logs: s3.IBucket | None = None,
) -> s3.Bucket:
    return s3.Bucket(
        scope,
        key,
        block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
        enforce_ssl=True,
        encryption=s3.BucketEncryption.S3_MANAGED,
        notifications_handler_role=notifications_handler_role,
        versioned=versioned,
        lifecycle_rules=lifecycle_rules,
        server_access_logs_bucket=access_logs,
        server_access_logs_prefix=f"access/{key}/" if access_logs is not None else None,
    )
