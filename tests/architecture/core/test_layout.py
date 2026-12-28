"""Gitに登録するファイルの種類と配置を、配布単位とディレクトリの用途から判定する。"""

import os
import subprocess
from pathlib import PurePosixPath

from packages.tools.design.development_rules import RULE_CATEGORIES

from .dependencies import PACKAGE_MODULES
from .project import EXCLUDED, ROOT

# 用途が一つの資材はファイル名を、同じ用途で増える資材はパターンを指定する。
PATTERNS = """
.editorconfig .gitattributes .gitignore .gitmessage.txt .python-version
AGENTS.md README.md Taskfile.yml pyproject.toml uv.lock
.agents/skills/*/SKILL.md .githooks/commit-msg .githooks/pre-commit .githooks/pre-push
.githooks/scan-secrets .githooks/secrets.config .github/actions/*/action.yml
.github/workflows/*.yml .github/pull_request_template.md .github/dependabot.yml
deploy/README.md deploy/rollback.json deploy/aws/*.yml deploy/config/*.toml docs/examples/*.json
docs/requirements/index.md docs/requirements/glossary.md docs/requirements/dev-rules.md
docs/dev-rules/README.md docs/requirements/decisions.md docs/requirements/template.md
docs/requirements/items/*.md docs/requirements/items/dev-rules/*.md
docs/generated/README.md docs/generated/logging.md docs/generated/apis/*.md docs/generated/db/*.md
docs/generated/security/cryptography.md docs/generated/screens.md docs/generated/operation-verification-plan.md
docs/generated/formal/domains.md docs/generated/dev-rules/definition-of-done.md
docs/generated/sample-api/*.yaml docs/generated/infra/README.md docs/generated/log-events.md
docs/generated/infra/component-*.md docs/generated/infra/architecture.svg docs/generated/infra/translations.json
packages/logging/src/tsugite_logging/py.typed packages/agent/src/*.py packages/model/src/*.py packages/model/src/manifest.json
packages/model/licenses/*.txt packages/model/decision-model/pyproject.toml packages/model/decision-model/uv.lock packages/model/decision-model/typings/tokenizers/__init__.pyi
packages/database/alembic.ini packages/database/migrations/env.py packages/database/migrations/versions/v[0-9]*_*.py
packages/frontend/public/*.css packages/frontend/public/*.js packages/frontend/public/*.svg packages/frontend/public/index.html
packages/frontend/src/web_app/components/**/*.css packages/frontend/src/web_app/pages/**/*.css packages/frontend/typings/**/*.pyi
packages/infra/app.py packages/infra/cdk.json packages/infra/src/**/*.py packages/infra/src/components/legacy_ids.json
packages/infra/tests/cdk_nag_baseline.json packages/infra/tests/cloudformation_snapshot.json packages/infra/tests/legacy_resources.json
packages/backend/src/app/authorization/portal.cedar
packages/backend/src/app/authorization/invocation.cedar
packages/tools/testing/mutations/*.py
packages/tools/ci/*.sh packages/tools/testing/*.sh packages/tools/testing/openapi-lint/ibm.cjs
packages/tools/testing/openapi-lint/redocly.yaml packages/tools/vendor/git-secrets/git-secrets
packages/tools/vendor/git-secrets/LICENSE.txt packages/tools/vendor/git-secrets/NOTICE.txt
tests/__init__.py tests/architecture/__init__.py tests/architecture/frontend/javascript_names.cjs tests/architecture/frontend/development_rules.cjs
tests/e2e/__init__.py tests/e2e/pyproject.toml tests/formal/**/*.qnt tests/formal/**/*.py
tests/formal/check.sh tests/formal/tables/check.sh tests/formal/proofs/*.lean tests/formal/proofs/check.sh
tests/recovery/*.py tests/recovery/check.sh tests/recovery/rollback.sh
tests/support/*.py tests/support/video/*.py tests/support/reviewed_index_scans.json
""".split()
PATTERNS += [
    f"packages/{p}/{pattern}" for p in PACKAGE_MODULES for pattern in ("pyproject.toml", "tests/**/*.py")
]
PATTERNS += [f"docs/dev-rules/{category}/*.md" for category in RULE_CATEGORIES]
PATTERNS += [
    f"packages/{p}/src/{PACKAGE_MODULES[p]}/**/*.py"
    for p in ("frontend", "database", "backend", "api-auth", "sample_api", "logging")
]
PATTERNS += [
    f"packages/tools/{area}/*.py"
    for area in ("ci", "design", "demo", "operations", "packaging", "testing")
]
PATTERNS += [f"tests/architecture/{area}/**/*.py" for area in (*PACKAGE_MODULES, "core")]
PATTERNS += [f"tests/e2e/{area}/**/*.py" for area in ("aws", "browser", "deployed")]
PATTERNS += [
    f"{directory}/{name}"
    for directory in (
        "tests/formal",
        "tests/architecture/frontend",
        "tests/e2e/accessibility",
        "packages/tools/testing/openapi-lint",
    )
    for name in ("package.json", "package-lock.json")
]


def permitted(path):
    if any(p in EXCLUDED or p.endswith(".egg-info") for p in path.parts):
        return False
    if path.suffix == ".py" and "packages" == path.parts[0] and "src" in path.parts:
        if path.name.startswith("test_") or path.name.endswith("_test.py") or path.name == "conftest.py":
            return False
    return any(path.full_match(pattern, case_sensitive=True) for pattern in PATTERNS)


def test_repository_file_layout():
    """Gitに登録する通常ファイルの配置と拡張子を照合し、配布先へのテストや作業用資材の混入を検出する。"""
    entries = subprocess.check_output(["git", "ls-files", "--stage", "-z"], cwd=ROOT)
    invalid = []
    for entry in filter(None, entries.split(b"\0")):
        header, name = entry.split(b"\t", 1)
        path = PurePosixPath(os.fsdecode(name))
        if header.split()[0] not in {b"100644", b"100755"} or not permitted(path):
            invalid.append(str(path))
    assert not invalid, "配置またはファイル形式を確認してください\n" + "\n".join(invalid)


def test_layout_rejects_misplaced_files():
    """正規の配布物や検証資材を許可し、同じファイルを別の用途の場所に置いた場合は拒否する。"""
    for path in (
        "packages/frontend/src/web_app/pages/organization/login.css",
        "packages/backend/tests/test_routes.py",
        "packages/model/decision-model/typings/tokenizers/__init__.pyi",
        "docs/dev-rules/README.md",
        "docs/dev-rules/architecture/画面から永続化層に依存しない.md",
    ):
        assert permitted(PurePosixPath(path)), path
    for path in (
        "notes.py",
        "docs/generate/manual.md",
        "packages/backend/src/app/secret.env",
        "packages/backend/src/app/apis/test_routes.py",
        "packages/model/src/model.gguf",
        "packages/backend/src/app/__pycache__/cached.py",
        "packages/frontend/src/web_app/apis/login.css",
        "packages/database/src/tsugite_db/manifest.json",
        "docs/generated/formal/note.md",
        "dev-rule/DEV-001.md",
        "docs/dev-rules/画面から永続化層に依存しない.md",
        "docs/dev-rules/unknown/画面から永続化層に依存しない.md",
    ):
        assert not permitted(PurePosixPath(path)), path


if __name__ == "__main__":
    test_repository_file_layout()
