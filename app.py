import base64
import copy
import json
import os
import uuid
from datetime import datetime
from urllib.request import Request, urlopen

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "karang-taruna-harapan-jaya-secret-2026")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IS_VERCEL = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))
RUNTIME_DIR = "/tmp/kt_harapan_jaya" if IS_VERCEL else os.path.join(BASE_DIR, "runtime_data")
UPLOAD_DIR = os.path.join(RUNTIME_DIR, "uploads")
DATA_FILE = os.path.join(RUNTIME_DIR, "site_data.json")

try:
    os.makedirs(UPLOAD_DIR, exist_ok=True)
except Exception:
    pass

ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "harapanjaya2026")

# Konfigurasi Supabase (opsional, diprioritaskan jika aktif)
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "").strip()
SUPABASE_TABLE = os.environ.get("SUPABASE_TABLE", "site_data").strip()
SUPABASE_ROW_ID = os.environ.get("SUPABASE_ROW_ID", "main").strip()

# Konfigurasi GitHub Sync (fallback / backup)
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GITHUB_REPO = os.environ.get("GITHUB_REPO", "").strip()
GITHUB_BRANCH = os.environ.get("GITHUB_BRANCH", "main").strip()
GITHUB_DATA_PATH = os.environ.get("GITHUB_DATA_PATH", "data/site_data.json").strip()

ALLOWED_UPLOAD_EXTS = {
    ".jpg", ".jpeg", ".png", ".webp", ".gif",
    ".pdf", ".doc", ".docx", ".txt",
}

DEFAULT_POSTER_PRIORITAS = {
    "judul": "PROGRAM PRIORITAS KARANG TARUNA YANG AKAN DIREALISASIKAN TA 2026",
    "subjudul": "1. BAZAAR UMKM DIGITAL, BANK SAMPAH UNIT RW, POSKO LBH GRATIS & TURNAMEN FUTSAL ANTAR RW",
    "keterangan": "Dilaksanakan serentak bersama Pengurus Unit RW 01–RW 21 & Kelurahan Harapan Jaya, Kecamatan Bekasi Utara.",
    "fotos": [
        {"gambar": "/static/logo.jpeg", "caption": "Bazaar UMKM Digital Harapan Jaya", "ig_url": ""},
        {"gambar": "/static/logo.jpeg", "caption": "Bank Sampah & Penghijauan Unit RW", "ig_url": ""},
        {"gambar": "/static/logo.jpeg", "caption": "Turnamen Olahraga & Festival Budaya Pemuda", "ig_url": ""},
    ],
}

DEFAULT_DATA = {
    "nama": "KARANG TARUNA HARAPAN JAYA",
    "alamat": "Jl. Albahar No.1, RT.004/RW.030, Harapan Jaya, Kec. Bekasi Utara, Kota Bekasi, Jawa Barat 17124",
    "telepon": "0896-3746-1289",
    "email": "karangtaruna.harapanjaya@gmail.com",
    "kontak": {
        "whatsapp": "6289637461289",
        "pesan_wa": "Halo Sekretariat / LBH Karang Taruna Harapan Jaya, saya ingin berkonsultasi.",
        "instagram": "karangtarunaharapanjaya_",
        "instagram_umkm": "umkm.harapanjaya",
    },
    "visi_misi": "Mewujudkan Karang Taruna Harapan Jaya yang solid, adaptif digital, berdaya ekonomi, peduli lingkungan, dan hadir dalam advokasi sosial warga.",
    "misi_list": [],
    "latar_belakang": "",
    "sambutan": [],
    "video_dokumentasi": {"judul": "Video Dokumentasi Kegiatan", "tipe": "embed", "sumber": "youtube", "url": ""},
    "posters": [],
    "berita": [],
    "galeri": [],
    "dokumentasi": [],
    "poster_prioritas": copy.deepcopy(DEFAULT_POSTER_PRIORITAS),
    "narasi_proker": "",
    "program_kerja": [],
    "sinergi": [],
    "pembina_dewan": {},
    "pengurus": {},
    "prestasi_narasi": "",
    "prestasi_list": [],
    "opini_list": [],
    "komplain_list": [],
    "artikel_masuk_list": [],
}

PROKER_ITEMS = [
    {"slug": "rencana-2026", "judul": "Rencana Kegiatan Tahun 2026"},
    {"slug": "lkpj-sinergi", "judul": "Hasil Program & Sinergi (LKPJ)"},
    {"slug": "rencana-2027-2031", "judul": "Rencana Strategis 2027–2031"},
    {"slug": "poster-prioritas", "judul": "Poster Program Prioritas 2026"},
]

PROFIL_ITEMS = [
    {"slug": "struktur", "judul": "Struktur Organisasi"},
    {"slug": "visi-misi", "judul": "Visi & Misi"},
    {"slug": "tugas-fungsi", "judul": "Tugas & Fungsi"},
    {"slug": "sdm", "judul": "Sumber Daya Manusia (SDM)"},
    {"slug": "monografi", "judul": "Monografi Wilayah"},
    {"slug": "sarpras", "judul": "Sarana & Prasarana"},
    {"slug": "sejarah", "judul": "Sejarah Harapan Jaya"},
    {"slug": "prestasi", "judul": "Prestasi"},
]


def _clean_ig_url(raw_url: str) -> str:
    val = (raw_url or "").strip()
    if not val:
        return ""
    if "instagram.com" in val:
        val = val.split("?")[0].rstrip("/")
    return val


def _deep_merge(base: dict, override: dict) -> dict:
    result = copy.deepcopy(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(result.get(k), dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


# ---------------- SUPABASE REST HELPERS ----------------
def _supabase_enabled() -> bool:
    return bool(SUPABASE_URL and SUPABASE_KEY)


def _supabase_headers() -> dict:
    return {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


def _supabase_fetch_json() -> dict | None:
    if not _supabase_enabled():
        return None
    endpoint = f"{SUPABASE_URL}/rest/v1/{SUPABASE_TABLE}?id=eq.{SUPABASE_ROW_ID}&select=payload"
    req = Request(endpoint, headers=_supabase_headers())
    try:
        with urlopen(req, timeout=6) as resp:
            rows = json.loads(resp.read().decode("utf-8"))
            if isinstance(rows, list) and rows:
                payload = rows[0].get("payload")
                if isinstance(payload, str):
                    payload = json.loads(payload)
                if isinstance(payload, dict):
                    return payload
    except Exception:
        return None
    return None


def _supabase_save_json(data: dict) -> tuple[bool, str]:
    if not _supabase_enabled():
        return False, "SUPABASE_URL / SUPABASE_KEY belum diset"
    endpoint = f"{SUPABASE_URL}/rest/v1/{SUPABASE_TABLE}?on_conflict=id"
    headers = _supabase_headers()
    headers["Prefer"] = "resolution=merge-duplicates,return=minimal"
    body = [{"id": SUPABASE_ROW_ID, "payload": data, "updated_at": datetime.utcnow().isoformat()}]
    try:
        req = Request(endpoint, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), headers=headers, method="POST")
        with urlopen(req, timeout=8):
            return True, "Supabase OK"
    except Exception as exc:
        return False, str(exc)


# ---------------- GITHUB REST HELPERS ----------------
def _github_enabled() -> bool:
    return bool(GITHUB_TOKEN and GITHUB_REPO)


def _github_fetch_json() -> dict | None:
    if not _github_enabled():
        return None
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_DATA_PATH}?ref={GITHUB_BRANCH}"
    req = Request(
        url,
        headers={
            "Authorization": f"Bearer {GITHUB_TOKEN}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "KT-Harapan-Jaya-App",
        },
    )
    try:
        with urlopen(req, timeout=6) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            content_b64 = payload.get("content", "")
            if content_b64:
                decoded = base64.b64decode(content_b64).decode("utf-8")
                parsed = json.loads(decoded)
                if isinstance(parsed, dict):
                    return parsed
    except Exception:
        return None
    return None


def _github_save_json(data: dict) -> tuple[bool, str]:
    if not _github_enabled():
        return False, "GITHUB_TOKEN / GITHUB_REPO belum diset"
    api_url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_DATA_PATH}"
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "KT-Harapan-Jaya-App",
        "Content-Type": "application/json",
    }
    sha = None
    try:
        req_get = Request(f"{api_url}?ref={GITHUB_BRANCH}", headers=headers)
        with urlopen(req_get, timeout=6) as resp:
            sha = json.loads(resp.read().decode("utf-8")).get("sha")
    except Exception:
        sha = None

    encoded = base64.b64encode(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")).decode("utf-8")
    body = {
        "message": f"Update portal data ({datetime.now().strftime('%Y-%m-%d %H:%M')})",
        "content": encoded,
        "branch": GITHUB_BRANCH,
    }
    if sha:
        body["sha"] = sha

    try:
        req_put = Request(api_url, data=json.dumps(body).encode("utf-8"), headers=headers, method="PUT")
        with urlopen(req_put, timeout=10):
            return True, "GitHub OK"
    except Exception as exc:
        return False, str(exc)


# ---------------- NORMALISASI & LOAD/SAVE ----------------
def normalize_data(raw: dict) -> dict:
    data = _deep_merge(DEFAULT_DATA, raw or {})
    if not isinstance(data.get("pengurus"), dict):
        data["pengurus"] = {}
    if not isinstance(data.get("kontak"), dict):
        data["kontak"] = copy.deepcopy(DEFAULT_DATA["kontak"])
    if not isinstance(data.get("video_dokumentasi"), dict):
        data["video_dokumentasi"] = copy.deepcopy(DEFAULT_DATA["video_dokumentasi"])

    prioritas = data.get("poster_prioritas")
    if not isinstance(prioritas, dict):
        prioritas = copy.deepcopy(DEFAULT_POSTER_PRIORITAS)

    prioritas.setdefault("judul", DEFAULT_POSTER_PRIORITAS["judul"])
    prioritas.setdefault("subjudul", DEFAULT_POSTER_PRIORITAS["subjudul"])
    prioritas.setdefault("keterangan", DEFAULT_POSTER_PRIORITAS["keterangan"])

    fotos = prioritas.get("fotos")
    if not isinstance(fotos, list) or not fotos:
        doc_fotos = data.get("dokumentasi") if isinstance(data.get("dokumentasi"), list) else []
        fotos = []
        for idx in range(3):
            if idx < len(doc_fotos) and isinstance(doc_fotos[idx], dict):
                fotos.append({
                    "gambar": doc_fotos[idx].get("gambar") or "/static/logo.jpeg",
                    "caption": doc_fotos[idx].get("caption") or DEFAULT_POSTER_PRIORITAS["fotos"][idx]["caption"],
                    "ig_url": _clean_ig_url(doc_fotos[idx].get("ig_url") or ""),
                })
            else:
                fotos.append(copy.deepcopy(DEFAULT_POSTER_PRIORITAS["fotos"][idx]))
    prioritas["fotos"] = fotos[:3]
    data["poster_prioritas"] = prioritas
    return data


def _read_json_file(path: str) -> dict | None:
    if not path or not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            parsed = json.load(f)
            if isinstance(parsed, dict):
                return parsed
    except Exception:
        return None
    return None


def load_data() -> dict:
    # 1. Supabase (jika dikonfigurasi)
    sb_data = _supabase_fetch_json()
    if sb_data is not None:
        normalized = normalize_data(sb_data)
        save_data(normalized, sync_remote=False)
        return normalized

    # 2. GitHub JSON (jika dikonfigurasi)
    gh_data = _github_fetch_json()
    if gh_data is not None:
        normalized = normalize_data(gh_data)
        save_data(normalized, sync_remote=False)
        return normalized

    # 3. Cache runtime (/tmp di Vercel)
    runtime_data = _read_json_file(DATA_FILE)
    if runtime_data is not None:
        return normalize_data(runtime_data)

    # 4. Seed lokal repo
    for candidate in (
        os.path.join(BASE_DIR, "data", "site_data.json"),
        os.path.join(BASE_DIR, "data.json"),
    ):
        seed = _read_json_file(candidate)
        if seed is not None:
            return normalize_data(seed)

    return normalize_data(DEFAULT_DATA)


def save_data(data: dict, sync_remote: bool = True) -> tuple[bool, str]:
    normalized = normalize_data(data)
    try:
        os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(normalized, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

    if not sync_remote:
        return True, "Cache lokal diperbarui"

    msgs = []
    ok_any = False

    if _supabase_enabled():
        ok_sb, detail_sb = _supabase_save_json(normalized)
        ok_any = ok_any or ok_sb
        msgs.append(detail_sb)

    if _github_enabled():
        ok_gh, detail_gh = _github_save_json(normalized)
        ok_any = ok_any or ok_gh
        msgs.append(detail_gh)

    if not msgs:
        return True, "Mode lokal (cache)"

    return ok_any, " | ".join(msgs)


def _save_upload(file_storage, prefix: str) -> str | None:
    if not file_storage or not file_storage.filename:
        return None
    clean_name = secure_filename(file_storage.filename) or "file"
    ext = os.path.splitext(clean_name)[1].lower()
    if ext not in ALLOWED_UPLOAD_EXTS:
        return None
    fname = f"{prefix}_{uuid.uuid4().hex[:8]}{ext}"
    try:
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        dest = os.path.join(UPLOAD_DIR, fname)
        file_storage.save(dest)
        return f"/uploads/{fname}"
    except Exception:
        return None


def simpan_poster_prioritas(req, data: dict) -> None:
    prioritas = copy.deepcopy(data.get("poster_prioritas") or DEFAULT_POSTER_PRIORITAS)
    existing_fotos = prioritas.get("fotos") or DEFAULT_POSTER_PRIORITAS["fotos"]

    prioritas["judul"] = (req.form.get("prioritas_judul") or prioritas["judul"]).strip() or DEFAULT_POSTER_PRIORITAS["judul"]
    prioritas["subjudul"] = (req.form.get("prioritas_subjudul") or prioritas["subjudul"]).strip() or DEFAULT_POSTER_PRIORITAS["subjudul"]
    prioritas["keterangan"] = (req.form.get("prioritas_keterangan") or prioritas["keterangan"]).strip() or DEFAULT_POSTER_PRIORITAS["keterangan"]

    fotos_baru = []
    for idx in range(3):
        prev = existing_fotos[idx] if idx < len(existing_fotos) else {"gambar": "/static/logo.jpeg", "caption": "", "ig_url": ""}
        caption = (req.form.get(f"prioritas_caption_{idx}") or prev.get("caption", "")).strip()
        ig_url = _clean_ig_url(req.form.get(f"prioritas_ig_{idx}") or prev.get("ig_url", ""))
        gambar_raw = (req.form.get(f"prioritas_gambar_url_{idx}") or prev.get("gambar", "/static/logo.jpeg")).strip()

        if "instagram.com" in gambar_raw:
            if not ig_url:
                ig_url = _clean_ig_url(gambar_raw)
            gambar_url = prev.get("gambar") or "/static/logo.jpeg"
        else:
            gambar_url = gambar_raw or "/static/logo.jpeg"

        uploaded_url = _save_upload(req.files.get(f"prioritas_foto_{idx}"), f"prioritas_{idx+1}")
        if uploaded_url:
            gambar_url = uploaded_url

        fotos_baru.append({"gambar": gambar_url, "caption": caption, "ig_url": ig_url})

    prioritas["fotos"] = fotos_baru
    data["poster_prioritas"] = prioritas
    data["dokumentasi"] = fotos_baru


def _neighbor_items(items: list[dict], current_slug: str):
    idx = next((i for i, it in enumerate(items) if it["slug"] == current_slug), 0)
    return items[(idx - 1) % len(items)], items[(idx + 1) % len(items)]


def _render_login_fallback():
    msgs = ""
    try:
        from flask import get_flashed_messages
        for _, m in get_flashed_messages(with_categories=True):
            msgs += f'<div style="padding:10px 12px;margin-bottom:12px;border-radius:4px;background:#fee2e2;color:#991b1b;font-weight:700;">{m}</div>'
    except Exception:
        pass
    return (
        '<!DOCTYPE html><html lang="id"><head><meta charset="UTF-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1.0">'
        '<title>Login Pengurus</title></head>'
        '<body style="font-family:sans-serif;background:#f3f4f6;padding:40px 16px;">'
        '<form method="post" style="max-width:360px;margin:0 auto;background:#fff;padding:24px;border-radius:8px;box-shadow:0 2px 8px rgba(0,0,0,.08);">'
        '<h3 style="margin:0 0 14px;color:#b52b22;">Login Pengurus</h3>'
        f"{msgs}"
        '<input name="username" placeholder="Username" required style="display:block;width:100%;padding:10px;margin:8px 0;border:1px solid #d1d5db;border-radius:4px;">'
        '<input type="password" name="password" placeholder="Password" required style="display:block;width:100%;padding:10px;margin:8px 0;border:1px solid #d1d5db;border-radius:4px;">'
        '<button type="submit" style="width:100%;padding:10px 16px;background:#b52b22;color:#fff;border:none;border-radius:4px;font-weight:700;cursor:pointer;">Masuk</button>'
        "</form></body></html>"
    )


def _flash_save(synced: bool, detail: str, ok_msg: str):
    flash(f"{ok_msg} ({detail})." if synced else f"Tersimpan di cache sementara ({detail}).", "success" if synced else "error")


# ---------------- RUTE PUBLIK ----------------
@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    safe = secure_filename(os.path.basename(filename))
    if not safe:
        return redirect(url_for("beranda"))
    return send_from_directory(UPLOAD_DIR, safe)


@app.route("/")
def beranda():
    return render_template("index.html", data=load_data(), halaman="beranda")


@app.route("/galeri")
def galeri():
    return render_template("index.html", data=load_data(), halaman="galeri")


@app.route("/berita/<berita_id>")
def berita_detail(berita_id):
    data = load_data()
    berita = next((b for b in data.get("berita", []) if str(b.get("id")) == str(berita_id)), None)
    if not berita:
        return redirect(url_for("beranda"))
    return render_template("index.html", data=data, halaman="berita_detail", berita=berita)


@app.route("/program-kerja")
def program_kerja():
    data = load_data()
    q = (request.args.get("q") or "").strip()
    hasil_cari = []
    if q:
        ql = q.lower()
        for item in PROKER_ITEMS:
            if ql in item["judul"].lower() or ql in item["slug"].lower():
                hasil_cari.append({"judul": item["judul"], "url": f"/program-kerja/{item['slug']}"})
        for item in PROFIL_ITEMS:
            if ql in item["judul"].lower() or ql in item["slug"].lower():
                hasil_cari.append({"judul": f"Profil: {item['judul']}", "url": f"/profil/{item['slug']}"})
        for b in data.get("berita", []):
            if ql in (b.get("judul", "") + " " + b.get("ringkasan", "")).lower():
                hasil_cari.append({"judul": f"Berita: {b.get('judul')}", "url": f"/berita/{b.get('id')}"})
    return render_template("index.html", data=data, halaman="proker", q=q, hasil_cari=hasil_cari)


@app.route("/program-kerja/<bagian>")
def program_kerja_detail(bagian):
    data = load_data()
    current = next((p for p in PROKER_ITEMS if p["slug"] == bagian), None)
    if not current:
        return redirect(url_for("program_kerja"))
    prev_proker, next_proker = _neighbor_items(PROKER_ITEMS, bagian)
    return render_template(
        "index.html",
        data=data,
        halaman="proker_detail",
        bagian=bagian,
        judul_proker=current["judul"],
        prev_proker=prev_proker,
        next_proker=next_proker,
    )


@app.route("/profil")
def profil():
    return render_template("index.html", data=load_data(), halaman="profil")


@app.route("/profil/<bagian>")
def profil_detail(bagian):
    data = load_data()
    current = next((p for p in PROFIL_ITEMS if p["slug"] == bagian), None)
    if not current:
        return redirect(url_for("profil"))
    prev_profil, next_profil = _neighbor_items(PROFIL_ITEMS, bagian)
    return render_template(
        "index.html",
        data=data,
        halaman="profil_detail",
        bagian=bagian,
        judul_profil=current["judul"],
        prev_profil=prev_profil,
        next_profil=next_profil,
    )


@app.route("/opini")
def opini():
    data = load_data()
    return render_template("index.html", data=data, halaman="opini", daftar_opini=data.get("opini_list", []))


@app.route("/opini/<opini_id>")
def opini_detail(opini_id):
    data = load_data()
    op = next((o for o in data.get("opini_list", []) if str(o.get("id")) == str(opini_id)), None)
    if not op:
        return redirect(url_for("opini"))
    return render_template("index.html", data=data, halaman="opini_detail", opini=op)


@app.route("/kontak")
def kontak():
    return render_template("index.html", data=load_data(), halaman="kontak")


@app.route("/kirim-komplain", methods=["POST"])
def kirim_komplain():
    data = load_data()
    nama = (request.form.get("nama_pelapor") or "").strip()
    subjek = (request.form.get("subjek") or "").strip()
    isi = (request.form.get("isi_komplain") or "").strip()
    if not (nama and subjek and isi):
        flash("Mohon lengkapi nama, perihal, dan detail komplain.", "error")
        return redirect(url_for("kontak") + "#form-komplain")

    bukti_url = _save_upload(request.files.get("file_bukti"), "komplain")
    data.setdefault("komplain_list", []).insert(0, {
        "id": uuid.uuid4().hex[:8],
        "jenis_kiriman": (request.form.get("jenis_kiriman") or "Komplain / Pengaduan").strip(),
        "nama_pelapor": nama,
        "kontak_pelapor": (request.form.get("kontak_pelapor") or "").strip(),
        "rw_wilayah": (request.form.get("rw_wilayah") or "").strip(),
        "kategori_bidang": (request.form.get("kategori_bidang") or "Umum / Sekretariat").strip(),
        "subjek": subjek,
        "isi_komplain": isi,
        "file_url": bukti_url or "",
        "file_nama": secure_filename(request.files["file_bukti"].filename) if (request.files.get("file_bukti") and request.files["file_bukti"].filename) else "",
        "status": "Baru",
        "tanggal": datetime.now().strftime("%d %B %Y %H:%M"),
    })
    save_data(data)
    flash("Komplain / pengaduan Anda berhasil dikirim.", "success")
    return redirect(url_for("kontak") + "#form-komplain")


@app.route("/kirim-artikel", methods=["GET", "POST"])
def kirim_artikel():
    data = load_data()
    if request.method == "POST":
        penulis = (request.form.get("nama_penulis") or "").strip()
        judul = (request.form.get("judul_artikel") or "").strip()
        isi = (request.form.get("isi_artikel") or "").strip()
        if not (penulis and judul and isi):
            flash("Mohon lengkapi nama penulis, judul artikel, dan isi naskah.", "error")
            return redirect(url_for("kirim_artikel") + "#form-artikel")

        file_obj = request.files.get("file_artikel")
        lampiran_url = _save_upload(file_obj, "artikel")
        item = {
            "id": uuid.uuid4().hex[:8],
            "jenis_kiriman": "Kirim / Upload Artikel",
            "nama_pelapor": penulis,
            "kontak_pelapor": (request.form.get("kontak_penulis") or "").strip(),
            "rw_wilayah": (request.form.get("rw_wilayah") or "").strip(),
            "kategori_bidang": (request.form.get("kategori_artikel") or "Opini Pemuda").strip(),
            "subjek": judul,
            "isi_komplain": isi,
            "file_url": lampiran_url or "",
            "file_nama": secure_filename(file_obj.filename) if (file_obj and file_obj.filename) else "",
            "status": "Baru",
            "tanggal": datetime.now().strftime("%d %B %Y %H:%M"),
        }
        data.setdefault("komplain_list", []).insert(0, item)
        data.setdefault("artikel_masuk_list", []).insert(0, item)
        save_data(data)
        flash("Artikel berhasil diunggah dan menunggu kurasi redaksi.", "success")
        return redirect(url_for("kirim_artikel") + "#form-artikel")

    return render_template("index.html", data=data, halaman="kirim_artikel")


# ---------------- AUTH & ADMIN ----------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("admin_logged_in"):
        return redirect(url_for("admin"))
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = (request.form.get("password") or "").strip()
        if username == ADMIN_USER and password == ADMIN_PASS:
            session["admin_logged_in"] = True
            session["admin_user"] = username
            return redirect(url_for("admin"))
        flash("Username atau password pengurus tidak sesuai.", "error")

    login_tpl = os.path.join(BASE_DIR, "templates", "login.html")
    if os.path.exists(login_tpl):
        try:
            return render_template("login.html", data=load_data())
        except Exception:
            return _render_login_fallback()
    return _render_login_fallback()


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("beranda"))


@app.route("/admin", methods=["GET", "POST"])
def admin():
    if not session.get("admin_logged_in"):
        return redirect(url_for("login"))

    data = load_data()

    if request.method == "POST":
        form_type = (request.form.get("form_type") or "").strip()
        anchor = "#tab-komplain"

        if form_type == "poster_prioritas":
            simpan_poster_prioritas(request, data)
            anchor = "#tab-prioritas"
        elif form_type == "struktur":
            pengurus = data.setdefault("pengurus", {})
            for key in ("ketua", "waketum", "sekretaris1", "bendahara", "direktur_lbh"):
                if request.form.get(key) is not None:
                    pengurus[key] = request.form.get(key, "").strip()
            anchor = "#tab-struktur"
        elif form_type == "profil_sambutan":
            if request.form.get("alamat") is not None:
                data["alamat"] = request.form.get("alamat", "").strip()
            if request.form.get("email") is not None:
                data["email"] = request.form.get("email", "").strip()
            if request.form.get("visi_misi") is not None:
                data["visi_misi"] = request.form.get("visi_misi", "").strip()
            sambutan_raw = request.form.get("sambutan_text")
            if sambutan_raw is not None:
                paragraf = [p.strip() for p in sambutan_raw.split("\n\n") if p.strip()]
                if paragraf:
                    data["sambutan"] = paragraf
            anchor = "#tab-profil"
        elif form_type == "narasi_proker":
            data["narasi_proker"] = (request.form.get("narasi_proker") or "").strip()
            anchor = "#tab-proker"
        elif form_type == "video_dokumentasi":
            vid = data.setdefault("video_dokumentasi", {})
            vid["judul"] = (request.form.get("video_judul") or vid.get("judul") or "Video Dokumentasi").strip()
            vid["url"] = (request.form.get("video_url") or vid.get("url") or "").strip()
            anchor = "#tab-galeri"
        elif form_type == "tambah_opini":
            judul = (request.form.get("judul") or "").strip() or "Tulisan Opini Pemuda"
            data.setdefault("opini_list", []).insert(0, {
                "id": uuid.uuid4().hex[:8],
                "kategori": (request.form.get("kategori") or "Opini Pemuda").strip(),
                "judul": judul,
                "penulis": (request.form.get("penulis") or "Redaksi").strip(),
                "tanggal": (request.form.get("tanggal") or datetime.now().strftime("%d %B %Y")).strip(),
                "ringkasan": (request.form.get("ringkasan") or "").strip(),
                "isi_lengkap": (request.form.get("ringkasan") or "").strip(),
                "gambar": "/static/logo.jpeg",
                "sumber": "upload",
            })
            anchor = "#tab-opini"
        elif form_type == "prestasi_narasi":
            data["prestasi_narasi"] = (request.form.get("prestasi_narasi") or "").strip()
            anchor = "#tab-prestasi"

        synced, detail = save_data(data, sync_remote=True)
        _flash_save(synced, detail, "Perubahan tersimpan")
        return redirect(url_for("admin") + anchor)

    remote_active = _supabase_enabled() or _github_enabled()
    return render_template(
        "admin.html",
        data=data,
        github_sync=remote_active,
        supabase_sync=_supabase_enabled(),
        daftar_komplain=data.get("komplain_list", []),
        daftar_artikel_masuk=data.get("artikel_masuk_list", []),
    )


@app.route("/admin/update-status-komplain/<komplain_id>", methods=["POST"])
def admin_update_status_komplain(komplain_id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("login"))
    data = load_data()
    status_baru = (request.form.get("status") or "Baru").strip()
    for item in data.get("komplain_list", []):
        if str(item.get("id")) == str(komplain_id):
            item["status"] = status_baru
            break
    synced, detail = save_data(data, sync_remote=True)
    _flash_save(synced, detail, f"Status diubah menjadi {status_baru}")
    return redirect(url_for("admin") + "#tab-komplain")


@app.route("/admin/terbitkan-artikel/<komplain_id>", methods=["POST"])
def admin_terbitkan_artikel(komplain_id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("login"))
    data = load_data()
    target = next((k for k in data.get("komplain_list", []) if str(k.get("id")) == str(komplain_id)), None)
    if target:
        target["status"] = "Diterbitkan ke Opini"
        data.setdefault("opini_list", []).insert(0, {
            "id": uuid.uuid4().hex[:8],
            "kategori": target.get("kategori_bidang") or "Opini Pemuda",
            "judul": target.get("subjek") or "Opini Warga",
            "penulis": target.get("nama_pelapor") or "Warga Harapan Jaya",
            "tanggal": datetime.now().strftime("%d %B %Y"),
            "ringkasan": (target.get("isi_komplain") or "")[:180],
            "isi_lengkap": target.get("isi_komplain") or "",
            "gambar": target.get("file_url") if str(target.get("file_url", "")).startswith(("/uploads/", "/static/", "http")) else "/static/logo.jpeg",
            "sumber": "warga",
        })
        synced, detail = save_data(data, sync_remote=True)
        _flash_save(synced, detail, "Artikel diterbitkan ke halaman Opini")
    return redirect(url_for("admin") + "#tab-komplain")


@app.route("/admin/hapus-komplain/<komplain_id>", methods=["POST"])
def admin_hapus_komplain(komplain_id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("login"))
    data = load_data()
    komplain = data.get("komplain_list", [])
    baru = [k for k in komplain if str(k.get("id")) != str(komplain_id)]
    if len(baru) != len(komplain):
        data["komplain_list"] = baru
        synced, detail = save_data(data, sync_remote=True)
        _flash_save(synced, detail, "Kiriman dihapus")
    return redirect(url_for("admin") + "#tab-komplain")


@app.route("/admin/hapus-galeri/<int:idx>", methods=["POST"])
def admin_hapus_galeri(idx):
    if not session.get("admin_logged_in"):
        return redirect(url_for("login"))
    data = load_data()
    galeri = data.get("galeri", [])
    if 0 <= idx < len(galeri):
        galeri.pop(idx)
        data["galeri"] = galeri
        synced, detail = save_data(data, sync_remote=True)
        _flash_save(synced, detail, "Foto galeri dihapus")
    else:
        flash("Item galeri tidak ditemukan.", "error")
    return redirect(url_for("admin") + "#tab-galeri")


@app.route("/admin/hapus-poster/<int:idx>", methods=["POST"])
def admin_hapus_poster(idx):
    if not session.get("admin_logged_in"):
        return redirect(url_for("login"))
    data = load_data()
    posters = data.get("posters", [])
    if 0 <= idx < len(posters):
        posters.pop(idx)
        data["posters"] = posters
        synced, detail = save_data(data, sync_remote=True)
        _flash_save(synced, detail, "Poster slider dihapus")
    return redirect(url_for("admin") + "#tab-berita")


@app.route("/admin/hapus-berita/<berita_id>", methods=["POST"])
def admin_hapus_berita(berita_id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("login"))
    data = load_data()
    berita = data.get("berita", [])
    baru = [b for b in berita if str(b.get("id")) != str(berita_id)]
    if len(baru) != len(berita):
        data["berita"] = baru
        synced, detail = save_data(data, sync_remote=True)
        _flash_save(synced, detail, "Berita dihapus")
    return redirect(url_for("admin") + "#tab-berita")


@app.route("/admin/hapus-opini/<opini_id>", methods=["POST"])
def admin_hapus_opini(opini_id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("login"))
    data = load_data()
    opini = data.get("opini_list", [])
    baru = [o for o in opini if str(o.get("id")) != str(opini_id)]
    if len(baru) != len(opini):
        data["opini_list"] = baru
        synced, detail = save_data(data, sync_remote=True)
        _flash_save(synced, detail, "Opini dihapus")
    return redirect(url_for("admin") + "#tab-opini")


@app.route("/admin/hapus-prestasi/<int:idx>", methods=["POST"])
def admin_hapus_prestasi(idx):
    if not session.get("admin_logged_in"):
        return redirect(url_for("login"))
    data = load_data()
    prestasi = data.get("prestasi_list", [])
    if 0 <= idx < len(prestasi):
        prestasi.pop(idx)
        data["prestasi_list"] = prestasi
        synced, detail = save_data(data, sync_remote=True)
        _flash_save(synced, detail, "Prestasi dihapus")
    return redirect(url_for("admin") + "#tab-prestasi")


@app.route("/admin/hapus-proker/<int:idx>", methods=["POST"])
def admin_hapus_proker(idx):
    if not session.get("admin_logged_in"):
        return redirect(url_for("login"))
    data = load_data()
    proker = data.get("program_kerja", [])
    if 0 <= idx < len(proker):
        proker.pop(idx)
        data["program_kerja"] = proker
        synced, detail = save_data(data, sync_remote=True)
        _flash_save(synced, detail, "Bidang proker dihapus")
    return redirect(url_for("admin") + "#tab-proker")


if __name__ == "__main__":
    app.run(debug=True, port=5000)
