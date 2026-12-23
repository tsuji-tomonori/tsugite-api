"""Compute per-profile, all trials (not pooling different roles or viewport widths)."""
import argparse
import collections
import csv
import json
import statistics
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("results", type=Path)
out = p.parse_args().results
env = json.loads((out / "environment.json").read_text())
rows = [json.loads(line) for line in (out / "samples.jsonl").read_text().splitlines()]
is_key = env["mode"] == "keyboard"
expected = 10 if is_key else 40
assert len(rows) == expected
groups = collections.defaultdict(dict)
for r in rows:
    profile = r["role"], r["width"]
    key = r["repeat"], r["revision"]
    assert key not in groups[profile]
    groups[profile][key] = r
    if r["journey"]["outcome"] == "ready" and not is_key:
        assert len(r["journey"]["actions"]) == {"consumer":5, "admin":2}[r["role"]]
        assert all(a["status"] == "done" for a in r["journey"]["actions"])
    assert all(k in ("cold", "warm") for k in r["home"])

def rounded(x):
    return None if x is None else round(x, 2)

def values(profile_rows, key, rev):
    got = []
    for pair in range(1, 6):
        row = profile_rows[pair, rev]
        if key == "journey":
            got.append(row["journey"].get("ready_ms"))
        else:
            got.append(row["home"].get(key, {}).get("ready_ms"))
    return got

def median(values):
    got = [x for x in values if x is not None]
    return rounded(statistics.median(got)) if got else None

summary = {}
metrics = ("journey",) if is_key else ("cold", "warm", "journey")
for (role, width), profile_rows in groups.items():
    record = {}
    assert len(profile_rows) == 10
    for i in range(1, 6):
        assert {profile_rows[i, r]["order"] for r in ("old", "new")} == {1, 2}
    for key in metrics:
        v0, v1 = (values(profile_rows, key, r) for r in ("old", "new"))
        diff = [b - a if a is not None and b is not None else None for a, b in zip(v0, v1, strict=True)]
        record[key] = {
            "old_ms": list(map(rounded, v0)), "new_ms": list(map(rounded, v1)), "paired_diff_ms": list(map(rounded, diff)),
            "old_median_ms": median(v0), "new_median_ms": median(v1), "paired_median_ms": median(diff),
            "old_success": sum(v is not None for v in v0), "new_success": sum(v is not None for v in v1),
            "pair_success": sum(v is not None for v in diff),
        }
    for rev in ("old", "new"):
        samples = [profile_rows[i, rev] for i in range(1, 6)]
        record[rev] = {
            "attempted_operations": [len(s["journey"]["actions"]) for s in samples],
            "completed_operations": [sum(x["status"] == "done" for x in s["journey"]["actions"]) for s in samples],
            "error_events_by_trial": [s["errors"] for s in samples],
            "write_counts_by_trial": [len(s["mutating_requests"]) for s in samples],
            "query_preserved": [s["journey"].get("query_preserved") for s in samples] if is_key else None,
            "product_visible": [s["journey"].get("product_visible") for s in samples] if is_key else None,
            "focus_restored": [s["journey"].get("focus_restored_to_product") for s in samples] if is_key else None,
            "cold_vendor_transfer": [s["home"].get("cold", {}).get("vendor_transferred") for s in samples] if not is_key else None,
            "warm_vendor_transfer": [s["home"].get("warm", {}).get("vendor_transferred") for s in samples] if not is_key else None,
        }
    summary[f"{role}-{width}"] = record
with (out / "summary.json").open("w") as f:
    json.dump(summary, f, ensure_ascii=False, indent=2)
    f.write("\n")
with (out / "trials.csv").open("w", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["role","width_px","pair","order","revision","home_cold_ms","home_warm_ms","journey_ms",
                "attempted_actions","completed_actions","write_requests","observable_errors","outcome",
                "query_preserved","product_visible","focus_restored"])
    for r in rows:
        actions = r["journey"]["actions"]
        w.writerow([r["role"],r["width"],r["repeat"],r["order"],r["revision"],
                    rounded(r["home"].get("cold",{}).get("ready_ms")),
                    rounded(r["home"].get("warm",{}).get("ready_ms")),
                    r["journey"].get("ready_ms"),len(actions),sum(a["status"] == "done" for a in actions),
                    len(r["mutating_requests"]),len(r["errors"]),r["journey"]["outcome"],
                    r["journey"].get("query_preserved"),r["journey"].get("product_visible"),
                    r["journey"].get("focus_restored_to_product")])
for name, record in summary.items():
    for metric in metrics:
        s = record[metric]
        print(f'{name:16} {metric:8} {s["old_median_ms"]} -> {s["new_median_ms"]}'
              f' (paired {s["paired_median_ms"]}, n={s["pair_success"]}/5)')
    for rev in ("old", "new"):
        s = record[rev]
        print(rev, "actions", s["completed_operations"], "errors", sum(map(len,s["error_events_by_trial"])), "writes",sum(s["write_counts_by_trial"]))
        if is_key:
            print("state on return", {k:s[k] for k in ("query_preserved","product_visible","focus_restored")})
