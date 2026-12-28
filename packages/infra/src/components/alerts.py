"""全Lambdaの障害ログを抽出し、蓄積したバッチを運用通知へ渡す。"""

import tomllib
from typing import cast

import jsii
from aws_cdk import ArnFormat, Aspects, Aws, CfnParameter, CfnResource, Duration, IAspect, Stack
from aws_cdk import aws_cloudwatch as cw
from aws_cdk import aws_iam as iam
from aws_cdk import aws_kinesisfirehose as firehose
from aws_cdk import aws_lambda as fn
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_s3_notifications as notifications
from aws_cdk import aws_sns as sns
from cdk_nag import NagSuppressions
from constructs import Construct

from .functions import EVENT_PYTHON, ROOT
from .storage import private_bucket

ERROR_FILTER = (
    "{ ($.status >= 500 && $.status < 600) || "
    "(($.status NOT EXISTS || $.status IS NULL) && "
    '($.level = "ERROR" || $.level = "CRITICAL" || $.level = "FATAL" || $.errorType = "*")) || '
    '($.record.status = "error" || $.record.status = "failure" || $.record.status = "timeout") }'
)


def service_role(scope, name, service, **options):
    principal = iam.ServicePrincipal(service + ".amazonaws.com", **options)
    return iam.Role(scope, name, assumed_by=cast(iam.IPrincipal, principal))


@jsii.implements(IAspect)
class FunctionLogRouting:
    def __init__(self, group, subscription, configured_paths):
        self.group = group
        self.subscription = subscription
        self.configured_paths = configured_paths

    def visit(self, node):
        if not isinstance(node, CfnResource) or node.cfn_resource_type != "AWS::Lambda::Function":
            return
        if node.node.path in self.configured_paths:
            return
        node.add_property_override(
            "LoggingConfig",
            {
                "LogFormat": "JSON",
                "LogGroup": self.group.log_group_name,
                "ApplicationLogLevel": "INFO",
                "SystemLogLevel": "INFO",
            },
        )
        node.add_dependency(self.subscription)


class LambdaAlerts(Construct):
    def __init__(self, stack, key):
        super().__init__(stack, key)
        self.group = logs.LogGroup(self, "FunctionLogs", retention=logs.RetentionDays.ONE_MONTH)

    def subscribe(self) -> s3.Bucket:
        stack = Stack.of(self)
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
        setup = service_role(self, "SetupRole", "lambda")
        self.group.grant_write(setup)
        bucket = private_bucket(
            self,
            "Buffer",
            notifications_handler_role=cast(iam.IRole, setup),
            lifecycle_rules=[s3.LifecycleRule(expiration=Duration.days(7))],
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
        subscription = logs.CfnSubscriptionFilter(
            self,
            "AlertFilter",
            log_group_name=self.group.log_group_name,
            destination_arn=stream.attr_arn,
            role_arn=writer.role_arn,
            filter_pattern=ERROR_FILTER,
        )
        grant.apply_before(subscription)
        configured_paths = set()
        for function in stack.node.find_all():
            if isinstance(function, fn.CfnFunction):
                function.logging_config = fn.CfnFunction.LoggingConfigProperty(
                    log_format="JSON",
                    log_group=self.group.log_group_name,
                    application_log_level="INFO",
                    system_log_level="INFO",
                )
                function.add_resource_dependency(subscription)
                configured_paths.add(function.node.path)
        publisher, notifier = self.forward(bucket, topic)
        configured_paths.add(cast(fn.CfnFunction, notifier.node.default_child).node.path)
        cast(iam.CfnRole, setup.node.default_child).managed_policy_arns = []
        Aspects.of(stack).add(FunctionLogRouting(self.group, subscription, configured_paths))
        for role in (delivery, publisher):
            NagSuppressions.add_resource_suppressions(
                role,
                [
                    {
                        "id": "AwsSolutions-IAM5",
                        "reason": "配信時に生成するバッチのキーだけは事前に確定しない。",
                        "appliesTo": [
                            "Resource::<OpsBufferE2F098F8.Arn>/errors/*",
                            "Resource::<OpsBufferE2F098F8.Arn>/mail-locks/errors/*",
                        ],
                    }
                ],
                apply_to_children=True,
            )
        return bucket

    def forward(self, bucket, topic):
        runner = service_role(self, "Publisher", "lambda")
        runner.add_to_policy(
            iam.PolicyStatement(actions=["logs:FilterLogEvents"], resources=[self.group.log_group_arn])
        )
        runner.add_to_policy(
            iam.PolicyStatement(
                actions=["s3:GetObject", "s3:GetObjectTagging", "s3:PutObjectTagging"],
                resources=[bucket.arn_for_objects("errors/*")],
            )
        )
        runner.add_to_policy(
            iam.PolicyStatement(
                actions=["s3:GetObject", "s3:PutObject"],
                resources=[bucket.arn_for_objects("mail-locks/errors/*")],
            )
        )
        topic.grant_publish(runner)
        runner.add_to_policy(
            iam.PolicyStatement(
                actions=["kms:GenerateDataKey", "kms:Decrypt"],
                resources=[
                    Stack.of(self).format_arn(
                        service="kms",
                        resource="key",
                        resource_name="*",
                        arn_format=ArnFormat.SLASH_RESOURCE_NAME,
                    )
                ],
                conditions={
                    "ForAnyValue:StringEquals": {"kms:ResourceAliases": "alias/aws/sns"},
                    "StringEquals": {
                        "kms:ViaService": f"sns.{Aws.REGION}.{Aws.URL_SUFFIX}",
                        "kms:EncryptionContext:aws:sns:topicArn": topic.topic_arn,
                    },
                },
            )
        )
        NagSuppressions.add_resource_suppressions(
            runner,
            [
                {
                    "id": "AwsSolutions-IAM5",
                    "reason": "SNS経由で通知トピックのAWS管理キーを使う操作だけを許可する。",
                    "appliesTo": [{"regex": "/^Resource::arn:.*:kms:.*:key.[*]$/"}],
                }
            ],
            apply_to_children=True,
        )
        diagnostic_logs = logs.LogGroup(self, "MailLogs", retention=logs.RetentionDays.ONE_MONTH)
        diagnostic_logs.grant_write(runner)
        notifier = fn.Function(
            self,
            "BatchMail",
            runtime=EVENT_PYTHON,
            code=fn.Code.from_asset(
                str(ROOT / "packages/infra/src/ops"), exclude=["__pycache__", "*.pyc"]
            ),
            handler="notify.notify",
            role=cast(iam.IRole, runner),
            environment={"ALERT_TOPIC": topic.topic_arn},
            log_group=diagnostic_logs,
            logging_format=fn.LoggingFormat.JSON,
            timeout=Duration.minutes(2),
        )
        bucket.add_event_notification(
            s3.EventType.OBJECT_CREATED,
            notifications.LambdaDestination(cast(fn.IFunction, notifier)),
            s3.NotificationKeyFilter(prefix="errors/"),
        )
        cw.Alarm(
            self,
            "MailFailures",
            metric=notifier.metric_errors(period=Duration.minutes(1)),
            threshold=1,
            evaluation_periods=1,
            treat_missing_data=cw.TreatMissingData.NOT_BREACHING,
            alarm_description="継手APIの障害メールを送信するLambdaでエラーが発生しました。",
        )
        return runner, notifier
