import os
import re
import json
import base64
import time
import urllib.request
import urllib.error
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "karang-taruna-harapan-jaya-2026-secret")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "data.json")
STATIC_DIR = os.path.join(BASE_DIR, "static")
os.makedirs(STATIC_DIR, exist_ok=True)

# Kredensial Login Admin (Bisa diatur lewat Environment Variables di Vercel)
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "katar2026")

# Konfigurasi GitHub API agar perubahan dari Panel Admin tersimpan permanen di Vercel
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
GITHUB_REPO = os.environ.get("GITHUB_REPO", "samudrareksa67-blip/karangtarunaharapanjaya")
GITHUB_BRANCH = os.environ.get("GITHUB_BRANCH", "main")


# ==========================================
# HELPER GITHUB & PENYIMPANAN DATA
# ==========================================
def github_upsert_file(repo_path, content_bytes, commit_message):
    if not GITHUB_TOKEN:
        return False
    api_url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{repo_path}"
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "KarangTarunaApp"
    }
    sha = None
    try:
        req = urllib.request.Request(f"{api_url}?ref={GITHUB_BRANCH}", headers=headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            existing = json.loads(resp.read().decode("utf-8"))
            sha = existing.get("sha")
    except Exception:
        sha = None

    payload = {
        "message": commit_message,
        "content": base64.b64encode(content_bytes).decode("utf-8"),
        "branch": GITHUB_BRANCH,
    }
    if sha:
        payload["sha"] = sha

    try:
        put_req = urllib.request.Request(
            api_url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="PUT"
        )
        with urllib.request.urlopen(put_req, timeout=15) as resp:
            return resp.status in (200, 201)
    except Exception:
        return False


def load_data():
    if GITHUB_TOKEN:
        try:
            api_url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/data.json?ref={GITHUB_BRANCH}"
            headers = {
                "Authorization": f"Bearer {GITHUB_TOKEN}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "KarangTarunaApp"
            }
            req = urllib.request.Request(api_url, headers=headers)
            with urllib.request.urlopen(req, timeout=8) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                raw_json = base64.b64decode(res["content"]).decode("utf-8")
                return json.loads(raw_json)
        except Exception:
            pass

    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_data(data, commit_msg="Update data.json via Panel Admin"):
    json_str = json.dumps(data, indent=2, ensure_ascii=False)
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            f.write(json_str)
    except OSError:
        pass
    github_upsert_file("data.json", json_str.encode("utf-8"), commit_msg)


# ==========================================
# HELPER UPLOAD FILE, GOOGLE DRIVE & INSTAGRAM
# ==========================================
def convert_gdrive_url(url):
    match = re.search(r"/file/d/([a-zA-Z0-9_-]+)", url)
    if not match:
        match = re.search(r"[?&]id=([a-zA-Z0-9_-]+)", url)
    if match:
        file_id = match.group(1)
        return f"https://drive.google.com/thumbnail?id={file_id}&sz=w1200"
    return url


def clean_instagram_url(url):
    match = re.search(r"(https?://(?:www\.)?instagram\.com/(?:p|reel|tv)/[a-zA-Z0-9_-]+)", url)
    if match:
        return match.group(1).rstrip("/") + "/"
    return url.split("?")[0].rstrip("/") + "/"


def process_media_input(sumber_tipe, file_obj, url_str, prefix="media"):
    sumber_tipe = (sumber_tipe or "file").strip()
    url_str = (url_str or "").strip()

    if sumber_tipe == "file" and file_obj and file_obj.filename:
        safe_name = secure_filename(file_obj.filename)
        filename = f"{prefix}_{int(time.time())}_{safe_name}"
        file_bytes = file_obj.read()
        if file_bytes:
            local_path = os.path.join(STATIC_DIR, filename)
            try:
                with open(local_path, "wb") as f:
                    f.write(file_bytes)
            except OSError:
                pass
            github_upsert_file(f"static/{filename}", file_bytes, f"Upload media: {filename}")
            return f"/static/{filename}", ""

    elif sumber_tipe == "gdrive" and url_str:
        return convert_gdrive_url(url_str), ""

    elif sumber_tipe == "instagram" and url_str:
        clean_ig = clean_instagram_url(url_str)
        return "/static/logo.jpeg", clean_ig

    elif sumber_tipe == "url" and url_str:
        return url_str, ""

    return "", ""


def convert_youtube_url(url):
    url = (url or "").strip()
    if not url:
        return ""
    if "youtube.com/embed/" in url:
        return url
    match = re.search(r"(?:v=|youtu\.be/|shorts/)([a-zA-Z0-9_-]{11})", url)
    if match:
        return f"https://www.youtube.com/embed/{match.group(1)}"
    return url


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("logged_in"):
            flash("Silakan login terlebih dahulu untuk mengakses Panel Admin.", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


# ==========================================
# ROUTE HALAMAN PUBLIK
# ==========================================
@app.route("/")
def index():
    data = load_data()
    return render_template("index.html", halaman="beranda", data=data)


@app.route("/berita/<int:berita_id>")
def berita_detail(berita_id):
    data = load_data()
    berita = next((b for b in data.get("berita", []) if b.get("id") == berita_id), None)
    if not berita:
        return redirect(url_for("index"))
    return render_template("index.html", halaman="berita_detail", data=data, berita=berita)


@app.route("/opini")
def opini():
    data = load_data()
    kategori_filter = request.args.get("kategori", "").strip()
    semua_opini = data.get("opini_list", [])
    if kategori_filter:
        daftar_opini = [o for o in semua_opini if o.get("kategori", "").lower() == kategori_filter.lower()]
    else:
        daftar_opini = semua_opini
    return render_template(
        "index.html",
        halaman="opini",
        data=data,
        daftar_opini=daftar_opini,
        kategori_filter=kategori_filter
    )


@app.route("/opini/<int:opini_id>")
def opini_detail(opini_id):
    data = load_data()
    item = next((o for o in data.get("opini_list", []) if o.get("id") == opini_id), None)
    if not item:
        return redirect(url_for("opini"))
    return render_template("index.html", halaman="opini_detail", data=data, opini=item)


@app.route("/program-kerja")
def program_kerja():
    data = load_data()
    q = request.args.get("q", "").strip()
    hasil_cari = []

    if q:
        ql = q.lower()
        katalog_halaman = [
            {"judul": "Rencana Kegiatan Tahun 2026 (10 Bidang & LBH)", "url": "/program-kerja/rencana-2026", "teks": "program kerja rencana kegiatan 2026 bidang"},
            {"judul": "Hasil Program dan Kegiatan (LKPJ & Sinergi Bidang)", "url": "/program-kerja/lkpj-sinergi", "teks": "lkpj hasil sinergi kolaborasi bidang"},
            {"judul": "Rencana Kegiatan Strategis Tahun 2027–2031", "url": "/program-kerja/rencana-2027-2031", "teks": "rencana strategis jangka panjang 2027 2031"},
            {"judul": "Poster Program Prioritas TA 2026", "url": "/program-kerja/poster-prioritas", "teks": "poster program prioritas bazaar umkm bank sampah futsal"},
            {"judul": "Opini Pemuda & News Update", "url": "/opini", "teks": "opini pemuda artikel news update berita tulisan kader"},
            {"judul": "Struktur Organisasi Karang Taruna Harapan Jaya", "url": "/profil/struktur", "teks": "struktur organisasi ketua wakil sekretaris bendahara lbh bidang mpkt"},
            {"judul": "Visi & Misi Kepengurusan 2026–2031", "url": "/profil/visi-misi", "teks": "visi misi tujuan organisasi"},
            {"judul": "Tugas dan Fungsi Karang Taruna", "url": "/profil/tugas-fungsi", "teks": "tugas pokok fungsi kesejahteraan sosial"},
            {"judul": "Prestasi & Capaian Kegiatan", "url": "/profil/prestasi", "teks": "prestasi penghargaan capaian juara"},
            {"judul": "Galeri Dokumentasi Kegiatan", "url": "/galeri", "teks": "galeri foto dokumentasi kegiatan"},
            {"judul": "Kontak Sekretariat & Layanan LBH", "url": "/kontak", "teks": "kontak alamat sekretariat whatsapp telepon email lbh"},
        ]
        for item in katalog_halaman:
            if ql in item["judul"].lower() or ql in item["teks"]:
                hasil_cari.append({"judul": item["judul"], "url": item["url"]})

        for idx, pk in enumerate(data.get("program_kerja", []), start=1):
            gabungan = f"{pk.get('kode','')} {pk.get('judul','')} {pk.get('tugas','')} {' '.join(pk.get('jangka_pendek',[]))} {' '.join(pk.get('jangka_menengah',[]))}".lower()
            if ql in gabungan:
                hasil_cari.append({
                    "judul": f"{idx}. {pk.get('kode')} : {pk.get('judul')}",
                    "url": "/program-kerja/rencana-2026"
                })

        for b in data.get("berita", []):
            gabungan_b = f"{b.get('judul','')} {b.get('ringkasan','')} {b.get('isi_lengkap','')}".lower()
            if ql in gabungan_b:
                hasil_cari.append({
                    "judul": f"Berita: {b.get('judul')}",
                    "url": f"/berita/{b.get('id')}"
                })

        for op in data.get("opini_list", []):
            gabungan_op = f"{op.get('judul','')} {op.get('penulis','')} {op.get('ringkasan','')} {op.get('isi_lengkap','')}".lower()
            if ql in gabungan_op:
                hasil_cari.append({
                    "judul": f"{op.get('kategori', 'Opini')}: {op.get('judul')}",
                    "url": f"/opini/{op.get('id')}"
                })

    return render_template("index.html", halaman="proker", data=data, q=q, hasil_cari=hasil_cari)


@app.route("/program-kerja/<bagian>")
def proker_detail(bagian):
    data = load_data()
    daftar_proker = [
        {"slug": "rencana-2026", "judul": "Rencana Kegiatan Tahun 2026"},
        {"slug": "lkpj-sinergi", "judul": "Hasil Program dan Kegiatan (LKPJ & Sinergi)"},
        {"slug": "rencana-2027-2031", "judul": "Rencana Kegiatan Strategis 2027–2031"},
        {"slug": "poster-prioritas", "judul": "Poster Program Prioritas 2026"},
    ]
    slugs = [d["slug"] for d in daftar_proker]
    if bagian not in slugs:
        return redirect(url_for("program_kerja"))

    idx = slugs.index(bagian)
    prev_proker = daftar_proker[(idx - 1) % len(daftar_proker)]
    next_proker = daftar_proker[(idx + 1) % len(daftar_proker)]
    judul_proker = daftar_proker[idx]["judul"]

    return render_template(
        "index.html",
        halaman="proker_detail",
        data=data,
        bagian=bagian,
        judul_proker=judul_proker,
        prev_proker=prev_proker,
        next_proker=next_proker
    )


@app.route("/profil")
def profil():
    data = load_data()
    return render_template("index.html", halaman="profil", data=data)


@app.route("/profil/<bagian>")
def profil_detail(bagian):
    data = load_data()
    daftar_profil = [
        {"slug": "struktur", "judul": "Struktur Organisasi"},
        {"slug": "visi-misi", "judul": "Visi & Misi"},
        {"slug": "tugas-fungsi", "judul": "Tugas dan Fungsi"},
        {"slug": "sdm", "judul": "Sumber Daya Manusia (SDM)"},
        {"slug": "monografi", "judul": "Monografi Wilayah"},
        {"slug": "sarpras", "judul": "Sarana dan Prasarana"},
        {"slug": "sejarah", "judul": "Sejarah Harapan Jaya"},
        {"slug": "prestasi", "judul": "Prestasi"},
    ]
    slugs = [d["slug"] for d in daftar_profil]
    if bagian not in slugs:
        return redirect(url_for("profil"))

    idx = slugs.index(bagian)
    prev_profil = daftar_profil[(idx - 1) % len(daftar_profil)]
    next_profil = daftar_profil[(idx + 1) % len(daftar_profil)]
    judul_profil = daftar_profil[idx]["judul"]

    return render_template(
        "index.html",
        halaman="profil_detail",
        data=data,
        bagian=bagian,
        judul_profil=judul_profil,
        prev_profil=prev_profil,
        next_profil=next_profil
    )


@app.route("/galeri")
def galeri():
    data = load_data()
    return render_template("index.html", halaman="galeri", data=data)


@app.route("/kontak")
def kontak():
    data = load_data()
    return render_template("index.html", halaman="kontak", data=data)


# ==========================================
# ROUTE AUTENTIKASI & PANEL ADMIN
# ==========================================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session["logged_in"] = True
            return redirect(url_for("admin_dashboard"))
        flash("Username atau Password salah.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Anda telah keluar dari Panel Admin.", "success")
    return redirect(url_for("login"))


@app.route("/admin")
@login_required
def admin_dashboard():
    data = load_data()
    return render_template("admin.html", data=data)


@app.route("/admin/update-video", methods=["POST"])
@login_required
def admin_update_video():
    data = load_data()
    judul_video = request.form.get("judul_video", "").strip()
    tipe_video = request.form.get("tipe_video", "youtube")

    if tipe_video == "file":
        vid_file = request.files.get("video_file")
        if vid_file and vid_file.filename:
            safe_name = secure_filename(vid_file.filename)
            filename = f"video_{int(time.time())}_{safe_name}"
            vid_bytes = vid_file.read()
            if vid_bytes:
                try:
                    with open(os.path.join(STATIC_DIR, filename), "wb") as f:
                        f.write(vid_bytes)
                except OSError:
                    pass
                github_upsert_file(f"static/{filename}", vid_bytes, f"Upload video: {filename}")
                data["video_dokumentasi"] = {
                    "judul": judul_video or data["video_dokumentasi"]["judul"],
                    "tipe": "file",
                    "url": f"/static/{filename}"
                }
        else:
            data["video_dokumentasi"]["judul"] = judul_video or data["video_dokumentasi"]["judul"]
    else:
        yt_url = convert_youtube_url(request.form.get("youtube_url", ""))
        data["video_dokumentasi"] = {
            "judul": judul_video or data["video_dokumentasi"]["judul"],
            "tipe": "youtube",
            "url": yt_url or data["video_dokumentasi"]["url"]
        }

    save_data(data, "Update video dokumentasi beranda")
    flash("Video profil & dokumentasi berhasil diperbarui.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/tambah-poster", methods=["POST"])
@login_required
def admin_tambah_poster():
    data = load_data()
    judul = request.form.get("judul", "").strip() or "Poster Kegiatan Karang Taruna"
    sumber_tipe = request.form.get("sumber_tipe", "file")
    gambar_file = request.files.get("gambar_file")
    gambar_url = request.form.get("gambar_url", "")

    gambar_final, ig_url = process_media_input(sumber_tipe, gambar_file, gambar_url, prefix="poster")
    if not gambar_final and not ig_url:
        flash("Silakan pilih file gambar atau masukkan link yang valid.", "error")
        return redirect(url_for("admin_dashboard"))

    posters = data.setdefault("posters", [])
    new_id = max([p.get("id", 0) for p in posters], default=0) + 1
    entry = {"id": new_id, "judul": judul, "gambar": gambar_final}
    if ig_url:
        entry["ig_url"] = ig_url
    posters.insert(0, entry)

    save_data(data, f"Tambah poster slider: {judul}")
    flash("Poster baru berhasil ditambahkan ke slider beranda.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/hapus-poster/<int:poster_id>", methods=["POST"])
@login_required
def admin_hapus_poster(poster_id):
    data = load_data()
    data["posters"] = [p for p in data.get("posters", []) if p.get("id") != poster_id]
    save_data(data, f"Hapus poster slider ID {poster_id}")
    flash("Poster berhasil dihapus.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/tambah-galeri", methods=["POST"])
@login_required
def admin_tambah_galeri():
    data = load_data()
    sumber_tipe = request.form.get("sumber_tipe", "file")
    gambar_file = request.files.get("gambar_file")
    gambar_url = request.form.get("gambar_url", "")
    caption = request.form.get("caption", "").strip()

    gambar_final, ig_url = process_media_input(sumber_tipe, gambar_file, gambar_url, prefix="galeri")
    if not gambar_final and not ig_url:
        flash("Silakan pilih file foto atau masukkan link foto/Instagram.", "error")
        return redirect(url_for("admin_dashboard"))

    galeri_list = data.setdefault("galeri", [])
    new_id = max([g.get("id", 0) for g in galeri_list], default=0) + 1
    entry = {
        "id": new_id,
        "gambar": gambar_final,
        "caption": caption or "Dokumentasi Kegiatan Karang Taruna Kelurahan Harapan Jaya",
        "tanggal": datetime.now().strftime("%d %B %Y"),
        "link": ig_url if ig_url else f"https://instagram.com/{data.get('kontak', {}).get('instagram', 'karangtarunaharapanjaya_')}"
    }
    if ig_url:
        entry["ig_url"] = ig_url
    galeri_list.insert(0, entry)

    save_data(data, "Tambah foto galeri")
    flash("Foto kegiatan berhasil ditambahkan ke galeri.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/hapus-galeri/<int:galeri_id>", methods=["POST"])
@login_required
def admin_hapus_galeri(galeri_id):
    data = load_data()
    data["galeri"] = [g for g in data.get("galeri", []) if g.get("id") != galeri_id]
    save_data(data, f"Hapus galeri ID {galeri_id}")
    flash("Foto galeri berhasil dihapus.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/update-umum", methods=["POST"])
@login_required
def admin_update_umum():
    data = load_data()
    data["nama"] = request.form.get("nama", data.get("nama", "")).strip()
    data["telepon"] = request.form.get("telepon", data.get("telepon", "")).strip()
    data["email"] = request.form.get("email", data.get("email", "")).strip()
    data["alamat"] = request.form.get("alamat", data.get("alamat", "")).strip()

    kontak = data.setdefault("kontak", {})
    kontak["whatsapp"] = request.form.get("whatsapp", kontak.get("whatsapp", "")).strip()
    kontak["instagram"] = request.form.get("instagram", kontak.get("instagram", "")).strip().lstrip("@")
    kontak["instagram_umkm"] = request.form.get("instagram_umkm", kontak.get("instagram_umkm", "")).strip().lstrip("@")
    kontak["pesan_wa"] = request.form.get("pesan_wa", kontak.get("pesan_wa", "")).strip()

    sambutan_raw = request.form.get("sambutan", "")
    data["sambutan"] = [p.strip() for p in sambutan_raw.splitlines() if p.strip()]
    data["narasi_proker"] = request.form.get("narasi_proker", "").strip()
    data["visi_misi"] = request.form.get("visi_misi", "").strip()

    misi_raw = request.form.get("misi_list", "")
    data["misi_list"] = [m.strip() for m in misi_raw.splitlines() if m.strip()]

    save_data(data, "Update informasi umum, sambutan & visi misi")
    flash("Informasi umum, sambutan ketua, dan visi misi berhasil disimpan.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/update-pengurus", methods=["POST"])
@login_required
def admin_update_pengurus():
    data = load_data()
    pd = data.setdefault("pembina_dewan", {})
    pd["pembina_umum"] = request.form.get("pembina_umum", "").strip()
    pd["pembina_teknis"] = request.form.get("pembina_teknis", "").strip()
    pd["pembina_keamanan"] = [x.strip() for x in request.form.get("pembina_keamanan", "").splitlines() if x.strip()]
    pd["mpkt"] = [x.strip() for x in request.form.get("mpkt", "").splitlines() if x.strip()]
    pd["majelis_kehormatan"] = [x.strip() for x in request.form.get("majelis_kehormatan", "").splitlines() if x.strip()]

    pengurus = data.setdefault("pengurus", {})
    fields = [
        "ketua", "waketum", "advisor_lbh", "direktur_lbh", "koordinator_lbh2",
        "sekretaris1", "sekretaris2", "bendahara",
        "waketum1", "waketum2", "waketum3", "waketum4", "waketum5",
        "bidang1", "bidang2", "bidang3", "bidang4", "bidang5",
        "bidang6", "bidang7", "bidang8", "bidang9", "bidang10"
    ]
    for f_name in fields:
        pengurus[f_name] = request.form.get(f_name, pengurus.get(f_name, "")).strip()
    pengurus["sekretaris"] = pengurus.get("sekretaris1", "")

    save_data(data, "Update struktur organisasi & dewan pembina")
    flash("Struktur organisasi, pembina, MPKT, dan Majelis Kehormatan berhasil disimpan.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/tambah-berita", methods=["POST"])
@login_required
def admin_tambah_berita():
    data = load_data()
    banner_judul = request.form.get("banner_judul", "").strip()
    judul = request.form.get("judul", "").strip()
    tanggal = request.form.get("tanggal", "").strip()
    bidang = request.form.get("bidang", "").strip()
    ringkasan = request.form.get("ringkasan", "").strip()
    isi_lengkap = request.form.get("isi_lengkap", "").strip()

    sumber_tipe = request.form.get("sumber_tipe", "file")
    gambar_file = request.files.get("gambar_file")
    gambar_url = request.form.get("gambar_url", "")

    gambar_final, ig_url = process_media_input(sumber_tipe, gambar_file, gambar_url, prefix="berita")
    if not gambar_final:
        gambar_final = "/static/logo.jpeg"

    berita_list = data.setdefault("berita", [])
    new_id = max([b.get("id", 0) for b in berita_list], default=0) + 1
    entry = {
        "id": new_id,
        "banner_judul": banner_judul,
        "judul": judul,
        "tanggal": tanggal,
        "bidang": bidang,
        "gambar": gambar_final,
        "ringkasan": ringkasan,
        "isi_lengkap": isi_lengkap
    }
    if ig_url:
        entry["ig_url"] = ig_url
    berita_list.insert(0, entry)

    save_data(data, f"Tambah berita: {judul}")
    flash("Artikel berita baru berhasil diterbitkan.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/hapus-berita/<int:berita_id>", methods=["POST"])
@login_required
def admin_hapus_berita(berita_id):
    data = load_data()
    data["berita"] = [b for b in data.get("berita", []) if b.get("id") != berita_id]
    save_data(data, f"Hapus berita ID {berita_id}")
    flash("Berita berhasil dihapus.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/tambah-opini", methods=["POST"])
@login_required
def admin_tambah_opini():
    data = load_data()
    kategori = request.form.get("kategori", "Opini Pemuda").strip()
    penulis = request.form.get("penulis", "").strip() or "Kader Karang Taruna"
    judul = request.form.get("judul", "").strip()
    tanggal = request.form.get("tanggal", "").strip() or datetime.now().strftime("%d %B %Y")
    ringkasan = request.form.get("ringkasan", "").strip()
    isi_lengkap = request.form.get("isi_lengkap", "").strip()

    sumber_tipe = request.form.get("sumber_tipe", "file")
    gambar_file = request.files.get("gambar_file")
    gambar_url = request.form.get("gambar_url", "")

    gambar_final, ig_url = process_media_input(sumber_tipe, gambar_file, gambar_url, prefix="opini")
    if not gambar_final:
        gambar_final = "/static/logo.jpeg"

    opini_list = data.setdefault("opini_list", [])
    new_id = max([o.get("id", 0) for o in opini_list], default=0) + 1
    entry = {
        "id": new_id,
        "kategori": kategori,
        "penulis": penulis,
        "judul": judul,
        "tanggal": tanggal,
        "gambar": gambar_final,
        "ringkasan": ringkasan,
        "isi_lengkap": isi_lengkap
    }
    if ig_url:
        entry["ig_url"] = ig_url
    opini_list.insert(0, entry)

    save_data(data, f"Tambah {kategori}: {judul}")
    flash(f"Tulisan {kategori} baru berhasil diterbitkan.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/hapus-opini/<int:opini_id>", methods=["POST"])
@login_required
def admin_hapus_opini(opini_id):
    data = load_data()
    data["opini_list"] = [o for o in data.get("opini_list", []) if o.get("id") != opini_id]
    save_data(data, f"Hapus opini ID {opini_id}")
    flash("Artikel opini / news update berhasil dihapus.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/tambah-proker", methods=["POST"])
@login_required
def admin_tambah_proker():
    data = load_data()
    kpi_raw = request.form.get("kpi", "")
    kpi_list = [k.strip() for k in kpi_raw.split(",") if k.strip()]
    kode = request.form.get("kode", "").strip()
    judul = request.form.get("judul", "").strip()

    data.setdefault("program_kerja", []).append({
        "kode": kode,
        "judul": judul,
        "tugas": request.form.get("tugas", "").strip(),
        "koordinator": request.form.get("koordinator", "").strip(),
        "kpi": kpi_list if kpi_list else ["-"],
        "mitra": request.form.get("mitra", "").strip(),
        "jangka_pendek": [x.strip() for x in request.form.get("jangka_pendek", "").splitlines() if x.strip()],
        "jangka_menengah": [x.strip() for x in request.form.get("jangka_menengah", "").splitlines() if x.strip()],
        "jangka_panjang": [x.strip() for x in request.form.get("jangka_panjang", "").splitlines() if x.strip()],
    })
    save_data(data, f"Tambah bidang program kerja: {kode} - {judul}")
    flash(f"Bidang program kerja baru ({kode}: {judul}) berhasil ditambahkan.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/edit-proker/<int:idx>", methods=["POST"])
@login_required
def admin_edit_proker(idx):
    data = load_data()
    proker_list = data.get("program_kerja", [])
    if 0 <= idx < len(proker_list):
        kpi_raw = request.form.get("kpi", "")
        kpi_list = [k.strip() for k in kpi_raw.split(",") if k.strip()]
        kode = request.form.get("kode", "").strip()
        proker_list[idx] = {
            "kode": kode,
            "judul": request.form.get("judul", "").strip(),
            "tugas": request.form.get("tugas", "").strip(),
            "koordinator": request.form.get("koordinator", "").strip(),
            "kpi": kpi_list if kpi_list else ["-"],
            "mitra": request.form.get("mitra", "").strip(),
            "jangka_pendek": [x.strip() for x in request.form.get("jangka_pendek", "").splitlines() if x.strip()],
            "jangka_menengah": [x.strip() for x in request.form.get("jangka_menengah", "").splitlines() if x.strip()],
            "jangka_panjang": [x.strip() for x in request.form.get("jangka_panjang", "").splitlines() if x.strip()],
        }
        save_data(data, f"Edit program kerja: {kode}")
        flash(f"Perubahan pada {kode} berhasil disimpan.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/hapus-proker/<int:idx>", methods=["POST"])
@login_required
def admin_hapus_proker(idx):
    data = load_data()
    proker_list = data.get("program_kerja", [])
    if 0 <= idx < len(proker_list):
        removed = proker_list.pop(idx)
        save_data(data, f"Hapus bidang program kerja: {removed.get('kode', '')}")
        flash("Bidang program kerja berhasil dihapus.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/update-prioritas", methods=["POST"])
@login_required
def admin_update_prioritas():
    data = load_data()
    data["poster_prioritas"] = {
        "judul": request.form.get("judul", "").strip(),
        "subjudul": request.form.get("subjudul", "").strip(),
        "keterangan": request.form.get("keterangan", "").strip(),
    }

    dok_list = data.setdefault("dokumentasi", [])
    while len(dok_list) < 3:
        dok_list.append({"gambar": "/static/logo.jpeg", "caption": "Dokumentasi Kegiatan"})

    for i in range(3):
        caption = request.form.get(f"caption_{i}", "").strip()
        if caption:
            dok_list[i]["caption"] = caption

        sumber_tipe = request.form.get(f"sumber_tipe_{i}", "file")
        foto_file = request.files.get(f"foto_file_{i}")
        foto_url = request.form.get(f"foto_url_{i}", "")

        gambar_baru, ig_url = process_media_input(sumber_tipe, foto_file, foto_url, prefix=f"prioritas_{i+1}")
        if gambar_baru or ig_url:
            dok_list[i]["gambar"] = gambar_baru
            if ig_url:
                dok_list[i]["ig_url"] = ig_url
            else:
                dok_list[i].pop("ig_url", None)

    save_data(data, "Update poster program prioritas")
    flash("Poster Program Prioritas berhasil diperbarui.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/update-prestasi-narasi", methods=["POST"])
@login_required
def admin_update_prestasi_narasi():
    data = load_data()
    data["prestasi_narasi"] = request.form.get("prestasi_narasi", "").strip()
    save_data(data, "Update narasi halaman prestasi")
    flash("Narasi halaman prestasi berhasil disimpan.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/tambah-prestasi", methods=["POST"])
@login_required
def admin_tambah_prestasi():
    data = load_data()
    judul = request.form.get("judul", "").strip()
    tahun = request.form.get("tahun", "").strip()
    keterangan = request.form.get("keterangan", "").strip()

    sumber_tipe = request.form.get("sumber_tipe", "file")
    gambar_file = request.files.get("gambar_file")
    gambar_url = request.form.get("gambar_url", "")

    gambar_final, ig_url = process_media_input(sumber_tipe, gambar_file, gambar_url, prefix="prestasi")
    if not gambar_final:
        gambar_final = "/static/logo.jpeg"

    prestasi_list = data.setdefault("prestasi_list", [])
    new_id = max([p.get("id", 0) for p in prestasi_list], default=0) + 1
    entry = {
        "id": new_id,
        "judul": judul,
        "tahun": tahun,
        "gambar": gambar_final,
        "keterangan": keterangan
    }
    if ig_url:
        entry["ig_url"] = ig_url
    prestasi_list.insert(0, entry)

    save_data(data, f"Tambah prestasi: {judul}")
    flash("Data prestasi baru berhasil ditambahkan.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/hapus-prestasi/<int:prestasi_id>", methods=["POST"])
@login_required
def admin_hapus_prestasi(prestasi_id):
    data = load_data()
    data["prestasi_list"] = [p for p in data.get("prestasi_list", []) if p.get("id") != prestasi_id]
    save_data(data, f"Hapus prestasi ID {prestasi_id}")
    flash("Data prestasi berhasil dihapus.", "success")
    return redirect(url_for("admin_dashboard"))


if __name__ == "__main__":
    app.run(debug=True)
