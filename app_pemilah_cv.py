import hashlib
import html
import io
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

import altair as alt
import docx
import pandas as pd
import streamlit as st
from groq import Groq
from pypdf import PdfReader

# ==================== KONFIGURASI HALAMAN ====================
st.set_page_config(page_title="Pemilah CV", page_icon="📑", layout="wide")

MODELS_TO_TRY = [
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
    "qwen/qwen3-32b",
    "llama-3.3-70b-versatile",
]
MAX_CV_CHARS = 9000
MAX_WORKERS = 3
INK = "#14213D"
TEAL = "#0B6E69"

# ==================== STYLE ====================
# Header, menu, footer & logo Streamlit disembunyikan + watermark pengembang.
APP_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,800&family=Plus+Jakarta+Sans:wght@400;500;600&display=swap');

#MainMenu, footer, header,
[data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"], [data-testid="stAppDeployButton"],
.stDeployButton, .viewerBadge_container__r5tak, [class*="viewerBadge"],
a[href*="github.com"][target="_blank"][class*="StyledGithub"] { display: none !important; visibility: hidden !important; }

:root { --ink: #14213D; --teal: #0B6E69; --paper: #F5F7FA; --line: #D9E0E8; --muted: #4A5568; }

html, body, [class*="css"], .stApp { font-family: 'Plus Jakarta Sans', system-ui, sans-serif; color: var(--ink); }
.stApp { background: var(--paper); }
.block-container { padding-top: 2.2rem; padding-bottom: 5rem; max-width: 1180px; }

h1, h2, h3, .brand { font-family: 'Bricolage Grotesque', 'Plus Jakarta Sans', sans-serif !important; color: var(--ink); letter-spacing: -0.01em; }
h2, h3 { font-weight: 800 !important; }

.hero h1 { font-size: clamp(2rem, 5vw, 3.1rem); font-weight: 800; margin: 0 0 .35rem 0; line-height: 1.05; }
.hero p { color: var(--muted); font-size: 1.05rem; max-width: 62ch; line-height: 1.55; margin: 0 0 1.6rem 0; }

/* Panel input */
[data-testid="stFileUploader"] section { background: #fff; border: 1.5px dashed #9FB0C3; border-radius: 12px; padding: 1.1rem; }
[data-testid="stFileUploader"] section:hover { border-color: var(--teal); }
.stTextInput input, .stTextArea textarea { background: #fff !important; border-radius: 10px !important; }
label, .stMarkdown p { line-height: 1.5; }

/* Tombol */
.stButton > button, .stDownloadButton > button {
  min-height: 44px; border-radius: 10px; font-weight: 600; cursor: pointer;
  transition: background-color .18s ease, border-color .18s ease, transform .18s ease;
}
.stButton > button[kind="primary"] { background: var(--ink); border: 1px solid var(--ink); color: #fff; }
.stButton > button[kind="primary"]:hover { background: #22345c; border-color: #22345c; }
.stButton > button:focus-visible, .stDownloadButton > button:focus-visible,
a:focus-visible, input:focus-visible, textarea:focus-visible { outline: 3px solid #FFC400 !important; outline-offset: 2px; }

/* KPI */
[data-testid="stMetric"] { background: #fff; border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px; }
[data-testid="stMetricLabel"] p { color: var(--muted); font-size: .85rem; }
[data-testid="stMetricValue"] { font-family: 'Bricolage Grotesque', sans-serif; font-weight: 800; }

/* Tab */
.stTabs [data-baseweb="tab"] { min-height: 44px; font-weight: 600; }

/* Kartu kandidat */
.cand { display: grid; grid-template-columns: 112px 1fr; gap: 18px; background: #fff; border: 1px solid var(--line);
  border-radius: 14px; padding: 18px 20px; margin-bottom: 12px; }
.cand-score { text-align: left; }
.rank { font-size: .8rem; color: var(--muted); font-weight: 600; margin-bottom: 4px; }
.score { display: inline-block; font-family: 'Bricolage Grotesque', sans-serif; font-weight: 800; font-size: 2.5rem; line-height: 1.05;
  padding: 0 8px; margin-left: -8px; border-radius: 3px; }
.score.hi { background: linear-gradient(transparent 38%, #FFE066 38%); }
.score.mid { background: linear-gradient(transparent 38%, #CFE0F1 38%); }
.score.lo { background: linear-gradient(transparent 38%, #F6D3CB 38%); }
.verdict { font-size: .8rem; font-weight: 600; margin-top: 6px; color: var(--ink); }
.cand h3 { margin: 0 0 2px 0; font-size: 1.2rem; }
.cand .role { color: var(--muted); font-size: .92rem; margin-bottom: 8px; }
.cand .sum { font-size: .95rem; line-height: 1.55; margin: 0 0 10px 0; max-width: 78ch; }
.cand dl { display: grid; grid-template-columns: max-content 1fr; gap: 3px 14px; margin: 0 0 10px 0; font-size: .88rem; }
.cand dt { color: var(--muted); }
.cand dd { margin: 0; word-break: break-word; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; }
.chip { background: #EEF2F7; border-radius: 999px; padding: 3px 11px; font-size: .8rem; }
.contact { display: flex; flex-wrap: wrap; gap: 8px; }
.contact a { display: inline-flex; align-items: center; min-height: 40px; padding: 0 14px; border-radius: 9px; border: 1px solid var(--line);
  color: var(--ink) !important; text-decoration: none; font-size: .88rem; font-weight: 600; background: #fff; cursor: pointer;
  transition: background-color .18s ease, border-color .18s ease; }
.contact a:hover { border-color: var(--teal); background: #F0F8F7; }
.contact a.wa { background: var(--teal); border-color: var(--teal); color: #fff !important; }
.contact a.wa:hover { background: #095a56; }

.note { background: #fff; border: 1px solid var(--line); border-left: 4px solid #FFC400; border-radius: 10px; padding: 12px 16px; font-size: .92rem; }
.howto { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; margin-top: 8px; }
.howto div { background: #fff; border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px; font-size: .92rem; line-height: 1.5; }
.howto b { display: block; font-family: 'Bricolage Grotesque', sans-serif; font-size: 1.02rem; margin-bottom: 2px; }

.watermark { position: fixed; right: 14px; bottom: 10px; z-index: 999; font-size: .78rem; color: #3B4658;
  background: rgba(255,255,255,.92); border: 1px solid var(--line); padding: 4px 11px; border-radius: 999px; }

@media (max-width: 640px) {
  .cand { grid-template-columns: 1fr; gap: 8px; padding: 16px; }
  .score { font-size: 2.1rem; }
  .watermark { left: 50%; right: auto; transform: translateX(-50%); }
}
@media (prefers-reduced-motion: reduce) { * { transition: none !important; animation: none !important; } }
</style>
<div class="watermark">Developed by iqbalmantam</div>
"""
st.markdown(APP_CSS, unsafe_allow_html=True)

# ==================== PENGATURAN GROQ AI ====================
try:
    client = Groq(api_key=st.secrets["GROQ_API_KEY"])
except Exception:
    st.error("GROQ_API_KEY belum diatur. Tambahkan di Streamlit Cloud: Settings → Secrets, lalu muat ulang halaman.")
    st.stop()


# ==================== FUNGSI EKSTRAKSI TEKS ====================
def extract_text_from_pdf(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = []
        for page in reader.pages:
            t = page.extract_text() or ""
            if t.strip():
                pages.append(t)
        return "\n".join(pages)
    except Exception:
        return ""


def extract_text_from_docx(data: bytes) -> str:
    try:
        document = docx.Document(io.BytesIO(data))
        parts = [p.text for p in document.paragraphs if p.text.strip()]
        # CV sering memakai tabel untuk layout; teks di dalamnya tidak ikut di document.paragraphs
        for table in document.tables:
            for row in table.rows:
                seen = []
                for cell in row.cells:
                    txt = cell.text.strip()
                    if txt and txt not in seen:
                        seen.append(txt)
                if seen:
                    parts.append(" | ".join(seen))
        return "\n".join(parts)
    except Exception:
        return ""


# ==================== PEMBERSIHAN HASIL AI ====================
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def to_score(value) -> int:
    m = re.search(r"\d+(?:[.,]\d+)?", str(value))
    if not m:
        return 0
    return max(0, min(100, int(float(m.group(0).replace(",", ".")))))


def to_gpa(value) -> str:
    m = re.search(r"\d+(?:[.,]\d+)?", str(value))
    if not m:
        return "-"
    num = float(m.group(0).replace(",", "."))
    return f"{num:.2f}" if 0 < num <= 4 else "-"


def to_years(value) -> float:
    m = re.search(r"\d+(?:[.,]\d+)?", str(value))
    return float(m.group(0).replace(",", ".")) if m else 0.0


def clean_text(value) -> str:
    if value is None:
        return "-"
    if isinstance(value, (list, tuple)):
        value = ", ".join(str(v) for v in value)
    value = str(value).strip()
    return value if value else "-"


def wa_number(raw: str) -> str:
    """Ambil nomor HP pertama yang valid dan ubah ke format 62xxxx untuk wa.me."""
    for part in re.split(r"[,;/\n]| dan ", str(raw)):
        digits = re.sub(r"\D", "", part)
        if digits.startswith("0"):
            digits = "62" + digits[1:]
        elif digits.startswith("8"):
            digits = "62" + digits
        if digits.startswith("62") and 10 <= len(digits) <= 15:
            return digits
    return ""


def parse_json(raw: str):
    raw = re.sub(r"<think>.*?</think>", "", raw or "", flags=re.DOTALL)
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    return json.loads(match.group(0)) if match else None


# ==================== FUNGSI AI ====================
def analyze_cv_with_groq(text: str, posisi: str = "", kriteria: str = ""):
    """Return (data, error). data = dict hasil AI, error = pesan bila semua model gagal."""
    if posisi or kriteria:
        skor_rule = (
            f"Berikan skor kecocokan (0-100) kandidat terhadap posisi \"{posisi or 'yang dibuka'}\" "
            f"dengan kriteria berikut:\n{kriteria or '(tidak ada kriteria tambahan)'}\n"
            "Nilai berdasarkan pengalaman, pendidikan, dan skill yang relevan dengan kriteria tersebut."
        )
    else:
        skor_rule = "Berikan skor kualitas profil kandidat secara umum (0-100). Jika kandidat berpengalaman, berikan nilai minimal 50."

    prompt = f"""
    Anda adalah HR Expert. Analisis teks CV berikut.
    Tugas Anda:
    1. Ekstrak Nama Lengkap kandidat utama.
    2. Ekstrak SEMUA Nomor HP/Seluler milik kandidat tersebut (jika ada lebih dari satu seperti Mobile 1 dan Mobile 2, cantumkan semuanya dan pisahkan dengan koma). JANGAN masukkan nomor telepon rumah/kantor (seperti 021, 022, dll) dan JANGAN masukkan nomor orang lain atau referensi.
    3. Ekstrak Email utama kandidat.
    4. Tentukan Profil Profesional/Latar Belakang utama kandidat (misal: "Administrasi", "Logistik", "Akuntan", "Human Resources", "IT Support"). Gunakan 1-2 kata yang konsisten.
    5. {skor_rule}
    6. Ekstrak total pengalaman kerja (angka tahun).
    7. Ekstrak Riwayat Jabatan (jabatan dan perusahaan secara ringkas).
    8. Ekstrak Pendidikan Terakhir (Jurusan dan Universitas).
    9. Cari nilai IPK/GPA maksimal 4.00.
    10. Sebutkan maksimal 5 skill utama yang relevan.
    11. Tulis ringkasan 1 kalimat (maks 25 kata) mengapa skor tersebut diberikan.

    Berikan jawaban HANYA dalam format JSON murni dengan struktur berikut tanpa teks lain di luar JSON:
    {{
        "nama_lengkap": "Nama Kandidat",
        "email": "Email",
        "no_hp": "0812..., 0896...",
        "profil_profesional": "Latar Belakang",
        "skor": 85,
        "pengalaman": "3 Tahun",
        "riwayat_jabatan": "Jabatan 1 di PT X, Jabatan 2 di PT Y",
        "pendidikan_terakhir": "S1 Jurusan - Univ X",
        "ipk": "3.50",
        "skill": "Skill A, Skill B",
        "ringkasan": "Alasan singkat skor"
    }}

    Teks CV:
    {text[:MAX_CV_CHARS]}
    """

    last_error = None
    for model_name in MODELS_TO_TRY:
        try:
            completion = client.chat.completions.create(
                messages=[
                    {"role": "system", "content": "Anda adalah sistem output JSON murni."},
                    {"role": "user", "content": prompt},
                ],
                model=model_name,
                temperature=0.1,
            )
            data = parse_json(completion.choices[0].message.content.strip())
            if isinstance(data, dict):
                return data, None
            last_error = f"{model_name}: respons bukan JSON"
        except Exception as e:  # rate limit, model tidak tersedia, JSON rusak, dll
            last_error = f"{model_name}: {e}"
    return None, last_error


def build_row(ai: dict, cv_text: str, filename: str) -> dict:
    email = clean_text(ai.get("email"))
    if not EMAIL_RE.fullmatch(email):
        found = EMAIL_RE.search(cv_text)
        email = found.group(0) if found else "-"
    return {
        "Nama Lengkap": clean_text(ai.get("nama_lengkap")),
        "Profil Profesional": clean_text(ai.get("profil_profesional")).title() if ai.get("profil_profesional") else "Lainnya",
        "Skor (%)": to_score(ai.get("skor")),
        "Pengalaman": clean_text(ai.get("pengalaman")),
        "Tahun": to_years(ai.get("pengalaman")),
        "Riwayat Jabatan": clean_text(ai.get("riwayat_jabatan")),
        "Pendidikan Terakhir": clean_text(ai.get("pendidikan_terakhir")),
        "IPK": to_gpa(ai.get("ipk")),
        "Skill Ditemukan": clean_text(ai.get("skill")),
        "Email": email,
        "No. HP": clean_text(ai.get("no_hp")),
        "Ringkasan": clean_text(ai.get("ringkasan")),
        "File": filename,
    }


def process_file(name: str, data: bytes, posisi: str, kriteria: str):
    text = extract_text_from_pdf(data) if name.lower().endswith(".pdf") else extract_text_from_docx(data)
    if len(text.strip()) < 50:
        return name, None, "Teks tidak terbaca (kemungkinan PDF hasil scan/gambar)."
    ai, err = analyze_cv_with_groq(text, posisi, kriteria)
    if ai is None:
        return name, None, f"Analisis AI gagal. {err}"
    return name, build_row(ai, text, name), None


# ==================== EXPORT ====================
EXPORT_COLS = ["Nama Lengkap", "Profil Profesional", "Skor (%)", "Pengalaman", "Riwayat Jabatan",
               "Pendidikan Terakhir", "IPK", "Skill Ditemukan", "Email", "No. HP", "Ringkasan", "File"]


def convert_df_to_csv(df: pd.DataFrame) -> bytes:
    # utf-8-sig agar Excel membaca karakter dengan benar
    return df[EXPORT_COLS].to_csv(index=False).encode("utf-8-sig")


def convert_df_to_excel(df: pd.DataFrame):
    try:
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df[EXPORT_COLS].to_excel(writer, index=False, sheet_name="Hasil Screening")
            ws = writer.sheets["Hasil Screening"]
            for col in ws.columns:
                width = max(len(str(c.value or "")) for c in col)
                ws.column_dimensions[col[0].column_letter].width = min(max(12, width + 2), 50)
            ws.freeze_panes = "A2"
        return buf.getvalue()
    except Exception:
        return None


# ==================== RENDER KARTU ====================
def tier(score: int):
    if score >= 75:
        return "hi", "Sangat cocok"
    if score >= 50:
        return "mid", "Cukup cocok"
    return "lo", "Kurang cocok"


def candidate_card(rank: int, r: pd.Series) -> str:
    e = lambda v: html.escape(str(v))
    css, verdict = tier(int(r["Skor (%)"]))
    skills = [s.strip() for s in str(r["Skill Ditemukan"]).split(",") if s.strip() and s.strip() != "-"][:6]
    chips = "".join(f'<span class="chip">{e(s)}</span>' for s in skills)

    rows = [("Pengalaman", r["Pengalaman"]), ("Jabatan", r["Riwayat Jabatan"]),
            ("Pendidikan", r["Pendidikan Terakhir"] + (f" · IPK {r['IPK']}" if r["IPK"] != "-" else ""))]
    dl = "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in rows)

    links = []
    wa = wa_number(r["No. HP"])
    if wa:
        links.append(f'<a class="wa" href="https://wa.me/{wa}" target="_blank" rel="noopener noreferrer">WhatsApp</a>')
    if EMAIL_RE.fullmatch(str(r["Email"])):
        links.append(f'<a href="mailto:{e(r["Email"])}">{e(r["Email"])}</a>')
    if r["No. HP"] != "-":
        links.append(f'<a href="tel:{e(re.sub(r"[^0-9+]", "", str(r["No. HP"]).split(",")[0]))}">{e(r["No. HP"])}</a>')

    summary = f'<p class="sum">{e(r["Ringkasan"])}</p>' if r["Ringkasan"] != "-" else ""
    return (
        '<div class="cand">'
        f'<div class="cand-score"><div class="rank">Peringkat {rank}</div>'
        f'<div class="score {css}">{int(r["Skor (%)"])}</div><div class="verdict">{verdict}</div></div>'
        f'<div><h3>{e(r["Nama Lengkap"])}</h3><div class="role">{e(r["Profil Profesional"])}</div>'
        f'{summary}<dl>{dl}</dl><div class="chips">{chips}</div>'
        f'<div class="contact">{"".join(links)}</div></div></div>'
    )


# ==================== UI: HEADER ====================
st.markdown(
    '<div class="hero"><h1>Pemilah CV</h1>'
    "<p>Unggah banyak CV sekaligus. AI membaca isi dan konteksnya, lalu mengurutkan kandidat "
    "berdasarkan kecocokan dengan posisi yang Anda buka.</p></div>",
    unsafe_allow_html=True,
)

# ==================== UI: INPUT ====================
col_up, col_crit = st.columns([1.1, 1], gap="large")
with col_up:
    uploaded_files = st.file_uploader(
        "Upload file CV (PDF atau DOCX)", type=["pdf", "docx"], accept_multiple_files=True,
        help="Bisa memilih banyak file sekaligus. PDF hasil scan (gambar) belum bisa dibaca.",
    )
with col_crit:
    posisi = st.text_input("Posisi yang dibuka (opsional)", placeholder="contoh: Admin Gudang")
    kriteria = st.text_area(
        "Kriteria kandidat (opsional)", height=110,
        placeholder="contoh: min. D3/S1, pengalaman gudang atau logistik 2 tahun, menguasai Excel",
        help="Jika diisi, skor dihitung berdasarkan kecocokan dengan kriteria ini. Jika kosong, skor menilai kualitas profil secara umum.",
    )

state = st.session_state
state.setdefault("cache", {})
state.setdefault("results", None)

run = st.button("Mulai analisis", type="primary", disabled=not uploaded_files)

if not uploaded_files and state.results is None:
    st.markdown(
        '<div class="howto">'
        "<div><b>Unggah CV</b>PDF atau DOCX, banyak file sekaligus.</div>"
        "<div><b>Isi kriteria</b>Tulis posisi dan syarat agar skor sesuai kebutuhan Anda.</div>"
        "<div><b>Lihat peringkat</b>Filter, hubungi lewat WhatsApp, lalu unduh ke Excel.</div>"
        "</div>",
        unsafe_allow_html=True,
    )

# ==================== PROSES ====================
if run and uploaded_files:
    crit_key = hashlib.md5(f"{posisi}|{kriteria}".encode()).hexdigest()
    rows, errors, tasks, seen = [], [], [], set()

    for f in uploaded_files:
        data = f.getvalue()
        key = (hashlib.md5(data).hexdigest(), crit_key)
        if key in seen:
            errors.append((f.name, "Duplikat: isi file sama dengan CV lain yang diunggah."))
            continue
        seen.add(key)
        if key in state.cache:  # sudah pernah dianalisis, tidak perlu panggil AI lagi
            rows.append({**state.cache[key], "File": f.name})
        else:
            tasks.append((key, f.name, data))

    progress = st.progress(0.0, text="Menyiapkan analisis…")
    done = 0
    if tasks:
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
            futures = {pool.submit(process_file, n, d, posisi.strip(), kriteria.strip()): k for k, n, d in tasks}
            for fut in as_completed(futures):
                name, row, err = fut.result()
                if row:
                    rows.append(row)
                    state.cache[futures[fut]] = row
                else:
                    errors.append((name, err))
                done += 1
                progress.progress(done / len(tasks), text=f"Menganalisis CV {done} dari {len(tasks)}")
    progress.empty()

    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values("Skor (%)", ascending=False).reset_index(drop=True)
    state.results = {"df": df, "errors": errors, "posisi": posisi.strip()}

# ==================== HASIL ====================
res = state.results
if res is not None:
    df_all, errors = res["df"], res["errors"]

    for name, msg in errors:
        st.warning(f"**{name}**: {msg}")

    if df_all.empty:
        st.markdown('<div class="note">Belum ada CV yang berhasil dibaca. Pastikan file berupa PDF/DOCX berisi teks, lalu coba lagi.</div>',
                    unsafe_allow_html=True)
    else:
        st.markdown("---")
        title = f"Hasil screening{' · ' + res['posisi'] if res['posisi'] else ''}"
        st.subheader(title)

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("CV terbaca", len(df_all))
        k2.metric("Rata-rata skor", f"{df_all['Skor (%)'].mean():.0f}")
        k3.metric("Skor 75 ke atas", int((df_all["Skor (%)"] >= 75).sum()))
        k4.metric("Profil terbanyak", df_all["Profil Profesional"].value_counts().idxmax())

        # ---- Filter ----
        st.write("")
        f1, f2, f3, f4 = st.columns([1.3, 1, 1, 1.2])
        profil_opts = sorted(df_all["Profil Profesional"].unique())
        pilih_profil = f1.multiselect("Profil", profil_opts, placeholder="Semua profil")
        min_skor = f2.slider("Skor minimal", 0, 100, 0, step=5)
        max_tahun = int(max(1, df_all["Tahun"].max()))
        min_tahun = f3.slider("Pengalaman min. (tahun)", 0, max_tahun, 0)
        cari = f4.text_input("Cari", placeholder="nama, skill, jabatan…")

        df = df_all
        if pilih_profil:
            df = df[df["Profil Profesional"].isin(pilih_profil)]
        df = df[(df["Skor (%)"] >= min_skor) & (df["Tahun"] >= min_tahun)]
        if cari.strip():
            q = cari.strip()
            hay = df[["Nama Lengkap", "Skill Ditemukan", "Riwayat Jabatan", "Pendidikan Terakhir"]].agg(" ".join, axis=1)
            df = df[hay.str.contains(q, case=False, regex=False)]

        c_info, c_csv, c_xls = st.columns([3, 1, 1])
        c_info.markdown(f"Menampilkan **{len(df)}** dari {len(df_all)} kandidat")
        c_csv.download_button("Unduh CSV", convert_df_to_csv(df), "hasil_screening_ai.csv", "text/csv",
                              disabled=df.empty, width="stretch")
        xlsx = convert_df_to_excel(df)
        if xlsx:
            c_xls.download_button("Unduh Excel", xlsx, "hasil_screening_ai.xlsx",
                                  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                  disabled=df.empty, width="stretch")

        tab_rank, tab_table, tab_chart = st.tabs(["Peringkat kandidat", "Tabel lengkap", "Grafik"])

        with tab_rank:
            if df.empty:
                st.markdown('<div class="note">Tidak ada kandidat yang cocok dengan filter. Turunkan skor minimal atau kosongkan pencarian.</div>',
                            unsafe_allow_html=True)
            else:
                limit = len(df) if st.toggle("Tampilkan semua kandidat", value=len(df) <= 20) else 20
                for i, (_, r) in enumerate(df.head(limit).iterrows(), start=1):
                    st.markdown(candidate_card(i, r), unsafe_allow_html=True)
                if limit < len(df):
                    st.caption(f"{len(df) - limit} kandidat lain disembunyikan.")

        with tab_table:
            st.dataframe(
                df[EXPORT_COLS], hide_index=True, width="stretch",
                column_config={
                    "Skor (%)": st.column_config.ProgressColumn("Skor (%)", min_value=0, max_value=100, format="%d"),
                    "Riwayat Jabatan": st.column_config.TextColumn(width="large"),
                    "Skill Ditemukan": st.column_config.TextColumn(width="large"),
                    "Ringkasan": st.column_config.TextColumn(width="large"),
                },
            )

        with tab_chart:
            g1, g2 = st.columns(2)
            with g1:
                st.markdown("**Distribusi profil**")
                df_chart = df["Profil Profesional"].value_counts().reset_index()
                df_chart.columns = ["Profil", "Jumlah"]
                chart = alt.Chart(df_chart).mark_bar(color=TEAL, cornerRadiusEnd=3).encode(
                    x=alt.X("Jumlah:Q", title="Jumlah kandidat", axis=alt.Axis(format="d", tickMinStep=1)),
                    y=alt.Y("Profil:N", sort="-x", title=None),
                    tooltip=["Profil", "Jumlah"],
                ).properties(height=max(120, 34 * len(df_chart)))
                st.altair_chart(chart, width="stretch")
            with g2:
                st.markdown("**Sebaran skor**")
                bins = pd.cut(df["Skor (%)"], bins=[-1, 49, 74, 100], labels=["Di bawah 50", "50 – 74", "75 ke atas"])
                df_bins = bins.value_counts().reindex(["75 ke atas", "50 – 74", "Di bawah 50"]).reset_index()
                df_bins.columns = ["Rentang", "Jumlah"]
                chart2 = alt.Chart(df_bins).mark_bar(color=INK, cornerRadiusEnd=3).encode(
                    x=alt.X("Jumlah:Q", title="Jumlah kandidat", axis=alt.Axis(format="d", tickMinStep=1)),
                    y=alt.Y("Rentang:N", sort=None, title=None),
                    tooltip=["Rentang", "Jumlah"],
                ).properties(height=140)
                st.altair_chart(chart2, width="stretch")
