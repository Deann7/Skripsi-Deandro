"""Perbarui bagian eksperimen pada satu LAPORAN.md dengan hasil terukur."""
import argparse
import json
from pathlib import Path

from ringkas_eksperimen import analyze

HERE=Path(__file__).resolve().parent
START='<!-- E1_E3_RESULTS_BEGIN -->'
END='<!-- E1_E3_RESULTS_END -->'

def f(x):
    return f'{float(x):.2f}'.replace('.',',') if x!='' else '—'

def render(folder):
    status=json.loads((folder/'status.json').read_text())
    has_data=(folder/'per_ue_baru.csv').exists()
    rows,contrasts=analyze(folder) if has_data else ([],[])
    target=folder.relative_to(HERE)
    md=[
        START,'### Hasil kampanye di Ubuntu','',
        'Urutan yang dirancang untuk E1 adalah **A–B–C–C–B–A**, 10 run per blok dengan 2 UE. '
        'A adalah baseline tanpa sidecar SBI. B memakai sidecar, namespace PeerAuthentication DISABLE, '
        'dan DestinationRule tls.mode DISABLE per layanan SBI. C mengembalikan PERMISSIVE. '
        'Status xDS memeriksa konfigurasi outbound layanan SBI bernama di setiap Envoy. '
        'Pemeriksaan konfigurasi tidak menyatakan semua request pada C benar-benar memakai mTLS.',
        '',
        'E2 (1 UE) dan E3 (2 UE) memakai baseline tanpa sidecar serta blok 200→20→200 ms. '
        'Capture NGAP/SCTP dimulai sebelum penggantian pod UE. Pasangan DATA→SACK diperoleh dari '
        'TSN dan ACK kumulatif pada endpoint aktual, lalu digolongkan per run. Nilai packet-level '
        'berguna untuk interpretasi mekanisme. Beberapa chunk dapat diakui oleh satu SACK. '
        'Nilai sack_ms turunan hanya diisi bila kandidat berbasis overlap waktu unik pada log UE dan capture. '
        'Pencocokan waktu tidak mendekode payload NGAP ke IMSI.',
        '',
        '| Tahap | Status |','|---|---|',
    ]
    for k in ('E1','E2','E3','restoration'):
        md.append(f"| {k} | {status.get(k,'belum dicapai')} |")
    md+=['','Latensi dihitung dari UE sukses di setiap run; satu run tanpa UE sukses tetap masuk denominator keberhasilan. '
         'Unit bootstrap adalah run dengan 10.000 resample (seed 20261122). '
         'P95 memakai nearest-rank. IK memakai pengambilan ulang run per kondisi, sehingga tidak '
         'mengukur ketidakpastian akibat urutan blok, restart antarkondisi, atau perubahan sesi.','']
    if rows:
        md+=['| Kampanye | Kondisi/blok | Run dengan latensi/total | Attach | Median total (ms) | p95 total (ms) | SD total (ms) | Median p95 PDU (ms) | PDU ≥200 ms | DATA–SACK p95 (ms) |',
             '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for r in rows:
            condition=r['blok']+(f" / {r['timer_ms']} ms" if r['timer_ms'] else '')
            md.append(f"| {r['kampanye']} | {condition} | {r['run_valid']}/{r['jumlah_run']} | {r['ue_sukses']}/{r['ue_target']} | "
                      f"{f(r['median_ms'])} | {f(r['p95_ms'])} | {f(r['sd_ms'])} | {f(r['median_p95_pdu_ms'])} | "
                      f"{r['pdu_ge_200']} | {f(r['data_sack_p95_ms'])} |")
        md+=['',
             '| Kampanye | Kontras | Selisih total (ms) | IK 95% (ms) | Overhead | IK 95% (%) |',
             '|---|---|---:|---:|---:|---:|']
        for r in contrasts:
            md.append(f"| {r['kampanye']} | {r['perlakuan']} − {r['pembanding']} | {f(r['selisih_ms'])} | "
                      f"{f(r['ci95_selisih_bawah'])} sampai {f(r['ci95_selisih_atas'])} | {f(r['overhead_persen'])}% | "
                      f"{f(r['ci95_overhead_bawah'])} sampai {f(r['ci95_overhead_atas'])} |")
        paths=('per_ue_baru.csv','per_run_baru.csv','ringkasan_per_blok.csv','ringkasan_baru.csv',
               'kontras_baru.csv','resource_per_run.csv','gnb_ip_per_run.csv','data_sack_per_packet.csv',
               'spike_timeline_baru.csv','per_ue_dengan_korelasi.csv','initial.json','final.json')
        links=', '.join(f'[{name}]({target}/{name})' for name in paths if (folder/name).exists())
        md+=['',f'Artefak pengukuran: {links}.','']
    md+=[END]
    return '\n'.join(md)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('folder',type=Path)
    args=ap.parse_args()
    fragment=render(args.folder.resolve())
    path=HERE/'LAPORAN.md'
    report=path.read_text()
    if START in report:
        begin=report.index(START)
        end=report.index(END)+len(END)
        report=report[:begin]+fragment+report[end:]
    else:
        marker='### Interpretasi eksperimen tambahan' if '### Interpretasi eksperimen tambahan' in report else '## B · Rekap perubahan yang disarankan per bagian'
        report=report.replace(marker,fragment+'\n\n'+marker,1)
    import re
    status=json.loads((args.folder/'status.json').read_text())
    for key in ('E1','E2','E3'):
        if key in status:
            result='Selesai' if status[key]=='completed' else 'Lihat status dan bukti di bawah'
            report=re.sub(rf'(?m)^\| {key} \| [^|]+ \|',f'| {key} | {result} |',report,count=1)
    path.write_text(report)
