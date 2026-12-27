"""手動の復旧演習で隔離アカウントと費用を確認し、復旧操作と結果を記録する。"""

import json
import os
import re
import subprocess
import sys
import tomllib
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic, sleep

REGION = "ap-northeast-1"
BUDGET = Path(__file__).resolve().parents[3] / "deploy/config/performance-budget.toml"


def check(env: Mapping[str, str]) -> None:
    """AWSに接続する前に、操作の承認・対象・月額内の費用を照合する。"""
    account = env.get("DRILL_ACCOUNT", "")
    production = env.get("PRODUCTION_ACCOUNT", "")
    if not all(re.fullmatch(r"[0-9]{12}", number) for number in (account, production)):
        raise ValueError("演習先と本番のアカウントIDを登録してください")
    if account == production:
        raise ValueError("演習先は本番とは別アカウントでなければなりません")
    role = rf"arn:aws:iam::{account}:role/[A-Za-z0-9_+=,.@/-]+"
    if not re.fullmatch(role, env.get("DRILL_ROLE", "")):
        raise ValueError("演習先のOIDCロールを登録してください")
    with BUDGET.open("rb") as config:
        cap = tomllib.load(config)["budget_yen"]
    amounts = [env.get(f"DRILL_{name}_YEN", "") for name in ("REMAINING", "ESTIMATE", "RESERVE")]
    if not all(re.fullmatch(r"[0-9]{1,4}", amount) for amount in amounts):
        raise ValueError("費用は円単位の整数で入力してください")
    remaining, estimate, reserve = map(int, amounts)
    if not 0 < estimate + reserve <= remaining <= cap or estimate == 0 or reserve == 0:
        raise ValueError("演習費と予備費を確認し、月額上限内の残予算に収めてください")

    scenario = env.get("DRILL_SCENARIO")
    if scenario == "preflight":
        return
    if env.get("DRILL_CONFIRMED") != "true":
        raise ValueError("演習の実行を承認してください")
    target = env.get("DRILL_TARGET", "")
    cluster = rf"arn:aws:dsql:{REGION}:{account}:cluster/[A-Za-z0-9-]+"
    source = env.get("DRILL_SOURCE_CLUSTER", "")
    if not re.fullmatch(cluster, source):
        raise ValueError("演習専用のDSQLクラスターを登録してください")
    if scenario == "release-rollback":
        if not re.fullmatch(r"[1-9][0-9]*", target):
            raise ValueError("切り戻し先には公開済みの版番号を指定してください")
        if not re.fullmatch(
            rf"arn:aws:lambda:{REGION}:{account}:function:[A-Za-z0-9_-]+:recovery-drill",
            env.get("DRILL_ALIAS", ""),
        ):
            raise ValueError("演習先の recovery-drill エイリアスを登録してください")
    elif scenario == "logical-restore":
        if not re.fullmatch(
            rf"(?:{re.escape(source)}/backup/|arn:aws:backup:{REGION}:{account}:recovery-point:)[A-Za-z0-9-]+",
            target,
        ):
            raise ValueError("演習アカウントの復旧点ARNを指定してください")
        restore_role = env.get("DRILL_RESTORE_ROLE", "")
        if (
            not re.fullmatch(r"[A-Za-z0-9_-]{2,50}", env.get("DRILL_VAULT", ""))
            or not re.fullmatch(role, restore_role)
            or restore_role == env["DRILL_ROLE"]
        ):
            raise ValueError("演習用の保管庫と復元サービスロールを登録してください")
    else:
        raise ValueError("演習の種類が不明です")


def aws(*args: str) -> dict:
    """AWS CLI の JSON 応答を読み、コマンド失敗を復旧成功として扱わない。"""
    output = subprocess.run(
        ["aws", "--region", REGION, "--no-cli-pager", "--output", "json", *args],
        check=True,
        capture_output=True,
        text=True,
        timeout=90,
    ).stdout
    return json.loads(output)


def note(*lines: str) -> None:
    """GitHub Actions のサマリーに演習操作の記録を追記する。"""
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
        summary.write("\n".join(lines) + "\n")


def rollback(alias: str, target: str) -> dict[str, str]:
    """比較した演習専用エイリアスを正常版に戻す。"""
    function, name = alias.rsplit(":", 1)
    alias_args = ("--function-name", function, "--name", name)
    current = aws("lambda", "get-alias", *alias_args)
    if current["AliasArn"] != alias or current.get("RoutingConfig", {}).get("AdditionalVersionWeights"):
        raise ValueError("演習専用エイリアスに重み付き転送がないことを確認してください")
    before = current["FunctionVersion"]
    if before == target:
        raise ValueError("すでに正常版です。演習の障害版を確認してください")
    candidate = aws(
        "lambda", "get-function-configuration", "--function-name", function, "--qualifier", target
    )
    if (
        candidate["FunctionArn"] not in {function, f"{function}:{target}"}
        or candidate["Version"] != target
        or candidate["State"] != "Active"
    ):
        raise ValueError("演習用の有効な公開版が見つかりません")
    aws(
        "lambda",
        "update-alias",
        *alias_args,
        "--function-version",
        target,
        "--revision-id",
        current["RevisionId"],
    )
    if aws("lambda", "get-alias", *alias_args)["FunctionVersion"] != target:
        raise ValueError("切り戻し後の公開版が一致しません")
    note(
        f"- 演習用Lambda切り戻し: v{before} → v{target}",
        f"- エイリアス切替確認（UTC）: {datetime.now(UTC).isoformat()}",
    )
    return {"alias": alias, "previous": before, "version": target}


def restore(env: Mapping[str, str]) -> dict[str, str]:
    """演習用の復旧点を別のDSQLクラスターに復元する。"""
    target = env["DRILL_TARGET"]
    point = aws(
        "backup",
        "describe-recovery-point",
        "--backup-vault-name",
        env["DRILL_VAULT"],
        "--recovery-point-arn",
        target,
    )
    source = env["DRILL_SOURCE_CLUSTER"]
    if point["Status"] != "COMPLETED" or point["ResourceArn"] != source:
        raise ValueError("指定した演習用クラスターの利用可能な復旧点が見つかりません")
    metadata = json.dumps(
        {"regionalConfig": json.dumps([{"region": REGION, "isDeletionProtectionEnabled": True}])}
    )
    started = aws(
        "backup",
        "start-restore-job",
        "--recovery-point-arn",
        target,
        "--iam-role-arn",
        env["DRILL_RESTORE_ROLE"],
        "--metadata",
        metadata,
        "--idempotency-token",
        f"tsugite-recovery-{env['GITHUB_RUN_ID']}",
    )
    job = started["RestoreJobId"]
    note(f"- AWS Backup 復元ジョブ: `{job}`", f"- 復旧点作成時刻（UTC）: {point['CreationDate']}")
    deadline = monotonic() + 45 * 60
    while monotonic() < deadline:
        result = aws("backup", "describe-restore-job", "--restore-job-id", job)
        status = result["Status"]
        if status == "COMPLETED":
            created = result["CreatedResourceArn"]
            if not created.startswith(source.split("cluster/", 1)[0] + "cluster/") or created == source:
                raise ValueError("復元先が演習アカウントの新規クラスターではありません")
            note(f"- 復元先: `{created}`", f"- 復元完了時刻（UTC）: {result['CompletionDate']}")
            return {"cluster": created, "point": target, "point_at": point["CreationDate"], "job": job}
        if status not in {"PENDING", "RUNNING"}:
            raise ValueError(f"復元ジョブが終了しました: {status}")
        sleep(30)
    raise ValueError("復元待機時間を超えました。AWS Backupで既存ジョブの結果を確認してください")


def run(env: Mapping[str, str]) -> None:
    """実際の認証先を照合してから選択された操作だけを実行する。"""
    check(env)
    if aws("sts", "get-caller-identity")["Account"] != env["DRILL_ACCOUNT"]:
        raise ValueError("AWSの認証先が演習用アカウントと一致しません")
    scenario = env["DRILL_SCENARIO"]
    note(
        "## 復旧演習",
        f"- 操作: {scenario}",
        f"- 開始時刻（UTC）: {datetime.now(UTC).isoformat()}",
        f"- 入力した残予算・演習費・予備費（円）: "
        f"{env['DRILL_REMAINING_YEN']} / {env['DRILL_ESTIMATE_YEN']} / {env['DRILL_RESERVE_YEN']}",
    )
    if scenario == "release-rollback":
        result = rollback(env["DRILL_ALIAS"], env["DRILL_TARGET"])
    elif scenario == "logical-restore":
        result = restore(env)
    else:
        return
    if path := env.get("DRILL_RECEIPT"):
        receipt = {
            "scenario": scenario,
            "sha": env["GITHUB_SHA"],
            "run": env["GITHUB_RUN_ID"],
            "source": env["DRILL_SOURCE_CLUSTER"],
            "account": env["DRILL_ACCOUNT"],
            "remaining_yen": int(env["DRILL_REMAINING_YEN"]),
            "finished": datetime.now(UTC).isoformat(),
            "result": result,
            "status": "業務再開は未測定",
        }
        Path(path).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    note(
        "- 業務再開、確定更新・権限・監査履歴・S3仕様版、実測RPO/RTO、実費は演習記録に追記してください。"
    )


if __name__ == "__main__":
    try:
        {"check": check, "run": run}[sys.argv[1]](os.environ)
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.stderr.strip() or "AWS CLIの実行に失敗しました") from error
    except ValueError as error:
        raise SystemExit(str(error)) from error
