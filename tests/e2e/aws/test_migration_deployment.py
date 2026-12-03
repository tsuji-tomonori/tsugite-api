"""合成したテンプレートから移行 Lambda を構築し、関数 ZIP と依存 Layer を登録できる。"""

import base64
import hashlib
import json
import shlex
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from boto3.s3.transfer import TransferConfig

ROOT = Path(__file__).resolve().parents[3]
LAMBDA_ASSET = ROOT / "build/migration"
LAYERS = [ROOT / "build" / name for name in ("runtime-layer.zip", "logging-layer.zip")]
WAITER = {"Delay": 1, "MaxAttempts": 60}


@pytest.fixture(scope="module")
def migration_archive(tmp_path_factory):
    target = tmp_path_factory.mktemp("migration-asset") / "migration"
    return Path(shutil.make_archive(str(target), "zip", LAMBDA_ASSET))


def test_deploy_migration_lambda(aws, migration_archive):
    """合成したテンプレートから移行 Lambda を構築し、関数 ZIP と依存 Layer を登録できる"""
    template = json.loads((ROOT / "packages/infra/cdk.out/TsugiteApi.template.json").read_text())
    resources = template["Resources"]
    logical_id, function = next(
        (name, spec)
        for name, spec in resources.items()
        if spec.get("Properties", {}).get("Handler") == "app.migrate.handler"
    )
    properties = function["Properties"]
    role = properties["Role"]["Fn::GetAtt"][0]
    log_group = properties["LoggingConfig"]["LogGroup"]["Ref"]

    bucket = "tsugite-emulator-migration-assets"
    s3 = aws.client("s3")
    s3.create_bucket(Bucket=bucket)
    part_size = 5 * 1024 * 1024
    transfer = TransferConfig(multipart_threshold=part_size, multipart_chunksize=part_size)
    s3.upload_file(str(migration_archive), bucket, "migration.zip", Config=transfer)
    layer_ids = [ref["Ref"] for ref in properties["Layers"]]
    for layer_id, archive in zip(layer_ids, LAYERS, strict=True):
        s3.upload_file(str(archive), bucket, archive.name, Config=transfer)
        resources[layer_id]["Properties"]["Content"] = {"S3Bucket": bucket, "S3Key": archive.name}
    properties["Code"] = {"S3Bucket": bucket, "S3Key": "migration.zip"}
    properties["Environment"]["Variables"]["DSQL_HOST"] = "127.0.0.1"
    properties["Environment"]["Variables"]["SPEC_BUCKET"] = bucket
    function["DependsOn"] = [role]

    stack = aws.client("cloudformation")
    name = "TsugiteMigrationEmulator"
    stack.create_stack(
        StackName=name,
        TemplateBody=json.dumps(
            {"Resources": {key: resources[key] for key in (role, log_group, *layer_ids, logical_id)}}
        ),
        Capabilities=["CAPABILITY_IAM"],
    )
    stack.get_waiter("stack_create_complete").wait(StackName=name, WaiterConfig=WAITER)
    deployed = stack.describe_stack_resource(StackName=name, LogicalResourceId=logical_id)
    physical_id = deployed["StackResourceDetail"]["PhysicalResourceId"]
    functions = aws.client("lambda")
    functions.get_waiter("function_active_v2").wait(FunctionName=physical_id, WaiterConfig=WAITER)
    configuration = functions.get_function_configuration(FunctionName=physical_id)
    assert [item["Arn"] for item in configuration["Layers"]] == [
        stack.describe_stack_resource(StackName=name, LogicalResourceId=layer_id)["StackResourceDetail"][
            "PhysicalResourceId"
        ]
        for layer_id in layer_ids
    ]
    with migration_archive.open("rb") as archive:
        checksum = base64.b64encode(hashlib.file_digest(archive, "sha256").digest()).decode("ascii")
    assert configuration["CodeSha256"] == checksum
    assert configuration["Handler"] == "app.migrate.handler"


def test_run_packaged_migration_on_postgresql(aws, migration_archive, tmp_path):
    """配布する関数 ZIP と依存 Layer の組み合わせで移行処理が DSQL 方言で全リビジョンを適用し、再実行できる"""
    package_dir = tmp_path / "lambda"
    shutil.unpack_archive(migration_archive, package_dir)
    layer_dir = tmp_path / "opt"
    for archive in LAYERS:
        shutil.unpack_archive(archive, layer_dir)
    template = json.loads((ROOT / "packages/infra/cdk.out/TsugiteApi.template.json").read_text())
    (sample,) = [
        r["Properties"]["CatalogSample"]
        for r in template["Resources"].values()
        if "CatalogSample" in r.get("Properties", {})
    ]
    bucket = "tsugite-emulator-catalog-specs"
    s3 = aws.client("s3")
    s3.create_bucket(Bucket=bucket)
    pg_bin = Path(subprocess.check_output(["pg_config", "--bindir"], text=True).strip())
    with TemporaryDirectory(prefix="tsugite-pg-") as directory:
        data_dir = Path(directory) / "data"
        subprocess.run(
            [
                pg_bin / "initdb",
                "-D",
                data_dir,
                "--username=admin",
                "--auth=trust",
                "--no-locale",
                "--encoding=UTF8",
            ],
            check=True,
            timeout=30,
        )
        control = [pg_bin / "pg_ctl", "-D", data_dir, "-w", "-t", "15"]
        subprocess.run(
            [
                *control,
                "-l",
                Path(directory) / "postgres.log",
                "-o",
                f"-h '' -k {shlex.quote(directory)}",
                "start",
            ],
            check=True,
            timeout=25,
        )
        try:
            runner = Path(__file__).with_name("migration_package.py")
            config = Config(str(ROOT / "packages/database/alembic.ini"))
            revision = ScriptDirectory.from_config(config).get_current_head()
            assert revision is not None
            subprocess.run(
                [
                    "uv",
                    "run",
                    "--no-project",
                    "--python",
                    "3.15",
                    "python",
                    "-I",
                    "-S",
                    str(runner),
                    str(package_dir),
                    str(layer_dir / "python"),
                    directory,
                    revision,
                    json.dumps(sample),
                    bucket,
                ],
                check=True,
                timeout=120,
            )
            key = f"specs/{sample['id']}/{sample['digest']}.yaml"
            stored = s3.get_object(Bucket=bucket, Key=key)["Body"].read()
            assert stored == (package_dir / "catalog-sample.yaml").read_bytes()
        finally:
            subprocess.run([*control, "-m", "fast", "stop"], check=True, timeout=25)
