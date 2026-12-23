"""新しい範囲別設定の段階リリースと旧版切戻しを確認する。"""

import json
from pathlib import Path

import pytest
from aws_cdk import App
from aws_cdk.assertions import Template

from packages.infra.src.components import scope_compatibility as release
from packages.infra.src.stack import CatalogStack
from packages.tools.ci.check_scope_compatibility import main

FLOORS: dict[str, release.Floor] = {
    "backend": {"version": 8, "commit": "a" * 40},
    "api-auth": {"version": 6, "commit": "b" * 40},
}
SOURCE = "c" * 40


def outputs(**changes: str) -> dict[str, str]:
    return {
        "LambdaReleases": json.dumps(FLOORS),
        "LambdaLiveVersions": json.dumps({"backend": "8", "api-auth": "6"}),
        "ScopeCompatibilityProtocol": release.PROTOCOL,
        "ScopeCompatibilitySource": SOURCE,
        **changes,
    }


def test_scope_compatibility_requires_prior_live_releases():
    """公開版候補だけで有効にせず、同じ証拠を持つ稼働版が必要。"""
    assert release.check_deployed({}, {}) == ""
    with pytest.raises(ValueError, match="backend"):
        release.check_deployed(
            FLOORS, outputs(LambdaLiveVersions=json.dumps({"backend": "7", "api-auth": "6"}))
        )
    assert release.check_deployed(FLOORS, outputs()) == SOURCE
    with pytest.raises(ValueError, match="api-auth"):
        release.check_deployed(
            FLOORS,
            outputs(
                LambdaReleases=json.dumps({**FLOORS, "api-auth": {"version": 6, "commit": "f" * 40}})
            ),
        )


@pytest.mark.parametrize(
    ("change", "message"),
    [
        pytest.param(
            {"ScopeCompatibilityProtocol": "unavailable"},
            "先行配備",
            id="no-protocol",
            marks=pytest.mark.case_detail("基盤だけの旧版は有効化の根拠にならない"),
        ),
        pytest.param(
            {"ScopeCompatibilitySource": "local"},
            "GitHub配備",
            id="no-source",
            marks=pytest.mark.case_detail("正式CIに対応しない配備を拒否する"),
        ),
        pytest.param(
            {"LambdaLiveVersions": "[]"},
            "記録が不正",
            id="bad-live",
            marks=pytest.mark.case_detail("壊れた稼働版の記録は受け付けない"),
        ),
        pytest.param(
            {"ScopedWriteActivationFloors": "[]"},
            "形式が不正",
            id="bad-old-floor",
            marks=pytest.mark.case_detail("壊れた下限記録を空とみなさない"),
        ),
        pytest.param(
            {"LambdaLiveVersions": '{"backend":8,"api-auth":false}'},
            "api-auth",
            id="boolean",
            marks=pytest.mark.case_detail("真偽値は確定済み版ではない"),
        ),
        pytest.param(
            {"LambdaLiveVersions": '{"backend":8,"api-auth":"$LATEST"}'},
            "api-auth",
            id="latest",
            marks=pytest.mark.case_detail("未発行の最新作業版は互換版ではない"),
        ),
    ],
)
def test_unverified_or_malformed_past_release_cannot_activate(change, message):
    """基盤単独、同一SHA証拠の不在、非稼働・不正な版を有効化の根拠にしない。"""
    with pytest.raises(ValueError, match=message):
        release.check_deployed(FLOORS, outputs(**change))


def test_scope_compatibility_keeps_floor_and_unrelated_pins():
    """互換下限を下回る切戻しだけを拒否し、他関数の既存切戻しは変えない。"""
    release.check_pins({"backend": 8}, FLOORS)
    release.check_pins({"tool": 2}, FLOORS)
    with pytest.raises(ValueError, match="切り戻し"):
        release.check_pins({"api-auth": 5}, FLOORS)
    release.keep_floors({}, FLOORS)
    release.keep_floors(FLOORS, FLOORS)
    raised = {**FLOORS, "backend": {"version": 9, "commit": "d" * 40}}
    release.keep_floors(FLOORS, raised)
    for changed in (
        {},
        {**FLOORS, "backend": {"version": 7, "commit": "a" * 40}},
        {**FLOORS, "backend": {"version": 8, "commit": "c" * 40}},
    ):
        with pytest.raises(ValueError, match="互換下限"):
            release.keep_floors(FLOORS, changed)


def test_scope_compatibility_rechecks_active_floor_before_deploy():
    """有効化済みなら新しい互換版リリースは許し、低い稼働版・登録消失は拒否する。"""
    active = outputs(
        ScopedWriteActivationFloors=json.dumps(FLOORS),
        LambdaLiveVersions=json.dumps({"backend": "10", "api-auth": "6"}),
    )
    assert release.check_deployed(FLOORS, active) == ""
    with pytest.raises(ValueError, match="互換下限"):
        release.check_deployed({}, active)
    active["LambdaLiveVersions"] = json.dumps({"backend": "7", "api-auth": "6"})
    with pytest.raises(ValueError, match="稼働版"):
        release.check_deployed(FLOORS, active)


@pytest.mark.parametrize(
    "floors",
    [
        pytest.param(
            {"backend": FLOORS["backend"]},
            id="one-route",
            marks=pytest.mark.case_detail("片方だけでは有効にしない"),
        ),
        pytest.param(
            {**FLOORS, "backend": {"version": 0, "commit": "a" * 40}},
            id="zero",
            marks=pytest.mark.case_detail("ゼロを公開済み版として扱わない"),
        ),
        pytest.param(
            {**FLOORS, "backend": {"version": True, "commit": "a" * 40}},
            id="boolean",
            marks=pytest.mark.case_detail("真偽値を下限番号として扱わない"),
        ),
        pytest.param(
            {**FLOORS, "backend": {"version": "8", "commit": "a" * 40}},
            id="text-number",
            marks=pytest.mark.case_detail("設定の下限番号は正の整数を使う"),
        ),
        pytest.param(
            {**FLOORS, "backend": {"version": 8, "commit": "local"}},
            id="local-source",
            marks=pytest.mark.case_detail("実コミットの証跡が必要"),
        ),
    ],
)
def test_configured_floor_requires_both_positive_release_numbers(floors):
    """不完全な設定を有効化せず、空のPhase 1と根拠のそろったPhase 2のみ区別する。"""
    assert release.parse_floors({}) == {}
    assert release.parse_floors(FLOORS) == FLOORS
    with pytest.raises(ValueError, match="両方が必要|実際の公開番号"):
        release.parse_floors(floors)


def test_scoped_floor_and_live_alias_from_real_cdk_synthesis(tmp_path, monkeypatch):
    """Phase 1と2で書込設定を区別し、実際のCDK alias と候補を別に出す。"""
    from packages.infra.src import stack

    registry = stack.ROOT / release.REGISTRY
    pin = stack.ROOT / "deploy/rollback.json"
    monkeypatch.setenv("GITHUB_SHA", SOURCE)

    def synth(name):
        return Template.from_stack(
            CatalogStack(App(outdir=str(tmp_path / name)), "TsugiteApi")
        ).to_json()

    def variables(template, handler):
        (function,) = (
            resource["Properties"]
            for resource in template["Resources"].values()
            if resource["Type"] == "AWS::Lambda::Function"
            and resource["Properties"]["Handler"] == handler
        )
        return function["Environment"]["Variables"]

    initial = synth("phase-one")
    assert initial["Outputs"]["ScopedWriteActivationFloors"]["Value"] == "{}"
    assert initial["Outputs"]["ScopeCompatibilityProtocol"]["Value"] == release.PROTOCOL
    assert initial["Outputs"]["ScopeCompatibilitySource"]["Value"] == SOURCE
    assert "TSUGITE_SCOPE_WRITE_FLOOR" not in variables(initial, "app.main.handler")
    assert "TSUGITE_SCOPE_WRITE_FLOOR" not in variables(initial, "api_auth.authorizer.handler")
    assert release.check_deployed({}, outputs()) == ""
    config = "\n".join(
        f'[{name}]\nversion = {floor["version"]}\ncommit = "{floor["commit"]}"'
        for name, floor in FLOORS.items()
    )
    registry.write_text(config, encoding="utf-8")
    with monkeypatch.context() as older:
        older.setattr(release, "SOURCE_PROTOCOL", "unavailable")
        with pytest.raises(ValueError, match="今回の配備ソース"):
            synth("no-reader")
    pin.write_text('{"backend": 8}', encoding="utf-8")
    template = synth("phase-two")
    assert template["Outputs"]["ScopeCompatibilityProtocol"]["Value"] == release.PROTOCOL
    assert json.loads(template["Outputs"]["ScopedWriteActivationFloors"]["Value"]) == FLOORS
    (backend_alias,) = (
        resource["Properties"]
        for resource in template["Resources"].values()
        if resource["Type"] == "AWS::Lambda::Alias" and resource["Properties"]["FunctionVersion"] == "8"
    )
    assert (
        template["Resources"][backend_alias["FunctionName"]["Ref"]]["Properties"]["Handler"]
        == "app.main.handler"
    )
    live_parts = template["Outputs"]["LambdaLiveVersions"]["Value"]["Fn::Join"][1]
    candidate_parts = template["Outputs"]["LambdaReleases"]["Value"]["Fn::Join"][1]
    assert '"backend":"8"' in "".join(value for value in live_parts if isinstance(value, str))
    assert '"version":"8"' not in "".join(value for value in candidate_parts if isinstance(value, str))
    assert variables(template, "app.main.handler")["TSUGITE_SCOPE_WRITE_FLOOR"] == "8"
    assert "TSUGITE_SCOPE_WRITE_FLOOR" not in variables(template, "api_auth.authorizer.handler")
    pin.write_text('{"api-auth": 5}', encoding="utf-8")
    with pytest.raises(ValueError, match="切り戻し"):
        synth("too-old")


def test_deployment_cli_does_not_accept_malformed_stack_outputs(tmp_path, monkeypatch, capsys):
    """空配列では無出力、先行互換版が要る場合はSHAだけを返し、壊れた出力やキー重複は拒否する。"""
    registry = tmp_path / release.REGISTRY
    registry.parent.mkdir(parents=True)
    registry.write_text("", encoding="utf-8")
    (tmp_path / "deploy/rollback.json").write_text("{}", encoding="utf-8")
    path = tmp_path / "outputs.json"
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["check_scope_compatibility", "--stack-outputs", str(path)])
    path.write_text("[]", encoding="utf-8")
    main()
    assert capsys.readouterr().out == ""
    registry.write_text(
        "\n".join(
            f'[{name}]\nversion = {floor["version"]}\ncommit = "{floor["commit"]}"'
            for name, floor in FLOORS.items()
        ),
        encoding="utf-8",
    )
    path.write_text(
        json.dumps([{"OutputKey": key, "OutputValue": value} for key, value in outputs().items()]),
        encoding="utf-8",
    )
    main()
    assert capsys.readouterr().out == SOURCE + "\n"
    for bad in (None, {}, [{}], [{"OutputKey": "X", "OutputValue": "Y"}] * 2):
        path.write_text(json.dumps(bad), encoding="utf-8")
        with pytest.raises(ValueError, match="スタック出力"):
            main()
        assert capsys.readouterr().out == ""


def test_ci_guard_checks_bootstrap_and_same_source_deployed_e2e(tmp_path, monkeypatch):
    """通常ロールの権限を増やさず、既存CDKロールの読取失敗を初回配備と誤認しない。"""
    import subprocess

    script = Path(__file__).resolve().parents[3] / "packages/tools/ci/check_scoped_release.sh"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    aws = bin_dir / "aws"
    aws.write_text(
        """#!/bin/bash
set -e
case "$1 $2" in
'sts get-caller-identity') printf '111111111111\\tarn:aws:sts::111111111111:assumed-role/GitHub/Run\\n' ;;
'sts assume-role')
    [[ "$4" == arn:aws:iam::111111111111:role/cdk-hnb659fds-deploy-role-111111111111-ap-northeast-1 ]]
    printf 'synthetic-key\\tsynthetic-secret\\tsynthetic-session\\n' ;;
'cloudformation describe-stacks')
    [[ "$4" == TsugiteApi && "$AWS_SESSION_TOKEN" == synthetic-session ]]
    if [[ -n "$FAKE_DESCRIBE_ERROR" ]]; then
        printf '%s\\n' "$FAKE_DESCRIBE_ERROR" >&2
        exit 254
    fi
    printf '[]\\n' ;;
*) exit 22 ;;
esac
""",
        encoding="utf-8",
    )
    aws.chmod(0o700)
    local_python = tmp_path / ".venv/bin/python"
    local_python.parent.mkdir(parents=True)
    local_python.write_text(
        "#!/bin/bash\nset -e\n"
        '[[ "$1" == -m && "$2" == packages.tools.ci.check_scope_compatibility '
        '&& "$3" == --stack-outputs && "$(cat "$4")" == "[]" ]]\n'
        '[[ -z "${FAKE_PRIOR_SHA:-}" ]] || printf "%s\\n" "$FAKE_PRIOR_SHA"\n',
        encoding="utf-8",
    )
    local_python.chmod(0o700)
    for key, value in {
        "PATH": str(bin_dir) + ":/usr/bin:/bin",
        "AWS_REGION": "ap-northeast-1",
        "GITHUB_RUN_ID": "1",
        "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_REPOSITORY": "owner/synthetic",
        "RUNNER_TEMP": str(tmp_path),
    }.items():
        monkeypatch.setenv(key, value)

    def run(error):
        monkeypatch.setenv("FAKE_DESCRIBE_ERROR", error)
        return subprocess.run(
            ["bash", str(script)], cwd=tmp_path, capture_output=True, text=True, check=False
        )

    known = "An error occurred (ValidationError) when calling the DescribeStacks operation"
    assert run(known + ": Stack with id TsugiteApi does not exist").returncode == 0
    for bad in (
        "AccessDenied",
        known + ": Stack with id AnotherStack does not exist",
        "connection timed out",
    ):
        failed = run(bad)
        assert failed.returncode != 0 and bad in failed.stderr

    gh = bin_dir / "gh"
    gh.write_text(
        """#!/bin/bash
set -e
[[ "$1" == api ]]
if [[ "$2" == "repos/owner/synthetic/actions/workflows/deploy.yml/runs?head_sha=$FAKE_PRIOR_SHA&branch=main&event=push&status=success&per_page=30" ]]; then
    printf '415\\n'
elif [[ "$2" == 'repos/owner/synthetic/actions/runs/415/jobs?per_page=100' ]]; then
    [[ "$4" == '.jobs[] | select(.name == "deployed-e2e" and .conclusion == "success") | .id' ]]
    if [[ "${FAKE_DEPLOYED_E2E:-}" == success ]]; then
        printf '121\\n'
    fi
else
    exit 99
fi
""",
        encoding="utf-8",
    )
    gh.chmod(0o700)
    monkeypatch.setenv("FAKE_PRIOR_SHA", SOURCE)
    assert run("").returncode != 0
    monkeypatch.setenv("FAKE_DEPLOYED_E2E", "success")
    assert run("").returncode == 0
