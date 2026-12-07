"""月額予算で処理できる呼び出し件数と負荷測定で達成したスループットを算出する。"""

import argparse
import csv
import json
import tomllib
from collections.abc import Mapping
from datetime import UTC, date, datetime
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


def monthly_result(
    profile: dict,
    month: str,
    environment: str,
    attempts: Path | None,
    expected: int | None,
    invoice: Path | None,
    now: datetime,
) -> dict:
    """呼出元の試行と確定請求のエクスポートから、環境ごとの月間実績を判定する。"""
    start = date.fromisoformat(month + "-01")
    if start.strftime("%Y-%m") != month or now.utcoffset() is None:
        raise ValueError("対象月とタイムゾーン付きの集計時刻が必要です")
    closed = month < now.astimezone(UTC).strftime("%Y-%m")
    if expected is not None and expected < 0:
        raise ValueError("呼出元の試行総数には非負の整数が必要です")
    if month > now.astimezone(UTC).strftime("%Y-%m"):
        raise ValueError("未来の月は集計できません")
    seen: set[str] = set()
    durations: list[Decimal] = []
    successes = 0
    if attempts:
        with attempts.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if not {
                "started_at",
                "environment",
                "observation",
                "attempt_id",
                "duration_ms",
                "outcome",
                "status",
            } <= set(reader.fieldnames or ()):
                raise ValueError("試行記録に必要な列がありません")
            for row in reader:
                instant = datetime.fromisoformat(row["started_at"])
                if instant.utcoffset() is None:
                    raise ValueError("試行日時にタイムゾーンがありません")
                if (
                    instant.astimezone(UTC).strftime("%Y-%m") != month
                    or row["environment"] != environment
                ):
                    continue
                if row["observation"] != "tokyo-cloudfront-standard-sample":
                    continue
                identifier = row["attempt_id"].strip()
                duration = Decimal(row["duration_ms"])
                if not identifier or identifier in seen or not duration.is_finite() or duration < 0:
                    raise ValueError("試行IDの欠落・重複または不正な経過時間です")
                if row["outcome"] not in ("expected", "unexpected", "timeout"):
                    raise ValueError("試行結果を特定できません")
                seen.add(identifier)
                durations.append(duration)
                if row["outcome"] == "timeout":
                    if row["status"]:
                        raise ValueError("タイムアウトした試行にHTTP応答が記録されています")
                else:
                    status_code = int(row["status"])
                    if not 100 <= status_code <= 599:
                        raise ValueError("HTTPステータスが不正です")
                    successes += row["outcome"] == "expected" and 200 <= status_code < 300
    amount = None
    invoice_ref = None
    if invoice:
        with invoice.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if not {"month", "status", "scope", "reference", "total_yen"} <= set(
                reader.fieldnames or ()
            ):
                raise ValueError("請求記録に必要な列がありません")
            for row in reader:
                if (
                    row["month"] == month
                    and row["status"] == "final"
                    and row["scope"] == "tsugite-tax-and-shared-included"
                ):
                    if invoice_ref is not None or not row["reference"].strip():
                        raise ValueError("対象月の確定請求の根拠を一意に特定できません")
                    invoice_ref = row["reference"].strip()
                    amount = Decimal(row["total_yen"])
                    if not amount.is_finite() or amount < 0:
                        raise ValueError("確定請求額を確認してください")
    count = len(durations)
    p95 = sorted(durations)[(95 * count + 99) // 100 - 1] if count else None
    availability = Decimal(successes * 100) / count if count else None
    if not closed:
        status = "月途中"
    elif attempts is None or expected is None or expected != count:
        status = "欠測"
    elif not count:
        status = "試行0件"
    else:
        status = "集計済み"
    return {
        "month": month,
        "environment": environment,
        "observation": "tokyo-cloudfront-standard-sample",
        "attempts_file": str(attempts) if attempts else None,
        "expected_attempts": expected,
        "observed_attempts": count,
        "successful_attempts": successes,
        "measurement": status,
        "p95_ms": p95,
        "availability_percent": availability,
        "p95_result": ("達成" if p95 <= profile["p95_ms"] else "未達")
        if status == "集計済み" and p95 is not None
        else status,
        "availability_result": ("達成" if availability >= profile["success_percent"] else "未達")
        if status == "集計済み" and availability is not None
        else status,
        "invoice_reference": invoice_ref,
        "cost_scope": "継手API全体・税込・共有資産按分込み",
        "billed_yen": amount,
        "cost_result": "月途中"
        if not closed
        else "請求未確定"
        if amount is None
        else "達成"
        if amount <= profile["budget_yen"]
        else "未達",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, default=PROFILE)
    parser.add_argument(
        "--samples",
        type=Path,
        help="試行のJSON配列。各要素に elapsed_seconds、durations_ms（全件）、failures、variable_yen を指定",
    )
    parser.add_argument("--month", help="運用実績を集計するUTC暦月 YYYY-MM")
    parser.add_argument("--environment", choices=("sandbox", "staging", "production"))
    parser.add_argument(
        "--attempts",
        type=Path,
        help="呼出元のCSV。started_at,environment,observation,attempt_id,duration_ms,outcome,status。東京の標準観測点はtokyo-cloudfront-standard-sample、結果はexpected/unexpected/timeout",
    )
    parser.add_argument(
        "--expected-attempts", type=int, help="同じ月・環境・観測点の呼出元で独立に数えた適格試行総数"
    )
    parser.add_argument(
        "--invoice",
        type=Path,
        help="確定請求のCSV。month,status,scope,reference,total_yen。finalおよびtsugite-tax-and-shared-includedの税込・共有分込みの月合計を使用",
    )
    args = parser.parse_args()
    profile = tomllib.loads(args.profile.read_text(encoding="utf-8"), parse_float=Decimal)
    if args.month:
        if not args.environment or args.samples:
            parser.error("月間実績には提供環境を指定してください。性能試験は別に集計します")
        result = monthly_result(
            profile,
            args.month,
            args.environment,
            args.attempts,
            args.expected_attempts,
            args.invoice,
            datetime.now(UTC),
        )
        print(json.dumps(result, default=str, ensure_ascii=False, indent=2))
        return
    if args.environment or args.attempts or args.invoice or args.expected_attempts is not None:
        parser.error("運用実績の入力には対象月を指定してください")
    result = capacity(profile)
    samples = json.loads(args.samples.read_text(encoding="utf-8")) if args.samples else []
    result["measured_success_rps"] = (
        measured_peak(profile, samples) if result["max_calls"] >= profile["min_observations"] else None
    )
    print(json.dumps(result, default=str, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
