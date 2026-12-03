"""エミュレーターへ登録した配布ZIPをCPythonで展開・実行する独立プロセス。"""

import json
import sys
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

# 起動オプション -I -S により、開発環境のsite-packagesは使用しない。
sys.path[:0] = [sys.argv[1], str(Path(sys.argv[1]) / "opt/python")]
from sample_api.main import handler  # noqa: E402

for event in json.load(sys.stdin):
    with redirect_stdout(StringIO()) as output:
        response = handler(event, None)
    records = [json.loads(line) for line in output.getvalue().splitlines()]
    print(json.dumps({"response": response, "logs": records}))
