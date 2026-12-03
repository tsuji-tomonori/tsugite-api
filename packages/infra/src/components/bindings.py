"""上流APIの接続設定を構成する。"""

from typing import cast

from aws_cdk import CfnOutput, Duration, Stack
from aws_cdk import aws_apigatewayv2 as http
from aws_cdk import aws_apigatewayv2_authorizers as authorizers
from aws_cdk import aws_apigatewayv2_integrations as integrations
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as fn
from aws_cdk import aws_logs as logs
from aws_cdk import aws_ssm as ssm
from constructs import Construct

from .functions import EVENT_PYTHON, ROOT
from .releases import live_alias


def sample_target(environment):
    return "stock-" + environment


class UpstreamBindings(Construct):
    def __init__(
        self,
        scope: Construct,
        key: str,
        cfg,
        include_sample,
        projects,
        identity,
        role,
        param,
        logging_layer,
    ):
        super().__init__(scope, key)
        targets = dict(cfg.get("targets", {}))
        if include_sample:
            gateway = http.HttpApi(self, "SampleGateway", api_name="TsugiteSampleApi")
            access_log = logs.LogGroup(
                self, "SampleAccessLog", retention=logs.RetentionDays.THREE_MONTHS
            )
            default_stage = gateway.default_stage
            if default_stage is None:
                raise ValueError("アクセスログの設定には既定ステージが必要です")
            stage = default_stage.node.default_child
            if not isinstance(stage, http.CfnStage):
                raise TypeError("既定ステージのCloudFormationリソースを取得できません")
            stage.access_log_settings = http.CfnStage.AccessLogSettingsProperty(
                destination_arn=access_log.log_group_arn,
                format='{"requestId":"$context.requestId","route":"$context.routeKey","status":"$context.status"}',
            )
            CfnOutput(Stack.of(self), "PublicSampleUrl", value=gateway.api_endpoint)
            for environment, name in (
                ("sandbox", "Sample"),
                ("staging", "StagingSample"),
                ("production", "ProductionSample"),
            ):
                sample = fn.Function(
                    self,
                    name,
                    runtime=EVENT_PYTHON,
                    handler="sample_api.main.handler",
                    code=fn.Code.from_asset(str(ROOT / "build/sample-api")),
                    layers=[logging_layer],
                    memory_size=256,
                    environment={
                        "SAMPLE_GATEWAY_PREFIX": "/" + environment,
                        "PORTAL_RUNTIME_ROLE": role.role_arn,
                    },
                    timeout=Duration.seconds(10),
                )
                integration = integrations.HttpLambdaIntegration(
                    name + "Integration", cast(fn.IFunction, live_alias(sample, "sample-" + environment))
                )
                for route in ("/" + environment, "/" + environment + "/{proxy+}"):
                    gateway.add_routes(
                        path=route,
                        methods=[http.HttpMethod.ANY],
                        integration=integration,
                        authorizer=authorizers.HttpIamAuthorizer(),
                    )
                targets[sample_target(environment)] = {
                    "owner": "supply",
                    "environment": environment,
                    "kind": "https",
                    "address": gateway.api_endpoint + "/" + environment,
                    "sign_gateway": True,
                }
            role.add_to_policy(
                iam.PolicyStatement(
                    actions=["execute-api:Invoke"],
                    resources=[gateway.arn_for_execute_api(stage="$default")],
                )
            )
        for target in targets.values():
            if target["owner"] not in projects or target["environment"] not in (
                "sandbox",
                "staging",
                "production",
            ):
                raise ValueError("invalid target owner or environment")
            if target["kind"] == "lambda":
                if "*" in target["address"]:
                    raise ValueError("use a specific Lambda ARN")
                role.add_to_policy(
                    iam.PolicyStatement(actions=["lambda:InvokeFunction"], resources=[target["address"]])
                )
            elif target["kind"] != "https":
                raise ValueError("unknown target")
            if target.get("secret_arn"):
                if "*" in target["secret_arn"]:
                    raise ValueError("use a specific secret ARN")
                role.add_to_policy(
                    iam.PolicyStatement(
                        actions=["secretsmanager:GetSecretValue"], resources=[target["secret_arn"]]
                    )
                )
        # CloudFormation dynamic values can be used in values, never as JSON keys.
        role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "cognito-idp:AdminCreateUser",
                    "cognito-idp:AdminDeleteUser",
                    "cognito-idp:AdminGetUser",
                    "cognito-idp:AdminAddUserToGroup",
                    "cognito-idp:ListUsers",
                    "cognito-idp:ListUsersInGroup",
                ],
                resources=[identity.pool.user_pool_arn],
            )
        )
        config = {
            "pool_id": identity.pool.user_pool_id,
            "projects": projects,
            "issuer": identity.pool.user_pool_provider_url,
            "domain": identity.domain.base_url(),
            "portal_client": identity.client.user_pool_client_id,
            "machine_projects": identity.machines,
            "targets": targets,
        }
        ssm.StringParameter(
            self,
            "PortalSettings",
            parameter_name=param,
            string_value=Stack.of(self).to_json_string(config),
        )
