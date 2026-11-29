"""関数ごとに配布物と実行設定に対応する版を保持し、呼び出し先を切り替える。"""

import os
from typing import cast

from aws_cdk import CfnCondition, CfnOutput, CfnParameter, Fn, RemovalPolicy
from aws_cdk import aws_lambda as fn


def live_alias(function, label, **options):
    version = function.current_version
    version.apply_removal_policy(RemovalPolicy.RETAIN)
    alias = fn.Alias(function, label, alias_name="live", version=version, **options)
    pin = CfnParameter(
        function,
        "LiveVersion",
        type="String",
        default="0",
        allowed_pattern="0|[1-9][0-9]*",
        description=f"{label}: 0 = follow deployments, 1+ = pin published version.",
    )
    pin.override_logical_id("LiveVersion" + function.node.id)
    automatic = CfnCondition(
        function, "FollowDeployment", expression=Fn.condition_equals(pin.value_as_string, "0")
    )
    cast(fn.CfnAlias, alias.node.default_child).add_property_override(
        "FunctionVersion", Fn.condition_if(automatic.logical_id, version.version, pin.value_as_string)
    )
    return alias


def record_releases(stack):
    records = {}
    for alias in stack.node.find_all():
        if not isinstance(alias, fn.Alias):
            continue
        label = alias.node.id
        version = alias.version
        resource = cast(fn.CfnVersion, version.node.default_child)
        version_id = stack.resolve(resource.logical_id)
        # 同じ版ではCDKが前回のパラメーター値を引き継ぐ。
        commit = CfnParameter(
            stack, version_id + "Commit", type="String", default=os.environ.get("GITHUB_SHA", "local")
        )
        resource.add_property_override("Description", commit.value_as_string)
        records[label] = {"commit": commit.value_as_string, "version": version.version}
    CfnOutput(stack, "LambdaReleases", value=stack.to_json_string(records))
