"""全Lambdaの障害ログを抽出し、蓄積したバッチを運用通知へ渡す。"""

import tomllib
from typing import cast

from aws_cdk import ArnFormat, Aws, CfnParameter, Duration, Stack
from aws_cdk import aws_events as events
from aws_cdk import aws_iam as iam
from aws_cdk import aws_kinesisfirehose as firehose
from aws_cdk import aws_lambda as fn
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_sns as sns
from aws_cdk import aws_ssm as ssm
from cdk_nag import NagSuppressions
from constructs import Construct

from .functions import ROOT

ERROR_FILTER = (
    "{ ($.status >= 500 && $.status < 600) || "
    "(($.status NOT EXISTS || $.status IS NULL) && "
    '($.level = "ERROR" || $.level = "CRITICAL" || $.level = "FATAL" || $.errorType = "*")) || '
    '($.record.status = "error" || $.record.status = "failure" || $.record.status = "timeout") }'
)


def service_role(scope, name, service, **options):
    principal = iam.ServicePrincipal(service + ".amazonaws.com", **options)
    return iam.Role(scope, name, assumed_by=cast(iam.IPrincipal, principal))


class LambdaAlerts(Construct):
    def __init__(self, stack, key):
        super().__init__(stack, key)
        email = CfnParameter(
            self,
            "Email",
            type="String",
            description="Email address for Lambda error notifications",
            default=tomllib.loads((ROOT / "deploy/config/alerts.toml").read_text())["email"],
            allowed_pattern=r"[^\s@]+@[^\s@]+\.[^\s@]+",
        )
        email.override_logical_id("LambdaAlertEmail")
        topic = sns.Topic(self, "Topic", enforce_ssl=True)
        cfn_topic = cast(sns.CfnTopic, topic.node.default_child)
        cfn_topic.kms_master_key_id = "alias/aws/sns"
        sns.CfnSubscription(
            self,
            "Recipient",
            topic_arn=topic.topic_arn,
            protocol="email",
            endpoint=email.value_as_string,
        )
        bucket = s3.Bucket(
            self,
            "Buffer",
            enforce_ssl=True,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            lifecycle_rules=[s3.LifecycleRule(expiration=Duration.days(7))],
        )
        cast(
            s3.CfnBucket, bucket.node.default_child
        ).notification_configuration = s3.CfnBucket.NotificationConfigurationProperty(
            event_bridge_configuration=s3.CfnBucket.EventBridgeConfigurationProperty(
                event_bridge_enabled=True
            )
        )
        delivery = service_role(self, "Delivery", "firehose")
        delivery.add_to_policy(
            iam.PolicyStatement(
                actions=["s3:GetBucketLocation", "s3:ListBucket", "s3:ListBucketMultipartUploads"],
                resources=[bucket.bucket_arn],
            )
        )
        delivery.add_to_policy(
            iam.PolicyStatement(
                actions=["s3:AbortMultipartUpload", "s3:GetObject", "s3:PutObject"],
                resources=[bucket.arn_for_objects("errors/*")],
            )
        )
        NagSuppressions.add_resource_suppressions(
            bucket,
            [
                {
                    "id": "AwsSolutions-S1",
                    "reason": "障害ログの一時保管先へのアクセスはサービスロールで制限し、7日で削除する。",
                }
            ],
        )
        stream = firehose.CfnDeliveryStream(
            self,
            "Stream",
            delivery_stream_type="DirectPut",
            delivery_stream_encryption_configuration_input={"keyType": "AWS_OWNED_CMK"},
            extended_s3_destination_configuration={
                "bucketArn": bucket.bucket_arn,
                "roleArn": delivery.role_arn,
                "bufferingHints": {"intervalInSeconds": 60, "sizeInMBs": 1},
                "compressionFormat": "UNCOMPRESSED",
                "prefix": "errors/",
            },
        )
        stream.node.add_dependency(delivery)
        writer = service_role(
            self,
            "LogsWriter",
            "logs",
            conditions={
                "ArnLike": {"aws:SourceArn": f"arn:{Aws.PARTITION}:logs:{Aws.REGION}:{Aws.ACCOUNT_ID}:*"}
            },
        )
        grant = iam.Grant.add_to_principal(
            grantee=writer,
            actions=["firehose:PutRecord", "firehose:PutRecordBatch"],
            resource_arns=[stream.attr_arn],
        )
        fallback = logs.LogGroup(self, "FunctionLogs", retention=logs.RetentionDays.ONE_MONTH)
        groups = {}
        for function in stack.node.find_all():
            if not isinstance(function, fn.CfnFunction):
                continue
            config = function.logging_config
            group = getattr(config, "log_group", None) or fallback.log_group_name
            function.logging_config = fn.CfnFunction.LoggingConfigProperty(
                log_format="JSON",
                log_group=group,
                application_log_level="ERROR"
                if getattr(config, "application_log_level", None) == "FATAL"
                else "INFO",
                system_log_level="INFO",
            )
            if group not in groups:
                subscription = logs.CfnSubscriptionFilter(
                    function,
                    "AlertFilter",
                    log_group_name=group,
                    destination_arn=stream.attr_arn,
                    role_arn=writer.role_arn,
                    filter_pattern=ERROR_FILTER,
                )
                grant.apply_before(subscription)
                groups[group] = subscription
            function.add_resource_dependency(groups[group])
        publisher = self.forward(bucket, topic)
        for role in (delivery, publisher):
            NagSuppressions.add_resource_suppressions(
                role,
                [
                    {
                        "id": "AwsSolutions-IAM5",
                        "reason": "配信時に生成するバッチのキーだけは事前に確定しない。",
                        "appliesTo": ["Resource::<OpsBufferE2F098F8.Arn>/errors/*"],
                    }
                ],
                apply_to_children=True,
            )

    def forward(self, bucket, topic):
        stack = Stack.of(self)
        runner = service_role(self, "Publisher", "ssm")
        runner.add_to_policy(
            iam.PolicyStatement(
                actions=["s3:GetObject"],
                resources=[bucket.arn_for_objects("errors/*")],
            )
        )
        topic.grant_publish(runner)
        document = ssm.CfnDocument(
            self,
            "Notify",
            document_type="Automation",
            update_method="NewVersion",
            content={
                "schemaVersion": "0.3",
                "description": "Lambda障害のログ全文をメールで通知する",
                "assumeRole": runner.role_arn,
                "parameters": {"Key": {"type": "String"}},
                "mainSteps": [
                    {
                        "name": "Notify",
                        "action": "aws:executeScript",
                        "maxAttempts": 3,
                        "inputs": {
                            "Runtime": "python3.11",
                            "Handler": "notify",
                            "Script": (ROOT / "packages/infra/src/ops/notify.py").read_text(),
                            "InputPayload": {
                                "bucket": bucket.bucket_name,
                                "key": "{{ Key }}",
                                "region": stack.region,
                                "topic": topic.topic_arn,
                            },
                        },
                    }
                ],
            },
        )
        trigger = service_role(self, "Trigger", "events")
        arn = stack.format_arn(
            service="ssm",
            resource="automation-definition",
            resource_name=document.ref,
            arn_format=ArnFormat.SLASH_RESOURCE_NAME,
        )
        trigger.add_to_policy(
            iam.PolicyStatement(actions=["ssm:StartAutomationExecution"], resources=[arn + ":$DEFAULT"])
        )
        runner.grant_pass_role(trigger)
        rule = events.CfnRule(
            self,
            "OnBatch",
            event_pattern={
                "source": ["aws.s3"],
                "detail-type": ["Object Created"],
                "detail": {"bucket": {"name": [bucket.bucket_name]}},
            },
            targets=[
                events.CfnRule.TargetProperty(
                    id="Notify",
                    arn=arn,
                    role_arn=trigger.role_arn,
                    input_transformer=events.CfnRule.InputTransformerProperty(
                        input_paths_map={"key": "$.detail.object.key"}, input_template='{"Key":[<key>]}'
                    ),
                )
            ],
        )
        rule.node.add_dependency(trigger, runner)
        return runner
