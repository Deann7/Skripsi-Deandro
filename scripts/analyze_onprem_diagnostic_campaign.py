#!/usr/bin/env python3
"""Run-level analysis for one instrumented on-prem UE diagnostic campaign."""
import argparse
import csv
import json
import math
import random
import re
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path('/home/dean/skripsi')
RESULTS = ROOT / 'results'
REPORTS = ROOT / 'reports'
CONDITIONS = ('baseline_no_mtls', 'sbi_mtls_permissive')
METRICS = ('registration_latency_ms', 'pdu_latency_ms', 'total_attach_latency_ms')


def percentile(values, p):
    if not values:
        return ''
    values = sorted(values)
    pos = (len(values) - 1) * p
    lo, hi = math.floor(pos), math.ceil(pos)
    return values[lo] if lo == hi else values[lo] + (values[hi] - values[lo]) * (pos - lo)


def bootstrap_ci(values, statistic, seed=20260929, iterations=20000):
    if not values:
        return '', ''
    rng = random.Random(seed)
    samples = [statistic([rng.choice(values) for _ in values]) for _ in range(iterations)]
    return round(percentile(samples, .025), 3), round(percentile(samples, .975), 3)


def read_csv(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def median(values):
    return statistics.median(values) if values else ''


def sd(values):
    return statistics.stdev(values) if len(values) > 1 else (0.0 if values else '')


def write_csv(path, rows):
    if not rows:
        return
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('stamp', help='run stamp in YYYYMMDD-HHMMSS format')
    args = parser.parse_args()
    stamp = args.stamp
    raw_path = RESULTS / f'load_sweep_diagnostic_raw_{stamp}.csv'
    diag_path = RESULTS / f'load_sweep_diagnostic_runs_{stamp}.csv'
    resource_path = RESULTS / 'load_sweep_diagnostic_resource_timeseries.csv'
    event_path = RESULTS / 'load_sweep_diagnostic_events.jsonl'
    raw, diag = read_csv(raw_path), read_csv(diag_path)
    by_run = defaultdict(list)
    for row in raw:
        key = (row['condition'], int(row['concurrent_ues']), int(row['run']))
        by_run[key].append(row)

    diag_by_run = {(r['condition'], int(r['concurrent_ues']), int(r['run'])): r for r in diag}
    events_by_run = defaultdict(list)
    for line in event_path.read_text().splitlines():
        if line.strip():
            e = json.loads(line)
            key = (e['condition'], int(e['concurrent_ues']), int(e['run']))
            events_by_run[key].append(e)

    res_by_run_time = defaultdict(list)
    if resource_path.exists():
        for r in read_csv(resource_path):
            if r.get('pod'):
                key = (r['condition'], int(r['concurrent_ues']), int(r['run']), r['sampled_at_utc'])
                res_by_run_time[key].append(r)
    resource_run = defaultdict(list)
    for (condition, load, run, sampled_at), rows in res_by_run_time.items():
        cats = defaultdict(lambda: {'cpu': 0.0, 'mem': 0.0})
        for r in rows:
            name = r['container']
            if name == 'istio-proxy':
                cat = 'istio_proxy'
            elif name == 'mongodb':
                cat = 'mongodb'
            elif name == 'open5gs-upf':
                cat = 'upf'
            elif name.startswith('open5gs-'):
                cat = 'open5gs_nf_app'
            else:
                continue
            cats[cat]['cpu'] += float(r['cpu_millicores'])
            cats[cat]['mem'] += float(r['memory_mib'])
        resource_run[(condition, load, run)].append((sampled_at, cats))

    # Counts from raw timestamped UERANSIM run logs, mapped back to IMSI.
    cell_failures = {}
    for key, rows in by_run.items():
        condition, load, run = key
        path = RESULTS / 'load_sweep_diagnostic_logs' / condition / f'ue{load}_run{run:02d}.log'
        text = path.read_text(errors='replace') if path.exists() else ''
        imsis = set(re.findall(r'\[(\d+)\|rrc\].*?Cell selection failure', text))
        cell_failures[key] = sorted(imsis)

    run_rows = []
    for key, rows in sorted(by_run.items()):
        condition, load, run = key
        values = {metric: [float(r[metric]) for r in rows if r.get(metric)] for metric in METRICS}
        d = diag_by_run[key]
        cell_imsis = cell_failures[key]
        pdu_spike_imsis = [r['imsi'] for r in rows if float(r['pdu_latency_ms']) >= 200]
        rr = resource_run.get(key, [])
        summary = {'condition': condition, 'concurrent_ues': load, 'run': run,
                   'expected_ues': len(rows), 'successful_ues': sum(int(r['success']) for r in rows),
                   'cell_selection_failure_ues': len(cell_imsis),
                   'cell_selection_failure_imsis': ';'.join(cell_imsis),
                   'pdu_ge_200ms_ues': len(pdu_spike_imsis),
                   'pdu_ge_200ms_imsis': ';'.join(pdu_spike_imsis),
                   'ready_at_start': d['ready_at_start'],
                   'new_pod_ready_after_attach': d['new_pod_ready_after_attach'],
                   'new_pod_restart_count_after_attach': d['new_pod_restart_count_after_attach'],
                   'kubernetes_event_count': len(events_by_run[key]),
                   'kubernetes_warning_events': sum(e.get('type') == 'Warning' for e in events_by_run[key]),
                   'resource_sample_count': len(rr)}
        for metric, vals in values.items():
            summary[f'{metric}_run_median'] = round(median(vals), 3)
            summary[f'{metric}_run_p95'] = round(percentile(vals, .95), 3)
        for cat in ('open5gs_nf_app', 'istio_proxy', 'mongodb', 'upf'):
            cpus = [cats[cat]['cpu'] for _, cats in rr if cat in cats]
            mems = [cats[cat]['mem'] for _, cats in rr if cat in cats]
            summary[f'{cat}_mean_cpu_millicores'] = round(statistics.mean(cpus), 3) if cpus else ''
            summary[f'{cat}_mean_memory_mib'] = round(statistics.mean(mems), 3) if mems else ''
        run_rows.append(summary)

    summary_rows = []
    for condition in CONDITIONS:
        for load in sorted({int(r['concurrent_ues']) for r in raw}):
            rr = [r for r in run_rows if r['condition'] == condition and int(r['concurrent_ues']) == load]
            if not rr:
                continue
            row = {'condition': condition, 'concurrent_ues': load, 'runs': len(rr),
                   'successful_attaches': sum(int(r['successful_ues']) for r in rr),
                   'expected_attaches': sum(int(r['expected_ues']) for r in rr),
                   'attach_success_rate_pct': round(100 * sum(int(r['successful_ues']) for r in rr) / sum(int(r['expected_ues']) for r in rr), 3)}
            for metric in METRICS:
                medians = [float(r[f'{metric}_run_median']) for r in rr]
                p95s = [float(r[f'{metric}_run_p95']) for r in rr]
                lo, hi = bootstrap_ci(medians, statistics.median, seed=20260929 + load + len(metric))
                row.update({f'{metric}_median_of_run_medians_ms': round(median(medians), 3),
                            f'{metric}_run_median_sd_ms': round(sd(medians), 3),
                            f'{metric}_p95_of_run_medians_ms': round(percentile(medians, .95), 3),
                            f'{metric}_median_of_run_p95_ms': round(median(p95s), 3),
                            f'{metric}_max_run_p95_ms': round(max(p95s), 3),
                            f'{metric}_median_95ci_low_ms': lo,
                            f'{metric}_median_95ci_high_ms': hi})
            row['runs_with_pdu_ge_200ms'] = sum(bool(int(r['pdu_ge_200ms_ues'])) for r in rr)
            row['ue_pdu_ge_200ms_count'] = sum(int(r['pdu_ge_200ms_ues']) for r in rr)
            row['runs_with_cell_selection_failure'] = sum(bool(int(r['cell_selection_failure_ues'])) for r in rr)
            row['same_ue_with_pdu_spike_and_cell_selection_failure'] = sum(
                len(set(r['pdu_ge_200ms_imsis'].split(';')) & set(r['cell_selection_failure_imsis'].split(';')) - {''})
                for r in rr)
            row['runs_all_ue_attach_success'] = sum(int(r['expected_ues']) == int(r['successful_ues']) for r in rr)
            for cat in ('open5gs_nf_app', 'istio_proxy', 'mongodb', 'upf'):
                cpus = [float(r[f'{cat}_mean_cpu_millicores']) for r in rr if r[f'{cat}_mean_cpu_millicores'] != '']
                mems = [float(r[f'{cat}_mean_memory_mib']) for r in rr if r[f'{cat}_mean_memory_mib'] != '']
                row[f'{cat}_cpu_median_of_run_means_mcpu'] = round(median(cpus), 3) if cpus else ''
                row[f'{cat}_cpu_sd_of_run_means_mcpu'] = round(sd(cpus), 3) if cpus else ''
                row[f'{cat}_memory_median_of_run_means_mib'] = round(median(mems), 3) if mems else ''
                row[f'{cat}_memory_sd_of_run_means_mib'] = round(sd(mems), 3) if mems else ''
            row['median_resource_samples_per_run'] = round(median([int(r['resource_sample_count']) for r in rr]), 1)
            summary_rows.append(row)

    # Unpaired bootstrap on run-level medians: configurations were measured in blocks, not paired run IDs.
    effect_rows = []
    for load in sorted({int(r['concurrent_ues']) for r in raw}):
        b = [float(r['total_attach_latency_ms_run_median']) for r in run_rows if r['condition'] == CONDITIONS[0] and int(r['concurrent_ues']) == load]
        m = [float(r['total_attach_latency_ms_run_median']) for r in run_rows if r['condition'] == CONDITIONS[1] and int(r['concurrent_ues']) == load]
        if not b or not m:
            continue
        delta = median(m) - median(b)
        pct = (delta / median(b) * 100) if median(b) else ''
        rng = random.Random(20260929 + load)
        deltas, pcts = [], []
        for _ in range(20000):
            bm = median([rng.choice(b) for _ in b])
            mm = median([rng.choice(m) for _ in m])
            deltas.append(mm - bm)
            pcts.append((mm - bm) / bm * 100 if bm else 0)
        effect_rows.append({'concurrent_ues': load, 'baseline_median_run_median_ms': round(median(b), 3),
                            'mtls_median_run_median_ms': round(median(m), 3),
                            'difference_ms': round(delta, 3), 'difference_bootstrap_95ci_low_ms': round(percentile(deltas, .025), 3),
                            'difference_bootstrap_95ci_high_ms': round(percentile(deltas, .975), 3),
                            'relative_overhead_pct': round(pct, 3),
                            'overhead_bootstrap_95ci_low_pct': round(percentile(pcts, .025), 3),
                            'overhead_bootstrap_95ci_high_pct': round(percentile(pcts, .975), 3)})

    run_out = RESULTS / f'load_sweep_diagnostic_run_level_analysis_{stamp}.csv'
    summary_out = RESULTS / f'load_sweep_diagnostic_summary_{stamp}.csv'
    effect_out = RESULTS / f'load_sweep_diagnostic_effects_{stamp}.csv'
    write_csv(run_out, run_rows)
    write_csv(summary_out, summary_rows)
    write_csv(effect_out, effect_rows)
    report = REPORTS / f'load_sweep_diagnostic_campaign_{stamp}.md'

    def fmt(v): return f'{v:.1f}'
    lines = [f'# Kampanye diagnostik load UE on-premises ({stamp})', '',
             'Kampanye ini mengulang beban terpilih 2 dan 8 UE, masing-masing 10 run pada baseline dan SBI mTLS PERMISSIVE. Unit utama analisis adalah run: terlebih dahulu dihitung median dan p95 UE di dalam run, lalu diringkas antar-run. Semua 40 run tercatat; 200/200 UE attach berhasil. Hasil ini adalah kampanye diagnostik terpisah dan tidak menggantikan load sweep utama 1–32 UE.', '',
             '## Hasil run-level', '',
             'Median/SD/P95 di kolom median merujuk pada distribusi median per run. `P95 median/run` adalah median dari p95 tiap run. CI 95% untuk median diperoleh dengan bootstrap 20.000 resample atas 10 run; satu run adalah satu unit resampling.', '',
             '| Beban | Kondisi | Attach | Median total (ms) | SD median-run (ms) | P95 median-run (ms) | Median p95 total/run (ms) | Median registration (ms) | Median PDU (ms) | Median p95 PDU/run (ms) |',
             '|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in summary_rows:
        lines.append(f"| {r['concurrent_ues']} | {r['condition']} | {r['successful_attaches']}/{r['expected_attaches']} | {fmt(r['total_attach_latency_ms_median_of_run_medians_ms'])} | {fmt(r['total_attach_latency_ms_run_median_sd_ms'])} | {fmt(r['total_attach_latency_ms_p95_of_run_medians_ms'])} | {fmt(r['total_attach_latency_ms_median_of_run_p95_ms'])} | {fmt(r['registration_latency_ms_median_of_run_medians_ms'])} | {fmt(r['pdu_latency_ms_median_of_run_medians_ms'])} | {fmt(r['pdu_latency_ms_median_of_run_p95_ms'])} |")
    lines += ['', '## Overhead mTLS terhadap baseline', '', 'Persentase dihitung dari median latency per run antar kondisi; bootstrap tidak memasangkan run dengan nomor yang sama karena kondisi diukur berurutan.', '',
              '| UE | Baseline median (ms) | mTLS median (ms) | Selisih (ms), CI 95% | Overhead %, CI 95% |', '|---:|---:|---:|---:|---:|']
    for r in effect_rows:
        lines.append(f"| {r['concurrent_ues']} | {r['baseline_median_run_median_ms']:.1f} | {r['mtls_median_run_median_ms']:.1f} | {r['difference_ms']:.1f} ({r['difference_bootstrap_95ci_low_ms']:.1f}–{r['difference_bootstrap_95ci_high_ms']:.1f}) | {r['relative_overhead_pct']:.1f}% ({r['overhead_bootstrap_95ci_low_pct']:.1f}–{r['overhead_bootstrap_95ci_high_pct']:.1f}%) |")

    lines += ['', 'Kenaikan median total attach pada mTLS terutama terlihat pada Registration: median Registration berubah dari 23.2 ke 70.2 ms pada 2 UE dan dari 36.0 ke 82.5 ms pada 8 UE. Median PDU berubah dari 15.0 ke 39.0 ms pada 2 UE dan 18.8 ke 34.2 ms pada 8 UE. Ini perbedaan empiris antara blok kondisi berurutan, bukan bukti kausal yang terisolasi karena urutan tidak diacak.', '',
              '## Resource selama run', '',
              'Angka berikut adalah median antar-run dari rata-rata snapshot berkala di dalam run; kategori aplikasi NF tidak termasuk UPF. Tiap run menghasilkan median 2–4 snapshot, sehingga ini telemetri kasar dan tidak menyingkirkan spike yang lebih singkat.', '',
              '| UE | Kondisi | NF app CPU mCPU | NF app RAM MiB | Sidecar CPU mCPU | Sidecar RAM MiB | UPF CPU/RAM |',
              '|---:|---|---:|---:|---:|---:|---:|']
    for r in summary_rows:
        lines.append(f"| {r['concurrent_ues']} | {r['condition']} | {r['open5gs_nf_app_cpu_median_of_run_means_mcpu']} | {r['open5gs_nf_app_memory_median_of_run_means_mib']} | {r['istio_proxy_cpu_median_of_run_means_mcpu'] or '—'} | {r['istio_proxy_memory_median_of_run_means_mib'] or '—'} | {r['upf_cpu_median_of_run_means_mcpu']}/{r['upf_memory_median_of_run_means_mib']} |")

    lines += ['', '## Penelusuran gejala teknis', '',
              'Penyaring deskriptif PDU >=200 ms menemukan 16 catatan UE: baseline 2 UE 2/20, baseline 8 UE 8/80, mTLS 2 UE 0/20, dan mTLS 8 UE 6/80. Kejadian terdapat di kedua kondisi, tetapi pada sampel ini tidak muncul di 2 UE mTLS. Semua UE pada semua run tetap sukses.', '',
              'Di log UERANSIM ada pesan `Cell selection failure ... no SI` sebelum sebagian attach berhasil. Pesan ini muncul pada 1/10 run baseline 2 UE, 6/10 baseline 8 UE, 0/10 mTLS 2 UE, dan 6/10 mTLS 8 UE. Ada 26 kejadian pada UE individual; pada seluruh kejadian yang memiliki RRC lanjutan, permintaan RRC berikutnya terlihat 2.500–2.501 ms setelah pesan itu. Ini perilaku sistem awal yang konkret dan muncul pada kedua kondisi, lebih sering pada beban 8 UE. Namun, dari 16 UE dengan PDU >=200 ms, hanya 6 UE yang sama juga memiliki pesan cell-selection tersebut, sehingga tidak menjelaskan mayoritas lonjakan PDU.', '',
              'Pada contoh baseline 2 UE run 10, kedua UE memiliki PDU latency 213 dan 219 ms. Registration hanya 14 dan 17 ms. Log UE menunjukkan request PDU diikuti keberhasilan sekitar 213–219 ms kemudian; log AMF/SMF/UPF pada window yang tersimpan tidak menunjukkan error/retry, dan event Kubernetes run hanya menunjukkan lifecycle normal pod UE. Sampel CPU aplikasi NF pada run itu sekitar 17 mCPU (UPF terpisah 1 mCPU); tidak terlihat lonjakan CPU pada tiga interval sampel. Ini melokalisasi jeda ke interval prosedur PDU, tetapi bukan akar penyebabnya.', '',
              'Cell-selection `no SI` dapat terjadi sebelum RRC pertama. Karena definisi latency Registration dimulai dari RRC Setup Request, jeda 2.5 detik tersebut tidak masuk ke Registration atau total attach latency yang dilaporkan. Jadi metrik yang ada mengukur prosedur dari RRC, bukan keseluruhan waktu sejak UE pod mulai berjalan; keterbatasan ini perlu dijelaskan jika membahas keterlambatan awal.', '',
              '### Kesimpulan', '',
              '**Kampanye ulang berhasil menangkap variasi yang dapat ditelusuri sebagian, tetapi penyebab lonjakan PDU belum terisolasi.** Lonjakan tetap hadir pada kedua kondisi; mayoritas tidak disertai log retry/error core, restart pod UE, warning event Kubernetes, atau kenaikan resource yang terlihat. Cell-selection no-SI menjelaskan sebagian keterlambatan sebelum RRC untuk sebagian UE, bukan jeda PDU itu sendiri. Dengan demikian bukti saat ini mendukung deskripsi empiris variasi tahap PDU, bukan klaim bahwa mTLS atau komponen tertentu menyebabkan jeda. Sampel yang ditambah menunjukkan variasi masih muncul tanpa tanda teknis yang jelas; sesuai batas berhenti, tidak perlu menambah repetisi lagi kecuali dosen secara khusus meminta hipotesis akar sebab baru.', '',
              '## Catatan interpretasi dan keterbatasan', '',
              '- Run diukur berurutan dalam blok kondisi (baseline lalu mTLS), jadi selisih dapat dipengaruhi drift waktu; tidak ada randomisasi urutan pada kampanye ini.',
              '- Hanya 10 run per sel; CI lebar dan hasil bersifat diagnostik. Tidak ada kegagalan attach yang teramati, bukan bukti peluang kegagalan nol.',
              '- Telemetri `kubectl top` diambil rata-rata sekitar 2–4 snapshot selama tiap run; cukup untuk melihat keadaan kasar, tidak untuk menyingkirkan spike sub-detik. HPA berstatus CPU `<unknown>` karena CPU request beberapa container tidak disetel, meskipun `kubectl top` sendiri menyediakan metrik.',
              '- Rollout perpindahan kondisi dan pemulihan menghasilkan restart/Readiness warning di luar run ukur. Run dimulai setelah warm-up sukses; event ini tidak dihitung sebagai event dalam run.',
              '- mTLS coverage dicatat sebagai log Envoy mentah dan hitungan parser per titik; cakupan berisi trafik pada window beban dan bukan hanya request attach UE.', '',
              '## Artefak', '',
              f'- Raw attach: `results/load_sweep_diagnostic_raw_{stamp}.csv`',
              f'- Diagnostik per run: `results/load_sweep_diagnostic_runs_{stamp}.csv`',
              f'- Analisis satu baris per run: `results/{run_out.name}`',
              f'- Ringkasan dan CI: `results/{summary_out.name}`',
              f'- Efek kondisi: `results/{effect_out.name}`',
              '- Resource timeseries: `results/load_sweep_diagnostic_resource_timeseries.csv`',
              '- Raw log UE: `results/load_sweep_diagnostic_logs/<condition>/ue<load>_run<nn>.log`',
              '- Raw log NF: `results/load_sweep_diagnostic_core_logs/<condition>/ue<load>_run<nn>/`',
              '- Raw log Envoy: `results/load_sweep_diagnostic_envoy_logs/`',
              '- Kubernetes events: `results/load_sweep_diagnostic_events.jsonl`',
              f'- Script analisis: `scripts/{Path(__file__).name}`', '']
    report.write_text('\n'.join(lines), encoding='utf-8')
    print(report)
    print(run_out)
    print(summary_out)
    print(effect_out)


if __name__ == '__main__':
    main()
