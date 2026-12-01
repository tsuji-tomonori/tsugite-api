"""Lambda関数と実行権限を構成する。"""

from pathlib import Path

from aws_cdk import Duration
from aws_cdk import aws_lambda as fn

ROOT = Path(__file__).resolve().parents[4]
EVENT_PYTHON = fn.Runtime.PYTHON_3_15


def catalog_function(
    scope, name, handler, env, code, dependencies, group, execution_role=None, *, timeout_seconds=60
):
    f = fn.Function(
        scope,
        name,
        runtime=EVENT_PYTHON,
        handler=handler,
        code=code,
        layers=[dependencies],
        environment=env,
        role=execution_role,
        timeout=Duration.seconds(timeout_seconds),
        memory_size=768,
        log_group=group,
    )
    group.grant_write(f)
    return f
