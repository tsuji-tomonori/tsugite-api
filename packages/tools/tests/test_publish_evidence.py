"""実際のGit履歴を使い、マージ方式ごとの証跡の保存順と再実行を検証する。"""

import json
import os
import subprocess
from pathlib import Path

import yaml

SCRIPT = Path(__file__).resolve().parents[1] / "ci/publish_evidence.sh"


def test_publish_each_merged_pull_once(tmp_path: Path) -> None:
    """通常・squash・rebaseのPRを統合順に保存し、失敗後は未保存のPRから再開する。"""
    repo = tmp_path / "repo"
    repo.mkdir()
    remote = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "--bare", remote], check=True)

    def git(*args: str) -> str:
        return subprocess.check_output(["git", *args], cwd=repo, text=True).strip()

    def commit(subject: str) -> str:
        git("commit", "--allow-empty", "-qm", subject)
        return git("rev-parse", "HEAD")

    git("init", "-qb", "main")
    git("config", "user.name", "test")
    git("config", "user.email", "test@example.com")
    git("remote", "add", "origin", str(remote))
    commit("初期化")
    git("switch", "-qc", "feature")
    workflow = repo / ".github/workflows/evidence.yml"
    workflow.parent.mkdir(parents=True)
    workflow.touch()
    rules = repo / "packages/tools/design/development_rules.py"
    rules.parent.mkdir(parents=True)
    rules.write_text("DEVELOPMENT_RULES = ()\n", encoding="utf-8")
    git("add", ".")
    normal_head = commit("証跡の保存を追加")
    git("switch", "-q", "main")
    git("merge", "--no-ff", "-qm", "通常マージ", "feature")
    normal = git("rev-parse", "HEAD")
    direct = commit("直接更新")
    squash = commit("squashマージ")
    midway = commit("rebase途中")
    rebase = commit("rebase最終")
    latest = commit("自動生成")
    checked = {normal: normal_head, squash: "a" * 40, rebase: "b" * 40}
    repository = "example/repo"
    pulls = [
        {
            "number": n,
            "merged_at": "2026-11-28",
            "base": {"ref": "main", "repo": {"full_name": repository}},
            "merge_commit_sha": merge,
            "head": {"sha": head},
        }
        for n, (merge, head) in enumerate(checked.items(), 1)
    ]
    pulls += [
        {**pulls[0], "number": 98, "head": {"sha": midway}},
        {**pulls[0], "merged_at": None, "merge_commit_sha": direct},
        {
            **pulls[1],
            "base": {"ref": "other", "repo": {"full_name": repository}},
            "merge_commit_sha": midway,
        },
    ]
    gh = tmp_path / "gh"
    gh.write_text(
        r"""#!/bin/bash
set -eu
case "$1 $2" in
    'api --paginate')
        if [[ "$3" == --slurp ]]; then
          if [[ "$4" == */commits/*/pulls ]]; then cat "$ASSOCIATED"; else cat "$PULLS"; fi
          exit
        fi
        if [[ "$3" == *"status=success"* ]]; then echo '{"workflow_runs":[]}'; exit; fi
        sha=${3##*head_sha=}
        sha=${sha%%&*}
        case "$sha" in
          "$NORMAL_HEAD") number=1 ;;
          "$SQUASH_HEAD") number=2 ;;
          *) number=3 ;;
        esac
        jq -nc --argjson n "$number" '{workflow_runs:[
          {id:91,status:"completed",conclusion:"failure",pull_requests:[{number:$n}]},
          {id:92,status:"completed",conclusion:"success",pull_requests:[{number:999}]},
          {id:93,status:"completed",conclusion:"success",pull_requests:[]},
          {id:$n,status:"completed",conclusion:"success",pull_requests:(if $n == 1 then [{number:$n}] else [] end)}
        ]}'
        ;;
    'api --method')
        [[ "$3" == GET && "$4" == */actions/runs/*/artifacts ]]
        id="${4%/artifacts}"
        id="${id##*/}"
        [[ "$id" != 91 && "$id" != 92 ]]
        jq -nc --argjson id "$id" '[{artifacts:[
          {id:$id,name:"requirement-evidence",expired:false,created_at:"2026-12-11T06:46:47Z"}
        ]}]'
        ;;
    'api repos/example/repo/actions/artifacts/1/zip'|'api repos/example/repo/actions/artifacts/2/zip'|'api repos/example/repo/actions/artifacts/3/zip'|'api repos/example/repo/actions/artifacts/93/zip')
        id="${2%/zip}"
        id="${id##*/}"
        dir=$(mktemp -d)
        mkdir "$dir/items"
        case "$id" in
          93) head=unrelated; echo 999 > "$dir/source-pr" ;;
          1) head="$NORMAL_HEAD" ;;
          2) head="$SQUASH_HEAD"; echo 2 > "$dir/source-pr" ;;
          3) head="$REBASE_HEAD"; echo 3 > "$dir/source-pr" ;;
        esac
        if [[ "$head" == "${BAD_HEAD:-}" ]]; then head=wrong; fi
        echo "対象コミット　\`$head\`" > "$dir/report.md"
        echo '<testsuite/>' > "$dir/requirements.xml"
        if [[ "$head" != "${NO_DEV_RULE_HEAD:-}" ]]; then
          mkdir "$dir/dev-rule"
          echo "検証コミット　\`$head\`" > "$dir/dev-rule/results.md"
          echo '<testsuite/>' > "$dir/dev-rule/results.xml"
        fi
        printf 'subject=key-%032x\nrequest_id=trace-018\nHTTP 200\n' 1 > "$dir/items/REQ-018.md"
        printf '<testsuite><system-out>subject=key-%032x</system-out></testsuite>\n' 1 > "$dir/items/REQ-018.xml"
        python3 -c 'import sys, zipfile; from pathlib import Path; root = Path(sys.argv[1]); z = zipfile.ZipFile(sys.stdout.buffer, "w"); [z.write(p, p.relative_to(root)) for p in root.rglob("*") if p.is_file()]; z.close()' "$dir"
        ;;
    *) exit 2 ;;
esac
""",
        encoding="utf-8",
    )
    gh.chmod(0o755)
    records = tmp_path / "pulls.json"
    records.write_text(json.dumps([pulls[:2], pulls[2:]]))

    associated = tmp_path / "associated.json"
    associated.write_text(json.dumps([[pulls[2]]]))
    sleep = tmp_path / "sleep"
    sleep.write_text("#!/bin/sh\nexit 0\n")
    sleep.chmod(0o755)

    def publish(tip: str, bad: str = "", no_dev_rule: str = "") -> subprocess.CompletedProcess:
        env = {
            **os.environ,
            "PATH": f"{tmp_path}:{os.environ['PATH']}",
            "PULLS": str(records),
            "NORMAL_HEAD": normal_head,
            "SQUASH_HEAD": checked[squash],
            "REBASE_HEAD": checked[rebase],
            "ASSOCIATED": str(associated),
            "BAD_HEAD": bad,
            "NO_DEV_RULE_HEAD": no_dev_rule,
            "GITHUB_REPOSITORY": repository,
            "GITHUB_SERVER_URL": "https://github.com",
            "GITHUB_SHA": tip,
            "PYTHONPATH": str(SCRIPT.parents[3]),
        }
        return subprocess.run(["bash", SCRIPT], cwd=repo, env=env, capture_output=True, text=True)

    def saved(trailer: str) -> list[str]:
        return git(
            "log", "--reverse", f"--format=%(trailers:key={trailer},valueonly)", "origin/evidence"
        ).split()

    assert publish(latest, no_dev_rule=normal_head).returncode != 0
    assert publish(latest, bad=checked[squash]).returncode != 0
    assert saved("Source-merge") == [normal]
    records.write_text(json.dumps([[pull for pull in pulls if pull["merge_commit_sha"] != rebase]]))
    result = publish(rebase)
    assert result.returncode == 0, result.stderr
    assert saved("Source-merge") == list(checked)
    assert saved("Source-head") == list(checked.values())
    assert saved("Source-pr") == ["1", "2", "3"]
    for commit_sha in git("rev-list", "origin/evidence").splitlines():
        item = git("show", f"{commit_sha}:evidence/items/REQ-018.md")
        assert item.splitlines() == ["subject=[REDACTED]", "request_id=trace-018", "HTTP 200"]
        assert "subject=[REDACTED]" in git("show", f"{commit_sha}:evidence/items/REQ-018.xml")
    tip = git("rev-parse", "origin/evidence")
    assert publish(latest).returncode == 0
    assert publish(normal).returncode == 0
    assert git("rev-parse", "origin/evidence") == tip
    records.write_text(json.dumps([[{**pulls[0], "merge_commit_sha": latest}] * 2]))
    assert publish(latest).returncode != 0
    records.write_text("unavailable")
    assert publish(latest).returncode != 0
    assert git("rev-parse", "origin/evidence") == tip


def test_evidence_publish_credentials(request) -> None:
    """mainの公開ジョブだけが専用環境を使い、Gitの認証と成果物の読み取りを分離する。"""
    path = SCRIPT.parents[3] / ".github/workflows/evidence.yml"
    workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
    publish = workflow["jobs"]["publish"]
    assert publish["environment"] == "evidence-publish"
    triggers = workflow[True]
    assert triggers == {"push": {"branches": ["main"]}, "workflow_dispatch": None}
    assert publish["if"] == "github.ref == 'refs/heads/main' && !github.event.deleted"
    assert publish["permissions"] == {"pull-requests": "read", "actions": "read", "contents": "read"}
    steps = publish["steps"]
    issue = next(
        step for step in steps if step.get("uses", "").startswith("actions/create-github-app-token@")
    )
    assert issue["with"] == {
        "client-id": "${{ vars.EVIDENCE_APP_CLIENT_ID }}",
        "private-key": "${{ secrets.EVIDENCE_APP_PRIVATE_KEY }}",
        "permission-contents": "write",
    }
    checkout = next(step for step in steps if step.get("uses", "").startswith("actions/checkout@"))
    assert checkout["with"]["ref"] == "${{ github.sha }}"
    assert checkout["with"]["token"] == "${{ steps." + issue["id"] + ".outputs.token }}"
    script = "bash packages/tools/ci/publish_evidence.sh"
    archive = next(step for step in steps if step.get("run") == script)
    assert steps.index(issue) < steps.index(checkout) < steps.index(archive)
    assert archive["env"]["GH_TOKEN"] == "${{ github.token }}"
    observed = (
        f"Environment={publish['environment']}, Git={checkout['with']['token']}, "
        f"GH_TOKEN={archive['env']['GH_TOKEN']}, 標準権限={publish['permissions']}"
    )
    request.node.user_properties.append(("measurement", observed))


def test_artifacts_upload_after_masking() -> None:
    """生JUnitと要件別証跡のアップロードは、対応するマスキングの成功を要求する。"""
    workflow = yaml.safe_load((SCRIPT.parents[3] / ".github/workflows/check.yml").read_text())
    for job, name, guard, directory in (
        ("package", "verify-package-${{ matrix.package }}", "mask_test_artifacts", "artifacts"),
        ("browser", "verify-browser-${{ matrix.shard }}", "mask_test_artifacts", "artifacts"),
        ("emulator", "verify-emulator", "mask_test_artifacts", "artifacts"),
        ("test", "contracts-and-test-results", "mask_test_artifacts", "artifacts"),
        ("test", "requirement-evidence", "mask_evidence", "evidence"),
    ):
        steps = workflow["jobs"][job]["steps"]
        mask = next(step for step in steps if step.get("id") == guard)
        upload = next(step for step in steps if step.get("with", {}).get("name") == name)
        assert mask["run"] == f"python3 -m packages.tools.testing.evidence_mask {directory}"
        assert steps.index(mask) < steps.index(upload)
        assert f"steps.{guard}.outcome == 'success'" in upload["if"]


def test_mask_mixed_evidence_before_publication(tmp_path):
    """壊れたHTTP証跡やXMLの本文・末尾も伏せ、バイナリと通常の説明を保つ。"""
    from xml.etree import ElementTree

    from packages.tools.testing.evidence_mask import MASK, mask_tree

    nested = tmp_path / "items"
    nested.mkdir()
    xml = nested / "results.xml"
    key = "key-" + "a" * 32
    xml.write_text(
        f'<testsuite><property name="password">{key}</property>{key}'
        f'<property name="http_exchange" value="{key}"/>'
        f'<property name="http_exchange" value="123"/><note>{key}</note></testsuite>'
    )
    log = nested / "test.log"
    log.write_text("Cookie: fixture\n")
    note = nested / "result.md"
    note.write_text("確認済み")
    image = nested / "result.png"
    image.write_bytes(bytes(range(256)))
    mask_tree(tmp_path)
    root = ElementTree.parse(xml).getroot()
    assert root[0].text == root[0].tail == root[1].get("value") == root[3].text == MASK
    assert root[2].get("value") == "123"
    assert log.read_text() == f"Cookie: {MASK}\n" and note.read_text() == "確認済み"
    assert image.read_bytes() == bytes(range(256))


def test_mask_command_checks_publication_directory(tmp_path, monkeypatch):
    """証跡がまだない場合は終了し、通常ファイルの誤指定は拒否し、出力先のログを伏せる。"""
    import sys

    import pytest

    from packages.tools.testing import evidence_mask

    target = tmp_path / "output"
    monkeypatch.setattr(sys, "argv", ["evidence_mask", str(target)])
    evidence_mask.main()
    assert not target.exists()
    target.touch()
    with pytest.raises(SystemExit) as error:
        evidence_mask.main()
    assert error.value.code == 2
    target.unlink()
    target.mkdir()
    log = target / "run.log"
    log.write_text("Cookie: private\n")
    evidence_mask.main()
    assert log.read_text() == "Cookie: [REDACTED]\n"


def test_demo_artifacts_stay_private(tmp_path):
    """字幕とログは公開前に伏せ、撮影用の画像一式や録画が混じればアップロードを止める。"""
    import pytest

    from packages.tools.testing.evidence_mask import MASK, mask_tree

    secret = "tsc_" + "c" * 64
    for name in ("clip.vtt", "clip.srt", "failure.log"):
        (tmp_path / name).write_text("確認 " + secret)
    mask_tree(tmp_path)
    assert all(path.read_text() == "確認 " + MASK for path in tmp_path.iterdir())
    for name in ("clip.webm", "clip.MP4", "demo-media/1.png"):
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"raw")
        with pytest.raises(ValueError, match="デモ撮影素材"):
            mask_tree(tmp_path)
        path.unlink()


def test_apply_recording_rejects_another_result():
    """申請結果を差し替えても別の環境や承認結果を動画用の正解として受理しない。"""
    import pytest

    from tests.support.demo_apply import DENIED, check_response

    row = {"status": "pending", "environment": "sandbox", "project": "finance", "asset_id": "stock"}
    path = "/api/apis/stock"
    assert check_response(row, path, False) == "承認待ち"
    for key, value in (
        ("status", "approved"),
        ("environment", "production"),
        ("project", "other"),
        ("asset_id", "other"),
    ):
        with pytest.raises(ValueError, match=DENIED):
            check_response({**row, key: value}, path, False)
    auto = {**row, "environment": "production", "status": "approved"}
    assert check_response(auto, path, True) == "利用中"
    with pytest.raises(ValueError, match=DENIED):
        check_response({**auto, "status": "pending"}, path, True)
