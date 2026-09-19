#!/usr/bin/env python3
"""Assembly skripsi UI (format monograf) dari template resmi -> docx, isi s/d Bab 2."""
import re
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

NAMA = "Deandro"
NPM = "2306213174"
PRODI = "Teknik Komputer"
FAKULTAS = "Teknik"
PEMBIMBING = "Dr. Ruki Harwahyu"
JUDUL = ("TRADE-OFF KINERJA DAN KEAMANAN ZERO TRUST BERBASIS MUTUAL TLS "
         "PADA 5G CORE SERVICE-BASED ARCHITECTURE: STUDI KOMPARATIF AZURE "
         "KUBERNETES SERVICE (AKS) DAN KUBERNETES ON-PREMISES")
JUDUL_TITLECASE = ("Trade-Off Kinerja dan Keamanan Zero Trust Berbasis Mutual TLS pada "
                    "5G Core Service-Based Architecture: Studi Komparatif Azure Kubernetes "
                    "Service (AKS) dan Kubernetes On-Premises")
BULAN_TAHUN = "Agustus 2026"

doc = Document()

# ---------- Style dasar ----------
normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(12)
rpr = normal.element.get_or_add_rPr()
rfonts = rpr.find(qn("w:rFonts"))
if rfonts is None:
    rfonts = OxmlElement("w:rFonts")
    rpr.append(rfonts)
rfonts.set(qn("w:eastAsia"), "Times New Roman")
pf = normal.paragraph_format
pf.line_spacing = 1.5
pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
pf.space_after = Pt(0)

for i in range(1, 4):
    hname = f"Heading {i}"
    if hname in [s.name for s in doc.styles]:
        h = doc.styles[hname]
        h.font.name = "Times New Roman"
        h.font.color.rgb = RGBColor(0, 0, 0)
        h.font.bold = True
        h.font.size = Pt(12)
        h.paragraph_format.space_before = Pt(12)
        h.paragraph_format.space_after = Pt(6)
        h.paragraph_format.line_spacing = 1.5

sec0 = doc.sections[0]
sec0.page_height = Cm(29.7)
sec0.page_width = Cm(21.5)
sec0.top_margin = Cm(3)
sec0.bottom_margin = Cm(3)
sec0.left_margin = Cm(3)
sec0.right_margin = Cm(3)
sec0.header_distance = Cm(1.5)
sec0.footer_distance = Cm(1.5)


def set_page_number_format(section, fmt):
    sectPr = section._sectPr
    pgNumType = sectPr.find(qn("w:pgNumType"))
    if pgNumType is None:
        pgNumType = OxmlElement("w:pgNumType")
        sectPr.append(pgNumType)
    pgNumType.set(qn("w:fmt"), fmt)
    pgNumType.set(qn("w:start"), "1")


def add_field(paragraph, field_code):
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = field_code
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(fld_end)


def add_centered_pagenum_footer(section):
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.text = ""
    add_field(p, "PAGE")


def add_ui_footer(section):
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = p.add_run("Universitas Indonesia")
    run.font.name = "Arial"
    run.font.size = Pt(10)
    run.font.bold = True


def add_topcorner_pagenum_header(section):
    # angka latin di kanan atas: pakai header, bukan footer
    header = section.header
    header.is_linked_to_previous = False
    p = header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    add_field(p, "PAGE")


def para(text="", size=12, bold=False, italic=False, align=None, spacing_single=False, space_after=0, font="Times New Roman"):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    if spacing_single:
        p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_after = Pt(space_after)
    if text:
        r = p.add_run(text)
        r.font.name = font
        r.font.size = Pt(size)
        r.bold = bold
        r.italic = italic
    return p


def blank(n=1):
    for _ in range(n):
        para()


# ============================================================
# 1. HALAMAN SAMPUL
# ============================================================
para("UNIVERSITAS INDONESIA", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
blank(6)
para(JUDUL_TITLECASE, size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
blank(4)
para("SKRIPSI", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
blank(4)
para(NAMA, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
para(NPM, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
blank(4)
para(f"FAKULTAS {FAKULTAS.upper()}", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
para(f"PROGRAM STUDI {PRODI.upper()}", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
para("DEPOK", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
para(BULAN_TAHUN.upper(), size=12, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
doc.add_page_break()

# ============================================================
# 2. HALAMAN JUDUL
# ============================================================
para("UNIVERSITAS INDONESIA", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
blank(6)
para(JUDUL_TITLECASE, size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
blank(3)
para("SKRIPSI", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
para("Diajukan sebagai salah satu syarat memperoleh gelar Sarjana Teknik",
     size=12, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
blank(4)
para(NAMA, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
para(NPM, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
blank(4)
para(f"FAKULTAS {FAKULTAS.upper()}", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
para(f"PROGRAM STUDI {PRODI.upper()}", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
para("DEPOK", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
para(BULAN_TAHUN.upper(), size=12, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
doc.add_page_break()

# ============================================================
# 3. HALAMAN PERNYATAAN ORISINALITAS  (spasi ganda, center)
# ============================================================
p = para("HALAMAN PERNYATAAN ORISINALITAS", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
p.paragraph_format.line_spacing = 2.0
blank(2)
p = para("Skripsi ini adalah hasil karya saya sendiri, dan semua sumber baik yang dikutip "
          "maupun dirujuk telah saya nyatakan dengan benar.", align=WD_ALIGN_PARAGRAPH.CENTER)
p.paragraph_format.line_spacing = 2.0
blank(3)
for label, val in [("Nama", NAMA), ("NPM", NPM)]:
    p = para(f"{label}\t\t: {val}", align=WD_ALIGN_PARAGRAPH.CENTER)
    p.paragraph_format.line_spacing = 2.0
blank(2)
p = para("Tanda Tangan\t: .......................................", align=WD_ALIGN_PARAGRAPH.CENTER)
p.paragraph_format.line_spacing = 2.0
p = para("Tanggal\t\t: .......................................", align=WD_ALIGN_PARAGRAPH.CENTER)
p.paragraph_format.line_spacing = 2.0
doc.add_page_break()

# ============================================================
# 4. HALAMAN PERNYATAAN PENGGUNAAN KECERDASAN ARTIFISIAL
# ============================================================
p = para("HALAMAN PERNYATAAN PENGGUNAAN KECERDASAN ARTIFISIAL", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
p.paragraph_format.line_spacing = 2.0
blank(2)
ai_text = (
    "Saya menyatakan bahwa dalam penyusunan Tugas Akhir ini, saya menggunakan teknologi "
    "Kecerdasan Artifisial dengan platform Claude (Claude Code, Anthropic) untuk tujuan: "
    "(1) bantuan penyusunan dan debugging konfigurasi infrastruktur eksperimen "
    "(Kubernetes/k3s, Helm, Istio, Open5GS, UERANSIM), (2) bantuan analisis statistik data "
    "hasil pengukuran, (3) bantuan penyusunan draf naskah dan pemeriksaan tata bahasa, serta "
    "(4) verifikasi kesesuaian format terhadap pedoman penulisan Tugas Akhir Universitas "
    "Indonesia. Seluruh data eksperimen merupakan hasil pengukuran nyata pada infrastruktur "
    "yang saya bangun dan jalankan sendiri. Saya bertanggung jawab penuh atas keakuratan, "
    "orisinalitas, dan integritas seluruh isi Tugas Akhir ini, termasuk telah membaca, "
    "memverifikasi, dan dapat mempertanggungjawabkan setiap bagian yang disusun dengan "
    "bantuan Kecerdasan Artifisial tersebut."
)
p = para(ai_text, align=WD_ALIGN_PARAGRAPH.CENTER)
p.paragraph_format.line_spacing = 2.0
blank(2)
for label, val in [("Nama", NAMA), ("NPM", NPM), ("Tanda Tangan", "......................................."),
                    ("Tanggal", ".......................................")]:
    p = para(f"{label}\t\t: {val}", align=WD_ALIGN_PARAGRAPH.CENTER)
    p.paragraph_format.line_spacing = 2.0
doc.add_page_break()

# ============================================================
# 5. HALAMAN PENGESAHAN (spasi tunggal)
# ============================================================
para("HALAMAN PENGESAHAN", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
blank(2)
para("Skripsi ini diajukan oleh:", spacing_single=True)
for label, val in [("Nama", NAMA), ("NPM", NPM), ("Program Studi", PRODI),
                    ("Judul Skripsi", JUDUL_TITLECASE)]:
    para(f"{label}\t\t: {val}", spacing_single=True)
blank(2)
para("Telah berhasil dipertahankan di hadapan Dewan Penguji dan diterima sebagai bagian "
     f"persyaratan yang diperlukan untuk memperoleh gelar Sarjana Teknik pada Program Studi "
     f"{PRODI}, Fakultas {FAKULTAS}, Universitas Indonesia.", spacing_single=True)
blank(2)
para("DEWAN PENGUJI", bold=True, spacing_single=True)
blank(1)
para(f"Pembimbing\t: {PEMBIMBING}\t\t(.......................)", spacing_single=True)
para("Penguji\t\t: .......................................\t(.......................)", spacing_single=True)
para("Penguji\t\t: .......................................\t(.......................)", spacing_single=True)
blank(2)
para("Ditetapkan di\t: Depok", spacing_single=True)
para(f"Tanggal\t\t: {BULAN_TAHUN}", spacing_single=True)
doc.add_page_break()

# ============================================================
# 6. KATA PENGANTAR
# ============================================================
para("KATA PENGANTAR", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
blank(2)
para(
    "Puji syukur saya panjatkan atas selesainya penyusunan Skripsi ini. Penulisan Skripsi ini "
    "dilakukan dalam rangka memenuhi salah satu syarat untuk mencapai gelar Sarjana Teknik "
    f"pada Program Studi {PRODI}, Fakultas {FAKULTAS}, Universitas Indonesia. Saya menyadari "
    "bahwa tanpa bantuan dan bimbingan dari berbagai pihak, sangat sulit bagi saya untuk "
    "menyelesaikan Skripsi ini."
)
para(f"Saya mengucapkan terima kasih kepada {PEMBIMBING} selaku dosen pembimbing yang telah "
     "menyediakan waktu, tenaga, dan pikiran untuk mengarahkan saya dalam penyusunan Skripsi "
     "ini, termasuk masukan kritis mengenai urgensi penelitian dan perumusan hipotesis "
     "eksperimen yang menjadi dasar Bab 1 karya ini.")
para("Akhir kata, saya berharap Tuhan Yang Maha Esa berkenan membalas segala kebaikan semua "
     "pihak yang telah membantu. Semoga Skripsi ini membawa manfaat bagi pengembangan ilmu.")
blank(2)
para(f"Depok, {BULAN_TAHUN}", align=WD_ALIGN_PARAGRAPH.RIGHT)
blank(3)
para(NAMA, align=WD_ALIGN_PARAGRAPH.RIGHT)
doc.add_page_break()

# ============================================================
# 7. HALAMAN PERNYATAAN PERSETUJUAN PUBLIKASI
# ============================================================
para("HALAMAN PERNYATAAN PERSETUJUAN PUBLIKASI TUGAS AKHIR", size=12, bold=True,
     align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
para("UNTUK KEPENTINGAN AKADEMIS", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
blank(2)
para("Sebagai sivitas akademik Universitas Indonesia, saya yang bertanda tangan di bawah ini:")
for label, val in [("Nama", NAMA), ("NPM", NPM), ("Program Studi", PRODI),
                    ("Fakultas", FAKULTAS), ("Jenis karya", "Skripsi")]:
    para(f"{label}\t\t: {val}")
para(
    "demi pengembangan ilmu pengetahuan, menyetujui untuk memberikan kepada Universitas "
    "Indonesia Hak Bebas Royalti Noneksklusif (Non-exclusive Royalty-Free Right) atas karya "
    f"ilmiah saya yang berjudul: “{JUDUL_TITLECASE}” beserta perangkat yang ada "
    "(jika diperlukan). Dengan Hak Bebas Royalti Noneksklusif ini Universitas Indonesia "
    "berhak menyimpan, mengalihmedia/formatkan, mengelola dalam bentuk pangkalan data "
    "(database), merawat, dan memublikasikan tugas akhir saya selama tetap mencantumkan "
    "nama saya sebagai penulis/pencipta dan sebagai pemilik Hak Cipta."
)
blank(2)
para(f"Dibuat di: Depok", align=WD_ALIGN_PARAGRAPH.RIGHT, spacing_single=True)
para(f"Pada tanggal: {BULAN_TAHUN}", align=WD_ALIGN_PARAGRAPH.RIGHT, spacing_single=True)
blank(3)
para(f"({NAMA})", align=WD_ALIGN_PARAGRAPH.RIGHT, spacing_single=True)

# akhir front matter, tutup section 1 (romawi kecil, center bottom, TANPA footer UI)
set_page_number_format(sec0, "lowerRoman")
add_centered_pagenum_footer(sec0)

# ============================================================
# SECTION 2 mulai dari ABSTRAK -- footer "Universitas Indonesia" + angka arab
# ============================================================
new_sec = doc.add_section(WD_SECTION.NEW_PAGE)
new_sec.top_margin = Cm(3); new_sec.bottom_margin = Cm(3)
new_sec.left_margin = Cm(3); new_sec.right_margin = Cm(3)
set_page_number_format(new_sec, "decimal")
add_ui_footer(new_sec)
add_topcorner_pagenum_header(new_sec)  # nomor halaman arab, pojok kanan atas

# ---------- ABSTRAK (ID) ----------
para(NAMA, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
para(f"Program Studi {PRODI}, Fakultas {FAKULTAS}, Universitas Indonesia", align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
blank(1)
para(JUDUL_TITLECASE, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
blank(1)
para("ABSTRAK", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)

abstrak_id = (
    "Arsitektur 5G Core generasi terbaru mengadopsi Service-Based Architecture (SBA), yang "
    "menghubungkan seluruh Network Function melalui antarmuka HTTP/2 (SBI). Struktur ini pada "
    "dasarnya kompatibel dengan prinsip Zero Trust berbasis mutual TLS (mTLS), sebagaimana "
    "lazim diterapkan melalui service mesh seperti Istio. Meski demikian, seberapa besar "
    "overhead performa yang ditimbulkan oleh penerapan mTLS ini masih jarang diukur secara "
    "empiris, terlebih pada perbandingan antara platform Kubernetes on-premises dan layanan "
    "cloud terkelola seperti Azure Kubernetes Service (AKS). Penelitian ini mengukur overhead "
    "performa mTLS pada 5G Core SBA yang dibangun menggunakan Open5GS dan UERANSIM, dengan "
    "waktu UE Registration dan PDU Session Establishment sebagai metrik utama, membandingkan "
    "kondisi tanpa Zero Trust dengan kondisi setelah penerapan Istio mTLS, pada dua platform: "
    "Kubernetes on-premises (k3s bare-metal) dan Azure Kubernetes Service (AKS). Hasil pada "
    "on-premises menunjukkan bahwa penerapan Istio mTLS mode PERMISSIVE meningkatkan rata-rata "
    "waktu attach total hingga 193,8%, sementara pada AKS overhead yang terukur adalah 195,1% "
    "— hampir identik meski kedua platform berbeda karakteristik infrastruktur — dan kedua "
    "peningkatan ini terbukti signifikan secara statistik melalui uji Mann-Whitney U (p "
    "mendekati 0, dengan ukuran efek maksimum). Penelitian ini juga menemukan keterbatasan "
    "struktural pada mekanisme service discovery Open5GS, yang mengandalkan pod IP secara "
    "langsung dan ternyata tidak sepenuhnya kompatibel dengan mode mTLS STRICT pada Istio, "
    "gagal secara identik pada kedua platform — temuan yang belum banyak didokumentasikan pada "
    "literatur sejenis. Throughput data-plane terbukti tidak terdampak signifikan oleh mTLS "
    "pada kedua platform, mengonfirmasi bahwa overhead yang terukur murni bersumber dari "
    "control plane. Secara keseluruhan, penelitian ini memperluas metodologi pengukuran "
    "overhead Zero Trust pada 5G Core yang sebelumnya divalidasi oleh Kulkarni dan Fahmy (2024, "
    "2025), dengan menambahkan dimensi perbandingan lintas platform yang belum ditemukan "
    "diteliti secara bersamaan dalam literatur yang ditelaah."
)
para(abstrak_id, spacing_single=True)
blank(1)
p = para(spacing_single=True)
r = p.add_run("Kata kunci: ")
r.bold = True
r.font.size = Pt(12)
r.font.name = "Times New Roman"
r2 = p.add_run("5G Core, Zero Trust Architecture, mutual TLS, Istio, service mesh, Azure Kubernetes Service, Kubernetes on-premises")
r2.italic = True
r2.font.size = Pt(12)
r2.font.name = "Times New Roman"
doc.add_page_break()

# ---------- ABSTRACT (EN) ----------
para(NAMA, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
para(f"Study Program of {PRODI}, Faculty of {FAKULTAS}, Universitas Indonesia", align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
blank(1)
para(JUDUL_TITLECASE, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
blank(1)
para("ABSTRACT", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)

abstract_en = (
    "The latest generation of 5G Core architecture adopts a Service-Based Architecture (SBA), "
    "in which every Network Function communicates through an HTTP/2 interface (SBI). This "
    "design is inherently compatible with Zero Trust principles built on mutual TLS (mTLS), "
    "commonly enforced through a service mesh such as Istio. Yet the actual performance cost "
    "of introducing mTLS into this environment remains largely unmeasured empirically, "
    "particularly when comparing an on-premises Kubernetes deployment against a managed cloud "
    "offering such as Azure Kubernetes Service (AKS). This study measures the performance "
    "overhead of mTLS on a 5G Core SBA built with Open5GS and UERANSIM, using UE Registration "
    "time and PDU Session Establishment time as the primary metrics, comparing conditions "
    "without Zero Trust to conditions under Istio mTLS, on two platforms: on-premises "
    "Kubernetes (bare-metal k3s) and Azure Kubernetes Service (AKS). Results on the on-premises "
    "platform show that enabling Istio mTLS in PERMISSIVE mode raised the mean total attach "
    "time by 193.8%, while the overhead measured on AKS was 195.1% — nearly identical despite "
    "the two platforms' differing infrastructure characteristics — and both increases were "
    "confirmed statistically significant through the Mann-Whitney U test (p approaching 0, "
    "with a maximum effect size). The study further uncovers a structural limitation in "
    "Open5GS's service discovery mechanism, which relies directly on pod IP addresses and is "
    "consequently incompatible with Istio's STRICT mTLS mode, failing identically on both "
    "platforms — a finding not widely documented in the related literature. Data-plane "
    "throughput was confirmed unaffected by mTLS on both platforms, confirming that the "
    "measured overhead is purely a control-plane cost. Taken together, this research extends "
    "the Zero Trust overhead measurement methodology previously validated by Kulkarni and "
    "Fahmy (2024, 2025) by adding a cross-platform comparison dimension not yet jointly "
    "explored in the literature reviewed."
)
para(abstract_en, spacing_single=True)
blank(1)
p = para(spacing_single=True)
r = p.add_run("Keywords: ")
r.bold = True
r.font.size = Pt(12)
r.font.name = "Times New Roman"
r2 = p.add_run("5G Core, Zero Trust Architecture, mutual TLS, Istio, service mesh, Azure Kubernetes Service, on-premises Kubernetes")
r2.italic = True
r2.font.size = Pt(12)
r2.font.name = "Times New Roman"
doc.add_page_break()

# ---------- DAFTAR ISI (field TOC) ----------
para("DAFTAR ISI", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, spacing_single=True)
blank(1)
p = doc.add_paragraph()
add_field(p, 'TOC \\o "1-3" \\h \\z \\u')
note = para("(Klik kanan, lalu “Update Field” di Word untuk memuat Daftar Isi setelah dokumen lengkap.)",
            italic=True, spacing_single=True)
# tidak perlu page_break manual di sini -- add_bab_title() di bawah sudah menyisipkannya
# sebelum "BAB 1 PENDAHULUAN"

print("Front matter selesai, siap isi Bab 1 & Bab 2.")

# ============================================================
# PARSER MARKDOWN SEDERHANA -> DOCX (khusus format bab1/bab2 kita)
# ============================================================

INLINE_RE = re.compile(r"(\*\*.+?\*\*|\*.+?\*|`.+?`)")


def add_inline_runs(p, text, base_italic=False, base_bold=False, base_size=12):
    """Pecah text jadi run-run docx, tangani **bold**, *italic*, `code` (termasuk bersarang)."""
    for chunk in INLINE_RE.split(text):
        if not chunk:
            continue
        if chunk.startswith("**") and chunk.endswith("**"):
            add_inline_runs(p, chunk[2:-2], base_italic=base_italic, base_bold=True, base_size=base_size)
            continue
        elif chunk.startswith("*") and chunk.endswith("*") and not chunk.startswith("**"):
            add_inline_runs(p, chunk[1:-1], base_italic=True, base_bold=base_bold, base_size=base_size)
            continue
        elif chunk.startswith("`") and chunk.endswith("`"):
            r = p.add_run(chunk[1:-1])
            r.font.name = "Courier New"
            r.bold = base_bold
            r.italic = base_italic
        else:
            r = p.add_run(chunk)
            r.italic = base_italic
            r.bold = base_bold
        r.font.size = Pt(base_size)
        if not r.font.name or r.font.name != "Courier New":
            r.font.name = "Times New Roman"


def add_body_paragraph(text, italic=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_after = Pt(6)
    add_inline_runs(p, text, base_italic=italic)
    return p


def add_bab_title(bab_text):
    doc.add_page_break()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.0
    r = p.add_run(bab_text.upper())
    r.bold = True
    r.font.size = Pt(12)
    r.font.name = "Times New Roman"
    blank(1)


def add_subbab(text, level=1):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.5
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(12)
    r.font.name = "Times New Roman"


def add_list_item(text, ordered=True, num=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.left_indent = Cm(0.75)
    prefix = f"{num}. " if ordered else "-  "
    r = p.add_run(prefix)
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
    add_inline_runs(p, text)


def add_table_from_md(rows):
    """rows: list of list-of-cell-strings, rows[0] = header."""
    if not rows:
        return
    ncols = len(rows[0])
    t = doc.add_table(rows=len(rows), cols=ncols)
    t.style = "Table Grid"
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            c = t.cell(i, j)
            c.text = ""
            p = c.paragraphs[0]
            p.paragraph_format.line_spacing = 1.0
            add_inline_runs(p, cell.strip(), base_size=11)
            for run in p.runs:
                if i == 0:
                    run.bold = True
    blank(1)


IMG_RE = re.compile(r"^!\[(.*?)\]\((.*?)\)$")


def add_image(alt_text, rel_path, base_dir):
    import os
    img_path = os.path.join(base_dir, rel_path)
    if not os.path.exists(img_path):
        add_body_paragraph(f"[GAMBAR TIDAK DITEMUKAN: {rel_path}]", italic=True)
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    run.add_picture(img_path, width=Cm(15))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.line_spacing = 1.0
    cap.paragraph_format.space_after = Pt(12)
    r = cap.add_run(alt_text)
    r.italic = True
    r.font.size = Pt(11)
    r.font.name = "Times New Roman"


def render_markdown_file(path, skip_h1=True):
    import os
    base_dir = os.path.dirname(os.path.abspath(path))
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    i = 0
    n = len(lines)
    first_h1_done = False
    while i < n:
        line = lines[i]
        stripped = line.strip()

        if stripped == "":
            i += 1
            continue

        m_img = IMG_RE.match(stripped)
        if m_img:
            add_image(m_img.group(1), m_img.group(2), base_dir)
            i += 1
            continue

        if stripped == "---":
            i += 1
            continue

        if stripped.startswith("# "):
            title = stripped[2:].strip()
            add_bab_title(title)
            first_h1_done = True
            i += 1
            continue

        if stripped.startswith("### "):
            add_subbab(stripped[4:].strip(), level=2)
            i += 1
            continue

        if stripped.startswith("## "):
            add_subbab(stripped[3:].strip(), level=1)
            i += 1
            continue

        # Tabel markdown
        if stripped.startswith("|"):
            table_lines = []
            while i < n and lines[i].strip().startswith("|"):
                table_lines.append(lines[i].strip())
                i += 1
            rows = []
            for tl in table_lines:
                if re.match(r"^\|[\s:\-|]+\|$", tl):
                    continue
                cells = [c.strip() for c in tl.strip("|").split("|")]
                rows.append(cells)
            add_table_from_md(rows)
            continue

        # List bernomor "1. text" (bisa multi-line lanjutan diabaikan sebagai paragraf baru)
        m = re.match(r"^(\d+)\.\s+(.*)$", stripped)
        if m:
            add_list_item(m.group(2), ordered=True, num=m.group(1))
            i += 1
            continue

        # Bullet "- text"
        if stripped.startswith("- "):
            add_list_item(stripped[2:], ordered=False)
            i += 1
            continue

        # Paragraf biasa (termasuk *italic note* penuh satu baris -> italic)
        is_full_italic = stripped.startswith("*") and stripped.endswith("*") and not stripped.startswith("**")
        text = stripped[1:-1] if is_full_italic else stripped
        add_body_paragraph(text, italic=is_full_italic)
        i += 1


render_markdown_file("/home/dean/skripsi/naskah/bab1-pendahuluan.md")
render_markdown_file("/home/dean/skripsi/naskah/bab2-tinjauan-pustaka.md")
render_markdown_file("/home/dean/skripsi/naskah/bab3-metodologi.md")
render_markdown_file("/home/dean/skripsi/naskah/bab4-eksperimen-analisis.md")
render_markdown_file("/home/dean/skripsi/naskah/bab5-penutup.md")


def render_daftar_pustaka(path):
    """Render khusus: judul center-bold (bukan format BAB), tiap baris [N] = paragraf
    gantung (hanging indent), tanpa justify (rata kiri saja, konvensi daftar referensi)."""
    doc.add_page_break()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("DAFTAR PUSTAKA")
    r.bold = True
    r.font.size = Pt(12)
    r.font.name = "Times New Roman"
    blank(1)

    with open(path, encoding="utf-8") as f:
        lines = [l.strip() for l in f.read().split("\n")]

    for line in lines:
        if not line or line.startswith("#") or line.startswith("*"):
            continue
        if re.match(r"^\[\d+\]", line):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.line_spacing = 1.5
            p.paragraph_format.space_after = Pt(10)
            p.paragraph_format.left_indent = Cm(1.0)
            p.paragraph_format.first_line_indent = Cm(-1.0)
            add_inline_runs(p, line)


render_daftar_pustaka("/home/dean/skripsi/naskah/daftar-pustaka.md")

doc.save("/home/dean/skripsi/naskah/skripsi_draft.docx")
print("Selesai: skripsi_draft.docx tersimpan.")
