"""リソースの所有者と既存の論理IDを維持する。"""

import json
import re
from pathlib import Path

from aws_cdk import CfnResource, DefaultStackSynthesizer, TagManager

from .descriptions import resource_description


def preserve_logical_ids(stack):
    """Keep existing physical resources when moving their constructs under new parents."""
    ids = json.loads(Path(__file__).with_name("legacy_ids.json").read_text())
    for resource in stack.node.find_all():
        if isinstance(resource, CfnResource):
            relative = resource.node.path.removeprefix(stack.node.path + "/")
            if relative in ids:
                resource.override_logical_id(ids[relative])


def resource_name(resource: CfnResource) -> str:
    """CDKの構成パスからラッパー名と補助リソースの自動生成IDを除く。"""
    path = resource.node.path
    path = re.sub(r"/Custom::CDKBucketDeployment[0-9A-F]{32}", "/CDKBucketDeployment", path)
    path = re.sub(r"/BucketNotificationsHandler[0-9a-f]{32}", "/S3NotificationSetup", path)
    path = re.sub(r"/AllowBucketNotificationsTo[^/]+$", "/AllowBatchMail", path)
    path = re.sub(r"[0-9A-F]{8}-Permission$", "-Permission", path)
    return "-".join(part for part in path.split("/") if part not in {"Default", "Resource"})


class CatalogSynthesizer(DefaultStackSynthesizer):
    """Apply ownership after CDK has created its deployment helpers and metadata."""

    def reusable_bind(self, stack):
        # CatalogStack creates a dedicated synthesizer for each stack.
        self.bind(stack)
        return self

    def synthesize(self, session):
        stack = self._bound_stack
        for resource in stack.node.find_all():
            if not isinstance(resource, CfnResource):
                continue
            component = resource.node.path.removeprefix(stack.node.path + "/").split("/")[0]
            if component.startswith("Custom::CDKBucketDeployment"):
                component = "Portal"
            elif component.startswith("BucketNotificationsHandler"):
                component = "Ops"
            elif component == "CDKMetadata":
                component = "Stack"
            name = resource_name(resource)
            tags = {
                "Application": "TsugiteAPI",
                "ManagedBy": "AWS-CDK",
                "Component": component,
                "Name": name,
            }
            manager = TagManager.of(resource)
            if manager is not None:
                for key, value in tags.items():
                    manager.set_tag(key, value)
            relative_name = name.removeprefix(stack.node.path.replace("/", "-") + "-")
            resource.add_metadata(
                "Tsugite",
                tags | {"Description": resource_description(relative_name, resource.cfn_resource_type)},
            )
        super().synthesize(session)
