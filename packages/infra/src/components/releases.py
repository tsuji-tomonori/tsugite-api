"""関数ごとに配布物と実行設定に対応する版を保持し、呼び出し先を切り替える。"""

import json
import os
from typing import cast

from aws_cdk import CfnOutput, CfnParameter, RemovalPolicy
from aws_cdk import aws_lambda as fn

from . import scope_compatibility
from .functions import ROOT


def live_alias(function, label, **options):
    version = function.current_version
    version.apply_removal_policy(RemovalPolicy.RETAIN)
    return fn.Alias(function, label, alias_name="live", version=version, **options)


def record_releases(stack):
    pin = json.loads((ROOT / "deploy/rollback.json").read_text())
    aliases = {a.node.id: a for a in stack.node.find_all() if isinstance(a, fn.Alias)}
    if (
        not isinstance(pin, dict)
        or len(pin) > 1
        or pin.keys() - (aliases.keys() - {"migration"})
        or any(type(value) is not int or value < 1 for value in pin.values())
    ):
        raise ValueError("切り戻しには移行用以外の1関数と正の公開番号を指定してください")
    floors = scope_compatibility.read_registry(ROOT)
    scope_compatibility.check_pins(pin, floors)
    records, live = {}, {}
    for label, alias in aliases.items():
        version = alias.version
        resource = cast(fn.CfnVersion, version.node.default_child)
        version_id = stack.resolve(resource.logical_id)
        # 同じ版ではCDKが前回のパラメーター値を引き継ぐ。
        commit = CfnParameter(
            stack, version_id + "Commit", type="String", default=os.environ.get("GITHUB_SHA", "local")
        )
        resource.add_property_override("Description", commit.value_as_string)
        if label in pin:
            cast(fn.CfnAlias, alias.node.default_child).function_version = str(pin[label])
        records[label] = {"commit": commit.value_as_string, "version": version.version}
        live[label] = str(pin[label]) if label in pin else version.version
    CfnOutput(stack, "LambdaLiveVersions", value=stack.to_json_string(live))
    CfnOutput(stack, "ScopedWriteActivationFloors", value=stack.to_json_string(floors))
    CfnOutput(stack, "ScopeCompatibilityProtocol", value=scope_compatibility.SOURCE_PROTOCOL)
    CfnOutput(stack, "ScopeCompatibilitySource", value=os.environ.get("GITHUB_SHA", "local"))
    CfnOutput(stack, "LambdaReleases", value=stack.to_json_string(records))
