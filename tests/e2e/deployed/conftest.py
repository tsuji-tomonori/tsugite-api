"""配備後試験の結果と失敗位置を、認証情報や画面の内容を含めずに保存する。"""

import json
import os
from pathlib import Path

import pytest
from playwright.sync_api import Error as PlaywrightError


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    location = None
    if call.excinfo is not None and report.failed:
        for entry in reversed(call.excinfo.traceback):
            if Path(entry.path) == item.path:
                location = entry.lineno + 1
                reporter = item.config.pluginmanager.get_plugin("terminalreporter")
                if reporter is not None:
                    reporter.write_line(
                        f"配備後試験 {item.name.split('[', 1)[0]} / {call.when} / "
                        f"{item.path.name}:{entry.lineno + 1}"
                    )
                break
    if destination := os.environ.get("TSUGITE_DEPLOYED_DIAGNOSTICS"):
        path = Path(destination)
        path.parent.mkdir(parents=True, exist_ok=True)
        frames = []
        screen = None
        if call.excinfo is not None and report.failed:
            for entry in call.excinfo.traceback:
                source = Path(entry.path)
                if source.is_relative_to(item.path.parent) and source.suffix == ".py":
                    frames.append(
                        {
                            "file": source.relative_to(item.path.parent).as_posix(),
                            "line": entry.lineno + 1,
                        }
                    )
            if consumer := item.funcargs.get("signed_in_consumer"):
                page, _ = consumer
                try:
                    screen = {tag: page.locator(tag).count() for tag in ("main", "nav", "form", "table")}
                except PlaywrightError:
                    screen = None
        evidence = {
            "run_id": os.environ.get("GITHUB_RUN_ID"),
            "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
            "sha": os.environ.get("GITHUB_SHA"),
            "job": os.environ.get("GITHUB_JOB"),
            "case": f"{item.path.name}::{item.name.split('[', 1)[0]}",
            "phase": call.when,
            "outcome": report.outcome,
            "line": location,
            "frames": frames,
            "screen_elements": screen,
            "exception_type": call.excinfo.typename if call.excinfo is not None else None,
        }
        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(evidence, ensure_ascii=False) + "\n")
    return report
