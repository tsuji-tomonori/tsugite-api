"""操作動画の非公開保管、配信経路と保管期限を検証する。"""

from aws_cdk import App, Environment
from aws_cdk.assertions import Template

from packages.infra.src.stack import CatalogStack


def test_private_guide_storage(tmp_path, monkeypatch):
    """動画は認証済みAPI経由でのみ読み、発行者と保管・監査ログの期限を限定する。"""
    publisher = "arn:aws:iam::111111111111:role/GuidePublisher"
    monkeypatch.setenv("TSUGITE_GUIDE_PUBLISH_ROLE", publisher)
    stack = CatalogStack(
        App(outdir=str(tmp_path)),
        "TsugiteApi",
        env=Environment(account="111111111111", region="ap-northeast-1"),
    )
    template = Template.from_stack(stack)
    bucket = template.to_json()["Outputs"]["GuideVideoBucket"]["Value"]
    buckets = template.find_resources("AWS::S3::Bucket")
    props = buckets[bucket["Ref"]]["Properties"]
    assert len(props["PublicAccessBlockConfiguration"]) == 4
    assert all(props["PublicAccessBlockConfiguration"].values())
    assert props["BucketEncryption"]
    assert props["LifecycleConfiguration"]["Rules"] == [
        {
            "Prefix": "guide/",
            "Status": "Enabled",
            "ExpirationInDays": 45,
            "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 1},
        }
    ]
    logging = props["LoggingConfiguration"]
    assert logging["LogFilePrefix"] == "access/GuideVideos/"
    logs = buckets[logging["DestinationBucketName"]["Ref"]]["Properties"]
    assert logs["LifecycleConfiguration"]["Rules"][0]["ExpirationInDays"] == 7
    assert bucket["Ref"] not in str(template.find_resources("AWS::CloudFront::Distribution"))
    (runtime,) = [
        v["Properties"]
        for v in template.find_resources("AWS::Lambda::Function").values()
        if v["Properties"].get("Handler") == "app.main.handler"
    ]
    variables = runtime["Environment"]["Variables"]
    assert variables["GUIDE_VIDEO_BUCKET"] == bucket != variables["GUIDE_PORTAL_BUCKET"]
    (policy,) = [
        v["Properties"]["PolicyDocument"]["Statement"]
        for v in template.find_resources("AWS::S3::BucketPolicy").values()
        if v["Properties"]["Bucket"] == bucket
    ]
    grants = [rule for rule in policy if rule["Effect"] == "Allow"]
    assert len(grants) == 2 and all("/guide/*" in str(rule["Resource"]) for rule in grants)
    (publish,) = [rule for rule in grants if rule["Principal"] == {"AWS": publisher}]
    assert set(publish["Action"]) == {"s3:GetObject", "s3:PutObject"}
    (read,) = [rule for rule in grants if rule["Principal"] == {"AWS": runtime["Role"]}]
    assert read["Action"] == "s3:GetObject"
