"""上流APIの接続設定を構成する。"""

from aws_cdk import CfnOutput, Duration, Stack, triggers
from aws_cdk import aws_apigatewayv2 as http
from aws_cdk import aws_apigatewayv2_authorizers as authorizers
from aws_cdk import aws_apigatewayv2_integrations as integrations
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as fn
from aws_cdk import aws_logs as logs
from aws_cdk import aws_ssm as ssm
from constructs import Construct

from .functions import EVENT_PYTHON, ROOT
from .private_upstream import PrivateUpstream


class UpstreamBindings(Construct):
    def __init__(
        self, scope: Construct, key: str, cfg, include_sample, projects, identity, runtime, param
    ):
        super().__init__(scope, key)
        role = runtime.role
        targets = dict(cfg.get("targets", {}))
        sample_code = fn.Code.from_asset(str(ROOT / "build/sample-api")) if include_sample else None
        network = PrivateUpstream(
            self, "Private", fn.Code.from_asset(str(ROOT / "build/lambda")), sample_code
        )
        CfnOutput(Stack.of(self), "PrivateUpstreamEndpointId", value=network.endpoint_id)
        relay_invoke = iam.PolicyStatement(
            actions=["lambda:InvokeFunction"], resources=[network.relay.function_arn]
        )
        runtime.api.add_to_role_policy(relay_invoke)
        runtime.api.add_environment("PRIVATE_UPSTREAM_FUNCTION", network.relay.function_name)
        if network.sample_url:
            targets["private-stock-sandbox"] = {
                "owner": "supply",
                "environment": "sandbox",
                "kind": "private_https",
                "sign_gateway": True,
                "address": network.sample_url,
            }
            CfnOutput(Stack.of(self), "PrivateSampleUrl", value=network.sample_url)
        if include_sample:
            gateway = http.HttpApi(self, "SampleGateway", api_name="TsugiteSampleApi")
            access_log = logs.LogGroup(
                self, "SampleAccessLog", retention=logs.RetentionDays.THREE_MONTHS
            )
            gateway.default_stage.node.default_child.access_log_settings = http.CfnStage.AccessLogSettingsProperty(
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
                    memory_size=256,
                    environment={"SAMPLE_GATEWAY_PREFIX": "/" + environment},
                    timeout=Duration.seconds(10),
                )
                integration = integrations.HttpLambdaIntegration(name + "Integration", sample)
                for route in ("/" + environment, "/" + environment + "/{proxy+}"):
                    gateway.add_routes(
                        path=route,
                        methods=[http.HttpMethod.ANY],
                        integration=integration,
                        authorizer=authorizers.HttpIamAuthorizer(),
                    )
                targets["stock-" + environment] = {
                    "owner": "supply",
                    "environment": environment,
                    "kind": "https",
                    "address": gateway.api_endpoint + "/" + environment,
                    "sign_gateway": True,
                }
            role.add_to_policy(
                iam.PolicyStatement(
                    actions=["execute-api:Invoke"], resources=[gateway.arn_for_execute_api()]
                )
            )
            check = fn.Function(
                self,
                "VerifySamples",
                runtime=EVENT_PYTHON,
                handler="app.integrations.sample_check.handler",
                code=fn.Code.from_asset(str(ROOT / "build/lambda")),
                layers=[runtime.dependencies],
                timeout=Duration.seconds(60),
                memory_size=512,
                environment={
                    "PRIVATE_UPSTREAM_FUNCTION": network.relay.function_name,
                    "PRIVATE_SAMPLE_URL": network.sample_url,
                    "PUBLIC_SAMPLE_URL": gateway.api_endpoint + "/sandbox",
                },
            )
            check.add_to_role_policy(relay_invoke)
            check.add_to_role_policy(
                iam.PolicyStatement(
                    actions=["execute-api:Invoke"],
                    resources=[
                        gateway.arn_for_execute_api(
                            "GET", "/sandbox/warehouse-stock/items/TS-01", "$default"
                        )
                    ],
                )
            )
            triggers.Trigger(self, "CheckSampleRoutes", handler=check, execute_after=[gateway, network])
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
            elif target["kind"] not in {"https", "private_https"}:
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
