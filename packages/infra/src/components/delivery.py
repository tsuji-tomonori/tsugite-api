"""ポータルの配信リソースを構成する。"""

import os
import re
from typing import cast

from aws_cdk import Duration, Stack
from aws_cdk import aws_cloudfront as cf
from aws_cdk import aws_cloudfront_origins as origins
from aws_cdk import aws_iam as iam
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_s3_deployment as deploy
from constructs import Construct

from .functions import ROOT
from .storage import private_bucket


class PortalDelivery(Construct):
    def __init__(self, scope: Construct, key: str, prefix, api, secret):
        super().__init__(scope, key)
        bucket = private_bucket(self, "Web")
        self.web = bucket
        static = cf.BehaviorOptions(
            origin=origins.S3BucketOrigin.with_origin_access_control(bucket),
            viewer_protocol_policy=cf.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
        )
        distribution = cf.Distribution(
            self,
            "Default",
            default_root_object="index.html",
            default_behavior=static,
            additional_behaviors={
                prefix.lstrip("/") + "/*": cf.BehaviorOptions(
                    origin=origins.HttpOrigin(
                        api.api_id
                        + ".execute-api."
                        + Stack.of(self).region
                        + "."
                        + Stack.of(self).url_suffix,
                        custom_headers={"X-Tsugite-Origin": secret.secret_value.unsafe_unwrap()},
                    ),
                    allowed_methods=cf.AllowedMethods.ALLOW_ALL,
                    cache_policy=cf.CachePolicy.CACHING_DISABLED,
                    origin_request_policy=cf.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER,
                    viewer_protocol_policy=cf.ViewerProtocolPolicy.HTTPS_ONLY,
                )
            },
        )
        deploy.BucketDeployment(
            self,
            "WebFiles",
            sources=[deploy.Source.asset(str(ROOT / "packages/frontend/dist"))],
            destination_bucket=bucket,
            distribution=distribution,
            distribution_paths=["/*"],
            memory_limit=512,
        )
        self.url = "https://" + distribution.distribution_domain_name + "/"

    def enable_guide_videos(self, runtime, logs) -> s3.Bucket:
        """CloudFrontの静的配信から独立させ、発行者と認証済みAPIのアクセスを分ける。"""
        videos = private_bucket(
            self,
            "GuideVideos",
            access_logs=logs,
            lifecycle_rules=[
                s3.LifecycleRule(
                    prefix="guide/",
                    expiration=Duration.days(45),
                    enabled=True,
                    abort_incomplete_multipart_upload_after=Duration.days(1),
                )
            ],
        )
        if publisher := os.getenv("TSUGITE_GUIDE_PUBLISH_ROLE"):
            if not re.fullmatch(r"arn:aws:iam::[0-9]{12}:role/[\w+=,.@/-]+", publisher):
                raise ValueError("操作動画の発行には配備ロールのARNを指定してください")
            videos.add_to_resource_policy(
                iam.PolicyStatement(
                    principals=[cast(iam.IPrincipal, iam.ArnPrincipal(publisher))],
                    actions=["s3:PutObject", "s3:GetObject"],
                    resources=[videos.arn_for_objects("guide/*")],
                )
            )

        videos.add_to_resource_policy(
            iam.PolicyStatement(
                principals=[cast(iam.IPrincipal, iam.ArnPrincipal(runtime.role.role_arn))],
                actions=["s3:GetObject"],
                resources=[videos.arn_for_objects("guide/*")],
            )
        )
        runtime.role.add_to_policy(
            iam.PolicyStatement(
                actions=["s3:GetObject"], resources=[self.web.arn_for_objects("entry.json")]
            )
        )
        runtime.api.add_environment("GUIDE_PORTAL_BUCKET", self.web.bucket_name)
        runtime.api.add_environment("GUIDE_VIDEO_BUCKET", videos.bucket_name)
        return videos
