import os
import re
import io
import html
import json
import time
import zipfile
import mimetypes
import xml.etree.ElementTree as ET
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime, timezone
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, Response
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'karang_taruna_harapan_jaya_2026_secret')

DATA_FILE = 'data.json'
ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', 'admin')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'harapanjaya2026')

DEFAULT_SUPABASE_URL = 'https://ttjythikwlorrxdcofga.supabase.co'
DEFAULT_SUPABASE_PUB_KEY = 'sb_publishable_zfQC2xFlHb-nwo1sfplmUQ__QASkP3h'

SUPABASE_URL = os.environ.get('SUPABASE_URL', DEFAULT_SUPABASE_URL).rstrip('/')
SUPABASE_KEY = (
    os.environ.get('SUPABASE_SERVICE_ROLE_KEY')
    or os.environ.get('SUPABASE_KEY')
    or DEFAULT_SUPABASE_PUB_KEY
).strip()
SUPABASE_BUCKET = os.environ.get('SUPABASE_BUCKET', 'uploads').strip()
SUPABASE_TABLE = 'portal_store'
PORTAL_ROW_ID = 1

ALLOWED_IMAGE_EXT = {'jpg', 'jpeg', 'png', 'webp', 'gif'}
ALLOWED_VIDEO_EXT = {'mp4', 'webm', 'ogg'}
ALLOWED_ARTIKEL_EXT = {'pdf', 'doc', 'docx', 'txt', 'jpg', 'jpeg', 'png', 'webp'}

_IG_PROXY_CACHE = {}
_IG_PROXY_TTL = 1800  # 30 menit


def allowed_file(filename, allowed_set):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed_set


def _supabase_configured():
    return bool(SUPABASE_URL and SUPABASE_KEY)


def _supabase_headers(content_type='application/json', extra=None):
    headers = {
        'apikey': SUPABASE_KEY,
        'Authorization': f'Bearer {SUPABASE_KEY}',
        'User-Agent': 'KarangTaruna-Portal'
    }
    if content_type:
        headers['Content-Type'] = content_type
    if extra:
        headers.update(extra)
    return headers


def _supabase_request(endpoint, method='GET', data=None, content_type='application/json', extra_headers=None, timeout=15):
    if not _supabase_configured():
        return None
    url = f"{SUPABASE_URL}{endpoint}"
    req = urllib.request.Request(
        url,
        data=data,
        headers=_supabase_headers(content_type=content_type, extra=extra_headers),
        method=method
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            if not raw:
                return b''
            return raw
    except urllib.error.HTTPError as e:
        err_body = e.read().decode('utf-8', errors='ignore')
        print(f"Supabase HTTP error ({e.code}) on {method} {endpoint}: {err_body}")
        return None
    except Exception as e:
        print(f"Supabase request warning on {method} {endpoint}: {e}")
        return None


def supabase_upload_file(object_path, file_bytes, filename):
    if not _supabase_configured():
        return None

    content_type, _ = mimetypes.guess_type(filename)
    if not content_type:
        content_type = 'application/octet-stream'

    endpoint = f"/storage/v1/object/{SUPABASE_BUCKET}/{object_path}"
    res = _supabase_request(
        endpoint,
        method='POST',
        data=file_bytes,
        content_type=content_type,
        extra_headers={'x-upsert': 'true'},
        timeout=30
    )
    if res is not None:
        return f"{SUPABASE_URL}/storage/v1/object/public/{SUPABASE_BUCKET}/{object_path}"
    return None


def extract_document_text(file_url):
    if not file_url:
        return ''

    file_bytes = None
    ext = file_url.split('?')[0].rsplit('.', 1)[-1].lower() if '.' in file_url else ''
    if ext not in {'txt', 'docx'}:
        return ''

    try:
        if file_url.startswith('/static/'):
            local_path = file_url.lstrip('/')
            if os.path.exists(local_path):
                with open(local_path, 'rb') as f:
                    file_bytes = f.read()
        elif file_url.startswith('http://') or file_url.startswith('https://'):
            req = urllib.request.Request(file_url, headers={'User-Agent': 'KarangTaruna-Portal'})
            with urllib.request.urlopen(req, timeout=15) as resp:
                file_bytes = resp.read()

        if not file_bytes:
            return ''

        if ext == 'txt':
            return file_bytes.decode('utf-8', errors='ignore').strip()
        elif ext == 'docx':
            with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
                xml_content = zf.read('word/document.xml')
            tree = ET.fromstring(xml_content)
            paragraphs = []
            for p in tree.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p'):
                texts = [t.text for t in p.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t') if t.text]
                if texts:
                    paragraphs.append(''.join(texts))
            return '\n\n'.join(paragraphs).strip()
    except Exception as e:
        print("Document text extract warning:", e)
    return ''


def fetch_instagram_metadata(ig_url):
    clean_url = (ig_url or '').split('?')[0].rstrip('/')
    if not clean_url:
        return '', ''

    caption_text = ''
    image_url = f"{clean_url}/media/?size=l"

    try:
        req = urllib.request.Request(
            f"{clean_url}/",
            headers={
                'User-Agent': 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)',
                'Accept-Language': 'id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7'
            }
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            page_html = resp.read().decode('utf-8', errors='ignore')

            img_match = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', page_html, re.I)
            if not img_match:
                img_match = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', page_html, re.I)
            if img_match:
                image_url = html.unescape(img_match.group(1))

            desc_match = re.search(r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']', page_html, re.I)
            if not desc_match:
                desc_match = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:description["\']', page_html, re.I)

            if desc_match:
                raw_desc = html.unescape(desc_match.group(1)).strip()
                colon_quote = re.search(r':\s*["""](.+)["""]\s*$', raw_desc, re.S)
                if colon_quote:
                    caption_text = colon_quote.group(1).strip()
                elif ': ' in raw_desc:
                    caption_text = raw_desc.split(': ', 1)[1].strip().strip('"\'“”')
                else:
                    caption_text = raw_desc

            if not caption_text:
                title_match = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']', page_html, re.I)
                if title_match:
                    raw_title = html.unescape(title_match.group(1)).strip()
                    if ': ' in raw_title:
                        caption_text = raw_title.split(': ', 1)[1].strip().strip('"\'“”')

            caption_text = re.sub(r'(?:\s*#[\w\u00C0-\u024F_]+)+\s*$', '', caption_text).strip()
    except Exception as e:
        print("Instagram metadata fetch warning:", e)

    return image_url, caption_text


def _is_instagram_url(url):
    u = (url or '').lower()
    return 'instagram.com' in u or 'cdninstagram.com' in u or 'fbcdn.net' in u


def build_ig_proxy_url(ig_url):
    clean_url = (ig_url or '').split('?')[0].rstrip('/')
    if not clean_url:
        return '/static/logo.jpeg'
    return '/media/ig?url=' + urllib.parse.quote(clean_url, safe='')


def resolve_photo_url(item, fallback='/static/logo.jpeg'):
    if not isinstance(item, dict):
        return fallback
    ig_url = (item.get('ig_url') or '').strip()
    gambar = (item.get('gambar') or '').strip()

    if ig_url and ('instagram.com' in ig_url.lower()):
        if not gambar or gambar == '/static/logo.jpeg' or _is_instagram_url(gambar):
            return build_ig_proxy_url(ig_url)
    if gambar and _is_instagram_url(gambar):
        return build_ig_proxy_url(gambar)
    return gambar or fallback


def normalize_media_url(raw_url, sumber='lainnya', is_video=False):
    url = (raw_url or '').strip()
    if not url:
        return ''

    if sumber == 'drive' or 'drive.google.com' in url:
        match = re.search(r'/d/([a-zA-Z0-9_-]+)', url)
        if not match:
            match = re.search(r'[?&]id=([a-zA-Z0-9_-]+)', url)
        if match:
            file_id = match.group(1)
            if is_video:
                return f"https://drive.google.com/file/d/{file_id}/preview"
            return f"https://drive.google.com/thumbnail?id={file_id}&sz=w1200"

    if sumber == 'instagram' or 'instagram.com' in url:
        clean_ig = url.split('?')[0].rstrip('/')
        if any(seg in clean_ig for seg in ['/p/', '/reel/', '/tv/']):
            if is_video:
                return f"{clean_ig}/embed"
            img_url, _ = fetch_instagram_metadata(clean_ig)
            return img_url or build_ig_proxy_url(clean_ig)
        return url

    if is_video and ('youtube.com' in url or 'youtu.be' in url):
        if 'youtu.be/' in url:
            vid_id = url.split('youtu.be/')[1].split('?')[0].split('/')[0]
            return f"https://www.youtube.com/embed/{vid_id}"
        if 'watch?v=' in url:
            vid_id = url.split('watch?v=')[1].split('&')[0]
            return f"https://www.youtube.com/embed/{vid_id}"
        if '/shorts/' in url:
            vid_id = url.split('/shorts/')[1].split('?')[0].split('/')[0]
            return f"https://www.youtube.com/embed/{vid_id}"

    return url


def _load_local_data():
    for path in (DATA_FILE, os.path.join('/tmp', DATA_FILE)):
        if os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    return data
            except Exception as e:
                print(f"Local JSON read warning ({path}): {e}")
    return {}


def load_data():
    if _supabase_configured():
        raw = _supabase_request(
            f"/rest/v1/{SUPABASE_TABLE}?id=eq.{PORTAL_ROW_ID}&select=payload",
            method='GET'
        )
        if raw:
            try:
                rows = json.loads(raw.decode('utf-8'))
                if isinstance(rows, list) and len(rows) > 0 and isinstance(rows[0].get('payload'), dict):
                    return rows[0]['payload']
            except Exception as e:
                print("Supabase parse warning:", e)

        local_data = _load_local_data()
        if local_data:
            save_data(local_data)
        return local_data

    return _load_local_data()


def save_data(data):
    if _supabase_configured():
        body = json.dumps({
            'id': PORTAL_ROW_ID,
            'payload': data,
            'updated_at': datetime.now(timezone.utc).isoformat()
        }, ensure_ascii=False).encode('utf-8')
        _supabase_request(
            f"/rest/v1/{SUPABASE_TABLE}?on_conflict=id",
            method='POST',
            data=body,
            extra_headers={'Prefer': 'resolution=merge-duplicates,return=minimal'}
        )

    json_str = json.dumps(data, indent=2, ensure_ascii=False)
    try:
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            f.write(json_str)
    except OSError:
        try:
            tmp_path = os.path.join('/tmp', DATA_FILE)
            with open(tmp_path, 'w', encoding='utf-8') as f:
                f.write(json_str)
        except OSError:
            pass


def save_uploaded_asset(file_storage, subfolder, allowed_set):
    if not file_storage or file_storage.filename == '':
        return None
    if not allowed_file(file_storage.filename, allowed_set):
        return None

    safe_name = f"{int(datetime.now().timestamp())}_{secure_filename(file_storage.filename)}"
    file_bytes = file_storage.read()
    object_path = f"{subfolder}/{safe_name}"

    if _supabase_configured():
        public_url = supabase_upload_file(object_path, file_bytes, safe_name)
        if public_url:
            return public_url

    rel_dir = os.path.join('static', 'uploads', subfolder)
    try:
        os.makedirs(rel_dir, exist_ok=True)
        local_path = os.path.join(rel_dir, safe_name)
        with open(local_path, 'wb') as f:
            f.write(file_bytes)
        return f"/static/uploads/{object_path}"
    except OSError:
        return None


def resolve_image_input(file_field, sumber_field, link_field, subfolder, ig_fallback_field=''):
    sumber = request.form.get(sumber_field, 'upload').strip()
    raw_link = request.form.get(link_field, '').strip()
    ig_fallback = request.form.get(ig_fallback_field, '').strip() if ig_fallback_field else ''
    file_img = request.files.get(file_field)

    if not raw_link and sumber == 'instagram' and ig_fallback:
        raw_link = ig_fallback

    if sumber == 'upload':
        if file_img and file_img.filename != '':
            saved = save_uploaded_asset(file_img, subfolder, ALLOWED_IMAGE_EXT)
            if saved:
                return saved, sumber, '', ''
            return None, sumber, '', 'Format file tidak didukung. Gunakan JPG, PNG, WEBP, atau GIF.'
        if raw_link:
            detected = 'drive' if 'drive.google.com' in raw_link else ('instagram' if 'instagram.com' in raw_link else 'lainnya')
            if detected == 'instagram':
                img_u, ig_cap = fetch_instagram_metadata(raw_link)
                return img_u, 'instagram', ig_cap, ''
            return normalize_media_url(raw_link, detected, is_video=False), detected, '', ''
        return '', sumber, '', ''

    if not raw_link:
        return None, sumber, '', 'Harap tempelkan link gambar pada kolom Link di sebelah pilihan sumber!'

    if sumber == 'instagram' or 'instagram.com' in raw_link:
        img_u, ig_cap = fetch_instagram_metadata(raw_link)
        return img_u, 'instagram', ig_cap, ''

    resolved = normalize_media_url(raw_link, sumber, is_video=False)
    return resolved, sumber, '', ''


@app.context_processor
def inject_media_helpers():
    return {'resolve_photo_url': resolve_photo_url}


# ==================== PROXY FOTO INSTAGRAM (POSTINGAN AWAL) ====================

@app.route('/media/ig')
def media_ig_proxy():
    raw_url = (request.args.get('url') or '').strip()
    clean_url = raw_url.split('?')[0].rstrip('/')
    if not clean_url or 'instagram.com' not in clean_url.lower():
        return redirect(url_for('static', filename='logo.jpeg'))

    now = time.time()
    cached = _IG_PROXY_CACHE.get(clean_url)
    if cached and (now - cached['ts']) < _IG_PROXY_TTL:
        return Response(cached['bytes'], mimetype=cached['mime'])

    img_url, _ = fetch_instagram_metadata(clean_url)
    candidates = []
    if img_url and img_url != f"{clean_url}/media/?size=l":
        candidates.append(img_url)
    candidates.extend([
        f"{clean_url}/media/?size=l",
        f"{clean_url}/media/?size=m"
    ])

    for cand in candidates:
        try:
            req = urllib.request.Request(
                cand,
                headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
                    'Accept': 'image/avif,image/webp,image/apng,image/*,*/*;q=0.8',
                    'Referer': 'https://www.instagram.com/'
                }
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                ctype = (resp.headers.get('Content-Type') or '').split(';')[0].strip().lower()
                data_bytes = resp.read()
                if data_bytes and (ctype.startswith('image/') or data_bytes[:3] == b'\xff\xd8\xff' or data_bytes[:8] == b'\x89PNG\r\n\x1a\n'):
                    mime = ctype if ctype.startswith('image/') else 'image/jpeg'
                    _IG_PROXY_CACHE[clean_url] = {'ts': now, 'bytes': data_bytes, 'mime': mime}
                    return Response(data_bytes, mimetype=mime)
        except Exception as e:
            print(f"IG proxy candidate warning ({cand}): {e}")

    return redirect(url_for('static', filename='logo.jpeg'))


@app.route('/api/ig-meta')
def api_ig_meta():
    if not session.get('logged_in'):
        return jsonify({'ok': False, 'error': 'unauthorized'}), 401
    raw_url = (request.args.get('url') or '').strip()
    clean_url = raw_url.split('?')[0].rstrip('/')
    if not clean_url or 'instagram.com' not in clean_url.lower():
        return jsonify({'ok': False, 'error': 'invalid_url'}), 400

    img_url, caption = fetch_instagram_metadata(clean_url)
    tanggal_match = re.search(
        r'\[\s*[^,\]]+,\s*(\d{1,2}\s+[A-Za-z]+\s+\d{4})\s*\]',
        caption or ''
    )
    tanggal_ig = tanggal_match.group(1) if tanggal_match else ''

    first_line = (caption or '').splitlines()[0].strip() if caption else ''
    judul_ig = re.sub(r'^\[[^\]]+\]\s*', '', first_line).strip()
    if '.' in judul_ig and len(judul_ig) > 90:
        judul_ig = judul_ig.split('.', 1)[0].strip()
    judul_ig = judul_ig[:120]

    return jsonify({
        'ok': True,
        'image_url': build_ig_proxy_url(clean_url),
        'og_image': img_url,
        'caption': caption,
        'judul': judul_ig,
        'tanggal': tanggal_ig
    })


# ==================== HALAMAN PUBLIK ====================

@app.route('/health')
def health():
    return jsonify({
        'status': 'ok',
        'supabase_url': SUPABASE_URL,
        'supabase_bucket': SUPABASE_BUCKET,
        'supabase_configured': _supabase_configured()
    })


@app.route('/')
def index():
    data = load_data()
    return render_template('index.html', data=data, halaman='beranda')


@app.route('/berita/<int:berita_id>')
def berita_detail(berita_id):
    data = load_data()
    berita = next((b for b in data.get('berita', []) if b.get('id') == berita_id), None)
    if not berita:
        return redirect(url_for('index'))
    return render_template('index.html', data=data, halaman='berita_detail', berita=berita)


@app.route('/program-kerja')
def program_kerja():
    data = load_data()
    q = request.args.get('q', '').strip()
    hasil_cari = []
    if q:
        q_low = q.lower()
        menu_items = [
            {"judul": "Rencana Kegiatan Tahun 2026 (10 Bidang & LBH)", "url": "/program-kerja/rencana-2026"},
            {"judul": "Hasil Program dan Kegiatan (LKPJ & Sinergi Bidang)", "url": "/program-kerja/lkpj-sinergi"},
            {"judul": "Rencana Kegiatan Strategis Tahun 2027–2031", "url": "/program-kerja/rencana-2027-2031"},
            {"judul": "Poster Program Prioritas 2026", "url": "/program-kerja/poster-prioritas"},
            {"judul": "Struktur Organisasi Karang Taruna", "url": "/profil/struktur"},
            {"judul": "Visi dan Misi Kepengurusan", "url": "/profil/visi-misi"},
            {"judul": "Tugas dan Fungsi", "url": "/profil/tugas-fungsi"},
            {"judul": "Sumber Daya Manusia (SDM)", "url": "/profil/sdm"},
            {"judul": "Monografi Wilayah Kelurahan Harapan Jaya", "url": "/profil/monografi"},
            {"judul": "Sarana dan Prasarana", "url": "/profil/sarpras"},
            {"judul": "Sejarah Harapan Jaya", "url": "/profil/sejarah"},
            {"judul": "Prestasi & Capaian", "url": "/profil/prestasi"},
            {"judul": "Opini Pemuda & News Update", "url": "/opini"},
            {"judul": "Galeri Kegiatan", "url": "/galeri"},
            {"judul": "Kontak, Pengaduan & Kirim Artikel", "url": "/kontak"}
        ]
        for m in menu_items:
            if q_low in m['judul'].lower():
                hasil_cari.append(m)

        for b in data.get('program_kerja', []):
            gabung = f"{b.get('kode','')} {b.get('judul','')} {b.get('tugas','')} {' '.join(b.get('jangka_pendek', []))}".lower()
            if q_low in gabung:
                hasil_cari.append({
                    "judul": f"{b.get('kode')} - {b.get('judul')}",
                    "url": "/program-kerja/rencana-2026"
                })

        for br in data.get('berita', []):
            if q_low in br.get('judul', '').lower() or q_low in br.get('ringkasan', '').lower():
                hasil_cari.append({
                    "judul": f"Berita: {br.get('judul')}",
                    "url": f"/berita/{br.get('id')}"
                })

    return render_template('index.html', data=data, halaman='proker', q=q, hasil_cari=hasil_cari)


@app.route('/program-kerja/<bagian>')
def proker_detail(bagian):
    data = load_data()
    daftar_proker = [
        {"slug": "rencana-2026", "judul": "Rencana Kegiatan Tahun 2026"},
        {"slug": "lkpj-sinergi", "judul": "Hasil Program & Sinergi Bidang"},
        {"slug": "rencana-2027-2031", "judul": "Rencana Kegiatan Tahun 2027–2031"},
        {"slug": "poster-prioritas", "judul": "Poster Program Prioritas 2026"}
    ]
    idx = next((i for i, item in enumerate(daftar_proker) if item['slug'] == bagian), None)
    if idx is None:
        return redirect(url_for('program_kerja'))

    prev_proker = daftar_proker[(idx - 1) % len(daftar_proker)]
    next_proker = daftar_proker[(idx + 1) % len(daftar_proker)]
    return render_template(
        'index.html',
        data=data,
        halaman='proker_detail',
        bagian=bagian,
        judul_proker=daftar_proker[idx]['judul'],
        prev_proker=prev_proker,
        next_proker=next_proker
    )


@app.route('/profil')
def profil():
    data = load_data()
    return render_template('index.html', data=data, halaman='profil')


@app.route('/profil/<bagian>')
def profil_detail(bagian):
    data = load_data()
    daftar_profil = [
        {"slug": "struktur", "judul": "Struktur Organisasi"},
        {"slug": "visi-misi", "judul": "Visi dan Misi"},
        {"slug": "tugas-fungsi", "judul": "Tugas dan Fungsi"},
        {"slug": "sdm", "judul": "Sumber Daya Manusia (SDM)"},
        {"slug": "monografi", "judul": "Monografi Wilayah"},
        {"slug": "sarpras", "judul": "Sarana dan Prasarana"},
        {"slug": "sejarah", "judul": "Sejarah Harapan Jaya"},
        {"slug": "prestasi", "judul": "Prestasi & Capaian"}
    ]
    idx = next((i for i, item in enumerate(daftar_profil) if item['slug'] == bagian), None)
    if idx is None:
        return redirect(url_for('profil'))

    prev_profil = daftar_profil[(idx - 1) % len(daftar_profil)]
    next_profil = daftar_profil[(idx + 1) % len(daftar_profil)]
    return render_template(
        'index.html',
        data=data,
        halaman='profil_detail',
        bagian=bagian,
        judul_profil=daftar_profil[idx]['judul'],
        prev_profil=prev_profil,
        next_profil=next_profil
    )


@app.route('/opini')
def opini():
    data = load_data()
    return render_template('index.html', data=data, halaman='opini', daftar_opini=data.get('opini_list', []))


@app.route('/opini/<int:opini_id>')
def opini_detail(opini_id):
    data = load_data()
    item = next((o for o in data.get('opini_list', []) if o.get('id') == opini_id), None)
    if not item:
        return redirect(url_for('opini'))
    return render_template('index.html', data=data, halaman='opini_detail', opini=item)


@app.route('/galeri')
def galeri():
    data = load_data()
    return render_template('index.html', data=data, halaman='galeri')


@app.route('/kontak')
def kontak():
    data = load_data()
    return render_template('index.html', data=data, halaman='kontak')


@app.route('/kirim-komplain', methods=['POST'])
def kirim_komplain():
    data = load_data()
    if 'komplain_list' not in data:
        data['komplain_list'] = []

    jenis_kiriman = request.form.get('jenis_kiriman', 'Komplain / Pengaduan').strip()
    nama_pelapor = request.form.get('nama_pelapor', '').strip()
    kontak_pelapor = request.form.get('kontak_pelapor', '').strip()
    rw_wilayah = request.form.get('rw_wilayah', '').strip()
    kategori_bidang = request.form.get('kategori_bidang', 'Umum / Sekretariat').strip()
    subjek = request.form.get('subjek', '').strip()
    isi_komplain = request.form.get('isi_komplain', '').strip()

    if not nama_pelapor or not isi_komplain:
        flash('Nama lengkap dan uraian isi wajib diisi.', 'error')
        return redirect('/kontak#form-komplain')

    file_url = ''
    file_nama = ''
    uploaded_file = request.files.get('file_artikel')
    if uploaded_file and uploaded_file.filename != '':
        if allowed_file(uploaded_file.filename, ALLOWED_ARTIKEL_EXT):
            saved_url = save_uploaded_asset(uploaded_file, 'artikel', ALLOWED_ARTIKEL_EXT)
            if saved_url:
                file_url = saved_url
                file_nama = uploaded_file.filename
        else:
            flash('Format file tidak didukung. Gunakan PDF, DOC, DOCX, TXT, JPG, PNG, atau WEBP.', 'error')
            return redirect('/kontak#form-komplain')

    new_id = max([item.get('id', 0) for item in data['komplain_list']], default=0) + 1
    data['komplain_list'].insert(0, {
        'id': new_id,
        'jenis_kiriman': jenis_kiriman,
        'nama_pelapor': nama_pelapor,
        'kontak_pelapor': kontak_pelapor,
        'rw_wilayah': rw_wilayah,
        'kategori_bidang': kategori_bidang,
        'subjek': subjek or ('Artikel Pemuda' if jenis_kiriman == 'Kirim / Upload Artikel' else 'Pengaduan Warga'),
        'isi_komplain': isi_komplain,
        'file_url': file_url,
        'file_nama': file_nama,
        'tanggal': datetime.now().strftime('%d %B %Y %H:%M'),
        'status': 'Baru'
    })

    save_data(data)
    if jenis_kiriman == 'Kirim / Upload Artikel':
        flash('Terima kasih! Naskah artikel Anda berhasil dikirim & diunggah untuk ditinjau redaksi.', 'success')
    else:
        flash('Terima kasih! Komplain / pengaduan Anda telah diterima oleh Sekretariat Karang Taruna.', 'success')
    return redirect('/kontak#form-komplain')


# ==================== AUTENTIKASI & PANEL ADMIN ====================

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session['logged_in'] = True
            flash('Login berhasil! Selamat datang di Panel Pengurus.', 'success')
            return redirect(url_for('admin'))
        flash('Username atau password salah!', 'error')
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    flash('Anda telah keluar dari Panel Pengurus.', 'success')
    return redirect(url_for('login'))


@app.route('/admin')
def admin():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    return render_template('admin.html', data=data, github_sync=_supabase_configured(), supabase_sync=_supabase_configured())


# ==================== PROGRAM PRIORITAS (INFO, TAMBAH & HAPUS FOTO) ====================

@app.route('/admin/update-prioritas-info', methods=['POST'])
def admin_update_prioritas_info():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    prioritas = data.setdefault('poster_prioritas', {})
    prioritas['judul'] = request.form.get('judul', '').strip()
    prioritas['subjudul'] = request.form.get('subjudul', '').strip()
    prioritas['keterangan'] = request.form.get('keterangan', '').strip()
    save_data(data)
    flash('Info Program Prioritas berhasil disimpan!', 'success')
    return redirect('/admin?tab=prioritas')


@app.route('/admin/tambah-foto-prioritas', methods=['POST'])
def admin_tambah_foto_prioritas():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    if 'dokumentasi' not in data or not isinstance(data['dokumentasi'], list):
        data['dokumentasi'] = []

    caption = request.form.get('caption_prioritas', '').strip()
    ig_url = request.form.get('ig_url_prioritas', '').strip()

    gambar, sumber, auto_caption, err = resolve_image_input(
        'file_prioritas',
        'sumber_prioritas',
        'url_prioritas',
        'prioritas',
        'ig_url_prioritas'
    )
    if err:
        flash(err, 'error')
        return redirect('/admin?tab=prioritas')
    if not gambar:
        flash('Harap upload foto atau tempelkan link Google Drive / Instagram / URL!', 'error')
        return redirect('/admin?tab=prioritas')

    if sumber == 'instagram' and not ig_url:
        ig_url = request.form.get('url_prioritas', '').strip()

    item = {
        'gambar': gambar,
        'sumber': sumber,
        'caption': caption or auto_caption or 'Dokumentasi Program Prioritas'
    }
    if ig_url:
        item['ig_url'] = ig_url

    data['dokumentasi'].append(item)
    prioritas = data.setdefault('poster_prioritas', {})
    if not prioritas.get('gambar'):
        prioritas['gambar'] = gambar
        prioritas['sumber'] = sumber

    save_data(data)
    flash('Foto Program Prioritas berhasil diposting!', 'success')
    return redirect('/admin?tab=prioritas')


@app.route('/admin/hapus-foto-prioritas/<int:idx>', methods=['POST'])
def admin_hapus_foto_prioritas(idx):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    dok = data.get('dokumentasi', [])
    if 0 <= idx < len(dok):
        dok.pop(idx)
        data['dokumentasi'] = dok
        save_data(data)
        flash('Foto Program Prioritas berhasil dihapus!', 'success')
    else:
        flash('Foto tidak ditemukan atau sudah terhapus.', 'error')
    return redirect('/admin?tab=prioritas')


@app.route('/admin/update-profil', methods=['POST'])
def admin_update_profil():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    data['nama'] = request.form.get('nama', data.get('nama', '')).strip()
    data['alamat'] = request.form.get('alamat', data.get('alamat', '')).strip()
    data['telepon'] = request.form.get('telepon', data.get('telepon', '')).strip()
    data['email'] = request.form.get('email', data.get('email', '')).strip()

    if 'kontak' not in data:
        data['kontak'] = {}
    data['kontak']['whatsapp'] = request.form.get('whatsapp', '').strip()
    data['kontak']['pesan_wa'] = request.form.get('pesan_wa', '').strip()
    data['kontak']['instagram'] = request.form.get('instagram', '').strip().lstrip('@')
    data['kontak']['instagram_umkm'] = request.form.get('instagram_umkm', '').strip().lstrip('@')

    sambutan_raw = request.form.get('sambutan', '').strip()
    if sambutan_raw:
        data['sambutan'] = [p.strip() for p in sambutan_raw.split('\n') if p.strip()]

    data['visi_misi'] = request.form.get('visi_misi', data.get('visi_misi', '')).strip()
    misi_raw = request.form.get('misi_list', '').strip()
    if misi_raw:
        data['misi_list'] = [m.strip() for m in misi_raw.split('\n') if m.strip()]

    data['latar_belakang'] = request.form.get('latar_belakang', data.get('latar_belakang', '')).strip()

    save_data(data)
    flash('Identitas portal, kontak, sambutan, dan visi misi berhasil disimpan!', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/update-struktur', methods=['POST'])
def admin_update_struktur():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()

    if 'pembina_dewan' not in data:
        data['pembina_dewan'] = {}
    data['pembina_dewan']['pembina_umum'] = request.form.get('pembina_umum', '').strip()
    data['pembina_dewan']['pembina_teknis'] = request.form.get('pembina_teknis', '').strip()
    keamanan_raw = request.form.get('pembina_keamanan', '').strip()
    data['pembina_dewan']['pembina_keamanan'] = [x.strip() for x in keamanan_raw.split('\n') if x.strip()]
    mpkt_raw = request.form.get('mpkt', '').strip()
    data['pembina_dewan']['mpkt'] = [x.strip() for x in mpkt_raw.split('\n') if x.strip()]
    mk_raw = request.form.get('majelis_kehormatan', '').strip()
    data['pembina_dewan']['majelis_kehormatan'] = [x.strip() for x in mk_raw.split('\n') if x.strip()]

    if 'pengurus' not in data:
        data['pengurus'] = {}
    fields = [
        'ketua', 'waketum', 'advisor_lbh', 'direktur_lbh', 'koordinator_lbh2',
        'sekretaris1', 'sekretaris2', 'bendahara',
        'waketum1', 'waketum2', 'waketum3', 'waketum4', 'waketum5',
        'bidang1', 'bidang2', 'bidang3', 'bidang4', 'bidang5',
        'bidang6', 'bidang7', 'bidang8', 'bidang9', 'bidang10'
    ]
    for f in fields:
        data['pengurus'][f] = request.form.get(f, '').strip()
    data['pengurus']['anggota_lbh'] = ''

    save_data(data)
    flash('Struktur Organisasi (termasuk LBH Advisor & 2 Koordinator) berhasil diperbarui!', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/update-video', methods=['POST'])
def admin_update_video():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    judul = request.form.get('judul_video', 'Video Dokumentasi Kegiatan').strip()
    sumber = request.form.get('sumber_video', 'youtube').strip()
    raw_url = request.form.get('url_video', '').strip()

    tipe = 'youtube'
    final_url = raw_url

    if sumber == 'upload':
        file_vid = request.files.get('file_video')
        if file_vid and file_vid.filename != '':
            saved_vid = save_uploaded_asset(file_vid, 'videos', ALLOWED_VIDEO_EXT)
            if saved_vid:
                tipe = 'file'
                final_url = saved_vid
            else:
                flash('Format video tidak didukung. Gunakan MP4, WEBM, atau OGG.', 'error')
                return redirect(url_for('admin'))
        else:
            flash('Harap pilih file video (.mp4/.webm) untuk diunggah!', 'error')
            return redirect(url_for('admin'))
    elif sumber == 'drive':
        tipe = 'youtube'
        final_url = normalize_media_url(raw_url, 'drive', is_video=True)
    elif sumber == 'instagram':
        tipe = 'youtube'
        final_url = normalize_media_url(raw_url, 'instagram', is_video=True)
    else:
        if raw_url.lower().endswith(('.mp4', '.webm', '.ogg')):
            tipe = 'file'
            final_url = raw_url
        else:
            tipe = 'youtube'
            final_url = normalize_media_url(raw_url, 'lainnya', is_video=True)

    if not final_url:
        flash('Harap isi URL video sesuai sumber yang dipilih!', 'error')
        return redirect(url_for('admin'))

    data['video_dokumentasi'] = {
        'judul': judul,
        'tipe': tipe,
        'sumber': sumber,
        'url': final_url
    }
    save_data(data)
    flash('Video dokumentasi beranda berhasil diperbarui!', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/tambah-poster', methods=['POST'])
def admin_tambah_poster():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    if 'posters' not in data:
        data['posters'] = []

    judul = request.form.get('judul_poster', '').strip()
    ig_url = request.form.get('ig_url_poster', '').strip()

    gambar, sumber, auto_caption, err = resolve_image_input('file_poster', 'sumber_poster', 'url_poster', 'posters', 'ig_url_poster')
    if err:
        flash(err, 'error')
        return redirect(url_for('admin'))
    if not gambar:
        flash('Harap upload gambar poster atau tempelkan link gambar!', 'error')
        return redirect(url_for('admin'))

    if sumber == 'instagram' and not ig_url:
        ig_url = request.form.get('url_poster', '').strip()
    if not judul:
        judul = auto_caption or 'Poster Kegiatan Karang Taruna'

    data['posters'].append({
        'judul': judul,
        'gambar': gambar,
        'sumber': sumber,
        'ig_url': ig_url
    })
    save_data(data)
    flash('Poster slider beranda berhasil ditambahkan!', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/hapus-poster/<int:idx>', methods=['POST'])
def admin_hapus_poster(idx):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    posters = data.get('posters', [])
    if 0 <= idx < len(posters):
        posters.pop(idx)
        data['posters'] = posters
        save_data(data)
        flash('Poster slider dihapus.', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/tambah-berita', methods=['POST'])
def admin_tambah_berita():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    if 'berita' not in data:
        data['berita'] = []

    banner_judul = request.form.get('banner_judul', '').strip() or 'KEGIATAN KARANG TARUNA'
    judul = request.form.get('judul_berita', '').strip()
    tanggal = request.form.get('tanggal_berita', '').strip()
    bidang = request.form.get('bidang_berita', 'Umum').strip()
    ringkasan = request.form.get('ringkasan_berita', '').strip()
    isi_lengkap = request.form.get('isi_berita', '').strip()
    ig_url = request.form.get('ig_url_berita', '').strip()

    gambar, sumber, auto_caption, err = resolve_image_input('file_berita', 'sumber_berita', 'url_berita', 'berita', 'ig_url_berita')
    if err:
        flash(err, 'error')
        return redirect(url_for('admin'))
    if not gambar:
        gambar = '/static/logo.jpeg'

    if sumber == 'instagram' and not ig_url:
        ig_url = request.form.get('url_berita', '').strip()

    if not tanggal and auto_caption:
        m_tgl = re.search(r'\[\s*[^,\]]+,\s*(\d{1,2}\s+[A-Za-z]+\s+\d{4})\s*\]', auto_caption)
        if m_tgl:
            tanggal = m_tgl.group(1)
    if not tanggal:
        tanggal = datetime.now().strftime('%d %B %Y')

    if not judul:
        if auto_caption:
            first_line = auto_caption.splitlines()[0].strip()
            judul = re.sub(r'^\[[^\]]+\]\s*', '', first_line).strip()[:120]
        if not judul:
            judul = f"Kegiatan Karang Taruna ({tanggal})"

    if not ringkasan and auto_caption:
        ringkasan = auto_caption[:260]

    new_id = max([b.get('id', 0) for b in data['berita']], default=0) + 1
    data['berita'].insert(0, {
        'id': new_id,
        'banner_judul': banner_judul,
        'judul': judul,
        'tanggal': tanggal,
        'bidang': bidang,
        'ringkasan': ringkasan,
        'isi_lengkap': isi_lengkap or auto_caption or ringkasan,
        'gambar': gambar,
        'sumber': sumber,
        'ig_url': ig_url,
        'tipe': 'foto'
    })
    save_data(data)
    flash('Berita kegiatan terbaru berhasil dipublikasikan!', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/hapus-berita/<int:berita_id>', methods=['POST'])
def admin_hapus_berita(berita_id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    data['berita'] = [b for b in data.get('berita', []) if b.get('id') != berita_id]
    save_data(data)
    flash('Berita berhasil dihapus.', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/tambah-galeri', methods=['POST'])
def admin_tambah_galeri():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    if 'galeri' not in data:
        data['galeri'] = []

    caption = request.form.get('caption_galeri', '').strip()
    tanggal = request.form.get('tanggal_galeri', datetime.now().strftime('%B %Y')).strip()
    ig_url = request.form.get('ig_url_galeri', '').strip()
    kategori_galeri = request.form.get('kategori_galeri', 'Dokumentasi Kegiatan').strip()

    gambar, sumber, auto_caption, err = resolve_image_input('file_galeri', 'sumber_galeri', 'url_galeri', 'galeri', 'ig_url_galeri')
    if err:
        flash(err, 'error')
        return redirect(url_for('admin'))
    if not gambar:
        flash('Harap upload foto galeri atau tempelkan link gambar!', 'error')
        return redirect(url_for('admin'))

    if sumber == 'instagram':
        if not ig_url:
            ig_url = request.form.get('url_galeri', '').strip()
        if not caption:
            caption = auto_caption or 'Dokumentasi Kegiatan Karang Taruna Kelurahan Harapan Jaya'
    elif not caption:
        caption = 'Dokumentasi Kegiatan Karang Taruna Kelurahan Harapan Jaya'

    data['galeri'].insert(0, {
        'gambar': gambar,
        'sumber': sumber,
        'kategori': kategori_galeri,
        'caption': caption,
        'tanggal': tanggal,
        'ig_url': ig_url
    })
    save_data(data)
    flash('Foto & caption berhasil ditambahkan ke Galeri!', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/hapus-galeri/<int:idx>', methods=['POST'])
def admin_hapus_galeri(idx):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    galeri_list = data.get('galeri', [])
    if 0 <= idx < len(galeri_list):
        galeri_list.pop(idx)
        data['galeri'] = galeri_list
        save_data(data)
        flash('Foto galeri dihapus.', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/update-proker-narasi', methods=['POST'])
def admin_update_proker_narasi():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    data['narasi_proker'] = request.form.get('narasi_proker', '').strip()
    data['poster_prioritas'] = {
        'judul': request.form.get('judul_prioritas', '').strip(),
        'subjudul': request.form.get('subjudul_prioritas', '').strip(),
        'keterangan': request.form.get('ket_prioritas', '').strip()
    }
    save_data(data)
    flash('Narasi Program Kerja & Poster Prioritas berhasil diperbarui!', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/tambah-proker', methods=['POST'])
def admin_tambah_proker():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    if 'program_kerja' not in data:
        data['program_kerja'] = []

    kode = request.form.get('kode', '').strip()
    judul = request.form.get('judul', '').strip()
    tugas = request.form.get('tugas', '').strip()
    koordinator = request.form.get('koordinator', '').strip()
    mitra = request.form.get('mitra', '').strip()
    kpi = [x.strip() for x in request.form.get('kpi', '').split('\n') if x.strip()]
    pendek = [x.strip() for x in request.form.get('jangka_pendek', '').split('\n') if x.strip()]
    menengah = [x.strip() for x in request.form.get('jangka_menengah', '').split('\n') if x.strip()]
    panjang = [x.strip() for x in request.form.get('jangka_panjang', '').split('\n') if x.strip()]

    data['program_kerja'].append({
        'kode': kode,
        'judul': judul,
        'tugas': tugas,
        'koordinator': koordinator,
        'kpi': kpi,
        'mitra': mitra,
        'jangka_pendek': pendek,
        'jangka_menengah': menengah,
        'jangka_panjang': panjang
    })
    save_data(data)
    flash(f'{kode} ({judul}) berhasil ditambahkan!', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/hapus-proker/<int:idx>', methods=['POST'])
def admin_hapus_proker(idx):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    pk = data.get('program_kerja', [])
    if 0 <= idx < len(pk):
        pk.pop(idx)
        data['program_kerja'] = pk
        save_data(data)
        flash('Item program kerja dihapus.', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/tambah-prestasi', methods=['POST'])
def admin_tambah_prestasi():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    if 'prestasi_list' not in data:
        data['prestasi_list'] = []

    data['prestasi_narasi'] = request.form.get('prestasi_narasi', data.get('prestasi_narasi', '')).strip()
    judul = request.form.get('judul_prestasi', '').strip()
    tahun = request.form.get('tahun_prestasi', '2026').strip()
    keterangan = request.form.get('ket_prestasi', '').strip()
    ig_url = request.form.get('ig_url_prestasi', '').strip()

    gambar, sumber, auto_caption, err = resolve_image_input('file_prestasi', 'sumber_prestasi', 'url_prestasi', 'prestasi', 'ig_url_prestasi')
    if err:
        flash(err, 'error')
        return redirect(url_for('admin'))
    if not gambar:
        gambar = '/static/logo.jpeg'

    if sumber == 'instagram' and not ig_url:
        ig_url = request.form.get('url_prestasi', '').strip()
    if not keterangan and auto_caption:
        keterangan = auto_caption

    if judul:
        data['prestasi_list'].insert(0, {
            'judul': judul,
            'tahun': tahun,
            'keterangan': keterangan,
            'gambar': gambar,
            'sumber': sumber,
            'ig_url': ig_url
        })
    save_data(data)
    flash('Data prestasi berhasil diperbarui!', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/hapus-prestasi/<int:idx>', methods=['POST'])
def admin_hapus_prestasi(idx):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    pr = data.get('prestasi_list', [])
    if 0 <= idx < len(pr):
        pr.pop(idx)
        data['prestasi_list'] = pr
        save_data(data)
        flash('Prestasi dihapus.', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/tambah-opini', methods=['POST'])
def admin_tambah_opini():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    if 'opini_list' not in data:
        data['opini_list'] = []

    kategori = request.form.get('kategori_opini', 'Opini Pemuda').strip()
    judul = request.form.get('judul_opini', '').strip()
    penulis = request.form.get('penulis_opini', 'Redaksi Karang Taruna').strip()
    tanggal = request.form.get('tanggal_opini', datetime.now().strftime('%d %B %Y')).strip()
    ringkasan = request.form.get('ringkasan_opini', '').strip()
    isi_lengkap = request.form.get('isi_opini', '').strip()
    ig_url = request.form.get('ig_url_opini', '').strip()

    gambar, sumber, auto_caption, err = resolve_image_input('file_opini', 'sumber_opini', 'url_opini', 'opini', 'ig_url_opini')
    if err:
        flash(err, 'error')
        return redirect(url_for('admin'))

    if sumber == 'instagram' and not ig_url:
        ig_url = request.form.get('url_opini', '').strip()
    if not isi_lengkap and auto_caption:
        isi_lengkap = auto_caption

    new_id = max([o.get('id', 0) for o in data['opini_list']], default=0) + 1
    data['opini_list'].insert(0, {
        'id': new_id,
        'kategori': kategori,
        'judul': judul,
        'penulis': penulis,
        'tanggal': tanggal,
        'ringkasan': ringkasan or isi_lengkap[:160],
        'isi_lengkap': isi_lengkap,
        'gambar': gambar or '',
        'sumber': sumber,
        'ig_url': ig_url
    })
    save_data(data)
    flash('Tulisan Opini / News Update berhasil diterbitkan!', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/hapus-opini/<int:opini_id>', methods=['POST'])
def admin_hapus_opini(opini_id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    data['opini_list'] = [o for o in data.get('opini_list', []) if o.get('id') != opini_id]
    save_data(data)
    flash('Opini berhasil dihapus.', 'success')
    return redirect(url_for('admin'))


def publish_komplain_to_opini(data, item_id):
    if 'opini_list' not in data:
        data['opini_list'] = []

    target = next((x for x in data.get('komplain_list', []) if x.get('id') == item_id), None)
    if not target:
        return False

    sudah_ada = any(o.get('source_komplain_id') == item_id for o in data['opini_list'])
    if not sudah_ada:
        new_opini_id = max([o.get('id', 0) for o in data['opini_list']], default=0) + 1
        penulis_label = target.get('nama_pelapor', 'Warga Harapan Jaya')
        if target.get('rw_wilayah'):
            penulis_label += f" ({target.get('rw_wilayah')})"

        file_url = target.get('file_url', '')
        gambar_opini = ''
        if file_url.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
            gambar_opini = file_url

        isi_teks = target.get('isi_komplain', '').strip()
        extracted_text = extract_document_text(file_url)
        if extracted_text:
            isi_teks = extracted_text if (not isi_teks or isi_teks == '.') else f"{isi_teks}\n\n{extracted_text}"

        judul_artikel = target.get('subjek', '').strip()
        if not judul_artikel or judul_artikel == '.':
            judul_artikel = target.get('file_nama') or f"Kiriman Warga - {penulis_label}"

        data['opini_list'].insert(0, {
            'id': new_opini_id,
            'source_komplain_id': item_id,
            'kategori': 'Opini Pemuda',
            'judul': judul_artikel,
            'penulis': penulis_label,
            'tanggal': datetime.now().strftime('%d %B %Y'),
            'ringkasan': isi_teks[:220] + ('...' if len(isi_teks) > 220 else ''),
            'isi_lengkap': isi_teks,
            'gambar': gambar_opini,
            'file_lampiran': file_url if not gambar_opini else '',
            'file_nama': target.get('file_nama', '')
        })

    target['status'] = 'Diterbitkan ke Opini'
    return True


@app.route('/admin/terbitkan-artikel/<int:item_id>', methods=['POST'])
def terbitkan_artikel(item_id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))

    data = load_data()
    if publish_komplain_to_opini(data, item_id):
        save_data(data)
        flash('Kiriman berhasil diterbitkan ke halaman publik Opini & News Update!', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/update-status-komplain/<int:item_id>', methods=['POST'])
def admin_update_status_komplain(item_id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    status_baru = request.form.get('status', 'Ditindaklanjuti').strip()

    if status_baru == 'Diterbitkan ke Opini':
        if publish_komplain_to_opini(data, item_id):
            save_data(data)
            flash('Kiriman berhasil diterbitkan ke halaman publik Opini & News Update!', 'success')
        return redirect(url_for('admin'))

    for k in data.get('komplain_list', []):
        if k.get('id') == item_id:
            k['status'] = status_baru
            break
    save_data(data)
    flash('Status kiriman warga diperbarui.', 'success')
    return redirect(url_for('admin'))


@app.route('/admin/hapus-komplain/<int:item_id>', methods=['POST'])
def admin_hapus_komplain(item_id):
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    data = load_data()
    data['komplain_list'] = [k for k in data.get('komplain_list', []) if k.get('id') != item_id]
    save_data(data)
    flash('Data kiriman warga dihapus.', 'success')
    return redirect(url_for('admin'))


if __name__ == '__main__':
    app.run(debug=True)
