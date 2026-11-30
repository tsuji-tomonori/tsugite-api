"""形式仕様の操作列を実装の観測点と対応付ける。"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CASES = {
    "reviewrace.retryTest": (
        "tests/recovery/test_writes.py::test_review_race[publication]",
        "tests/recovery/test_writes.py::test_review_race[usage]",
    ),
    "jobdeadline.lateTest": ("tests/recovery/test_writes.py::test_deadline[observed]",),
    "jobdeadline.unobservedTest": ("tests/recovery/test_writes.py::test_deadline[unobserved]",),
    "specwrite.retryTest": ("tests/recovery/test_writes.py::test_registration_retry",),
    "boarddelivery.lostTest": ("tests/recovery/test_delivery.py::test_lost_response",),
    "releasepair.oldScreenTest": ("tests/recovery/test_versions.py::test_old_screen",),
    "releasepair.oldServerTest": ("tests/recovery/test_versions.py::test_old_server",),
}


def states(case):
    return json.loads((HERE / "cases.json").read_text())[case]
