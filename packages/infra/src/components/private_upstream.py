"""隔離サブネットに中継関数と商品APIを置き、共有VPCエンドポイント経由の通信を許可する。"""

from aws_cdk import Duration
from aws_cdk import aws_apigateway as rest
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as fn
from aws_cdk import aws_logs as logs
from constructs import Construct

from .functions import EVENT_PYTHON


class PrivateUpstream(Construct):
    def __init__(self, scope, key, backend_code, sample_code):
        super().__init__(scope, key)
        vpc = ec2.Vpc(
            self,
            "Network",
            max_azs=1,
            nat_gateways=0,
            subnet_configuration=[
                ec2.SubnetConfiguration(name="Private", subnet_type=ec2.SubnetType.PRIVATE_ISOLATED)
            ],
        )
        relay_group = ec2.SecurityGroup(self, "RelayGroup", vpc=vpc, allow_all_outbound=False)
        endpoint_group = ec2.SecurityGroup(self, "EndpointGroup", vpc=vpc, allow_all_outbound=False)
        relay_group.connections.allow_to(endpoint_group, ec2.Port.tcp(443))
        endpoint = vpc.add_interface_endpoint(
            "ExecuteApi",
            service=ec2.InterfaceVpcEndpointAwsService.APIGATEWAY,
            private_dns_enabled=True,
            security_groups=[endpoint_group],
            open=False,
        )
        self.endpoint_id = endpoint.vpc_endpoint_id
        flow_logs = logs.LogGroup(self, "FlowLogs", retention=logs.RetentionDays.ONE_MONTH)
        vpc.add_flow_log("Flow", destination=ec2.FlowLogDestination.to_cloud_watch_logs(flow_logs))
        self.relay = fn.Function(
            self,
            "Relay",
            runtime=EVENT_PYTHON,
            code=backend_code,
            handler="app.integrations.endpoint_http.private_handler",
            timeout=Duration.seconds(20),
            memory_size=256,
            vpc=vpc,
            security_groups=[relay_group],
        )
        self.sample_url = None
        if sample_code is None:
            return
        sample_group = ec2.SecurityGroup(self, "SampleGroup", vpc=vpc, allow_all_outbound=False)
        sample = fn.Function(
            self,
            "Sample",
            runtime=EVENT_PYTHON,
            code=sample_code,
            handler="sample_api.main.handler",
            memory_size=256,
            timeout=Duration.seconds(10),
            vpc=vpc,
            security_groups=[sample_group],
        )
        api = rest.LambdaRestApi(
            self,
            "Gateway",
            rest_api_name="TsugitePrivateSampleApi",
            handler=sample,
            cloud_watch_role=False,
            default_method_options=rest.MethodOptions(authorization_type=rest.AuthorizationType.IAM),
            deploy_options=rest.StageOptions(stage_name="sample"),
            endpoint_configuration=rest.EndpointConfiguration(
                types=[rest.EndpointType.PRIVATE], vpc_endpoints=[endpoint]
            ),
            policy=iam.PolicyDocument(
                statements=[
                    iam.PolicyStatement(
                        principals=[iam.AnyPrincipal()],
                        actions=["execute-api:Invoke"],
                        resources=["execute-api:/*"],
                        conditions={"StringEquals": {"aws:SourceVpce": endpoint.vpc_endpoint_id}},
                    )
                ]
            ),
        )
        self.sample_url = api.url
        self.relay.add_environment("SIGNED_SAMPLE_URL", api.url)
        self.relay.add_to_role_policy(
            iam.PolicyStatement(
                actions=["execute-api:Invoke"], resources=[api.arn_for_execute_api(stage="sample")]
            )
        )
