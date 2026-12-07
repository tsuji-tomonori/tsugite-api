"""形式操作列を実装再生が観測した項目を検査する。"""

from typing import Any


class ObservedState(dict[str, Any]):
    """形式状態から実装再生が読み取った観測項目を記録する。"""

    def __init__(self, state: dict[str, Any]) -> None:
        super().__init__(state)
        self.reads: set[str] = set()

    def _read(self, *keys: object) -> None:
        self.reads.update(key for key in keys if isinstance(key, str))

    def __getitem__(self, key: str) -> Any:
        self._read(key)
        return super().__getitem__(key)

    def get(self, key: str, default: Any = None) -> Any:
        self._read(key)
        return super().get(key, default)

    def __contains__(self, key: object) -> bool:
        self._read(key)
        return super().__contains__(key)

    def __iter__(self):
        self._read(*super().keys())
        return super().__iter__()

    def keys(self):
        self._read(*super().keys())
        return super().keys()

    def items(self):
        self._read(*super().keys())
        return super().items()

    def values(self):
        self._read(*super().keys())
        return super().values()

    def copy(self):
        self._read(*super().keys())
        return super().copy()

    def __eq__(self, other: object) -> bool:
        self._read(*super().keys())
        return super().__eq__(other)


class ObservedTrace(list[ObservedState]):
    """名前付き操作列の各遷移で変化した期待状態が観測されたことを検査する。"""

    def __init__(self, case: str, states: list[dict[str, Any]]) -> None:
        self.case = case
        self.plan = getattr(states, "case", None)
        super().__init__(ObservedState(state) for state in states)

    def verify(self) -> tuple[str, ...]:
        """初期状態以降の全操作で、変化した項目を一つ以上読んだことを返す。"""
        observations = []
        for index, (before, state) in enumerate(zip(self, self[1:], strict=False), start=1):
            changed = {
                key
                for key in set(dict.keys(before)) | set(dict.keys(state))
                if dict.get(before, key) != dict.get(state, key)
            }
            witnesses = (
                changed | {"operation", "outcome", "response"} if changed else set(dict.keys(state))
            )
            observed = witnesses & state.reads
            if not observed:
                expected = "、".join(sorted(changed)) or "状態のいずれか"
                raise AssertionError(
                    f"{self.case} の操作 {index} で変化した期待状態を観測していません: {expected}"
                )
            observations.append(f"{self.case} 操作{index}　" + "、".join(sorted(observed)))
        return tuple(observations)


def observe(case: str, states: list[dict[str, Any]]) -> ObservedTrace:
    """既存の形式状態列を読取り記録付きの状態列へ変換する。"""
    return ObservedTrace(case, states)
