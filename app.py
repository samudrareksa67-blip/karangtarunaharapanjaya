import base64
import html
import json
import os
import re
import time
import urllib.request
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "kunci-rahasia-karang-taruna-harapan-jaya-2026"
app.config["TEMPLATES_AUTO_RELOAD"] = True

# Akun Login Admin
ADMIN_USER = "admin"
ADMIN_PASS = "harapanjaya2026"

# Konfigurasi GitHub API untuk penyimpanan permanen saat di-deploy di Vercel
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GITHUB_REPO = os.environ.get("GITHUB_REPO", "samudrareksa67-blip/KarangTarunaHarapanJaya.").strip()
GITHUB_DATA_PATH = "data.json"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "data.json")
IS_VERCEL = bool(os.environ.get("VERCEL") or GITHUB_TOKEN)
UPLOAD_FOLDER = "/tmp/uploads" if IS_VERCEL else os.path.join(BASE_DIR, "static", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
ALLOWED_VIDEO_EXTENSIONS = {"mp4", "webm", "ogg", "mov"}

PROKER_PAGES = [
    {"slug": "rencana-2026", "judul": "Rencana Kegiatan Tahun 2026"},
    {"slug": "lkpj-sinergi", "judul": "Hasil Program dan Kegiatan (LKPJ & Sinergi)"},
    {"slug": "rencana-2027-2031", "judul": "Rencana Kegiatan Strategis Tahun 2027–2031"},
    {"slug": "poster-prioritas", "judul": "Poster Program Prioritas 2026"},
]

PROFIL_PAGES = [
    {"slug": "struktur", "judul": "Struktur Organisasi"},
    {"slug": "visi-misi", "judul": "Visi dan Misi"},
    {"slug": "tugas-fungsi", "judul": "Tugas dan Fungsi"},
    {"slug": "sdm", "judul": "Sumber Daya Manusia (SDM)"},
    {"slug": "monografi", "judul": "Monografi Wilayah"},
    {"slug": "sarpras", "judul": "Sarana dan Prasarana"},
    {"slug": "sejarah", "judul": "Sejarah Harapan Jaya"},
    {"slug": "prestasi", "judul": "Prestasi"},
]

DEFAULT_POSTERS = [
    {"id": 1, "judul": "Poster Utama Karang Taruna Harapan Jaya", "gambar": "/static/poster1.png"},
    {"id": 2, "judul": "Poster Program Kerja & Pelayanan", "gambar": "/static/poster2.png"},
    {"id": 3, "judul": "Poster Kegiatan Pemuda Bekasi Utara", "gambar": "/static/poster3.png"},
]

DEFAULT_VIDEO = {
    "tipe": "youtube",
    "url": "https://www.youtube.com/embed/aqz-KE-bpKQ",
    "judul": "Profil & Dokumentasi Video Kegiatan Karang Taruna Harapan Jaya",
}

DEFAULT_POSTER_PRIORITAS = {
    "judul": "PROGRAM PRIORITAS KARANG TARUNA YANG AKAN DIREALISASIKAN TA 2026",
    "subjudul": "1. BAZAAR UMKM DIGITAL, BANK SAMPAH UNIT RW & TURNAMEN FUTSAL ANTAR RW",
    "keterangan": "Dilaksanakan serentak bersama Pengurus Unit RW 01–RW 15 & Kelurahan Harapan Jaya, Kecamatan Bekasi Utara.",
}

DEFAULT_PRESTASI_NARASI = (
    "Aktif menyelenggarakan turnamen olahraga antar-RW, bazar UMKM pemuda, gerakan Jumat Bersih & bank sampah, "
    "pelatihan keterampilan kerja, serta pendampingan konsultasi hukum gratis bagi warga kurang mampu di Kelurahan Harapan Jaya."
)

DEFAULT_PEMBINA_DEWAN = {
    "pembina_umum": "Lurah Harapan Jaya",
    "pembina_teknis": "Kasie Kesos Kelurahan Harapan Jaya",
    "pembina_keamanan": [
        "Babinkamtibmas",
        "Bimaspol",
    ],
    "mpkt": [
        "Aminullah Zedink",
        "Ihsan Mansur",
        "Ahmad Mustopa Kamal, S.I.P., M.I.Pol.",
        "Ahmad Tamami",
        "Aldin Sofianur",
        "Jeyhan Albarry, S.E., M.Tr.Ip",
        "Mahfud Latuconsina, S.H.",
        "Hudori",
    ],
    "majelis_kehormatan": [
        "H. Arif Rahman Hakim, S.H (RW 02)",
        "Lukman Hakim (RW 18)",
        "Muhaimin, S.E. (RW 18)",
        "Wiwit Widjanarko (RW 05)",
        "Dedi Hanly, S.I.Kom., M.M. (RW 11)",
        "Alamsyah Purba, ST (RW 21)",
        "Reenfiel Elesten Sandra (RW 12)",
        "Faris Ismu Amir Hatala, S.IP., M.Sos. (RW 14)",
        "Ahmad Sayuti Astari (RW 03)",
        "Matsahi (RW 16)",
        "Moch Syafrianto (RW 11)",
    ],
}

DEFAULT_PENGURUS = {
    "ketua": "Resdi Firmansyah Karim",
    "waketum": "Aji Sumantri",
    "sekretaris": "Fadli Rabani Assalam",
    "sekretaris1": "Fadli Rabani Assalam",
    "sekretaris2": "Pupung Dianing Ratri",
    "bendahara": "Fera Riske Anggita",
    "waketum1": "Agus Supriyadi",
    "waketum2": "Wildan Azizi R",
    "waketum3": "Randha Pramuditya Wiratama",
    "waketum4": "Moch. Yaser",
    "waketum5": "Kurniadi",
    "direktur_lbh": "Ari Wijaya",
    "anggota_lbh": "Faqih",
    "bidang1": "Renvino Akbar",
    "bidang2": "Mulia (Bedel)",
    "bidang3": "Fredik Tony",
    "bidang4": "Akmal Faiz",
    "bidang5": "M. Firman",
    "bidang6": "Rizky M",
    "bidang7": "Rabiatul Adawiyah",
    "bidang8": "Indra Bayu",
    "bidang9": "Rizki Anggraini",
    "bidang10": "Arief",
}

DEFAULT_DATA = {
    "nama": "Karang Taruna Harapan Jaya",
    "alamat": "Jl. Raya Harapan Jaya, Kel. Harapan Jaya, Kec. Bekasi Utara, Kota Bekasi",
    "telepon": "(021) 8890-2026",
    "email": "karangtaruna.harapanjaya@gmail.com",
    "kontak": {
        "whatsapp": "6281234567890",
        "pesan_wa": "Halo Sekretariat / LBH Karang Taruna Harapan Jaya, saya ingin berkonsultasi / mendaftar.",
        "instagram": "karangtarunaharapanjaya_",
        "instagram_umkm": "umkm.harapanjaya",
    },
    "video_dokumentasi": DEFAULT_VIDEO,
    "poster_prioritas": DEFAULT_POSTER_PRIORITAS,
    "prestasi_narasi": DEFAULT_PRESTASI_NARASI,
    "prestasi_list": [],
    "posters": DEFAULT_POSTERS,
    "galeri": [],
    "sambutan": [
        "Assalamu'alaikum Warahmatullahi Wabarakatuh. Salam sejahtera dan salam kesetiakawanan sosial bagi kita semua.",
        "Selamat datang di portal resmi Karang Taruna Kelurahan Harapan Jaya, Kecamatan Bekasi Utara, Kota Bekasi. Wadah ini kami hadirkan sebagai ruang informasi, kolaborasi, dan pelayanan bagi seluruh pemuda serta warga sekitar.",
        "Mari bersama-sama menguatkan peran pemuda dalam pemberdayaan UMKM, kepedulian lingkungan, olahraga, seni budaya, serta pendampingan hukum masyarakat.",
    ],
    "narasi_proker": (
        "Karang Taruna Kelurahan Harapan Jaya memiliki 40 pengurus. Strukturnya terdiri dari "
        "Ketua Umum sebagai pemegang visi dan keputusan tertinggi, Wakil Ketua Umum sebagai pelaksana operasional harian, "
        "Sekretaris 1 yang menangani surat menyurat, proposal, MoU, dan legalitas, Sekretaris 2 yang menangani database anggota, "
        "data program, dan KPI tiap bidang, Bendahara Umum yang menangani seluruh keuangan secara transparan, "
        "5 Wakil Ketua yang masing-masing mengoordinasikan 2 bidang, 10 bidang sebagai pelaksana program, "
        "dan 1 Badan Otonom LBH yang independen dan langsung berada di bawah Ketua Umum.\n"
        "Alur koordinasi berjalan secara tertib. Perintah turun dari Ketua Umum ke Wakil Ketua Umum, lalu ke Wakil Ketua, "
        "lalu ke Ketua Bidang, baru ke anggota. Laporan naik dari anggota ke Ketua Bidang, ke Wakil Ketua, ke Wakil Ketua Umum, "
        "lalu ke Ketua Umum, dan tidak diperkenankan melompati jalur. Permasalahan diselesaikan terlebih dahulu di tingkat Wakil Ketua. "
        "Apabila tidak terselesaikan, naik ke Wakil Ketua Umum. Apabila tidak terselesaikan, baru ke Ketua Umum. "
        "Ketua Umum adalah pemegang keputusan terakhir."
    ),
    "pembina_dewan": DEFAULT_PEMBINA_DEWAN,
    "pengurus": DEFAULT_PENGURUS,
    "visi_misi": (
        "Mewujudkan Karang Taruna Kelurahan Harapan Jaya yang solid, adaptif, berdaya saing, "
        "dan bermanfaat nyata bagi generasi muda serta warga Kecamatan Bekasi Utara."
    ),
    "misi_list": [
        "Memperkuat solidaritas kader pemuda dan kolaborasi lintas unit RW 01–RW 15.",
        "Mendorong kemandirian ekonomi pemuda melalui UMKM digital, pelatihan keterampilan, dan akses bursa kerja.",
        "Menjaga kebersihan dan kelestarian lingkungan melalui bank sampah unit RW serta mitigasi bencana.",
        "Menghadirkan pelayanan sosial, kesehatan, seni budaya, olahraga, dan pendampingan hukum gratis melalui LBH.",
    ],
    "latar_belakang": (
        "Karang Taruna Kelurahan Harapan Jaya merupakan organisasi sosial kemasyarakatan yang tumbuh "
        "dan berkembang atas dasar kesadaran dan tanggung jawab sosial dari, oleh, dan untuk masyarakat, "
        "khususnya generasi muda di wilayah Kelurahan Harapan Jaya, Kecamatan Bekasi Utara, Kota Bekasi."
    ),
    "berita": [
        {
            "id": 1,
            "banner_judul": "TURNAMEN FUTSAL & OLAHRAGA PEMUDA ANTAR RW",
            "judul": "Turnamen Futsal Pemuda Antar Unit RW Harapan Jaya",
            "tanggal": "12 Oktober 2026",
            "bidang": "Kaderisasi & Olahraga",
            "gambar": "https://images.unsplash.com/photo-1574629810360-7efbbe195018?auto=format&fit=crop&w=800&q=80",
            "ringkasan": "Ajang silaturahmi dan pembinaan sportivitas pemuda antar unit RW di Kelurahan Harapan Jaya.",
            "isi_lengkap": (
                "Karang Taruna Kelurahan Harapan Jaya menggelar turnamen olahraga pemuda antar unit RW "
                "sebagai wadah pembinaan bakat, kesehatan jasmani, dan mempererat kerukunan warga."
            ),
        },
        {
            "id": 2,
            "banner_judul": "JUMAT BERSIH & GERAKAN BANK SAMPAH WARGA",
            "judul": "Jumat Bersih dan Pengaktifan Bank Sampah Unit RW",
            "tanggal": "05 Oktober 2026",
            "bidang": "Lingkungan & Kebersihan",
            "gambar": "https://images.unsplash.com/photo-1593113598332-cd288d649433?auto=format&fit=crop&w=800&q=80",
            "ringkasan": "Kerja bakti lingkungan dan edukasi pemilahan sampah rumah tangga bersama warga.",
            "isi_lengkap": (
                "Bersama pengurus lingkungan dan kader pemuda, kegiatan Jumat Bersih difokuskan pada "
                "kebersihan saluran air, titik kumpul warga, serta edukasi bank sampah berkelanjutan."
            ),
        },
        {
            "id": 3,
            "banner_judul": "BAZAAR UMKM DIGITAL & PELATIHAN USAHA MUDA",
            "judul": "Bazaar UMKM Digital dan Pendampingan Usaha Warga",
            "tanggal": "28 September 2026",
            "bidang": "UMKM & Ekonomi Kreatif",
            "gambar": "https://images.unsplash.com/photo-1556740738-b6a63e27c4df?auto=format&fit=crop&w=800&q=80",
            "ringkasan": "Promosi produk kuliner dan kriya warga serta pengenalan pemasaran digital.",
            "isi_lengkap": (
                "Bidang UMKM dan Ekonomi Kreatif memfasilitasi pelaku usaha lokal untuk memperluas "
                "jangkauan pemasaran melalui katalog digital dan kolaborasi acara lingkungan."
            ),
        },
    ],
    "program_kerja": [
        {
            "kode": "BIDANG 1",
            "judul": "ORGANISASI, KADERISASI & KEANGGOTAAN",
            "tugas": "Pembinaan kader muda, penguatan unit RW, dan pengelolaan keanggotaan organisasi.",
            "koordinator": "Wakil Ketua 1 (Agus Supriyadi)",
            "kpi": ["Rutin per triwulan", "Minimal 15 unit RW aktif"],
            "mitra": "Kelurahan Harapan Jaya & Pengurus RW",
            "jangka_pendek": [
                "Pendataan aktif pengurus dan kader pemuda per RW.",
                "Konsolidasi penguatan unit Karang Taruna tingkat RW.",
            ],
            "jangka_menengah": [
                "Pelatihan kepemimpinan dan administrasi organisasi.",
                "Rapat koordinasi triwulan kader pemuda kelurahan.",
            ],
            "jangka_panjang": [
                "Sistem kaderisasi berkelanjutan seluruh RW di Kelurahan Harapan Jaya.",
                "Database keanggotaan pemuda terintegrasi.",
            ],
        },
        {
            "kode": "BIDANG 2",
            "judul": "UMKM & EKONOMI KREATIF (DIGITAL)",
            "tugas": "Pengembangan usaha mikro warga, pemasaran digital, dan kemandirian ekonomi.",
            "koordinator": "Wakil Ketua 2 (Wildan Azizi R)",
            "kpi": ["Katalog UMKM aktif", "Pelatihan berkala"],
            "mitra": "Pelaku UMKM Lokal & Komunitas Kreatif",
            "jangka_pendek": [
                "Kurasi dan pembaruan katalog UMKM warga.",
                "Sesi berbagi tips foto produk dan media sosial.",
            ],
            "jangka_menengah": [
                "Bazaar UMKM tematik pada momentum kegiatan warga.",
                "Pendampingan perizinan dan kemasan usaha.",
            ],
            "jangka_panjang": [
                "Ekosistem UMKM digital warga yang terhubung antar-RW.",
                "Program inkubasi wirausaha muda mandiri.",
            ],
        },
    ],
    "sinergi": [
        {
            "kolaborasi": "UMKM + Kominfo & Hub. Antar Lembaga",
            "kegiatan": "Publikasi katalog produk warga dan liputan bazaar kegiatan pemuda.",
        },
        {
            "kolaborasi": "Inovasi Lingkungan + Organisasi & Kaderisasi",
            "kegiatan": "Jumat Bersih terpadu, bank sampah lingkungan, dan kesiapsiagaan bencana.",
        },
        {
            "kolaborasi": "LBH + Kesehatan & Kesejahteraan Masyarakat",
            "kegiatan": "Penyuluhan hukum masyarakat dan rujukan konsultasi warga.",
        },
    ],
    "dokumentasi": [
        {
            "gambar": "https://images.unsplash.com/photo-1556740738-b6a63e27c4df?auto=format&fit=crop&w=800&q=80",
            "caption": "Bazaar UMKM Digital",
        },
        {
            "gambar": "https://images.unsplash.com/photo-1593113598332-cd288d649433?auto=format&fit=crop&w=600&q=80",
            "caption": "Bank Sampah Unit RW",
        },
        {
            "gambar": "https://images.unsplash.com/photo-1574629810360-7efbbe195018?auto=format&fit=crop&w=600&q=80",
            "caption": "Turnamen Futsal Antar RW",
        },
    ],
}


def github_upsert_file(repo_path: str, raw_bytes: bytes, commit_msg: str):
    """Mengunggah atau memperbarui file langsung di repositori GitHub via REST API."""
    api_url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{repo_path}"
    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "KarangTarunaHarapanJayaApp",
        "Content-Type": "application/json",
    }

    sha = None
    try:
        req_get = urllib.request.Request(api_url, headers=headers)
        with urllib.request.urlopen(req_get, timeout=15) as resp:
            info = json.loads(resp.read().decode("utf-8"))
            sha = info.get("sha")
    except Exception:
        sha = None

    body = {
        "message": commit_msg,
        "content": base64.b64encode(raw_bytes).decode("utf-8"),
    }
    if sha:
        body["sha"] = sha

    payload = json.dumps(body).encode("utf-8")
    req_put = urllib.request.Request(api_url, data=payload, headers=headers, method="PUT")
    with urllib.request.urlopen(req_put, timeout=20) as put_resp:
        return json.loads(put_resp.read().decode("utf-8"))


def simpan_media_upload(filename: str, raw_bytes: bytes) -> str:
    """Menyimpan media upload ke lokal atau ke folder static/uploads/ di GitHub agar permanen di Vercel."""
    if GITHUB_TOKEN:
        repo_path = f"static/uploads/{filename}"
        github_upsert_file(repo_path, raw_bytes, f"Upload media {filename} via Admin")
        return f"/static/uploads/{filename}"
    if IS_VERCEL:
        raise RuntimeError(
            "GITHUB_TOKEN belum diatur di Vercel Environment Variables. "
            "Tambahkan GITHUB_TOKEN di pengaturan Vercel atau gunakan opsi Link URL / YouTube / Google Drive."
        )
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    with open(filepath, "wb") as f:
        f.write(raw_bytes)
    return f"/static/uploads/{filename}"


def pastikan_struktur_lengkap(data: dict) -> bool:
    """Memastikan field default tersedia dan mengisi nama pengurus resmi jika masih placeholder."""
    changed = False
    for key, val in [
        ("posters", DEFAULT_POSTERS),
        ("galeri", []),
        ("video_dokumentasi", DEFAULT_VIDEO),
        ("poster_prioritas", DEFAULT_POSTER_PRIORITAS),
        ("prestasi_narasi", DEFAULT_PRESTASI_NARASI),
        ("prestasi_list", []),
        ("pembina_dewan", DEFAULT_PEMBINA_DEWAN),
    ]:
        if key not in data:
            data[key] = val
            changed = True

    pd = data.setdefault("pembina_dewan", {})
    for pk, pv in DEFAULT_PEMBINA_DEWAN.items():
        if pk not in pd or not pd[pk]:
            pd[pk] = pv
            changed = True

    pg = data.setdefault("pengurus", {})
    placeholders = {
        "NAMA KETUA UMUM", "NAMA WAKIL KETUA UMUM", "NAMA SEKRETARIS 1", "NAMA SEKRETARIS 2",
        "NAMA BENDAHARA", "WAKIL KETUA 1", "WAKIL KETUA 2", "WAKIL KETUA 3", "WAKIL KETUA 4",
        "WAKIL KETUA 5", "DIREKTUR LBH", "Ketua Bidang 1", "Ketua Bidang 2", "Ketua Bidang 3",
        "Ketua Bidang 4", "Ketua Bidang 5", "Ketua Bidang 6", "Ketua Bidang 7", "Ketua Bidang 8",
        "Ketua Bidang 9", "Ketua Bidang 10", "",
    }
    for k, v in DEFAULT_PENGURUS.items():
        if k not in pg or str(pg.get(k, "")).strip() in placeholders:
            pg[k] = v
            changed = True
    return changed


def load_data():
    if GITHUB_TOKEN:
        try:
            api_url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_DATA_PATH}"
            headers = {
                "Authorization": f"Bearer {GITHUB_TOKEN}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "KarangTarunaHarapanJayaApp",
            }
            req = urllib.request.Request(api_url, headers=headers)
            with urllib.request.urlopen(req, timeout=10) as resp:
                info = json.loads(resp.read().decode("utf-8"))
                decoded = base64.b64decode(info["content"]).decode("utf-8")
                data = json.loads(decoded)
                pastikan_struktur_lengkap(data)
                return data
        except Exception:
            pass

    if not os.path.exists(DATA_FILE):
        if not IS_VERCEL:
            save_data(DEFAULT_DATA)
        return DEFAULT_DATA

    with open(DATA_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    if pastikan_struktur_lengkap(data) and not IS_VERCEL:
        save_data(data)
    return data


def save_data(new_data):
    json_str = json.dumps(new_data, ensure_ascii=False, indent=2)
    if GITHUB_TOKEN:
        github_upsert_file(GITHUB_DATA_PATH, json_str.encode("utf-8"), "Update data.json via Admin Panel")
        return
    if IS_VERCEL:
        raise RuntimeError(
            "Server Vercel bersifat read-only. Tambahkan Environment Variable GITHUB_TOKEN di dashboard Vercel agar tombol Simpan berfungsi permanen."
        )
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        f.write(json_str)


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def allowed_video(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_VIDEO_EXTENSIONS


def konversi_youtube_embed(url: str) -> str:
    """Mengubah berbagai format link YouTube (watch, youtu.be, shorts, live, embed) ke URL embed standar."""
    url = (url or "").strip()
    patterns = [
        r"(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/|youtube\.com/shorts/|youtube\.com/live/)([A-Za-z0-9_-]{11})",
    ]
    for pat in patterns:
        m = re.search(pat, url)
        if m:
            video_id = m.group(1)
            return f"https://www.youtube.com/embed/{video_id}"
    raise ValueError("Format link YouTube tidak dikenali. Contoh valid: https://www.youtube.com/watch?v=dQw4w9WgXcQ atau https://youtu.be/dQw4w9WgXcQ")


def normalisasi_url_gambar(raw_url: str) -> str:
    """Menormalisasi link Google Drive atau URL langsung agar tampil sebagai gambar."""
    raw_url = (raw_url or "").strip()
    if "drive.google.com" in raw_url:
        match_gd = re.search(r"(?:/d/|id=)([A-Za-z0-9_-]{15,})", raw_url)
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


def ambil_data_instagram(ig_url: str):
    """Mengambil foto & caption dari postingan Instagram dengan jalur fallback."""
    match = re.search(r"instagram\.com/(?:p|reel|tv)/([A-Za-z0-9_-]+)", ig_url)
    if not match:
        raise ValueError("Format link Instagram tidak valid. Contoh: https://www.instagram.com/p/C8Q_QOaSfOY/")

    shortcode = match.group(1)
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
        with urllib.request.urlopen(req, timeout=15) as resp:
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

    if not img_url:
        try:
            main_url = f"https://www.instagram.com/p/{shortcode}/"
            req2 = urllib.request.Request(main_url, headers=headers_browser)
            with urllib.request.urlopen(req2, timeout=15) as resp2:
                main_html = resp2.read().decode("utf-8", errors="ignore")

            m_img = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', main_html, re.I)
            if m_img:
                img_url = html.unescape(m_img.group(1))

            if not caption:
                m_desc = re.search(r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']', main_html, re.I)
                if m_desc:
                    og_desc = html.unescape(m_desc.group(1))
                    cap_m = re.search(r':\s*["“](.*)["”]\s*$', og_desc, re.S)
                    caption = cap_m.group(1).strip() if cap_m else og_desc.strip()
        except Exception:
            pass

    if not img_url:
        raise ValueError("Instagram memblokir pengambilan otomatis dari server ini. Silakan pilih opsi Upload File atau Link Google Drive / URL Gambar Langsung.")

    filename = f"ig_{shortcode}_{int(time.time())}.jpg"
    img_req = urllib.request.Request(img_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(img_req, timeout=15) as img_resp:
        img_bytes = img_resp.read()

    saved_path = simpan_media_upload(filename, img_bytes)

    baris_bersih = [b.strip() for b in caption.splitlines() if b.strip() and not b.strip().startswith("#")]
    judul_otomatis = baris_bersih[0][:95] if baris_bersih else f"Kegiatan Karang Taruna ({shortcode})"

    teks_tanpa_tag = re.sub(r"#\S+", "", caption).strip()
    ringkasan_otomatis = (teks_tanpa_tag[:155] + "...") if len(teks_tanpa_tag) > 155 else teks_tanpa_tag

    return {
        "banner_judul": judul_otomatis.upper(),
        "judul": judul_otomatis,
        "tanggal": time.strftime("%d %B %Y"),
        "gambar": saved_path,
        "ringkasan": ringkasan_otomatis or judul_otomatis,
        "isi_lengkap": caption or judul_otomatis,
    }


def proses_sumber_gambar(sumber_tipe: str, file_upload, raw_url: str, prefix: str = "img"):
    """Memproses gambar dari 4 opsi sumber: file upload, link Instagram, link Google Drive, atau URL gambar langsung."""
    raw_url = (raw_url or "").strip()

    if sumber_tipe == "file":
        if not file_upload or not file_upload.filename or not allowed_file(file_upload.filename):
            raise ValueError("Pilih file gambar berformat JPG, PNG, atau WEBP terlebih dahulu.")
        filename = f"{prefix}_{int(time.time())}_{secure_filename(file_upload.filename)}"
        saved_path = simpan_media_upload(filename, file_upload.read())
        return saved_path, "", ""

    if sumber_tipe == "instagram":
        if not raw_url or "instagram.com/" not in raw_url:
            raise ValueError("Masukkan link postingan Instagram yang valid (contoh: https://www.instagram.com/p/C8Q_QOaSfOY/).")
        hasil_ig = ambil_data_instagram(raw_url)
        return hasil_ig["gambar"], hasil_ig["judul"], hasil_ig["isi_lengkap"]

    if sumber_tipe == "gdrive":
        match_gd = re.search(r"(?:/d/|id=)([A-Za-z0-9_-]{15,})", raw_url)
        if not match_gd:
            raise ValueError("Format link Google Drive tidak valid. Pastikan memakai link berbagi file (https://drive.google.com/file/d/.../view).")
        file_id = match_gd.group(1)
        return f"https://drive.google.com/thumbnail?id={file_id}&sz=w1600", "", ""

    if sumber_tipe == "url":
        if not raw_url.startswith(("http://", "https://", "/static/")):
            raise ValueError("Masukkan URL gambar yang diawali http:// atau https://.")
        if "instagram.com/" in raw_url:
            hasil_ig = ambil_data_instagram(raw_url)
            return hasil_ig["gambar"], hasil_ig["judul"], hasil_ig["isi_lengkap"]
        return normalisasi_url_gambar(raw_url), "", ""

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


# ================= RUTE PUBLIK =================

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


# ================= RUTE ADMIN (EDIT WEB) =================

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
    return render_template("admin.html", data=data)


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

        save_data(data)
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

        save_data(data)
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

        save_data(data)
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

            file_upload = request.files.get(f"foto_file_{i}")
            url_input = request.form.get(f"foto_url_{i}", "").strip()

            if file_upload and file_upload.filename:
                gambar_baru, _, _ = proses_sumber_gambar("file", file_upload, "", prefix=f"prioritas_{i+1}")
                dok[i]["gambar"] = gambar_baru
            elif url_input:
                if "instagram.com/" in url_input:
                    gambar_baru, _, _ = proses_sumber_gambar("instagram", None, url_input, prefix=f"prioritas_{i+1}")
                elif "drive.google.com" in url_input:
                    gambar_baru, _, _ = proses_sumber_gambar("gdrive", None, url_input, prefix=f"prioritas_{i+1}")
                else:
                    gambar_baru, _, _ = proses_sumber_gambar("url", None, url_input, prefix=f"prioritas_{i+1}")
                dok[i]["gambar"] = gambar_baru

        save_data(data)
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
        save_data(data)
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

        hasil_gambar, judul_otomatis, caption_otomatis = proses_sumber_gambar(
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
        })
        save_data(data)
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
        save_data(data)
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
            "ig_url": ig_url,
        })
        save_data(data)
        flash("Berita dari Instagram berhasil diambil dan diterbitkan!", "success")
    except Exception as e:
        flash(f"Gagal mengambil otomatis dari Instagram ({e}).", "error")

    return redirect(url_for("admin_panel"))


@app.route("/admin/tambah-berita", methods=["POST"])
@login_required
def admin_tambah_berita():
    try:
        data = load_data()
        gambar_url = normalisasi_url_gambar(request.form.get("gambar_url", "").strip())

        file = request.files.get("gambar_file")
        if file and file.filename and allowed_file(file.filename):
            filename = f"{int(time.time())}_{secure_filename(file.filename)}"
            gambar_url = simpan_media_upload(filename, file.read())

        if not gambar_url:
            gambar_url = "https://images.unsplash.com/photo-1517486808906-6ca8b3f04846?auto=format&fit=crop&w=800&q=80"

        new_id = max([b["id"] for b in data["berita"]], default=0) + 1
        data["berita"].insert(0, {
            "id": new_id,
            "banner_judul": request.form.get("banner_judul", "").upper(),
            "judul": request.form.get("judul", ""),
            "tanggal": request.form.get("tanggal", ""),
            "bidang": request.form.get("bidang", ""),
            "gambar": gambar_url,
            "ringkasan": request.form.get("ringkasan", ""),
            "isi_lengkap": request.form.get("isi_lengkap", ""),
        })
        save_data(data)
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
        save_data(data)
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

        data["program_kerja"].append({
            "kode": request.form.get("kode", "").upper(),
            "judul": request.form.get("judul", "").upper(),
            "tugas": request.form.get("tugas", ""),
            "koordinator": request.form.get("koordinator", ""),
            "kpi": [k.strip() for k in kpi_raw.split(",") if k.strip()],
            "mitra": request.form.get("mitra", ""),
            "jangka_pendek": [line.strip() for line in jp_raw.splitlines() if line.strip()],
            "jangka_menengah": [line.strip() for line in jm_raw.splitlines() if line.strip()],
            "jangka_panjang": [line.strip() for line in jpan_raw.splitlines() if line.strip()],
        })
        save_data(data)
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

            data["program_kerja"][idx] = {
                "kode": request.form.get("kode", "").upper(),
                "judul": request.form.get("judul", "").upper(),
                "tugas": request.form.get("tugas", ""),
                "koordinator": request.form.get("koordinator", ""),
                "kpi": [k.strip() for k in kpi_raw.split(",") if k.strip()],
                "mitra": request.form.get("mitra", ""),
                "jangka_pendek": [line.strip() for line in jp_raw.splitlines() if line.strip()],
                "jangka_menengah": [line.strip() for line in jm_raw.splitlines() if line.strip()],
                "jangka_panjang": [line.strip() for line in jpan_raw.splitlines() if line.strip()],
            }
            save_data(data)
            flash(f"Perubahan pada {data['program_kerja'][idx]['kode']} berhasil disimpan!", "success")
    except Exception as e:
        flash(f"Gagal menyimpan perubahan program kerja: {e}", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/hapus-proker/<int:idx>", methods=["POST"])
@login_required
def admin_hapus_proker(idx):
    try:
        data = load_data()
        if 0 <= idx < len(data["program_kerja"]):
            data["program_kerja"].pop(idx)
            save_data(data)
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

        hasil_gambar, judul_otomatis, _ = proses_sumber_gambar(sumber_tipe, file, gambar_url, prefix="poster")

        if not judul:
            judul = judul_otomatis or "Poster Kegiatan Karang Taruna"

        posters = data.setdefault("posters", [])
        new_id = max([p["id"] for p in posters], default=0) + 1
        posters.insert(0, {
            "id": new_id,
            "judul": judul,
            "gambar": hasil_gambar,
        })
        save_data(data)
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
        save_data(data)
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

        hasil_gambar, judul_otomatis, caption_otomatis = proses_sumber_gambar(sumber_tipe, file, gambar_url, prefix="galeri")

        if not caption:
            caption = caption_otomatis or judul_otomatis or "Dokumentasi Kegiatan Karang Taruna Harapan Jaya #karangtaruna #harapanjaya"

        galeri_list = data.setdefault("galeri", [])
        new_id = max([g["id"] for g in galeri_list], default=0) + 1
        galeri_list.insert(0, {
            "id": new_id,
            "gambar": hasil_gambar,
            "caption": caption,
            "tanggal": time.strftime("%d %b %Y"),
            "link": gambar_url if sumber_tipe == "instagram" else "",
        })
        save_data(data)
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
        save_data(data)
        flash("Foto berhasil dihapus dari halaman Galeri.", "success")
    except Exception as e:
        flash(f"Gagal menghapus foto galeri: {e}", "error")
    return redirect(url_for("admin_panel"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
