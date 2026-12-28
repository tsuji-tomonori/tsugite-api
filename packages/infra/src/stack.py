"""カタログのCDKスタックを組み立てる。"""

import hashlib
import json
import re
import tomllib
from pathlib import Path

import yaml
from aws_cdk import CfnOutput, Stack
from aws_cdk import aws_lambda as fn
from constructs import Construct

from .components.alerts import LambdaAlerts
from .components.bindings import UpstreamBindings, sample_target
from .components.chat import PortalChat
from .components.database import CatalogDatabase
from .components.delivery import PortalDelivery
from .components.functions import ROOT
from .components.gateway import CatalogGateway
from .components.identity import PortalIdentity
from .components.ownership import CatalogSynthesizer, preserve_logical_ids
from .components.releases import live_alias, record_releases
from .components.runtime import ApiRuntime
from .components.scope_compatibility import check_source, read_registry


class CatalogStack(Stack):
    def __init__(self, scope: Construct, key: str, **kwargs):
        super().__init__(scope, key, synthesizer=CatalogSynthesizer(), **kwargs)
        self.node.set_context("@aws-cdk/aws-lambda:recognizeVersionProps", True)
        self.node.set_context("@aws-cdk/aws-lambda:recognizeLayerVersion", True)
        self.node.set_context("@aws-cdk/aws-s3:serverAccessLogsUseBucketPolicy", True)
        self.tags.set_tag("Name", self.node.path.replace("/", "-"))
        self.tags.set_tag("Component", "Stack")
        self.tags.set_tag("Application", "TsugiteAPI")
        self.tags.set_tag("ManagedBy", "AWS-CDK")
        prefix = tomllib.loads((ROOT / "deploy/config/http.toml").read_text())["api_prefix"]
        config_file = self.node.try_get_context("bindings")
        cfg = json.loads(Path(config_file).read_text()) if config_file else {}
        projects = cfg.get("projects", ["supply", "finance"])
        if not projects or len(set(projects)) != len(projects):
            raise ValueError("projects must contain unique project names")

        if any(not re.fullmatch(r"[a-z][a-z0-9-]{0,62}", p) for p in projects):
            raise ValueError("invalid project name")
        param = "/" + self.stack_name + "/portal"
        code = fn.Code.from_asset(str(ROOT / "build/backend"))
        auth_code = fn.Code.from_asset(str(ROOT / "build/authorizer"))
        dependency_code = fn.Code.from_asset(str(ROOT / "build/runtime-layer.zip"))
        alerts = LambdaAlerts(self, "Ops")
        database = CatalogDatabase(self, "Database")
        runtime = ApiRuntime(
            self,
            "Runtime",
            database.cluster,
            param,
            code,
            auth_code,
            dependency_code,
            fn.Code.from_asset(str(ROOT / "build/logging-layer.zip")),
            alerts.group,
        )
        chat = PortalChat(
            self,
            "Chat",
            runtime.api,
            database.cluster,
            fn.Code.from_asset(str(ROOT / "build/chat-worker")),
            runtime.dependencies,
            runtime.logging_layer,
            alerts.group,
        )
        sample = {}
        if not config_file:
            sample = tomllib.loads((ROOT / "deploy/config/catalog-sample.toml").read_text())
            sample["target"] = sample_target("sandbox")
            sample["digest"] = hashlib.sha256(
                json.dumps(
                    yaml.safe_load((ROOT / "build/lambda/catalog-sample.yaml").read_bytes()),
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode()
            ).hexdigest()
        schema = database.install_schema(
            runtime.role,
            fn.Code.from_asset(str(ROOT / "build/migration")),
            runtime.dependencies,
            chat.worker_role,
            sample,
            runtime.specifications,
            alerts.group,
        )
        schema.node.add_dependency(chat)
        floors = read_registry(ROOT)
        check_source(floors)
        if floors:
            runtime.api.add_environment("TSUGITE_SCOPE_WRITE_FLOOR", str(floors["backend"]["version"]))
        runtime.api.node.add_dependency(schema)
        runtime.authorizer.node.add_dependency(schema)
        gateway = CatalogGateway(
            self,
            "Gateway",
            prefix,
            live_alias(runtime.api, "backend"),
            live_alias(runtime.authorizer, "api-auth"),
        )
        delivery = PortalDelivery(self, "Portal", prefix, gateway.api, runtime.origin_secret)
        identity = PortalIdentity(self, "Identities", projects, delivery.url)
        UpstreamBindings(
            self,
            "Bindings",
            cfg,
            not config_file,
            projects,
            identity,
            runtime.role,
            param,
            runtime.logging_layer,
        )
        access_logs = alerts.subscribe()
        videos = delivery.enable_guide_videos(runtime, access_logs)
        preserve_logical_ids(self)
        record_releases(self)
        CfnOutput(self, "GatewayEndpoint", value=gateway.api.api_endpoint)
        CfnOutput(self, "PortalUrl", value=delivery.url)
        CfnOutput(self, "GuideVideoBucket", value=videos.bucket_name)
        CfnOutput(self, "UserPoolId", value=identity.pool.user_pool_id)
        CfnOutput(self, "TokenEndpoint", value=identity.domain.base_url() + "/oauth2/token")
