"""Print change of processor performance between two versions of ldmx from summary.json
files

Exit codes: 0 passed with no regressions, 1 regressed, 2 bad usage/unreadable input,
 3 mismatching metadata (not comparable runs)
"""

import json
import os
import sys


THRESHOLD = 30.0

MATCHES = [
    "benchmark_mode",
    "max_event_count",
    "completed_event_count",
    "CPU_model",
    "container_runner",
    "container_image_tag",
]

USAGE_PATH = "vers1.json vers2.json"

if len(sys.argv) != 3:
    print(
        f"Error, expected two versions. Usage: {sys.argv[0]} {USAGE_PATH}",
        file=sys.stderr,
    )
    # Exit 2, file usage error
    sys.exit(2)

old_vers = sys.argv[1]
new_vers = sys.argv[2]

if not os.path.isfile(old_vers) or not os.path.isfile(new_vers):
    print(f"Files not found. Usage: {sys.argv[0]} {USAGE_PATH}", file=sys.stderr)
    sys.exit(2)


def load_json(path):
    """Returns data in processor, total_duration format"""
    try:
        with open(path) as f:
            data = json.load(f)
        meta = data["metadata"]
        proc_durs = {r["processor"]: r["total"] for r in data["processors"]}
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as err:
        print(f"Could not read {path}: {err!r}", file=sys.stderr)
        sys.exit(2)
    return meta, proc_durs


old_meta, old = load_json(old_vers)
new_meta, new = load_json(new_vers)

for key in MATCHES:
    if old_meta.get(key) != new_meta.get(key):
        print(
            f"Error, {key} differs: {old_meta.get(key)} vs {new_meta.get(key)}",
            file=sys.stderr,
        )
        # Exit 3, metadata mismatch
        sys.exit(3)

header = (
    f"| {'Processor':<30} | {'Old (s)':>10} | {'New (s)':>10} | {'Change (s)':>11} | "
    f"{'Change %':>9} | {'Flag':<10} |"
)

print("-" * len(header))
print(header)
print("-" * len(header))

regressions = []
for proc in sorted(set(old) | set(new)):
    if proc not in old:
        print(
            f"| {proc:<30} | {'-':>10} | {new[proc]:>10.4g} | {'-':>11} | {'-':>9}"
            f" | {'':<10} |"
        )
        continue
    if proc not in new:
        print(
            f"| {proc:<30} | {old[proc]:>10.4g} | {'-':>10} | {'-':>11} | {'-':>9}"
            f" | {'':<10} |"
        )
        continue

    change = new[proc] - old[proc]
    change_pct = change / old[proc] * 100 if old[proc] != 0 else 0.0

    if change_pct > THRESHOLD:
        flag = "REGRESSION"
        regressions.append(proc)
    else:
        flag = ""
    print(
        f"| {proc:<30} | {old[proc]:>10.4g} | {new[proc]:>10.4g} | {change:>+11.3g} | "
        f"{change_pct:>+8.1f}% | {flag:<10} |"
    )
print("-" * len(header))

if regressions:
    print(
        f"{len(regressions)} processor(s) regressed more than {THRESHOLD}%: "
        f"{', '.join(regressions)}"
    )
    # Exit 1, regression
    sys.exit(1)
