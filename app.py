from flask import Flask, render_template, request

app = Flask(__name__)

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

data = {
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
            "gambar": "https://images.unsplash.com/photo-1526676037777-05a232554f77?auto=format&fit=crop&w=800&q=80",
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
            "judul": "KADERISASI, KEORGANISASIAN & OLAHRAGA",
            "tugas": "Pembinaan kader muda, penguatan unit RW, dan pengembangan kegiatan olahraga.",
            "koordinator": "Wakil Ketua 1",
            "kpi": ["Rutin per triwulan", "Minimal 10 unit RW aktif"],
            "mitra": "Kelurahan Harapan Jaya & Pengurus RW",
            "jangka_pendek": [
                "Pendataan aktif pengurus dan kader pemuda per RW.",
                "Penyelenggaraan kompetisi olahraga persahabatan warga.",
            ],
            "jangka_menengah": [
                "Pelatihan kepemimpinan dan administrasi organisasi.",
                "Pembentukan tim olahraga rutin pemuda kelurahan.",
            ],
            "jangka_panjang": [
                "Sistem kaderisasi berkelanjutan seluruh RW 01–RW 15.",
                "Kalender tahunan turnamen olahraga kepemudaan.",
            ],
        },
        {
            "kode": "BIDANG 2",
            "judul": "UMKM, EKONOMI KREATIF & KOPERASI",
            "tugas": "Pengembangan usaha mikro warga, pemasaran digital, dan kemandirian ekonomi.",
            "koordinator": "Wakil Ketua 2",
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
            "kolaborasi": "UMKM + Humas & Dokumentasi",
            "kegiatan": "Publikasi katalog produk warga dan liputan bazaar kegiatan pemuda.",
        },
        {
            "kolaborasi": "Lingkungan + Kaderisasi Unit RW",
            "kegiatan": "Jumat Bersih terpadu, bank sampah lingkungan, dan kesiapsiagaan bencana.",
        },
        {
            "kolaborasi": "LBH + Sosial & Pelayanan Warga",
            "kegiatan": "Penyuluhan hukum masyarakat dan rujukan konsultasi warga.",
        },
    ],
    "dokumentasi": [
        {
            "gambar": "https://images.unsplash.com/photo-1526676037777-05a232554f77?auto=format&fit=crop&w=600&q=80",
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


def cari_konten(query: str):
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

    profil_extra = {
        "struktur": "struktur organisasi ketua sekretaris bendahara wakil ketua lbh",
        "visi-misi": f"visi misi {data['visi_misi']} {' '.join(data['misi_list'])}",
        "tugas-fungsi": f"tugas pokok fungsi {data['latar_belakang']}",
        "sdm": "sumber daya manusia sdm pengurus kader rw",
        "monografi": f"monografi wilayah geografis penduduk peta unit rw sekretariat {data['alamat']}",
        "sarpras": "sarana prasarana sekretariat bank sampah olahraga",
        "sejarah": "sejarah harapan jaya bekasi utara",
        "prestasi": "prestasi capaian kegiatan turnamen bazaar",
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
    return render_template("index.html", halaman="beranda", data=data)


@app.route("/berita/<int:berita_id>")
def berita_detail(berita_id):
    berita = next((b for b in data["berita"] if b["id"] == berita_id), None)
    return render_template("index.html", halaman="berita_detail", data=data, berita=berita)


@app.route("/program-kerja")
def program_kerja():
    q = request.args.get("q", "").strip()
    hasil_cari = cari_konten(q) if q else []
    return render_template("index.html", halaman="proker", data=data, q=q, hasil_cari=hasil_cari)


@app.route("/program-kerja/<bagian>")
def proker_detail(bagian):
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
    return render_template("index.html", halaman="profil", data=data)


@app.route("/profil/<bagian>")
def profil_detail(bagian):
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
    return render_template("index.html", halaman="galeri", data=data)


@app.route("/kontak")
def kontak():
    return render_template("index.html", halaman="kontak", data=data)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)