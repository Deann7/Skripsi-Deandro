#!/usr/bin/env python3
"""Run-level statistical analysis for the archived on-prem load-sweep CSVs.

Uses only Python's standard library. Confidence intervals are percentile
bootstrap intervals over runs (the experimental unit), not individual UEs.
"""
import csv
import math
import random
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
RUNS = [
    ("20260922-130816", [1, 2, 4, 8, 16]),
    ("20260923-141752", [32]),
]
CONDITIONS = ("baseline_no_mtls", "sbi_mtls_permissive")
APP_CONTAINERS = {"open5gs-amf", "open5gs-ausf", "open5gs-bsf", "open5gs-nrf",
                  "open5gs-nssf", "open5gs-pcf", "open5gs-scp", "open5gs-smf",
                  "open5gs-udm", "open5gs-udr"}
CATEGORIES = ("open5gs_nf", "istio_proxy", "mongodb", "upf", "webui")
BOOTSTRAPS = 20000


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def quantile(values, p):
    if not values:
        return ""
    vals = sorted(values)
    pos = (len(vals) - 1) * p
    lo, hi = math.floor(pos), math.ceil(pos)
    return vals[lo] if lo == hi else vals[lo] + (vals[hi] - vals[lo]) * (pos - lo)


def bootstrap_ci(values, stat=statistics.median, seed=17):
    if not values:
        return "", ""
    if len(values) == 1:
        return values[0], values[0]
    rng = random.Random(seed)
    n = len(values)
    samples = [stat([values[rng.randrange(n)] for _ in range(n)]) for _ in range(BOOTSTRAPS)]
    return quantile(samples, .025), quantile(samples, .975)


def diff_bootstrap_ci(a, b, seed=71):
    if not a or not b:
        return "", ""
    rng = random.Random(seed)
    na, nb = len(a), len(b)
    samples = []
    pct_samples = []
    for _ in range(BOOTSTRAPS):
        aa = [a[rng.randrange(na)] for _ in range(na)]
        bb = [b[rng.randrange(nb)] for _ in range(nb)]
        med_a, med_b = statistics.median(aa), statistics.median(bb)
        samples.append(med_b - med_a)
        if med_a:
            pct_samples.append(100 * (med_b-med_a) / med_a)
    return (quantile(samples, .025), quantile(samples, .975),
            quantile(pct_samples, .025), quantile(pct_samples, .975))


def rank(values):
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        avg = (i + 1 + j) / 2
        for k in order[i:j]:
            ranks[k] = avg
        i = j
    return ranks


def corr(a, b):
    ma, mb = statistics.mean(a), statistics.mean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return num / den if den else 0.0


def wilson_ci(successes, total, z=1.959963984540054):
    if total == 0:
        return "", ""
    p = successes / total
    den = 1 + z*z/total
    center = (p + z*z/(2*total)) / den
    half = z * math.sqrt(p*(1-p)/total + z*z/(4*total*total)) / den
    return max(0.0, center-half), min(1.0, center+half)


def write_csv(path, rows):
    if not rows:
        return
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load_inputs():
    raw, resources, coverage = [], [], []
    for stamp, loads in RUNS:
        raw.extend(read_csv(RESULTS / f"load_sweep_raw_{stamp}.csv"))
        resources.extend(read_csv(RESULTS / f"load_sweep_resources_{stamp}.csv"))
        coverage.extend(read_csv(RESULTS / f"load_sweep_coverage_{stamp}.csv"))
    if not raw or not resources:
        raise RuntimeError("CSV load sweep tidak ditemukan atau kosong")
    return raw, resources, coverage


def main():
    raw, resources, coverage_rows = load_inputs()
    expected_loads = sorted({load for _, loads in RUNS for load in loads})
    latency_by_run = defaultdict(list)
    success_by_run = defaultdict(list)
    for row in raw:
        key = (row["condition"], int(row["concurrent_ues"]), int(row["run"]))
        success_by_run[key].append(int(row["success"]))
        if int(row["success"]):
            for metric in ("registration_latency_ms", "pdu_latency_ms", "total_attach_latency_ms"):
                latency_by_run[(key, metric)].append(float(row[metric]))

    resource_by_run = defaultdict(lambda: {c: {"cpu": 0.0, "ram": 0.0, "rows": 0} for c in CATEGORIES})
    resource_rows_seen = defaultdict(set)
    for row in resources:
        key = (row["condition"], int(row["concurrent_ues"]), int(row["run"]))
        name = row["container"]
        if name == "istio-proxy":
            category = "istio_proxy"
        elif name in APP_CONTAINERS:
            category = "open5gs_nf"
        elif name == "mongodb":
            category = "mongodb"
        elif name == "open5gs-upf":
            category = "upf"
        elif name == "open5gs-webui":
            category = "webui"
        else:
            continue
        target = resource_by_run[key][category]
        target["cpu"] += float(row["cpu_millicores"])
        target["ram"] += float(row["memory_mib"])
        target["rows"] += 1
        resource_rows_seen[key].add(category)

    keys = sorted(success_by_run)
    run_rows = []
    for key in keys:
        condition, load, run = key
        successes = success_by_run[key]
        result = {"condition": condition, "concurrent_ues": load, "run": run,
                  "ue_samples": len(successes), "successful_ues": sum(successes),
                  "attach_success_rate_pct": round(100 * sum(successes) / len(successes), 4),
                  "all_ues_success": int(all(successes))}
        for metric in ("registration_latency_ms", "pdu_latency_ms", "total_attach_latency_ms"):
            vals = latency_by_run.get((key, metric), [])
            prefix = metric.removesuffix("_latency_ms")
            result[f"{prefix}_median_ms"] = round(statistics.median(vals), 3) if vals else ""
            result[f"{prefix}_p95_ms"] = round(quantile(vals, .95), 3) if vals else ""
            result[f"{prefix}_p99_ms"] = round(quantile(vals, .99), 3) if vals else ""
        for category in CATEGORIES:
            target = resource_by_run[key][category]
            result[f"{category}_cpu_mcpu"] = round(target["cpu"], 3) if target["rows"] else 0
            result[f"{category}_ram_mib"] = round(target["ram"], 3) if target["rows"] else 0
            result[f"{category}_containers_observed"] = target["rows"]
        result["resource_categories_observed"] = ";".join(sorted(resource_rows_seen[key]))
        run_rows.append(result)
    write_csv(RESULTS / "load_sweep_run_level_analysis.csv", run_rows)

    grouped = defaultdict(list)
    for row in run_rows:
        grouped[(row["condition"], row["concurrent_ues"])].append(row)
    summary = []
    measures = [
        ("attach_success_rate_pct", "mean"),
        ("registration_median_ms", "median"), ("registration_p95_ms", "median"), ("registration_p99_ms", "median"),
        ("pdu_median_ms", "median"), ("pdu_p95_ms", "median"), ("pdu_p99_ms", "median"),
        ("total_attach_median_ms", "median"), ("total_attach_p95_ms", "median"), ("total_attach_p99_ms", "median"),
    ]
    for category in CATEGORIES:
        measures.extend(((f"{category}_cpu_mcpu", "mean"), (f"{category}_ram_mib", "mean")))
    for (condition, load), rows in sorted(grouped.items()):
        out = {"condition": condition, "concurrent_ues": load, "n_runs": len(rows),
               "runs_all_ues_success": sum(int(row["all_ues_success"]) for row in rows)}
        run_lo, run_hi = wilson_ci(out["runs_all_ues_success"], out["n_runs"])
        out["run_all_ues_success_wilson95_low_pct"] = round(100*run_lo, 4)
        out["run_all_ues_success_wilson95_high_pct"] = round(100*run_hi, 4)
        for measure, stat_name in measures:
            vals = [float(row[measure]) for row in rows if row[measure] != ""]
            stat = statistics.mean if stat_name == "mean" else statistics.median
            estimate = stat(vals) if vals else ""
            stable_seed = sum((i + 1) * ord(ch) for i, ch in enumerate(f"{condition}:{load}:{measure}"))
            lo, hi = bootstrap_ci(vals, stat, seed=stable_seed)
            out[f"{measure}_estimate"] = round(estimate, 4) if vals else ""
            out[f"{measure}_ci95_low"] = round(lo, 4) if vals else ""
            out[f"{measure}_ci95_high"] = round(hi, 4) if vals else ""
        summary.append(out)
    write_csv(RESULTS / "load_sweep_run_level_summary_ci.csv", summary)

    effects = []
    for load in expected_loads:
        base = grouped[(CONDITIONS[0], load)]
        mtls = grouped[(CONDITIONS[1], load)]
        for metric in ("registration_median_ms", "registration_p95_ms", "registration_p99_ms",
                       "pdu_median_ms", "pdu_p95_ms", "pdu_p99_ms",
                       "total_attach_median_ms", "total_attach_p95_ms", "total_attach_p99_ms"):
            a = [float(r[metric]) for r in base if r[metric] != ""]
            b = [float(r[metric]) for r in mtls if r[metric] != ""]
            med_a, med_b = statistics.median(a), statistics.median(b)
            lo, hi, pct_lo, pct_hi = diff_bootstrap_ci(a, b, seed=load * 100 + len(metric))
            effects.append({"concurrent_ues": load, "metric": metric, "baseline_median_of_run_metric": round(med_a, 4),
                            "mtls_median_of_run_metric": round(med_b, 4), "difference_mtls_minus_baseline": round(med_b-med_a, 4),
                            "overhead_pct_vs_baseline": round(100*(med_b-med_a)/med_a, 4) if med_a else "",
                            "overhead_pct_ci95_low": round(pct_lo, 4) if med_a else "",
                            "overhead_pct_ci95_high": round(pct_hi, 4) if med_a else "",
                            "difference_ci95_low": round(lo, 4), "difference_ci95_high": round(hi, 4)})
    write_csv(RESULTS / "load_sweep_condition_effects_ci.csv", effects)

    security = []
    for row in coverage_rows:
        security.append({**row, "source": "load_sweep_point",
                         "validation_status": "aggregate_only_raw_envoy_logs_not_archived"})
    # Preserve the earlier 71.6% result as a separate, non-load-attributable
    # aggregate. Its raw Envoy lines are not present, so it cannot be audited or
    # compared directly with the later load-window counts.
    security.append({"condition": "sbi_mtls_permissive", "concurrent_ues": "not_attributable",
                     "window_started_utc": "", "mtls_requests": 898,
                     "plaintext_requests": 356, "identified_sbi_requests": 1254,
                     "mtls_coverage_pct": 71.6,
                     "status": "legacy_aggregate_raw_lines_unavailable",
                     "source": "prior_all_logs_aggregate",
                     "validation_status": "aggregate_only_raw_envoy_logs_not_archived"})
    write_csv(RESULTS / "load_sweep_coverage_audit.csv", security)

    write_figures(summary, expected_loads)
    write_report(summary, effects, run_rows, security, expected_loads)


def write_figures(summary, loads):
    outdir = RESULTS / "load_sweep_figures"
    outdir.mkdir(exist_ok=True)
    by_key = {(r["condition"], r["concurrent_ues"]): r for r in summary}
    colors = {CONDITIONS[0]: "#2563eb", CONDITIONS[1]: "#dc2626"}

    def svg_chart(filename, title, ylabel, series, log_y=False, ymin=0, ymax=None):
        width, height = 900, 520
        left, right, top, bottom = 95, 60, 75, 95
        pw, ph = width-left-right, height-top-bottom
        allv = [v for _, points in series for _, v, _, _ in points if v is not None]
        ymax0 = ymax if ymax is not None else max(allv or [1]) * 1.18
        ymin0 = ymin
        def yy(v):
            if log_y:
                a, b, x = math.log(max(ymin0, .01)), math.log(max(ymax0, .02)), math.log(max(v, .01))
            else:
                a, b, x = ymin0, ymax0, v
            return top + ph - (x-a)/(b-a)*ph
        def xx(i):
            return left + (i/(len(loads)-1 if len(loads)>1 else 1))*pw
        parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
                 '<rect width="100%" height="100%" fill="white"/>',
                 f'<text x="{width/2}" y="32" text-anchor="middle" font-family="sans-serif" font-size="20" font-weight="bold">{title}</text>']
        ticks = 5
        for j in range(ticks+1):
            val = ymin0 + (ymax0-ymin0)*j/ticks
            y = yy(val)
            parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" stroke="#e5e7eb"/>')
            parts.append(f'<text x="{left-12}" y="{y+5:.1f}" text-anchor="end" font-family="sans-serif" font-size="12">{val:.0f}</text>')
        for i, load in enumerate(loads):
            x = xx(i)
            parts.append(f'<line x1="{x:.1f}" y1="{top+ph}" x2="{x:.1f}" y2="{top+ph+5}" stroke="#374151"/>')
            parts.append(f'<text x="{x:.1f}" y="{top+ph+25}" text-anchor="middle" font-family="sans-serif" font-size="12">{load}</text>')
        parts.extend([f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top+ph}" stroke="#374151"/>',
                      f'<line x1="{left}" y1="{top+ph}" x2="{width-right}" y2="{top+ph}" stroke="#374151"/>',
                      f'<text x="{width/2}" y="{height-25}" text-anchor="middle" font-family="sans-serif" font-size="14">Concurrent UE</text>',
                      f'<text transform="translate(25 {top+ph/2}) rotate(-90)" text-anchor="middle" font-family="sans-serif" font-size="14">{ylabel}</text>'])
        leg_y = height-58
        for si, (name, points) in enumerate(series):
            color = colors.get(name, ("#16a34a" if "Open5GS" in name else "#7c3aed" if "Mongo" in name else "#d97706" if "UPF" in name else "#0891b2"))
            coords = [(xx(i), yy(p[1])) for i, p in enumerate(points) if p[1] is not None]
            if coords:
                parts.append(f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x,y in coords)}" fill="none" stroke="{color}" stroke-width="3"/>')
            for i, (load, val, lo, hi) in enumerate(points):
                if val is None: continue
                x, y = xx(i), yy(val)
                if lo is not None and hi is not None:
                    ylo, yhi = yy(lo), yy(hi)
                    parts.append(f'<line x1="{x:.1f}" y1="{ylo:.1f}" x2="{x:.1f}" y2="{yhi:.1f}" stroke="{color}" stroke-width="2"/>')
                    parts.append(f'<line x1="{x-5:.1f}" y1="{ylo:.1f}" x2="{x+5:.1f}" y2="{ylo:.1f}" stroke="{color}"/>')
                    parts.append(f'<line x1="{x-5:.1f}" y1="{yhi:.1f}" x2="{x+5:.1f}" y2="{yhi:.1f}" stroke="{color}"/>')
                parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{color}"/>')
            lx = left + si * 220
            parts.append(f'<line x1="{lx}" y1="{leg_y}" x2="{lx+25}" y2="{leg_y}" stroke="{color}" stroke-width="3"/>')
            parts.append(f'<text x="{lx+32}" y="{leg_y+5}" font-family="sans-serif" font-size="12">{name}</text>')
        parts.append('</svg>')
        (outdir/filename).write_text("\n".join(parts), encoding="utf-8")

    for metric, label, file in (("total_attach_median_ms", "Median attach latency per run (ms)", "latency_median.svg"),
                                ("total_attach_p95_ms", "Run-level p95 attach latency (ms)", "latency_p95.svg")):
        series = []
        for condition in CONDITIONS:
            points=[]
            for load in loads:
                row=by_key[(condition,load)]
                points.append((load,row[f"{metric}_estimate"],row[f"{metric}_ci95_low"],row[f"{metric}_ci95_high"]))
            series.append(("Baseline" if condition==CONDITIONS[0] else "SBI mTLS permissive",points))
        svg_chart(file,label,"Latency (ms)",series)
    series=[]
    for metric,label in (("registration_median_ms","Registration"),("pdu_median_ms","PDU session")):
        for condition in CONDITIONS:
            points=[]
            for load in loads:
                row=by_key[(condition,load)]
                points.append((load,row[f"{metric}_estimate"],row[f"{metric}_ci95_low"],row[f"{metric}_ci95_high"]))
            series.append((label + (" baseline" if condition==CONDITIONS[0] else " mTLS"),points))
    svg_chart("latency_procedures.svg","Procedural latency by load","Median latency (ms)",series)
    series=[]
    mapping=(("open5gs_nf_cpu_mcpu","Open5GS NF app CPU"),("istio_proxy_cpu_mcpu","Istio sidecar CPU"))
    for metric,label in mapping:
        for condition in CONDITIONS:
            points=[]
            for load in loads:
                row=by_key[(condition,load)]
                val=row[f"{metric}_estimate"]
                if metric.startswith("istio_proxy") and condition==CONDITIONS[0]: val=0
                points.append((load,val,row[f"{metric}_ci95_low"],row[f"{metric}_ci95_high"]))
            if metric.startswith("istio_proxy") and condition==CONDITIONS[0]: continue
            series.append((label+ (" (baseline)" if condition==CONDITIONS[0] else " (mTLS)"),points))
    svg_chart("resource_cpu.svg","Per-run CPU snapshot by component","CPU (millicores)",series)
    series=[]
    for metric,label in (("open5gs_nf_ram_mib","Open5GS NF app RAM"),("istio_proxy_ram_mib","Istio sidecar RAM")):
        for condition in CONDITIONS:
            if metric.startswith("istio_proxy") and condition==CONDITIONS[0]: continue
            points=[]
            for load in loads:
                row=by_key[(condition,load)]
                points.append((load,row[f"{metric}_estimate"],row[f"{metric}_ci95_low"],row[f"{metric}_ci95_high"]))
            series.append((label+ (" (baseline)" if condition==CONDITIONS[0] else " (mTLS)"),points))
    svg_chart("resource_ram.svg","Per-run RAM snapshot by component","RAM (MiB)",series)
    series=[]
    for condition in CONDITIONS:
        points=[]
        for load in loads:
            row=by_key[(condition,load)]
            val=row["attach_success_rate_pct_estimate"]
            points.append((load,val,row["attach_success_rate_pct_ci95_low"],row["attach_success_rate_pct_ci95_high"]))
        series.append(("Baseline" if condition==CONDITIONS[0] else "SBI mTLS permissive",points))
    svg_chart("success_rate.svg","Attach success rate","Successful UE attach (%)",series,ymax=100,ymin=0)


def write_report(summary, effects, run_rows, coverage, loads):
    by_key={(r["condition"],r["concurrent_ues"]):r for r in summary}
    lines=["# Analisis Load Sweep On-Premises", "",
           "Analisis ini memakai run sebagai unit eksperimen: tiap run berisi satu attach serentak untuk seluruh UE pada titik beban. Latensi diringkas dulu dalam tiap run; CPU/RAM dijumlahkan per kategori dalam satu snapshot per run. Interval kepercayaan 95% adalah percentile bootstrap 20.000 resample atas 20 run, dengan seed tetap. Tidak ada UE individual yang diperlakukan sebagai replikasi independen.", "",
           "Data berasal dari dua akuisisi yang berbeda: 1–16 UE (`20260922-130816`) dan titik tambahan 32 UE (`20260923-141752`). Oleh sebab itu tren 16 ke 32 UE adalah pembandingan lintas sesi, bukan satu eksperimen acak yang sepenuhnya diblok dan dapat dipengaruhi drift waktu/host.", "",
           "## Latensi dan keberhasilan attach", "",
           "Ringkasan utama berikut melaporkan median dari statistik per-run. CI merujuk pada estimasi median run-level; success rate diringkas sebagai rata-rata proporsi sukses per run. P95/P99 adalah median dari p95/p99 UE dalam setiap run.", "",
           "| UE | Kondisi | Sukses UE | Run semua sukses | Median total ms (95% CI) | p95 per-run ms (95% CI) | p99 per-run ms | Median registration ms | Median PDU ms |", "|---:|---|---:|---:|---:|---:|---:|---:|---:|"]
    for load in loads:
        for condition in CONDITIONS:
            r=by_key[(condition,load)]
            latency= r["total_attach_median_ms_estimate"]
            lo,hi=r["total_attach_median_ms_ci95_low"],r["total_attach_median_ms_ci95_high"]
            p95=r["total_attach_p95_ms_estimate"]
            p95lo,p95hi=r["total_attach_p95_ms_ci95_low"],r["total_attach_p95_ms_ci95_high"]
            prefix="Baseline" if condition==CONDITIONS[0] else "SBI mTLS permissive"
            runlevel=f'{r["runs_all_ues_success"]}/{r["n_runs"]} run (Wilson 95% {r["run_all_ues_success_wilson95_low_pct"]:.1f}–{r["run_all_ues_success_wilson95_high_pct"]:.1f}%)'
            n_success=sum(int(x["successful_ues"]) for x in run_rows if x["condition"]==condition and x["concurrent_ues"]==load)
            n_total=sum(int(x["ue_samples"]) for x in run_rows if x["condition"]==condition and x["concurrent_ues"]==load)
            reg=by_key[(condition,load)]["registration_median_ms_estimate"]
            pdu=by_key[(condition,load)]["pdu_median_ms_estimate"]
            lines.append(f"| {load} | {prefix} | {n_success}/{n_total} ({n_success/n_total*100:.1f}%) | {runlevel} | {latency:.1f} ({lo:.1f}–{hi:.1f}) | {p95:.1f} ({p95lo:.1f}–{p95hi:.1f}) | {r['total_attach_p99_ms_estimate']:.1f} | {reg:.1f} | {pdu:.1f} |")
    lines += ["", "Perbandingan overhead total attach berdasarkan median statistik per-run:", "", "| UE | Baseline median ms | mTLS median ms | Selisih ms (95% CI) | Overhead relatif |", "|---:|---:|---:|---:|---:|"]
    effect_index={(x["concurrent_ues"],x["metric"]):x for x in effects}
    for load in loads:
        e=effect_index[(load,"total_attach_median_ms")]
        lines.append(f"| {load} | {e['baseline_median_of_run_metric']:.1f} | {e['mtls_median_of_run_metric']:.1f} | {e['difference_mtls_minus_baseline']:.1f} ({e['difference_ci95_low']:.1f}–{e['difference_ci95_high']:.1f}) | {e['overhead_pct_vs_baseline']:.1f}% ({e['overhead_pct_ci95_low']:.1f}–{e['overhead_pct_ci95_high']:.1f}%) |")
    lines += ["", "## CPU dan RAM per komponen", "", "Angka adalah jumlah mCPU dan MiB dari container dalam kategori pada satu pengambilan `kubectl top` setelah run, lalu diringkas antar-run. Ini snapshot pasca-run, bukan puncak CPU/RAM selama attach. CI adalah bootstrap atas 20 snapshot run.", "",
              "| UE | Kondisi | NF app CPU mCPU | Istio proxy CPU mCPU | NF app RAM MiB | Istio proxy RAM MiB | Mongo CPU/RAM | UPF CPU/RAM | WebUI CPU/RAM |", "|---:|---|---:|---:|---:|---:|---:|---:|---:|"]
    for load in loads:
        for condition in CONDITIONS:
            r=by_key[(condition,load)]
            def cell(cat,metric):
                k=f"{cat}_{metric}"
                return f"{r[k+'_estimate']:.1f} ({r[k+'_ci95_low']:.1f}–{r[k+'_ci95_high']:.1f})"
            lines.append(f"| {load} | {'Baseline' if condition==CONDITIONS[0] else 'SBI mTLS permissive'} | {cell('open5gs_nf','cpu_mcpu')} | {cell('istio_proxy','cpu_mcpu')} | {cell('open5gs_nf','ram_mib')} | {cell('istio_proxy','ram_mib')} | {r['mongodb_cpu_mcpu_estimate']:.1f}/{r['mongodb_ram_mib_estimate']:.1f} | {r['upf_cpu_mcpu_estimate']:.1f}/{r['upf_ram_mib_estimate']:.1f} | {r['webui_cpu_mcpu_estimate']:.1f}/{r['webui_ram_mib_estimate']:.1f} |")
    lines += ["", "## Pola kuantitatif", ""]
    for condition in CONDITIONS:
        name="baseline" if condition==CONDITIONS[0] else "mTLS"
        same_session_loads=[l for l in loads if l <= 16]
        vals=[by_key[(condition,l)]["total_attach_median_ms_estimate"] for l in same_session_loads]
        rho=corr(rank(same_session_loads),rank(vals))
        lines.append(f"- Korelasi peringkat Spearman eksploratif antara beban dan median latency run-level pada {name}, dibatasi pada sesi yang sama (1–16 UE, n=5): ρ={rho:.3f}. Nilai kecil ini konsisten dengan pola latency yang tidak monoton; tidak digunakan sebagai model prediksi atau bukti sebab-akibat.")
    for cat, label in (("istio_proxy","sidecar CPU"),("istio_proxy","sidecar RAM"),("open5gs_nf","NF app CPU"),("open5gs_nf","NF app RAM")):
        metric="cpu_mcpu" if label.endswith("CPU") else "ram_mib"
        a=by_key[(CONDITIONS[1],loads[0])][f"{cat}_{metric}_estimate"]
        b=by_key[(CONDITIONS[1],loads[-1])][f"{cat}_{metric}_estimate"]
        lines.append(f"- {label} pada kondisi mTLS berubah dari {a:.2f} pada {loads[0]} UE menjadi {b:.2f} pada {loads[-1]} UE ({b/a:.2f}×; {(b/a-1)*100:.1f}%) berdasarkan jumlah container per-run.")
    lines += ["", "Dampak latency dinilai dari selisih mTLS minus baseline pada setiap tingkat UE beserta CI bootstrap, bukan dengan menganggap tren harus linear. Titik kegagalan attach belum teramati sampai 32 UE jika dilihat dari run yang diuji. Karena keberhasilan semua run tidak bervariasi, bootstrap success-rate menghasilkan CI degenerat 100%; hasil ini adalah observasi 20/20 run per kondisi/beban dan tidak membuktikan probabilitas kegagalan populasi nol.", "",
              "## Audit cakupan mTLS dan batas interpretasi", "",
              "Coverage yang tersimpan adalah hitungan agregat yang dihasilkan parser regex Envoy pada saat eksperimen. Raw log Envoy tidak diarsipkan, sehingga klasifikasi setiap baris, deduplikasi request, dan perbandingan ulang parser tidak dapat dilakukan sekarang. Hitungan juga mencakup request yang terjadi sepanjang jendela observasi `--since-time`, sehingga dapat memuat request SBI berulang dan aktivitas latar belakang; angka tersebut bukan persentase dari hanya request attach UE.", "",
              "| UE | mTLS-classified | Passthrough-classified | Coverage tercatat | Audit |", "|---:|---:|---:|---:|---|"]
    for row in coverage:
        lines.append(f"| {row['concurrent_ues']} | {row['mtls_requests']} | {row['plaintext_requests']} | {row['mtls_coverage_pct']}% | {row['source']}; raw log tidak tersedia |")
    lines += ["", "Ringkasan agregat terdahulu sebesar 71,6% (898 mTLS-classified dari 1.254 request teridentifikasi) berasal dari kumpulan log yang lebih luas dan tidak memiliki jumlah UE yang dapat diatribusikan. Angka ini tidak sebanding langsung dengan titik load sweep 1/8/16/32 UE. Untuk seluruh angka coverage, raw log Envoy tidak tersedia untuk audit ulang, dan jendela hitung dapat memuat trafik selain attach; karena itu tidak ditafsirkan sebagai perubahan coverage akibat beban. Gunakan frasa **‘SBI service-mesh dengan konfigurasi mTLS permissive dan cakupan terukur oleh parser’**. Jangan menyebutnya mTLS penuh. Sebagian request diklasifikasikan Passthrough, yang konsisten dengan keterbatasan service discovery Open5GS yang memakai IP pod.", "",
              "## Grafik", "", "![Median latency attach](load_sweep_figures/latency_median.svg)", "", "![Tail latency p95](load_sweep_figures/latency_p95.svg)", "", "![Latensi prosedural](load_sweep_figures/latency_procedures.svg)", "", "![CPU aplikasi NF dan sidecar](load_sweep_figures/resource_cpu.svg)", "", "![RAM aplikasi NF dan sidecar](load_sweep_figures/resource_ram.svg)", "", "![Attach success rate](load_sweep_figures/success_rate.svg)", "",
              "## Kesimpulan untuk rumusan masalah", "", "Pada 1–32 UE dalam eksperimen on-prem ini, attach sukses pada seluruh 20 run per kondisi dan tingkat beban. Median dan tail latency mTLS dapat dibandingkan terhadap baseline pada unit run; besar overhead dan intervalnya tersedia di tabel efek. CPU/RAM dicatat sebagai snapshot per run dan telah dipisahkan antara 10 aplikasi NF, 10 sidecar Envoy, MongoDB, UPF, dan WebUI. Data mendukung penilaian empiris tentang latency serta kebutuhan resource dalam kondisi uji. Cakupan keamanan hanya dapat dilaporkan sebagai estimasi parser agregat karena raw Envoy log tidak disimpan; validasi coverage yang dapat direproduksi memerlukan pengukuran ulang dengan arsip log mentah.", "",
              "## Artefak yang dapat direproduksi", "", "- `results/load_sweep_run_level_analysis.csv`: satu baris per run, statistik latensi per run dan resource terpisah per kategori.", "- `results/load_sweep_run_level_summary_ci.csv`: estimasi dan CI 95% bootstrap per kondisi/beban.", "- `results/load_sweep_condition_effects_ci.csv`: selisih mTLS-baseline dan overhead relatif per tingkat beban.", "- `results/load_sweep_coverage_audit.csv`: hitungan coverage historis dengan status audit.", "- `results/load_sweep_figures/*.svg`: grafik vektor.", "- Analisis dibuat oleh `scripts/analyze_load_sweep.py` memakai Python standard library."]
    (ROOT/"reports"/"load_sweep_analysis.md").write_text("\n".join(lines)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
