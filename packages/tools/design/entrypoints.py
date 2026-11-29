"""開発用タスクと配備ワークフローから、起動手順と配備設定の一覧を生成する。"""

import re
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
SIGNATURE = "<!-- task docs:entrypoints で生成 -->"


def read_yaml(path):
    return yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


def configuration_keys(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from configuration_keys(item)
    elif isinstance(value, list):
        for item in value:
            yield from configuration_keys(item)
    elif isinstance(value, str):
        pattern = r"""\b(vars|secrets)(?:\.([\w-]+)|\[\s*['"]([\w-]+)['"]\s*\])"""
        for kind, attr, index in re.findall(pattern, value):
            yield kind, attr or index


def entrypoints(root):
    workflows = root / ".github/workflows"
    tasks = read_yaml(root / "Taskfile.yml")["tasks"]
    steps = read_yaml(workflows / "check.yml")["jobs"]["test"]["steps"]
    (install,) = [
        step["run"] for step in steps if step.get("run", "").startswith("uv tool install go-task-bin")
    ]
    for task in ("setup", "demo"):
        if task not in tasks:
            raise ValueError(f"ローカル起動に必要なタスクがありません: {task}")
    readme = f"""# 継手API

社内APIを探し、利用を申請し、承認されたAPIを呼び出すためのカタログです。

uv を用意し、リポジトリのルートで実行します。

```sh
{install}
task setup
task demo
```

[要件一覧](docs/requirements/index.md) · [設計書](docs/generated/README.md) · [配備の初回設定](deploy/README.md) · [検証証跡](https://github.com/tsuji-tomonori/tsugite-api/blob/evidence/evidence/report.md)
"""
    deploy = [
        "# 配備の初回設定",
        "",
        "1. 配備先のアカウントとリージョンで CDK をブートストラップし、"
        "[OIDC スタック](aws/github-actions-oidc.yml)を作成します。"
        "既存の OIDC プロバイダーを共有する場合は作成オプションを無効にします。",
        "2. GitHub の Settings → Environments で下表の環境を作成し、配備ブランチを main に制限します。"
        "配備先リージョンと OIDC スタックが出力するロール ARN を登録します。",
        "3. 初回配備後、OIDC スタックの管理者登録用パラメーターにユーザープール ID を設定します。"
        "初代管理者のメールアドレスを登録し、[管理者の招待](../.github/workflows/bootstrap-admin.yml)を実行します。",
        "4. 配備後の検証には一般権限の専用ユーザーを招待し、初回ログインでパスワード変更と MFA 登録を済ませます。"
        "検証用環境に接続先 URL、ユーザーの sub、ログイン名、変更後のパスワード、TOTP 設定キーを登録します。",
        "",
        "| GitHub Environment | Variables | Secrets | 設定を使うワークフロー |",
        "| --- | --- | --- | --- |",
    ]
    environments: dict[str, dict[str, set[str]]] = defaultdict(
        lambda: {"vars": set(), "secrets": set(), "links": set()}
    )
    for path in sorted((*workflows.glob("*.yml"), *workflows.glob("*.yaml"))):
        workflow = read_yaml(path)
        for job in workflow["jobs"].values():
            if env := job.get("environment"):
                name = env["name"] if isinstance(env, dict) else env
                settings = environments[name]
                settings["links"].add(f"[{workflow['name']}](../.github/workflows/{path.name})")
                for kind, key in configuration_keys(job):
                    settings[kind].add(key)
    for name, settings in sorted(environments.items()):
        values = [
            "、".join(f"`{key}`" for key in sorted(settings[k])) or "—" for k in ("vars", "secrets")
        ]
        links = "、".join(sorted(settings["links"]))
        deploy.append(f"| `{name}` | {values[0]} | {values[1]} | {links} |")
    return {
        "README.md": f"{SIGNATURE}\n\n{readme}",
        "deploy/README.md": f"{SIGNATURE}\n\n" + "\n".join(deploy) + "\n",
    }


if __name__ == "__main__":
    for relative, content in entrypoints(ROOT).items():
        (ROOT / relative).write_text(content, encoding="utf-8", newline="\n")
