"""月額予算で処理できる呼び出し件数と負荷測定で達成したスループットを算出する。"""

import argparse
import json
import tomllib
from collections.abc import Mapping
from decimal import Decimal
from pathlib import Path

PROFILE = Path(__file__).resolve().parents[3] / "deploy/config/performance-budget.toml"


def subtotal(lines: Mapping[str, list]) -> Decimal:
    total = Decimal(0)
    for name, (quantity, price) in lines.items():
        if quantity < 0 or price < 0:
            raise ValueError(f"{name} の数量と単価には非負の値が必要です")
        total += Decimal(quantity) * Decimal(price)
    return total


def capacity(profile: dict) -> dict:
    exchange = profile["yen_per_usd"] * profile["tax_multiplier"]
    fixed = subtotal(profile["monthly"]) * exchange
    per_call = subtotal(profile["per_thousand"]) * exchange / 1000
    limit = profile["budget_yen"]
    if exchange <= 0 or per_call <= 0 or limit <= 0:
        raise ValueError("為替・換算後の従量単価・予算には正の値が必要です")
    calls = max(0, int((limit - fixed) // per_call))
    return {
        "budget_yen": limit,
        "monthly_base_yen": fixed,
        "yen_per_call": per_call,
        "max_calls": calls,
        "estimated_yen": fixed + calls * per_call,
        "base_within_budget": fixed <= limit,
    }


def measured_peak(profile: dict, samples: list[dict]) -> Decimal | None:
    rates = []
    unit_limit = capacity(profile)["yen_per_call"]
    for sample in samples:
        elapsed = Decimal(str(sample["elapsed_seconds"]))
        durations = sorted(sample["durations_ms"])
        count = len(durations)
        failures = sample["failures"]
        variable_yen = Decimal(str(sample["variable_yen"]))
        if (
            elapsed <= 0
            or variable_yen < 0
            or not 0 <= failures <= count
            or any(ms < 0 for ms in durations)
        ):
            raise ValueError("測定時間・失敗数・応答時間を確認してください")
        if count < profile["min_observations"] or variable_yen > count * unit_limit:
            continue
        p95 = durations[(95 * count + 99) // 100 - 1]
        if p95 <= profile["p95_ms"] and (count - failures) * 100 >= count * profile["success_percent"]:
            rates.append((count - failures) / elapsed)
    return max(rates, default=None)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, default=PROFILE)
    parser.add_argument(
        "--samples",
        type=Path,
        help="試行のJSON配列。各要素に elapsed_seconds、durations_ms（全件）、failures、variable_yen を指定",
    )
    args = parser.parse_args()
    profile = tomllib.loads(args.profile.read_text(encoding="utf-8"), parse_float=Decimal)
    result = capacity(profile)
    samples = json.loads(args.samples.read_text(encoding="utf-8")) if args.samples else []
    result["measured_success_rps"] = (
        measured_peak(profile, samples) if result["max_calls"] >= profile["min_observations"] else None
    )
    print(json.dumps(result, default=str, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
