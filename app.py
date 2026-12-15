import os
import re
import json
import time
import html
import base64
import shutil
import urllib.request
import urllib.error
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "katar_harapan_jaya_2026_secret")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DATA_FILE = os.path.join(BASE_DIR, "data.json")
STATIC_UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")

IS_VERCEL = bool(os.environ.get("VERCEL"))
if IS_VERCEL:
    DATA_FILE = "/tmp/data.json"
    TMP_UPLOAD_FOLDER = "/tmp/uploads"
    os.makedirs(TMP_UPLOAD_FOLDER, exist_ok=True)
    if not os.path.exists(DATA_FILE) and os.path.exists(REPO_DATA_FILE):
        shutil.copyfile(REPO_DATA_FILE, DATA_FILE)
else:
    DATA_FILE = REPO_DATA_FILE
    TMP_UPLOAD_FOLDER = STATIC_UPLOAD_FOLDER
    os.makedirs(TMP_UPLOAD_FOLDER, exist_ok=True)

# Konfigurasi Akun Admin
ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "harapanjaya2026")

# Konfigurasi GitHub Sync (Diisi lewat Environment Variables Vercel)
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GITHUB_REPO = os.environ.get("GITHUB_REPO", "samudrareksa67-blip/karangtarunaharapanjaya").strip()
GITHUB_BRANCH = os.environ.get("GITHUB_BRANCH", "main").strip()

ALLOWED_IMAGE_EXT = {"png", "jpg", "jpeg", "webp", "gif"}
ALLOWED_VIDEO_EXT = {"mp4", "webm", "ogg", "mov"}

DEFAULT_POSTER_PRIORITAS = {
    "judul": "PROGRAM PRIORITAS KARANG TARUNA YANG AKAN DIREALISASIKAN TA 2026",
    "subjudul": "1. BAZAAR UMKM DIGITAL, BANK SAMPAH UNIT RW & TURNAMEN FUTSAL ANTAR RW",
    "keterangan": "Dilaksanakan serentak bersama Pengurus Unit RW 01–RW 15 & Kelurahan Harapan Jaya, Kecamatan Bekasi Utara.",
}

PROKER_PAGES = [
    {"slug": "rencana-2026", "judul": "Rencana Kegiatan Tahun 2026 (10 Bidang & LBH)"},
    {"slug": "lkpj-sinergi", "judul": "Hasil Program dan Kegiatan (LKPJ & Sinergi Bidang)"},
    {"slug": "rencana-2027-2031", "judul": "Rencana Kegiatan Strategis Tahun 2027–2031"},
    {"slug": "poster-prioritas", "judul": "Poster Program Prioritas 2026"},
]

PROFIL_PAGES = [
    {"slug": "struktur", "judul": "Struktur Organisasi"},
    {"slug": "visi-misi", "judul": "Visi & Misi"},
    {"slug": "tugas-fungsi", "judul": "Tugas dan Fungsi"},
    {"slug": "sdm", "judul": "Sumber Daya Manusia (SDM)"},
    {"slug": "monografi", "judul": "Monografi Wilayah"},
    {"slug": "sarpras", "judul": "Sarana Prasarana"},
    {"slug": "sejarah", "judul": "Sejarah Harapan Jaya"},
    {"slug": "prestasi", "judul": "Prestasi & Capaian"},
]


def github_commit_file(repo_path: str, content_bytes: bytes, commit_message: str) -> None:
    """Mengunggah atau memperbarui file langsung ke repository GitHub."""
    if not GITHUB_TOKEN or not GITHUB_REPO:
        return

    api_url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{repo_path}"
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "KarangTarunaHarapanJaya-Web",
    }

    sha = None
    try:
        req_get = urllib.request.Request(f"{api_url}?ref={GITHUB_BRANCH}", headers=headers)
        with urllib.request.urlopen(req_get, timeout=15) as resp:
            existing = json.loads(resp.read().decode("utf-8"))
            sha = existing.get("sha")
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise RuntimeError(f"GitHub API gagal membaca {repo_path}: HTTP {e.code}")

    payload = {
        "message": commit_message,
        "content": base64.b64encode(content_bytes).decode("ascii"),
        "branch": GITHUB_BRANCH,
    }
    if sha:
        payload["sha"] = sha

    req_put = urllib.request.Request(
        api_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={**headers, "Content-Type": "application/json"},
        method="PUT",
    )
    try:
        with urllib.request.urlopen(req_put, timeout=20) as resp_put:
            resp_put.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"GitHub API gagal menyimpan {repo_path}: HTTP {e.code} ({detail[:120]})")


def load_data() -> dict:
    target = DATA_FILE if os.path.exists(DATA_FILE) else REPO_DATA_FILE
    with open(target, "r", encoding="utf-8") as f:
        return json.load(f)


def save_data(data: dict, commit_msg: str = "Update konten web via Panel Admin") -> None:
    json_str = json.dumps(data, ensure_ascii=False, indent=2)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        f.write(json_str)

    if GITHUB_TOKEN:
        github_commit_file("data.json", json_str.encode("utf-8"), commit_msg)


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_IMAGE_EXT


def allowed_video(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_VIDEO_EXT


def simpan_media_upload(filename: str, file_bytes: bytes) -> str:
    filepath = os.path.join(TMP_UPLOAD_FOLDER, filename)
    with open(filepath, "wb") as f:
        f.write(file_bytes)

    if GITHUB_TOKEN:
        github_commit_file(f"static/uploads/{filename}", file_bytes, f"Upload media: {filename}")

    return f"/static/uploads/{filename}"


@app.route("/static/uploads/<path:filename>")
def serve_uploads(filename):
    tmp_path = os.path.join(TMP_UPLOAD_FOLDER, filename)
    if os.path.exists(tmp_path):
        return send_from_directory(TMP_UPLOAD_FOLDER, filename)
    return send_from_directory(STATIC_UPLOAD_FOLDER, filename)


def konversi_youtube_embed(raw_url: str) -> str:
    match = re.search(r"(?:v=|youtu\.be/|embed/|shorts/)([A-Za-z0-9_-]{11})", raw_url)
    if not match:
        raise ValueError("Link YouTube tidak valid. Contoh: https://www.youtube.com/watch?v=aqz-KE-bpKQ")
    return f"https://www.youtube.com/embed/{match.group(1)}"


def normalisasi_url_gambar(raw_url: str) -> str:
    if not raw_url:
        return ""
    match_gd = re.search(r"drive\.google\.com/(?:file/d/|open\?id=|uc\?id=)([A-Za-z0-9_-]{15,})", raw_url)
    if match_gd:
        return f"https://drive.google.com/thumbnail?id={match_gd.group(1)}&sz=w1600"
    return raw_url


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("admin_logged_in"):
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def bersihkan_url_instagram(ig_url: str) -> str:
    """Mengambil URL bersih Instagram (p, reel, atau tv) tanpa parameter tracking."""
    match = re.search(r"instagram\.com/(p|reel|tv)/([A-Za-z0-9_-]+)", ig_url)
    if not match:
        raise ValueError("Format link Instagram tidak valid. Contoh: https://www.instagram.com/p/C8Q_QOaSfOY/")
    tipe, shortcode = match.group(1), match.group(2)
    return f"https://www.instagram.com/{tipe}/{shortcode}/"


def ambil_data_instagram(ig_url: str):
    """
    Mendukung postingan 1 foto maupun banyak foto (carousel).
    Jika server Vercel diblokir Instagram, otomatis fallback menggunakan Embed Resmi Instagram
    sehingga seluruh slide carousel tetap tampil interaktif di browser pengunjung.
    """
    clean_url = bersihkan_url_instagram(ig_url)
    shortcode = re.search(r"instagram\.com/(?:p|reel|tv)/([A-Za-z0-9_-]+)", clean_url).group(1)

    headers_browser = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8",
    }

    img_url = ""
    caption = ""

    try:
        embed_url = f"https://www.instagram.com/p/{shortcode}/embed/captioned/"
        req = urllib.request.Request(embed_url, headers=headers_browser)
        with urllib.request.urlopen(req, timeout=10) as resp:
            embed_html = resp.read().decode("utf-8", errors="ignore")

        for pattern in [
            r'<img[^>]+class=["\'][^"\']*EmbeddedMediaImage[^"\']*["\'][^>]+src=["\']([^"\']+)["\']',
            r'<img[^>]+src=["\']([^"\']+)["\'][^>]+class=["\'][^"\']*EmbeddedMediaImage[^"\']*["\']',
            r'"display_url"\s*:\s*"([^"]+)"',
            r'src=["\'](https://[^"\']*cdninstagram\.com/[^"\']+\.jpg[^"\']*)["\']',
        ]:
            m = re.search(pattern, embed_html, re.I)
            if m:
                img_url = html.unescape(m.group(1)).replace("\\u0026", "&").replace("\\/", "/")
                break

        cap_match = re.search(r'<div[^>]+class=["\'][^"\']*Caption[^"\']*["\'][^>]*>(.*?)</div>', embed_html, re.S | re.I)
        if cap_match:
            raw_cap = cap_match.group(1)
            raw_cap = re.sub(r'<a[^>]+class=["\'][^"\']*CaptionUsername[^"\']*["\'][^>]*>.*?</a>', '', raw_cap, flags=re.S | re.I)
            raw_cap = re.sub(r'<br\s*/?>', '\n', raw_cap, flags=re.I)
            caption = html.unescape(re.sub(r'<[^>]+>', '', raw_cap)).strip()
            caption = re.sub(r'\n{3,}', '\n\n', caption)
    except Exception:
        pass

    saved_path = ""
    if img_url:
        try:
            filename = f"ig_{shortcode}_{int(time.time())}.jpg"
            img_req = urllib.request.Request(img_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(img_req, timeout=10) as img_resp:
                img_bytes = img_resp.read()
            saved_path = simpan_media_upload(filename, img_bytes)
        except Exception:
            saved_path = ""

    baris_bersih = [b.strip() for b in caption.splitlines() if b.strip() and not b.strip().startswith("#")]
    judul_otomatis = baris_bersih[0][:95] if baris_bersih else f"Postingan Instagram ({shortcode})"

    teks_tanpa_tag = re.sub(r"#\S+", "", caption).strip()
    ringkasan_otomatis = (teks_tanpa_tag[:155] + "...") if len(teks_tanpa_tag) > 155 else teks_tanpa_tag

    return {
        "banner_judul": judul_otomatis.upper(),
        "judul": judul_otomatis,
        "tanggal": time.strftime("%d %B %Y"),
        "gambar": saved_path or "/static/logo.jpeg",
        "ig_url": clean_url,
        "ig_embed": True,
        "ringkasan": ringkasan_otomatis or f"Dokumentasi kegiatan Karang Taruna Harapan Jaya ({clean_url})",
        "isi_lengkap": caption or f"Lihat dokumentasi selengkapnya pada postingan Instagram: {clean_url}",
    }


def proses_sumber_gambar(sumber_tipe: str, file_upload, raw_url: str, prefix: str = "img"):
    """
    Mengembalikan tuple: (gambar_path, judul_otomatis, caption_otomatis, ig_embed_url)
    """
    raw_url = (raw_url or "").strip()

    if sumber_tipe == "file":
        if not file_upload or not file_upload.filename or not allowed_file(file_upload.filename):
            raise ValueError("Pilih file gambar berformat JPG, PNG, atau WEBP terlebih dahulu.")
        filename = f"{prefix}_{int(time.time())}_{secure_filename(file_upload.filename)}"
        saved_path = simpan_media_upload(filename, file_upload.read())
        return saved_path, "", "", ""

    if sumber_tipe == "instagram":
        if not raw_url or "instagram.com/" not in raw_url:
            raise ValueError("Masukkan link postingan Instagram yang valid (contoh: https://www.instagram.com/p/C8Q_QOaSfOY/).")
        hasil_ig = ambil_data_instagram(raw_url)
        return hasil_ig["gambar"], hasil_ig["judul"], hasil_ig["isi_lengkap"], hasil_ig["ig_url"]

    if sumber_tipe == "gdrive":
        match_gd = re.search(r"(?:/d/|id=)([A-Za-z0-9_-]{15,})", raw_url)
        if not match_gd:
            raise ValueError("Format link Google Drive tidak valid. Pastikan memakai link berbagi file (https://drive.google.com/file/d/.../view).")
        file_id = match_gd.group(1)
        return f"https://drive.google.com/thumbnail?id={file_id}&sz=w1600", "", "", ""

    if sumber_tipe == "url":
        if not raw_url.startswith(("http://", "https://", "/static/")):
            raise ValueError("Masukkan URL gambar yang diawali http:// atau https://.")
        if "instagram.com/" in raw_url:
            hasil_ig = ambil_data_instagram(raw_url)
            return hasil_ig["gambar"], hasil_ig["judul"], hasil_ig["isi_lengkap"], hasil_ig["ig_url"]
        return normalisasi_url_gambar(raw_url), "", "", ""

    raise ValueError("Pilih salah satu opsi sumber gambar.")


def get_prev_next(items, slug):
    idx = next((i for i, item in enumerate(items) if item["slug"] == slug), 0)
    prev_item = items[(idx - 1) % len(items)]
    next_item = items[(idx + 1) % len(items)]
    return prev_item, next_item


def cocok_kata(query: str, *teks_sumber: str) -> bool:
    q = " ".join(query.lower().split())
    if not q:
        return False
    gabungan = " ".join(t.lower() for t in teks_sumber if t)
    if q in gabungan:
        return True
    kata_kata = q.split()
    return all(k in gabungan for k in kata_kata)


def cari_konten(query: str, data: dict):
    hasil = []
    if not query.strip():
        return hasil

    menu_proker = [
        ("Program & Kegiatan (2026–2031)", "/program-kerja"),
        ("Rencana Kegiatan Tahun 2026 (10 Bidang & LBH)", "/program-kerja/rencana-2026"),
        ("Hasil Program dan Kegiatan (LKPJ & Sinergi Bidang)", "/program-kerja/lkpj-sinergi"),
        ("Rencana Kegiatan Strategis Tahun 2027–2031", "/program-kerja/rencana-2027-2031"),
        ("Poster Program Prioritas 2026", "/program-kerja/poster-prioritas"),
    ]
    for judul, url in menu_proker:
        if cocok_kata(query, judul, "program kerja kegiatan"):
            hasil.append({"judul": judul, "url": url})

    for item in data["program_kerja"]:
        isi_prog = " ".join(
            [item["kode"], item["judul"], item["tugas"], item["koordinator"], item["mitra"]]
            + item.get("jangka_pendek", [])
            + item.get("jangka_menengah", [])
            + item.get("jangka_panjang", [])
        )
        if cocok_kata(query, isi_prog):
            hasil.append({
                "judul": f"{item['kode']} : {item['judul']}",
                "url": "/program-kerja/rencana-2026",
            })

    if cocok_kata(query, "Profil Karang Taruna Harapan Jaya", "/profil"):
        hasil.append({"judul": "Profil Karang Taruna Harapan Jaya", "url": "/profil"})

    pd = data.get("pembina_dewan", {})
    pg = data.get("pengurus", {})
    struktur_extra = " ".join(
        [
            "struktur organisasi ketua sekretaris bendahara wakil ketua lbh pembina umum teknis babinkamtibmas bimaspol mpkt majelis kehormatan",
            pd.get("pembina_umum", ""),
            pd.get("pembina_teknis", ""),
            " ".join(pd.get("pembina_keamanan", [])),
            " ".join(pd.get("mpkt", [])),
            " ".join(pd.get("majelis_kehormatan", [])),
            " ".join(str(v) for v in pg.values()),
        ]
    )

    prestasi_extra = " ".join(
        [data.get("prestasi_narasi", "")]
        + [f"{p.get('judul', '')} {p.get('keterangan', '')}" for p in data.get("prestasi_list", [])]
    )
    profil_extra = {
        "struktur": struktur_extra,
        "visi-misi": f"visi misi {data['visi_misi']} {' '.join(data['misi_list'])}",
        "tugas-fungsi": f"tugas pokok fungsi {data['latar_belakang']}",
        "sdm": "sumber daya manusia sdm pengurus kader rw",
        "monografi": f"monografi wilayah geografis penduduk peta unit rw sekretariat {data['alamat']}",
        "sarpras": "sarana prasarana sekretariat bank sampah olahraga",
        "sejarah": "sejarah harapan jaya bekasi utara",
        "prestasi": f"prestasi capaian kegiatan turnamen bazaar {prestasi_extra}",
    }
    for p in PROFIL_PAGES:
        extra = profil_extra.get(p["slug"], "")
        if cocok_kata(query, p["judul"], extra):
            hasil.append({"judul": f"Profil — {p['judul']}", "url": f"/profil/{p['slug']}"})

    for b in data["berita"]:
        if cocok_kata(query, b["judul"], b["bidang"], b["ringkasan"], b["isi_lengkap"], "berita kegiatan"):
            hasil.append({"judul": f"Berita: {b['judul']}", "url": f"/berita/{b['id']}"})

    if cocok_kata(query, "Galeri Foto Kegiatan Instagram", "galeri dokumentasi foto instagram"):
        hasil.append({"judul": "Galeri Kegiatan", "url": "/galeri"})

    if cocok_kata(
        query,
        "Kontak Sekretariat & LBH",
        f"kontak alamat telepon whatsapp email {data['alamat']} {data['email']} {data['telepon']} lbh pendaftaran anggota",
    ):
        hasil.append({"judul": "Kontak & Layanan Sekretariat / LBH", "url": "/kontak"})

    unik = []
    seen = set()
    for item in hasil:
        if item["url"] not in seen:
            seen.add(item["url"])
            unik.append(item)
    return unik


@app.route("/")
def beranda():
    data = load_data()
    return render_template("index.html", halaman="beranda", data=data)


@app.route("/berita/<int:berita_id>")
def berita_detail(berita_id):
    data = load_data()
    berita = next((b for b in data["berita"] if b["id"] == berita_id), None)
    return render_template("index.html", halaman="berita_detail", data=data, berita=berita)


@app.route("/program-kerja")
def program_kerja():
    data = load_data()
    q = request.args.get("q", "").strip()
    hasil_cari = cari_konten(q, data) if q else []
    return render_template("index.html", halaman="proker", data=data, q=q, hasil_cari=hasil_cari)


@app.route("/program-kerja/<bagian>")
def proker_detail(bagian):
    data = load_data()
    valid_slugs = {p["slug"] for p in PROKER_PAGES}
    if bagian not in valid_slugs:
        bagian = "rencana-2026"
    judul_proker = next(p["judul"] for p in PROKER_PAGES if p["slug"] == bagian)
    prev_proker, next_proker = get_prev_next(PROKER_PAGES, bagian)
    return render_template(
        "index.html",
        halaman="proker_detail",
        bagian=bagian,
        judul_proker=judul_proker,
        prev_proker=prev_proker,
        next_proker=next_proker,
        data=data,
    )


@app.route("/profil")
def profil():
    data = load_data()
    return render_template("index.html", halaman="profil", data=data)


@app.route("/profil/<bagian>")
def profil_detail(bagian):
    data = load_data()
    valid_slugs = {p["slug"] for p in PROFIL_PAGES}
    if bagian not in valid_slugs:
        bagian = "struktur"
    judul_profil = next(p["judul"] for p in PROFIL_PAGES if p["slug"] == bagian)
    prev_profil, next_profil = get_prev_next(PROFIL_PAGES, bagian)
    return render_template(
        "index.html",
        halaman="profil_detail",
        bagian=bagian,
        judul_profil=judul_profil,
        prev_profil=prev_profil,
        next_profil=next_profil,
        data=data,
    )


@app.route("/galeri")
def galeri():
    data = load_data()
    return render_template("index.html", halaman="galeri", data=data)


@app.route("/kontak")
def kontak():
    data = load_data()
    return render_template("index.html", halaman="kontak", data=data)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if username == ADMIN_USER and password == ADMIN_PASS:
            session["admin_logged_in"] = True
            return redirect(url_for("admin_panel"))
        flash("Username atau Password salah!", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("admin_logged_in", None)
    return redirect(url_for("beranda"))


@app.route("/admin")
@login_required
def admin_panel():
    data = load_data()
    return render_template("admin.html", data=data, github_sync=bool(GITHUB_TOKEN))


@app.route("/admin/update-video", methods=["POST"])
@login_required
def admin_update_video():
    try:
        data = load_data()
        tipe_video = request.form.get("tipe_video", "youtube").strip()
        judul_video = request.form.get("judul_video", "").strip() or "Profil & Dokumentasi Video Kegiatan"

        if tipe_video == "file":
            file_vid = request.files.get("video_file")
            if not file_vid or not file_vid.filename or not allowed_video(file_vid.filename):
                flash("Pilih file video berformat MP4, WEBM, OGG, atau MOV terlebih dahulu.", "error")
                return redirect(url_for("admin_panel"))
            filename = f"video_{int(time.time())}_{secure_filename(file_vid.filename)}"
            saved_path = simpan_media_upload(filename, file_vid.read())
            data["video_dokumentasi"] = {
                "tipe": "file",
                "url": saved_path,
                "judul": judul_video,
            }
        else:
            raw_yt = request.form.get("youtube_url", "").strip()
            embed_url = konversi_youtube_embed(raw_yt)
            data["video_dokumentasi"] = {
                "tipe": "youtube",
                "url": embed_url,
                "judul": judul_video,
            }

        save_data(data, "Update video dokumentasi beranda")
        flash("Video Profil & Dokumentasi Kegiatan di Beranda berhasil diperbarui!", "success")
    except Exception as e:
        flash(f"Gagal memperbarui video: {e}", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/update-umum", methods=["POST"])
@login_required
def admin_update_umum():
    try:
        data = load_data()
        data["nama"] = request.form.get("nama", data["nama"])
        data["alamat"] = request.form.get("alamat", data["alamat"])
        data["telepon"] = request.form.get("telepon", data["telepon"])
        data["email"] = request.form.get("email", data["email"])
        data["kontak"]["whatsapp"] = request.form.get("whatsapp", data["kontak"]["whatsapp"])
        data["kontak"]["pesan_wa"] = request.form.get("pesan_wa", data["kontak"]["pesan_wa"])
        data["kontak"]["instagram"] = request.form.get("instagram", data["kontak"]["instagram"])
        data["kontak"]["instagram_umkm"] = request.form.get("instagram_umkm", data["kontak"]["instagram_umkm"])
        data["visi_misi"] = request.form.get("visi_misi", data["visi_misi"])
        data["narasi_proker"] = request.form.get("narasi_proker", data.get("narasi_proker", ""))

        misi_raw = request.form.get("misi_list", "")
        data["misi_list"] = [line.strip() for line in misi_raw.splitlines() if line.strip()]

        sambutan_raw = request.form.get("sambutan", "")
        data["sambutan"] = [line.strip() for line in sambutan_raw.splitlines() if line.strip()]

        save_data(data, "Update informasi umum, sambutan, & visi misi")
        flash("Informasi umum, kontak, sambutan, & visi misi berhasil diperbarui!", "success")
    except Exception as e:
        flash(f"Gagal menyimpan perubahan: {e}", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/update-pengurus", methods=["POST"])
@login_required
def admin_update_pengurus():
    try:
        data = load_data()
        keys = [
            "ketua", "waketum", "sekretaris1", "sekretaris2", "bendahara",
            "waketum1", "waketum2", "waketum3", "waketum4", "waketum5",
            "direktur_lbh", "anggota_lbh",
            "bidang1", "bidang2", "bidang3", "bidang4", "bidang5",
            "bidang6", "bidang7", "bidang8", "bidang9", "bidang10",
        ]
        for key in keys:
            if key in request.form:
                data["pengurus"][key] = request.form.get(key, "").strip()
        if "sekretaris1" in request.form:
            data["pengurus"]["sekretaris"] = request.form.get("sekretaris1", "").strip()

        pd = data.setdefault("pembina_dewan", {})
        pd["pembina_umum"] = request.form.get("pembina_umum", pd.get("pembina_umum", "")).strip()
        pd["pembina_teknis"] = request.form.get("pembina_teknis", pd.get("pembina_teknis", "")).strip()

        keamanan_raw = request.form.get("pembina_keamanan", "")
        pd["pembina_keamanan"] = [line.strip() for line in keamanan_raw.splitlines() if line.strip()]

        mpkt_raw = request.form.get("mpkt", "")
        pd["mpkt"] = [line.strip() for line in mpkt_raw.splitlines() if line.strip()]

        mk_raw = request.form.get("majelis_kehormatan", "")
        pd["majelis_kehormatan"] = [line.strip() for line in mk_raw.splitlines() if line.strip()]

        save_data(data, "Update struktur pengurus, pembina, MPKT, & MK")
        flash("Pembina, MPKT, Majelis Kehormatan, & Struktur Organisasi berhasil diperbarui!", "success")
    except Exception as e:
        flash(f"Gagal memperbarui struktur organisasi: {e}", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/update-prioritas", methods=["POST"])
@login_required
def admin_update_prioritas():
    try:
        data = load_data()
        prioritas = data.setdefault("poster_prioritas", {})
        prioritas["judul"] = request.form.get("judul", "").strip() or DEFAULT_POSTER_PRIORITAS["judul"]
        prioritas["subjudul"] = request.form.get("subjudul", "").strip() or DEFAULT_POSTER_PRIORITAS["subjudul"]
        prioritas["keterangan"] = request.form.get("keterangan", "").strip()

        dok = data.setdefault("dokumentasi", [])
        while len(dok) < 3:
            dok.append({"gambar": "", "caption": f"Foto Prioritas {len(dok) + 1}"})

        for i in range(3):
            caption_baru = request.form.get(f"caption_{i}", "").strip()
            if caption_baru:
                dok[i]["caption"] = caption_baru

            sumber_tipe = request.form.get(f"sumber_tipe_{i}", "file").strip()
            file_upload = request.files.get(f"foto_file_{i}")
            url_input = request.form.get(f"foto_url_{i}", "").strip()

            if sumber_tipe == "file" and file_upload and file_upload.filename:
                gambar_baru, _, _, ig_embed_url = proses_sumber_gambar("file", file_upload, "", prefix=f"prioritas_{i+1}")
                dok[i]["gambar"] = gambar_baru
                dok[i]["ig_url"] = ig_embed_url
            elif sumber_tipe != "file" and url_input:
                gambar_baru, _, _, ig_embed_url = proses_sumber_gambar(sumber_tipe, None, url_input, prefix=f"prioritas_{i+1}")
                dok[i]["gambar"] = gambar_baru
                dok[i]["ig_url"] = ig_embed_url

        save_data(data, "Update poster program prioritas")
        flash("Poster Program Prioritas berhasil diperbarui!", "success")
    except Exception as e:
        flash(f"Gagal memperbarui Poster Program Prioritas: {e}", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/update-prestasi-narasi", methods=["POST"])
@login_required
def admin_update_prestasi_narasi():
    try:
        data = load_data()
        data["prestasi_narasi"] = request.form.get("prestasi_narasi", "").strip()
        save_data(data, "Update narasi halaman prestasi")
        flash("Narasi pengantar halaman Prestasi berhasil diperbarui!", "success")
    except Exception as e:
        flash(f"Gagal memperbarui narasi Prestasi: {e}", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/tambah-prestasi", methods=["POST"])
@login_required
def admin_tambah_prestasi():
    try:
        data = load_data()
        judul = request.form.get("judul", "").strip()
        keterangan = request.form.get("keterangan", "").strip()
        tahun = request.form.get("tahun", "").strip()
        sumber_tipe = request.form.get("sumber_tipe", "file").strip()
        gambar_url = request.form.get("gambar_url", "").strip()
        file = request.files.get("gambar_file")

        hasil_gambar, judul_otomatis, caption_otomatis, ig_embed_url = proses_sumber_gambar(
            sumber_tipe, file, gambar_url, prefix="prestasi"
        )

        if not judul:
            judul = judul_otomatis or "Prestasi & Penghargaan Karang Taruna"
        if not keterangan:
            keterangan = caption_otomatis or judul

        prestasi_list = data.setdefault("prestasi_list", [])
        new_id = max([p["id"] for p in prestasi_list], default=0) + 1
        prestasi_list.insert(0, {
            "id": new_id,
            "judul": judul,
            "keterangan": keterangan,
            "tahun": tahun or time.strftime("%Y"),
            "gambar": hasil_gambar,
            "ig_url": ig_embed_url,
        })
        save_data(data, f"Tambah prestasi: {judul[:40]}")
        flash("Item Prestasi baru berhasil ditambahkan!", "success")
    except Exception as e:
        flash(f"Gagal menambahkan Prestasi: {e}", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/hapus-prestasi/<int:prestasi_id>", methods=["POST"])
@login_required
def admin_hapus_prestasi(prestasi_id):
    try:
        data = load_data()
        data["prestasi_list"] = [p for p in data.get("prestasi_list", []) if p["id"] != prestasi_id]
        save_data(data, f"Hapus prestasi ID {prestasi_id}")
        flash("Item Prestasi berhasil dihapus.", "success")
    except Exception as e:
        flash(f"Gagal menghapus Prestasi: {e}", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/import-ig", methods=["POST"])
@login_required
def admin_import_ig():
    try:
        data = load_data()
        ig_url = request.form.get("ig_url", "").strip()
        bidang = request.form.get("bidang", "Kegiatan Pemuda").strip()
        judul_custom = request.form.get("judul_custom", "").strip()

        hasil = ambil_data_instagram(ig_url)
        if judul_custom:
            hasil["judul"] = judul_custom
            hasil["banner_judul"] = judul_custom.upper()

        new_id = max([b["id"] for b in data["berita"]], default=0) + 1
        data["berita"].insert(0, {
            "id": new_id,
            "banner_judul": hasil["banner_judul"],
            "judul": hasil["judul"],
            "tanggal": hasil["tanggal"],
            "bidang": bidang,
            "gambar": hasil["gambar"],
            "ringkasan": hasil["ringkasan"],
            "isi_lengkap": hasil["isi_lengkap"],
            "ig_url": hasil["ig_url"],
        })
        save_data(data, f"Import berita IG: {hasil['judul'][:40]}")
        flash("Berita dari Instagram berhasil diambil dan diterbitkan!", "success")
    except Exception as e:
        flash(f"Gagal mengambil otomatis dari Instagram ({e}).", "error")

    return redirect(url_for("admin_panel"))


@app.route("/admin/tambah-berita", methods=["POST"])
@login_required
def admin_tambah_berita():
    try:
        data = load_data()
        sumber_tipe = request.form.get("sumber_tipe", "file").strip()
        gambar_url = request.form.get("gambar_url", "").strip()
        file = request.files.get("gambar_file")

        hasil_gambar = ""
        ig_embed_url = ""
        judul_otomatis = ""
        caption_otomatis = ""
        if sumber_tipe == "file":
            if file and file.filename:
                hasil_gambar, _, _, _ = proses_sumber_gambar("file", file, "", prefix="berita")
        elif gambar_url:
            hasil_gambar, judul_otomatis, caption_otomatis, ig_embed_url = proses_sumber_gambar(
                sumber_tipe, None, gambar_url, prefix="berita"
            )

        if not hasil_gambar:
            hasil_gambar = "https://images.unsplash.com/photo-1517486808906-6ca8b3f04846?auto=format&fit=crop&w=800&q=80"

        new_id = max([b["id"] for b in data["berita"]], default=0) + 1
        judul = request.form.get("judul", "").strip() or judul_otomatis or "Kegiatan Karang Taruna"
        banner_judul = request.form.get("banner_judul", "").strip() or judul
        ringkasan = request.form.get("ringkasan", "").strip() or caption_otomatis[:155] or judul
        isi_lengkap = request.form.get("isi_lengkap", "").strip() or caption_otomatis or ringkasan

        data["berita"].insert(0, {
            "id": new_id,
            "banner_judul": banner_judul.upper(),
            "judul": judul,
            "tanggal": request.form.get("tanggal", "") or time.strftime("%d %B %Y"),
            "bidang": request.form.get("bidang", "") or "Kegiatan Pemuda",
            "gambar": hasil_gambar,
            "ig_url": ig_embed_url,
            "ringkasan": ringkasan,
            "isi_lengkap": isi_lengkap,
        })
        save_data(data, f"Tambah berita: {judul[:40]}")
        flash("Berita baru berhasil diterbitkan!", "success")
    except Exception as e:
        flash(f"Gagal menerbitkan berita: {e}", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/hapus-berita/<int:berita_id>", methods=["POST"])
@login_required
def admin_hapus_berita(berita_id):
    try:
        data = load_data()
        data["berita"] = [b for b in data["berita"] if b["id"] != berita_id]
        save_data(data, f"Hapus berita ID {berita_id}")
        flash("Berita berhasil dihapus.", "success")
    except Exception as e:
        flash(f"Gagal menghapus berita: {e}", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/tambah-proker", methods=["POST"])
@login_required
def admin_tambah_proker():
    try:
        data = load_data()
        kpi_raw = request.form.get("kpi", "")
        jp_raw = request.form.get("jangka_pendek", "")
        jm_raw = request.form.get("jangka_menengah", "")
        jpan_raw = request.form.get("jangka_panjang", "")
        kode = request.form.get("kode", "").upper()

        data["program_kerja"].append({
            "kode": kode,
            "judul": request.form.get("judul", "").upper(),
            "tugas": request.form.get("tugas", ""),
            "koordinator": request.form.get("koordinator", ""),
            "kpi": [k.strip() for k in kpi_raw.split(",") if k.strip()],
            "mitra": request.form.get("mitra", ""),
            "jangka_pendek": [line.strip() for line in jp_raw.splitlines() if line.strip()],
            "jangka_menengah": [line.strip() for line in jm_raw.splitlines() if line.strip()],
            "jangka_panjang": [line.strip() for line in jpan_raw.splitlines() if line.strip()],
        })
        save_data(data, f"Tambah program kerja: {kode}")
        flash("Bidang Program Kerja baru berhasil ditambahkan!", "success")
    except Exception as e:
        flash(f"Gagal menambahkan program kerja: {e}", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/edit-proker/<int:idx>", methods=["POST"])
@login_required
def admin_edit_proker(idx):
    try:
        data = load_data()
        if 0 <= idx < len(data["program_kerja"]):
            kpi_raw = request.form.get("kpi", "")
            jp_raw = request.form.get("jangka_pendek", "")
            jm_raw = request.form.get("jangka_menengah", "")
            jpan_raw = request.form.get("jangka_panjang", "")
            kode = request.form.get("kode", "").upper()

            data["program_kerja"][idx] = {
                "kode": kode,
                "judul": request.form.get("judul", "").upper(),
                "tugas": request.form.get("tugas", ""),
                "koordinator": request.form.get("koordinator", ""),
                "kpi": [k.strip() for k in kpi_raw.split(",") if k.strip()],
                "mitra": request.form.get("mitra", ""),
                "jangka_pendek": [line.strip() for line in jp_raw.splitlines() if line.strip()],
                "jangka_menengah": [line.strip() for line in jm_raw.splitlines() if line.strip()],
                "jangka_panjang": [line.strip() for line in jpan_raw.splitlines() if line.strip()],
            }
            save_data(data, f"Edit program kerja: {kode}")
            flash(f"Perubahan pada {kode} berhasil disimpan!", "success")
    except Exception as e:
        flash(f"Gagal menyimpan perubahan program kerja: {e}", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/hapus-proker/<int:idx>", methods=["POST"])
@login_required
def admin_hapus_proker(idx):
    try:
        data = load_data()
        if 0 <= idx < len(data["program_kerja"]):
            removed = data["program_kerja"].pop(idx)
            save_data(data, f"Hapus program kerja: {removed.get('kode', idx)}")
            flash("Program kerja berhasil dihapus.", "success")
    except Exception as e:
        flash(f"Gagal menghapus program kerja: {e}", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/tambah-poster", methods=["POST"])
@login_required
def admin_tambah_poster():
    try:
        data = load_data()
        judul = request.form.get("judul", "").strip()
        sumber_tipe = request.form.get("sumber_tipe", "file").strip()
        gambar_url = request.form.get("gambar_url", "").strip()
        file = request.files.get("gambar_file")

        hasil_gambar, judul_otomatis, _, ig_embed_url = proses_sumber_gambar(
            sumber_tipe, file, gambar_url, prefix="poster"
        )

        if not judul:
            judul = judul_otomatis or "Poster Kegiatan Karang Taruna"

        posters = data.setdefault("posters", [])
        new_id = max([p["id"] for p in posters], default=0) + 1
        posters.insert(0, {
            "id": new_id,
            "judul": judul,
            "gambar": hasil_gambar,
            "ig_url": ig_embed_url,
        })
        save_data(data, f"Tambah poster: {judul[:40]}")
        flash("Poster baru berhasil ditambahkan ke slider Beranda!", "success")
    except Exception as e:
        flash(f"Gagal menambahkan poster: {e}", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/hapus-poster/<int:poster_id>", methods=["POST"])
@login_required
def admin_hapus_poster(poster_id):
    try:
        data = load_data()
        data["posters"] = [p for p in data.get("posters", []) if p["id"] != poster_id]
        save_data(data, f"Hapus poster ID {poster_id}")
        flash("Poster berhasil dihapus dari slider Beranda.", "success")
    except Exception as e:
        flash(f"Gagal menghapus poster: {e}", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/tambah-galeri", methods=["POST"])
@login_required
def admin_tambah_galeri():
    try:
        data = load_data()
        caption = request.form.get("caption", "").strip()
        sumber_tipe = request.form.get("sumber_tipe", "file").strip()
        gambar_url = request.form.get("gambar_url", "").strip()
        file = request.files.get("gambar_file")

        hasil_gambar, judul_otomatis, caption_otomatis, ig_embed_url = proses_sumber_gambar(
            sumber_tipe, file, gambar_url, prefix="galeri"
        )

        if not caption:
            caption = caption_otomatis or judul_otomatis or "Dokumentasi Kegiatan Karang Taruna Harapan Jaya #karangtaruna #harapanjaya"

        galeri_list = data.setdefault("galeri", [])
        new_id = max([g["id"] for g in galeri_list], default=0) + 1
        galeri_list.insert(0, {
            "id": new_id,
            "gambar": hasil_gambar,
            "caption": caption,
            "tanggal": time.strftime("%d %b %Y"),
            "link": ig_embed_url or (gambar_url if sumber_tipe == "instagram" else ""),
            "ig_url": ig_embed_url,
        })
        save_data(data, f"Tambah galeri ID {new_id}")
        flash("Foto baru berhasil ditambahkan ke halaman Galeri!", "success")
    except Exception as e:
        flash(f"Gagal menambahkan foto galeri: {e}", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/hapus-galeri/<int:galeri_id>", methods=["POST"])
@login_required
def admin_hapus_galeri(galeri_id):
    try:
        data = load_data()
        data["galeri"] = [g for g in data.get("galeri", []) if g["id"] != galeri_id]
        save_data(data, f"Hapus galeri ID {galeri_id}")
        flash("Foto berhasil dihapus dari halaman Galeri.", "success")
    except Exception as e:
        flash(f"Gagal menghapus foto galeri: {e}", "error")
    return redirect(url_for("admin_panel"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
