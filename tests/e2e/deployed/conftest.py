"""配備後試験の失敗位置を、認証情報や画面の内容を含めずに出力する。"""

from pathlib import Path


def pytest_runtest_makereport(item, call):
    if call.excinfo is None:
        return
    reporter = item.config.pluginmanager.get_plugin("terminalreporter")
    if reporter is None:
        return
    for entry in reversed(call.excinfo.traceback):
        if Path(entry.path) == item.path:
            reporter.write_line(
                f"配備後試験 {item.name} / {call.when} / {item.path.name}:{entry.lineno + 1}"
            )
            break
