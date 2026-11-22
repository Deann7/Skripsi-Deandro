"""Gambar 5.1 dari median dan interval bootstrap run di ringkasan.csv."""
import csv
import subprocess
from pathlib import Path

HERE=Path(__file__).resolve().parent
with (HERE/'data/ringkasan.csv').open() as f:
    values={(r['kondisi'],int(r['n_ue'])):r for r in csv.DictReader(f) if r['kampanye']=='load_sweep'}

svg=['<svg xmlns="http://www.w3.org/2000/svg" width="660" height="340" viewBox="0 0 660 340">',
     '<rect width="660" height="340" fill="white"/><g font-family="Liberation Sans" fill="#142536">']
def line(x,y,xx,yy, color='#415566', w=1, dash=''):
    svg.append(f'<line x1="{x}" y1="{y}" x2="{xx}" y2="{yy}" stroke="{color}" stroke-width="{w}" {dash}/>')
def txt(x,y,s,anchor='middle',size=15):
    svg.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}">{s}</text>')
def mark(x,y,col,square):
    shape=f'<rect x="{x-4.5}" y="{y-4.5}" width="9" height="9"' if square else f'<circle cx="{x}" cy="{y}" r="5"'
    svg.append(f'{shape} fill="white" stroke="{col}" stroke-width="2.4"/>')
y=lambda v:262-float(v)*.65
xs=[111,205,299,393,487,581]
loads=[1,2,4,8,16,32]
for tick in range(0,351,50):
    line(75,y(tick),625,y(tick),'#d8e1e7')
    txt(68,y(tick)+5,tick,'end',14)
line(75,34,75,262);line(75,262,625,262)
txt(21,20,'Latensi total attach (ms)','start',16)
for x,n in zip(xs,loads):
    txt(x,285,str(n)+('*' if n==32 else ''))
txt(350,315,'UE konkuren')
for i,(name,caption,color) in enumerate([
    ('baseline_no_mtls','Baseline', '#075782'),('sbi_mtls_permissive','Mesh SBI mTLS PERMISSIVE','#a4412a')]):
    dash='stroke-dasharray="6 4"' if i else ''
    points = [(x+(-4 if not i else 4),values[name,n]) for x,n in zip(xs,loads)]
    for (x,r),(xx,rr) in zip(points[:4],points[1:5]):
        line(x,y(r['median_ms']),xx,y(rr['median_ms']),color,2.5,dash)
    for x,r in points:
        hi,lo=y(r['ci95_atas']),y(r['ci95_bawah'])
        line(x,hi,x,lo,color,1.7);line(x-5,hi,x+5,hi,color,1.5);line(x-5,lo,x+5,lo,color,1.5)
        mark(x,y(r['median_ms']),color,bool(i))
    lx=(230,367)[i]
    line(lx,15,lx+31,15,color,2.4,dash)
    mark(lx+15,15,color,bool(i))
    txt(lx+38,20,caption,'start',15)
svg.append('</g></svg>')
path=HERE/'data/gambar_5_1.svg'
path.write_text('\n'.join(svg))
subprocess.run(['rsvg-convert','-z','3','-o',str(path.with_suffix('.png')),str(path)],check=True)
