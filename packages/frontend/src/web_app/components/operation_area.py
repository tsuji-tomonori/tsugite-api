"""主操作から分離した運用操作と、その影響を表示する。"""

from collections.abc import Iterator
from contextlib import contextmanager

from puepy import t


@contextmanager
def operation_area(label: str) -> Iterator[None]:
    with t.fieldset(classes="operation-area"):
        t.legend(label)
        yield
