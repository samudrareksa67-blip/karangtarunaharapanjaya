import base64
import copy
import json
import os
import uuid
from datetime import datetime
from urllib.parse import quote_plus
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
os.makedirs(UPLOAD_DIR, exist_ok=True)

ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "harapanjaya2026")

GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GITHUB_REPO = os.environ.get("GITHUB_REPO", "").strip()  # contoh: owner/repo
GITHUB_BRANCH = os.environ.get("GITHUB_BRANCH", "main").strip()
GITHUB_DATA_PATH = os.environ.get("GITHUB_DATA_PATH", "data/site_data.json").strip()

DEFAULT_POSTER_PRIORITAS = {
    "judul": "PROGRAM PRIORITAS KARANG TARUNA YANG AKAN DIREALISASIKAN TA 2026",
    "subjudul": "1. BAZAAR UMKM DIGITAL, BANK SAMPAH UNIT RW, POSKO LBH GRATIS & TURNAMEN FUTSAL ANTAR RW",
    "keterangan": "Dilaksanakan serentak bersama Pengurus Unit RW 01–RW 21 & Kelurahan Harapan Jaya, Kecamatan Bekasi Utara.",
    "fotos": [
        {
            "gambar": "/static/logo.jpeg",
            "caption": "Bazaar UMKM Digital Harapan Jaya",
            "ig_url": "",
        },
        {
            "gambar": "/static/logo.jpeg",
            "caption": "Bank Sampah & Penghijauan Unit RW",
            "ig_url": "",
        },
        {
            "gambar": "/static/logo.jpeg",
            "caption": "Turnamen Olahraga & Festival Budaya Pemuda",
            "ig_url": "",
        },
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
    "misi_list": [
        "Menguatkan kaderisasi dan sinergi pemuda lintas RW 01–RW 21 bersama Kelurahan Harapan Jaya.",
        "Mendorong digitalisasi UMKM warga, pelatihan kerja, dan ekonomi kreatif.",
        "Menggerakkan bank sampah unit RW, mitigasi bencana, dan kepedulian lingkungan.",
        "Menghadirkan layanan konsultasi hukum gratis (LBH) serta pembinaan generasi muda.",
    ],
    "latar_belakang": "Karang Taruna Kelurahan Harapan Jaya merupakan organisasi sosial kemasyarakatan wadah pengembangan generasi muda yang tumbuh dan berkembang atas dasar kesadaran dan tanggung jawab sosial.",
    "sambutan": [
        "Assalamu'alaikum warahmatullahi wabarakatuh. Puji syukur ke hadirat Allah SWT atas segala rahmat dan karunia-Nya.",
        "Portal resmi ini kami hadirkan sebagai ruang informasi, kolaborasi pemuda, katalog UMKM, layanan LBH, serta kanal aspirasi warga Kelurahan Harapan Jaya, Kecamatan Bekasi Utara, Kota Bekasi.",
    ],
    "video_dokumentasi": {
        "judul": "Video Dokumentasi Kegiatan",
        "tipe": "embed",
        "url": "https://www.youtube.com/embed/dQw4w9WgXcQ",
    },
    "posters": [
        {
            "judul": "Selamat & Sukses Kepengurusan Karang Taruna Harapan Jaya",
            "gambar": "/static/logo.jpeg",
            "ig_url": "",
            "sumber": "lokal",
        }
    ],
    "berita": [
        {
            "id": "1",
            "banner_judul": "Sinergi Pemuda & Kelurahan",
            "judul": "Konsolidasi Program Kerja Karang Taruna Harapan Jaya",
            "ringkasan": "Penyusunan rencana kerja 10 bidang, bank sampah RW, dan layanan LBH warga.",
            "isi_lengkap": "Pengurus Karang Taruna Kelurahan Harapan Jaya melaksanakan konsolidasi program kerja bersama unsur kewilayahan untuk mendukung pemberdayaan pemuda dan warga.",
            "tanggal": "Desember 2026",
            "bidang": "Sekretariat & Bidang 1",
            "gambar": "/static/logo.jpeg",
            "ig_url": "",
        }
    ],
    "galeri": [
        {
            "gambar": "/static/logo.jpeg",
            "caption": "Dokumentasi Kegiatan Karang Taruna Harapan Jaya",
            "tanggal": "2026",
            "sumber": "lokal",
            "ig_url": "",
        }
    ],
    "dokumentasi": [
        {"gambar": "/static/logo.jpeg", "caption": "Bazaar UMKM Digital Harapan Jaya", "ig_url": ""},
        {"gambar": "/static/logo.jpeg", "caption": "Bank Sampah & Penghijauan Unit RW", "ig_url": ""},
        {"gambar": "/static/logo.jpeg", "caption": "Turnamen Olahraga & Festival Budaya Pemuda", "ig_url": ""},
    ],
    "poster_prioritas": copy.deepcopy(DEFAULT_POSTER_PRIORITAS),
    "narasi_proker": "Program kerja disusun terukur melalui 10 bidang strategis dan Badan Otonom LBH.",
    "program_kerja": [
        {
            "kode": "BIDANG 1",
            "judul": "Organisasi, Kaderisasi & Keanggotaan",
            "tugas": "Konsolidasi pengurus dan kaderisasi pemuda RW.",
            "koordinator": "Wakil Ketua 1",
            "kpi": ["Pendataan kader aktif", "Rapat koordinasi rutin"],
            "mitra": "Kelurahan Harapan Jaya & Unit RW",
            "jangka_pendek": ["Pemutakhiran database pengurus & kader"],
            "jangka_menengah": ["Pelatihan kepemimpinan pemuda"],
            "jangka_panjang": ["Regenerasi kader berkelanjutan 2027–2031"],
        }
    ],
    "sinergi": [
        {
            "kolaborasi": "Bidang 2 (UMKM) + Bidang 8 (Kominfo)",
            "kegiatan": "Katalog digital UMKM warga dan promosi bazaar kelurahan.",
        }
    ],
    "pembina_dewan": {
        "pembina_umum": "Lurah Harapan Jaya",
        "pembina_teknis": "Kasie Kesos Kelurahan Harapan Jaya",
        "pembina_keamanan": ["Babinkamtibmas", "Bimaspol"],
        "mpkt": ["Tokoh Masyarakat Harapan Jaya"],
        "majelis_kehormatan": ["Senior & Penasihat Karang Taruna"],
    },
    "pengurus": {
        "ketua": "Ketua Umum Karang Taruna",
        "waketum": "Aji Sumantri",
        "sekretaris1": "Fadli Rabani Assalam",
        "sekretaris2": "Pupung Dianing Ratri",
        "bendahara": "Bendahara Umum",
        "waketum1": "Waketum 1",
        "waketum2": "Waketum 2",
        "waketum3": "Waketum 3",
        "waketum4": "Waketum 4",
        "waketum5": "Waketum 5",
        "direktur_lbh": "Ari Wijaya",
        "advisor_lbh": "Mahfud Latuconsina, S.H",
        "koordinator_lbh2": "M. Faqih Zuhdy, S.H",
    },
    "prestasi_narasi": "Capaian kolaborasi pemuda, sosial kemasyarakatan, dan pemberdayaan warga.",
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


def _deep_merge(base: dict, override: dict) -> dict:
    result = copy.deepcopy(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(result.get(k), dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


def _github_fetch_json() -> dict | None:
    if not (GITHUB_TOKEN and GITHUB_REPO):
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
        with urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            content_b64 = payload.get("content", "")
            if content_b64:
                decoded = base64.b64decode(content_b64).decode("utf-8")
                return json.loads(decoded)
    except Exception:
        return None
    return None


def _github_save_json(data: dict) -> None:
    if not (GITHUB_TOKEN and GITHUB_REPO):
        return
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
        with urlopen(req_get, timeout=8) as resp:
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
            pass
    except Exception:
        pass


def normalize_data(raw: dict) -> dict:
    data = _deep_merge(DEFAULT_DATA, raw or {})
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
                    "ig_url": doc_fotos[idx].get("ig_url") or "",
                })
            else:
                fotos.append(copy.deepcopy(DEFAULT_POSTER_PRIORITAS["fotos"][idx]))
    prioritas["fotos"] = fotos[:3]
    data["poster_prioritas"] = prioritas
    return data


def load_data() -> dict:
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return normalize_data(json.load(f))
        except Exception:
            pass

    repo_data = _github_fetch_json()
    if repo_data is not None:
        normalized = normalize_data(repo_data)
        save_data(normalized, sync_github=False)
        return normalized

    repo_seed = os.path.join(BASE_DIR, "data", "site_data.json")
    if os.path.exists(repo_seed):
        try:
            with open(repo_seed, "r", encoding="utf-8") as f:
                return normalize_data(json.load(f))
        except Exception:
            pass

    return normalize_data(DEFAULT_DATA)


def save_data(data: dict, sync_github: bool = True) -> None:
    normalized = normalize_data(data)
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(normalized, f, ensure_ascii=False, indent=2)
    if sync_github:
        _github_save_json(normalized)


def _save_upload(file_storage, prefix: str) -> str | None:
    if not file_storage or not file_storage.filename:
        return None
    clean_name = secure_filename(file_storage.filename) or "file"
    ext = os.path.splitext(clean_name)[1].lower()
    fname = f"{prefix}_{uuid.uuid4().hex[:8]}{ext}"
    dest = os.path.join(UPLOAD_DIR, fname)
    file_storage.save(dest)
    return f"/uploads/{fname}"


def simpan_poster_prioritas(req, data: dict) -> None:
    prioritas = copy.deepcopy(data.get("poster_prioritas") or DEFAULT_POSTER_PRIORITAS)
    existing_fotos = prioritas.get("fotos") or DEFAULT_POSTER_PRIORITAS["fotos"]

    prioritas["judul"] = req.form.get("prioritas_judul", prioritas["judul"]).strip() or DEFAULT_POSTER_PRIORITAS["judul"]
    prioritas["subjudul"] = req.form.get("prioritas_subjudul", prioritas["subjudul"]).strip() or DEFAULT_POSTER_PRIORITAS["subjudul"]
    prioritas["keterangan"] = req.form.get("prioritas_keterangan", prioritas["keterangan"]).strip() or DEFAULT_POSTER_PRIORITAS["keterangan"]

    fotos_baru = []
    for idx in range(3):
        prev = existing_fotos[idx] if idx < len(existing_fotos) else {"gambar": "/static/logo.jpeg", "caption": "", "ig_url": ""}
        caption = req.form.get(f"prioritas_caption_{idx}", prev.get("caption", "")).strip()
        ig_url = req.form.get(f"prioritas_ig_{idx}", prev.get("ig_url", "")).strip()
        gambar_url = req.form.get(f"prioritas_gambar_url_{idx}", prev.get("gambar", "/static/logo.jpeg")).strip() or "/static/logo.jpeg"

        uploaded_url = _save_upload(req.files.get(f"prioritas_foto_{idx}"), f"prioritas_{idx+1}")
        if uploaded_url:
            gambar_url = uploaded_url

        fotos_baru.append({
            "gambar": gambar_url,
            "caption": caption,
            "ig_url": ig_url,
        })

    prioritas["fotos"] = fotos_baru
    data["poster_prioritas"] = prioritas
    data["dokumentasi"] = fotos_baru


def _neighbor_items(items: list[dict], current_slug: str):
    idx = next((i for i, it in enumerate(items) if it["slug"] == current_slug), 0)
    prev_item = items[(idx - 1) % len(items)]
    next_item = items[(idx + 1) % len(items)]
    return prev_item, next_item


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(UPLOAD_DIR, filename)


@app.route("/")
def beranda():
    data = load_data()
    return render_template("index.html", data=data, halaman="beranda")


@app.route("/galeri")
def galeri():
    data = load_data()
    return render_template("index.html", data=data, halaman="galeri")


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
    data = load_data()
    return render_template("index.html", data=data, halaman="profil")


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
    data = load_data()
    return render_template("index.html", data=data, halaman="kontak")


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
        "nama_pelapor": nama,
        "kontak_pelapor": (request.form.get("kontak_pelapor") or "").strip(),
        "rw_wilayah": (request.form.get("rw_wilayah") or "").strip(),
        "kategori_bidang": (request.form.get("kategori_bidang") or "Umum / Sekretariat").strip(),
        "subjek": subjek,
        "isi_komplain": isi,
        "file_bukti": bukti_url or "",
        "tanggal": datetime.now().strftime("%d %B %Y %H:%M"),
    })
    save_data(data)
    flash("Komplain / pengaduan Anda berhasil dikirim dan tercatat di panel pengurus.", "success")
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
        data.setdefault("artikel_masuk_list", []).insert(0, {
            "id": uuid.uuid4().hex[:8],
            "nama_penulis": penulis,
            "kontak_penulis": (request.form.get("kontak_penulis") or "").strip(),
            "rw_wilayah": (request.form.get("rw_wilayah") or "").strip(),
            "kategori_artikel": (request.form.get("kategori_artikel") or "Opini Pemuda").strip(),
            "judul_artikel": judul,
            "isi_artikel": isi,
            "file_lampiran": lampiran_url or "",
            "file_nama": secure_filename(file_obj.filename) if (file_obj and file_obj.filename) else "",
            "tanggal": datetime.now().strftime("%d %B %Y %H:%M"),
        })
        save_data(data)
        flash("Artikel berhasil diunggah dan menunggu kurasi redaksi.", "success")
        return redirect(url_for("kirim_artikel") + "#form-artikel")

    return render_template("index.html", data=data, halaman="kirim_artikel")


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
    return render_template("login.html") if os.path.exists(os.path.join(BASE_DIR, "templates", "login.html")) else (
        '<form method="post" style="max-width:360px;margin:60px auto;font-family:sans-serif;">'
        '<h3>Login Pengurus</h3>'
        '<input name="username" placeholder="Username" required style="display:block;width:100%;padding:8px;margin:8px 0;">'
        '<input type="password" name="password" placeholder="Password" required style="display:block;width:100%;padding:8px;margin:8px 0;">'
        '<button type="submit" style="padding:8px 16px;">Masuk</button></form>'
    )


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

        if form_type == "poster_prioritas":
            simpan_poster_prioritas(request, data)
            save_data(data)
            flash("Poster Program Prioritas TA 2026 berhasil disimpan.", "success")
            return redirect(url_for("admin") + "#poster-prioritas")

        if form_type == "struktur":
            pengurus = data.setdefault("pengurus", {})
            for key in ("ketua", "waketum", "sekretaris1", "bendahara", "direktur_lbh"):
                if request.form.get(key) is not None:
                    pengurus[key] = request.form.get(key, "").strip()
            save_data(data)
            flash("Struktur pengurus berhasil diperbarui.", "success")
            return redirect(url_for("admin") + "#struktur")

        if form_type == "profil_sambutan":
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
            save_data(data)
            flash("Profil & sambutan berhasil diperbarui.", "success")
            return redirect(url_for("admin") + "#profil-sambutan")

        if form_type == "narasi_proker":
            data["narasi_proker"] = (request.form.get("narasi_proker") or "").strip()
            save_data(data)
            flash("Narasi program kerja berhasil diperbarui.", "success")
            return redirect(url_for("admin") + "#proker")

        if form_type == "video_dokumentasi":
            vid = data.setdefault("video_dokumentasi", {})
            vid["judul"] = (request.form.get("video_judul") or vid.get("judul") or "Video Dokumentasi").strip()
            vid["url"] = (request.form.get("video_url") or vid.get("url") or "").strip()
            save_data(data)
            flash("Video dokumentasi berhasil diperbarui.", "success")
            return redirect(url_for("admin") + "#galeri-video")

        if form_type == "tambah_opini":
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
            })
            save_data(data)
            flash("Opini / News Update berhasil diterbitkan.", "success")
            return redirect(url_for("admin") + "#opini")

        if form_type == "prestasi_narasi":
            data["prestasi_narasi"] = (request.form.get("prestasi_narasi") or "").strip()
            save_data(data)
            flash("Narasi prestasi berhasil diperbarui.", "success")
            return redirect(url_for("admin") + "#prestasi")

    return render_template(
        "admin.html",
        data=data,
        daftar_komplain=data.get("komplain_list", []),
        daftar_artikel_masuk=data.get("artikel_masuk_list", []),
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
