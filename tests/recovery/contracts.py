"""形式仕様の操作列を実装の観測点と対応付ける。"""

from pathlib import Path

from tests.recovery.scenarios import recovery_cases

HERE = Path(__file__).resolve().parent
CASES = {
    "interleavings.demoteTest": ("tests/recovery/test_interleavings.py::test_admin_delete[demote]",),
    "interleavings.deleteTest": ("tests/recovery/test_interleavings.py::test_admin_delete[delete]",),
    "interleavings.approveTest": (
        "tests/recovery/test_interleavings.py::test_parallel_approval[approve]",
    ),
    "interleavings.transferTest": (
        "tests/recovery/test_interleavings.py::test_transfer_grant[transfer]",
    ),
    "interleavings.revokeTest": ("tests/recovery/test_interleavings.py::test_transfer_grant[revoke]",),
    "interleavings.cancelTest": ("tests/recovery/test_interleavings.py::test_dispatch_cancel[cancel]",),
    "interleavings.sentTest": ("tests/recovery/test_interleavings.py::test_dispatch_cancel[sent]",),
    "interleavings.retryCancelTest": (
        "tests/recovery/test_interleavings.py::test_dispatch_cancel[retryCancel]",
    ),
    "interleavings.retryTest": ("tests/recovery/test_interleavings.py::test_dispatch_cancel[retry]",),
    "interleavings.limitTest": ("tests/recovery/test_interleavings.py::test_dispatch_cancel[limit]",),
    "inquiryrace.differentTest": (
        "tests/recovery/test_inquiries.py::test_concurrent_replies[different]",
        "tests/recovery/test_delivery.py::test_inquiry_delivery",
    ),
    "inquiryrace.sameTest": ("tests/recovery/test_inquiries.py::test_concurrent_replies[same]",),
    "inquiryrace.snapshotTest": ("tests/recovery/test_inquiries.py::test_board_snapshot",),
    "reviewrace.retryTest": (
        "tests/recovery/test_writes.py::test_review_race[publication]",
        "tests/recovery/test_writes.py::test_review_race[usage]",
    ),
    "jobdeadline.lateTest": ("tests/recovery/test_writes.py::test_deadline[observed]",),
    "jobdeadline.unobservedTest": ("tests/recovery/test_writes.py::test_deadline[unobserved]",),
    "specwrite.retryTest": ("tests/recovery/test_writes.py::test_registration_retry",),
    "boarddelivery.lostTest": ("tests/recovery/test_delivery.py::test_lost_response",),
    "releasepair.retirementTest": ("tests/recovery/test_release_matrix.py::test_retirement_window",),
    "releasepair.redeployTest": ("tests/recovery/test_release_matrix.py::test_release_matrix",),
    "releasepair.oldScreenTest": ("tests/recovery/test_versions.py::test_old_screen",),
    "releasepair.oldServerTest": ("tests/recovery/test_versions.py::test_old_server",),
}


def states(case):
    return recovery_cases()[case]
