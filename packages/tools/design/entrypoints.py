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

## 操作ガイドの動画

配備済みのポータルで「使い方ガイド」を開き、記事の「手順○から動画を見る」を押すと、その場面で止まった動画が開きます。
業務画面のナビゲーションにある「この画面の動画」からも、該当する業務を選べます。
動画にフォーカスを移した後はスペースで再生・停止、左右キーで5秒移動、Escで元の操作に戻ります。
「業務の流れを役割別に確認する」には、本人が視聴できる短編と通し版の入口があります。
配備直後などで動画がないときは、記事の文章と画面例をご利用ください。

### 隔離環境での生成

Chromium、FFmpeg（libx264 と ffprobe）、Fontconfig、Noto Sans CJK JP を用意します。
次のコマンドは新規の隔離データベースを使って、検索・申請、審査、実行を試写します。

```sh
uv run --locked --all-packages playwright install chromium
task guide:videos -- --chapters 4 9 7
```

全20業務と役割別・全体の通し版は `task guide:videos` で生成します。
`build/guide-videos` の実行別フォルダーに MP4、字幕とチャプターの WebVTT、時刻索引 `index.json` を保存します。
再生位置は `videos` の各版の `steps` から手順名で引きます。各動画の先頭からのミリ秒です。
通し版の章の先頭は `starts` で確認できます。第12編と提供者の通し版には管理者の審査場面を除いた提供者専用版もあります。
`requirements` には対応する受入試験と参考場面を記録します。要件の合否は試験証跡で確認してください。
動画・字幕・索引は非公開です。リポジトリや公開用の証跡には追加しないでください。

### 配備と発行の確認

PRの `guide-preview` では変更した業務を試写します。共通部や影響範囲が不明な場合は全編を生成します。
main への配備後と定期検査後は [Guide videos](.github/workflows/guide-videos.yml) が全編を生成します。
同じコミットの配備と配備後試験、配信中の画面との一致、隔離環境での三役の再生を確認してから非公開で発行します。
発行後はCloudFrontの画面と非公開の索引・第04・09・17編を読み戻し、隔離環境で利用者・提供者・管理者の開始位置と字幕を再確認します。
`playback` は配備先で専用の利用者アカウントから第04編の再生と第09・17編の取得拒否を確認します。本番の画面は撮影しません。
失敗時は実行サマリーで失敗した段階、対象コミット、生成時間と容量を確認し、同じ版が配備中なら失敗したジョブを再実行します。
切り戻しの指定中は動画を発行しません。動画の保存期限は45日、アクセスログの保存期限は7日です。

### マージ時の動画をまとめて取得する

main へのマージ後は、配備と発行を確認した全編を GitHub Packages（GHCR）にも非公開で保存します。
`Guide videos` の `package` ジョブが[専用の非公開リポジトリ](deploy/README.md#操作動画の保存先)へ処理を依頼します。
初回の `format-v1` は非公開設定を確認するための空の版です。
動画のタグは `sha-<コミットの40桁>-<Guide videos の実行ID>-<試行番号>` です。
保存後に全ファイルを読み戻し、非公開設定、匿名取得の拒否、タグと内容の一致を確認した結果を実行サマリーに記録します。
定期検査では GHCR に動画を追加せず、専用の発行元で45日経過した動画版を整理します。

閲覧権限のある方は GitHub の Packages で、保存用リポジトリと同名のパッケージを開きます。
ORAS で取得するには、タグを除いたパッケージ名（ホスト・所有者を含む）を `PACKAGE`、対象のタグを `TAG` に設定します。
次のコマンドでは GitHub の利用者名と `read:packages` 権限の個人用アクセストークン（classic）を入力します。
トークンはこの取得に限って標準入力で渡します。

```bash
(
  set -eu
  umask 077
  dest=$(mktemp -d)
  read -rp "GitHub 利用者名 " account
  read -rsp "アクセストークン " token
  echo
  printf '%s' "$token" | oras pull --username "$account" --password-stdin --output "$dest" "$PACKAGE:$TAG"
  echo "$dest"
)
```

各編の MP4、日本語字幕、チャプターと全体の `index.json` を取得できます。ポータルでの視聴には GHCR の認証は不要です。

[要件一覧](docs/requirements/index.md) · [設計書](docs/generated/README.md) · [開発ルール](docs/dev-rules/README.md) · [配備の初回設定](deploy/README.md) · [検証証跡](https://github.com/tsuji-tomonori/tsugite-api/blob/evidence/evidence/report.md)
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
    workflow = read_yaml(workflows / "recovery-drill.yml")
    scenarios = workflow["on"]["workflow_dispatch"]["inputs"]["scenario"]["options"]
    deploy.extend(
        [
            "",
            "[運用計測と復旧演習の計画](../docs/generated/operation-verification-plan.md)で、"
            "試行の条件、中止と撤収の基準を確認します。",
            "",
            "## 操作動画の保存先",
            "",
            "1. 同じ所有者の非公開リポジトリ `tsugite-api-videos` に、[保存用の定義](aws/guide-package.yml)を"
            " `main` の `.github/workflows/package.yml` として置きます。"
            "発行元を公開すると保存を拒否します。閲覧者は全役割の映像を取得できる人に限定します。",
            "2. 保存先の数値リポジトリ ID を配備側の `main` 環境の `GUIDE_PACKAGE_REPOSITORY_ID` に設定します。"
            "CDK が保存側の main と指定ワークフローだけを信頼する読み取り専用のロールを作成し、"
            "取得時には対象コミットに絞った15分のセッションを使います。",
            "3. 保存先に専用の書き込み可能なデプロイキーを登録します。"
            "秘密鍵は配備側の main ブランチ限定の環境 `guide-packages` の `GUIDE_PACKAGE_DISPATCH_KEY` に登録します。"
            "鍵を交換するときは新しい鍵での往復を確認してから旧鍵を削除します。",
            "4. `Guide videos` の `package` で保存依頼と同じコミットを指す完了通知を確認します。"
            "依頼には動画・署名付きURL・認証情報を含めません。"
            "保存定義の変更時は両方のファイルを一致させてください。失敗時には両方の実行記録を確認し、"
            "主ブランチと発行版が変わっていなければ失敗したジョブを再実行します。",
            "",
            "## 範囲別設定の段階配備",
            "",
            "1. `deploy/config/scope-compatibility.toml` を空のまま保ち、新しい設定を読み取り・強制できる互換版を先に配備します。"
            "基盤だけの版からは有効化できません。",
            "2. `scoped-write-v1` と、backend / api-auth の CloudFormation 管理の live 版、"
            "公開元コミット、同一の配備コミットで正式検証と配備E2Eが成功したことを照合します。"
            "その実測値だけを下限として登録し、次の配備で新しい設定の保存を有効にします。",
            "3. 切戻しは従来どおり一度に一関数です。各互換下限の削除、引下げ、同番号のコミット差し替えは禁止します。"
            "有効化前の互換版に戻した場合は既存設定を読み取り・強制し、新しい設定の保存は止まります。",
            "",
            "## 復旧演習の手動実行",
            "",
            "1. 本番と別の東京リージョンのアカウントに、合成データを入れた演習先を準備します。"
            "`recovery-drill` 環境は main のみに制限し、OIDC の信頼条件を同じリポジトリと環境に限定します。"
            "演習ロールには指定のLambdaエイリアス更新、指定保管庫の復旧点の参照・復元、"
            "演習用AWS Backupサービスロールだけの引渡しを許可します。",
            "2. 月額上限から当月の通常利用見込み（未請求分・共有分・税を含む）を引いた残予算、"
            "演習と後片付けの見積もり、予備費を用意します。費用は1円単位で、"
            "残予算は切り下げ、見積もり・予備費は切り上げます。",
            f"3. GitHub の Actions → {workflow['name']} → Run workflow で main と"
            f" `{scenarios[0]}` を選ぶと、入力と認証先を事前確認できます。",
            "4. 両シナリオで `RECOVERY_DRILL_SOURCE_CLUSTER_ARN` を指定します。"
            "[合成データの記録例](../docs/examples/recovery-record.json)に沿い、演習行だけを主キー順、監査は時刻とID順で採取します。"
            "before は移行前、point は移行後のバックアップ時点、last は障害直前です。"
            "各時点でアプリ・Alembicの版、最終確定時刻、公開商品と承認済み権限の検索結果、S3の版IDと取得内容のダイジェストを別途読み取ります。"
            "例は028から029への移行です。観測世代を設定してから復旧点を作り、その後に別の転送を確定します。",
            f"5. `{scenarios[1]}` は、演習ポータルが使う `recovery-drill` エイリアスを障害版に設定してから、"
            "正常版の番号を target に入力します。"
            f" `{scenarios[2]}` は、合成データのある演習用DSQLクラスターを事前にバックアップし、"
            "保管庫の復旧点ARNを target に入力します。どちらも実行確認欄を選んで起動します。",
            "6. 実行結果のサマリーでエイリアス切替または復元ジョブを確認します。"
            "論理復元では新しいクラスターと対応するS3仕様版を隔離先で接続します。"
            "確定済みの申請・承認・利用権・監査履歴、認証・検索・承認・商品転送の再開を確認し、"
            "障害時刻、最後に回復できた確定更新の時刻、業務再開時刻、費用を #298 に記録します。",
            "7. 実行の成果物 recovery-action と同じSHA・実行IDで、実際の接続先と再開前の行を restored に記録します。"
            "復元時は point、切り戻し時は last の確定行を保持し、失った差分のキーと理由を記録します。"
            "合成ユーザーでログイン、検索、別プロジェクトの拒否、新規申請、単段の承認、転送、取消、再転送拒否を順に確認します。"
            "別接続で新規の利用権とその申請・承認・取消の監査を読み、write に記録します。"
            "時刻はすべてUTCで記入します。",
            "8. 復元待機が終了しても、AWS Backup のジョブは継続する場合があります。"
            "サマリーにあるジョブIDを追跡し、復旧結果の記録後に演習資材を片付けます。"
            "実費・撤収時刻・残存資材・一時権限の解除を記入します。",
            "9. リポジトリのルートで `python3 -m packages.tools.operations.recovery_evidence recovery-action.json recovery-record.json` を実行します。"
            "操作記録の出所と手動採取の内容は確認者が照合し、匿名化した結果と権限制限した原本の参照を #298 と #514 で共用します。"
            "認証情報や本番の値、アカウントIDを公開しません。演習目標の超過は within_goal が false になります。"
            "予行には [操作例](../docs/examples/recovery-action.json)と記録例を使います。example が付いた記録は実測に数えません。",
        ]
    )
    return {
        "README.md": f"{SIGNATURE}\n\n{readme}",
        "deploy/README.md": f"{SIGNATURE}\n\n" + "\n".join(deploy) + "\n",
    }


if __name__ == "__main__":
    for relative, content in entrypoints(ROOT).items():
        (ROOT / relative).write_text(content, encoding="utf-8", newline="\n")
