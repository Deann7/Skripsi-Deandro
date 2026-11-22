"""Reproduce descriptive between-run variability reported in the paper.

Each observation is the median attach latency of one run; UEs from the same
run are never treated as independent replicates. The original CSVs are read
only. Percentiles use the nearest-rank convention used in the manuscript.
"""

from __future__ import annotations

import csv
import math
import statistics
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "run_variability.csv"


def nearest_rank(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(probability * len(ordered)) - 1)]


def cells_from_csv(path: Path, campaign: str, key_names: tuple[str, ...], value: str):
    groups: dict[tuple[str, ...], list[float]] = defaultdict(list)
    with path.open(newline="") as file:
        for row in csv.DictReader(file):
            groups[tuple(row[key] for key in key_names)].append(float(row[value]))
    for keys, observations in sorted(groups.items()):
        mean = statistics.mean(observations)
        median = statistics.median(observations)
        sd = statistics.stdev(observations) if len(observations) > 1 else math.nan
        p95 = nearest_rank(observations, 0.95)
        yield {
            "campaign": campaign,
            "condition": keys[0] if campaign != "host_pilot" else keys[1],
            "phase": keys[0] if campaign == "host_pilot" else "",
            "concurrent_ues": keys[1] if campaign != "host_pilot" else "2",
            "n_runs": len(observations),
            "mean_run_median_ms": f"{mean:.4f}",
            "median_run_median_ms": f"{median:.4f}",
            "sd_run_median_ms": f"{sd:.4f}",
            "p95_run_median_ms": f"{p95:.4f}",
            "cv_run_median": f"{sd / mean:.4f}" if mean else "",
            "p95_to_median": f"{p95 / median:.4f}" if median else "",
        }


rows = []
rows.extend(
    cells_from_csv(
        ROOT / "results/load_sweep_run_level_analysis.csv",
        "load_sweep",
        ("condition", "concurrent_ues"),
        "total_attach_median_ms",
    )
)
rows.extend(
    cells_from_csv(
        ROOT / "results/variance_mitigation_20261007_retry_1018/run_level.csv",
        "host_pilot",
        ("phase", "condition"),
        "total_attach_latency_ms_run_median",
    )
)
with OUT.open("w", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print(f"Wrote {len(rows)} cells to {OUT}")
