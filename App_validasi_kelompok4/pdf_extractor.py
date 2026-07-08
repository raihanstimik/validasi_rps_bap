# pdf_extractor.py
# Anggota 4: PDF Data Extractor
# Tugas: Mengurus penyerapan berkas dokumen luar berbentuk PDF (RPS maupun BAP)
#        menggunakan library PyPDF2 / pdfplumber, lalu menyimpan hasil parsing ke database.

import re
import datetime

_RE_SANITASI = re.compile(r'[^\n\x20-\x7E\xA0-\xFF\u0100-\uFFFF]')

def _sanitasi_text(txt):
    if not isinstance(txt, str):
        return str(txt) if txt is not None else ""
    txt = txt.replace("\ufffd", "").replace("\u0000", "")
    txt = _RE_SANITASI.sub('', txt)
    return txt.strip()

try:
    import pdfplumber
    _PDF_ENGINE = "pdfplumber"
except ImportError:
    pdfplumber = None
    _PDF_ENGINE = None

try:
    import PyPDF2
    if _PDF_ENGINE is None:
        _PDF_ENGINE = "PyPDF2"
except ImportError:
    PyPDF2 = None

try:
    from database import execute_query, execute_many
except ImportError:
    def execute_query(query, params=None):
        print("[WARN] database.execute_query tidak ditemukan. Query tidak dieksekusi.")
        print("Query  :", query)
        print("Params :", params)
        return False
    def execute_many(query, params_list):
        return False

try:
    from models import preprocess_and_stem
except ImportError:
    def preprocess_and_stem(t):
        return t


# ---------------------------------------------------------------------------
# UTILITAS UMUM
# ---------------------------------------------------------------------------

_PDF_TEXT_CACHE = {}
_PDF_TABLE_CACHE = {}

def _read_pdf_text(file_path):
    if file_path in _PDF_TEXT_CACHE:
        return _PDF_TEXT_CACHE[file_path]
    full_text = ""
    if pdfplumber is not None:
        try:
            with pdfplumber.open(file_path) as pdf:
                pages_text = []
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        pages_text.append(text)
                full_text = "\n".join(pages_text)
        except Exception as e:
            print(f"[ERROR] Gagal membaca PDF dengan pdfplumber: {e}")
            full_text = ""
    if not full_text and PyPDF2 is not None:
        try:
            with open(file_path, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                pages_text = []
                for page in reader.pages:
                    text = page.extract_text()
                    if text:
                        pages_text.append(text)
                full_text = "\n".join(pages_text)
        except Exception as e:
            print(f"[ERROR] Gagal membaca PDF dengan PyPDF2: {e}")
            full_text = ""
    if not full_text:
        raise RuntimeError(
            "Tidak dapat membaca isi PDF. Pastikan PyPDF2 atau pdfplumber "
            "telah terinstal dan file PDF tidak rusak / tidak terenkripsi."
        )
    _PDF_TEXT_CACHE[file_path] = full_text
    return full_text


def _normalize_date(raw_date):
    raw_date = raw_date.strip()
    bulan_map = {
        "januari": "01", "februari": "02", "maret": "03", "april": "04",
        "mei": "05", "juni": "06", "juli": "07", "agustus": "08",
        "september": "09", "oktober": "10", "november": "11", "desember": "12",
    }
    match = re.match(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", raw_date)
    if match:
        day, bulan_text, year = match.groups()
        bulan_num = bulan_map.get(bulan_text.lower())
        if bulan_num:
            return f"{year}-{bulan_num}-{day.zfill(2)}"
    match = re.match(r"(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})", raw_date)
    if match:
        day, month, year = match.groups()
        return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
    match = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", raw_date)
    if match:
        year, month, day = match.groups()
        return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
    return None


# ---------------------------------------------------------------------------
# EKSTRAKSI TABEL — pdfplumber table extraction
# ---------------------------------------------------------------------------

def _get_tables(file_path):
    if file_path in _PDF_TABLE_CACHE:
        return _PDF_TABLE_CACHE[file_path]
    if pdfplumber is None:
        return []
    try:
        with pdfplumber.open(file_path) as pdf:
            all_tables = []
            for page in pdf.pages:
                tables = page.extract_tables()
                if tables:
                    all_tables.extend(tables)
        _PDF_TABLE_CACHE[file_path] = all_tables
        return all_tables
    except Exception as e:
        print(f"[ERROR] Gagal ekstrak tabel dari PDF: {e}")
        return []


def _find_header_row(table, keywords):
    """Cari baris header: minimal 2 non-kosong + salah satu keyword cocok."""
    for ri, row in enumerate(table):
        if not row:
            continue
        cells = [str(c).lower().strip() if c else "" for c in row]
        non_empty = sum(1 for c in cells if c)
        if non_empty < 2:
            continue
        if any(any(kw in c for c in cells) for kw in keywords):
            return ri, cells
    return None, None

def _resolve_col_from_header(header_cells, keywords, fallback_order):
    """Cari indeks kolom yang header-nya mengandung salah satu keyword."""
    for i, h in enumerate(header_cells):
        if any(kw in h for kw in keywords):
            return i
    return fallback_order[0] if fallback_order else 0

def _find_data_start(table, min_row, sesi_col):
    """Cari baris pertama data (kolom sesi berisi angka)."""
    for ri in range(min_row, len(table)):
        row = table[ri]
        if not row or sesi_col >= len(row):
            continue
        txt = str(row[sesi_col]).strip() if row[sesi_col] else ""
        if txt.replace(".", "").replace(",", "").isdigit():
            return ri
    return None

def _get_cell(row, col):
    if not row or col >= len(row):
        return ""
    return "\n".join(str(row[col]).split("\n") if row[col] else []).strip()

def _parse_rps_from_tables(tables):
    KEYWORDS = (["sesi", "pertemuan"], ["sub", "cp", "pokok", "bahasan"], ["materi", "pembelajaran", "pustaka", "bahan"])
    all_results = []
    for table in tables:
        if not table or len(table) < 2:
            continue
        hr, header = _find_header_row(table, [KEYWORDS[0][0]])
        if hr is None:
            continue
        has_konten = any(any(kw in h for kw in KEYWORDS[1] + KEYWORDS[2]) for h in header)
        if not has_konten:
            continue
        sesi_col = _resolve_col_from_header(header, KEYWORDS[0], [0])
        pokok_col_header = _resolve_col_from_header(header, KEYWORDS[1], [1])
        materi_col_header = _resolve_col_from_header(header, KEYWORDS[2], [2])
        skip = hr + 1
        data_start = _find_data_start(table, skip, sesi_col)
        if data_start is None:
            continue
        pokok_col = pokok_col_header
        sample = table[data_start]
        if pokok_col < len(sample) and not _get_cell(sample, pokok_col):
            for ci in range(pokok_col - 1, sesi_col, -1):
                if _get_cell(sample, ci):
                    pokok_col = ci
                    break
        for ri in range(data_start, len(table)):
            row = table[ri]
            if not row:
                continue
            sesi_text = str(row[sesi_col]).strip() if sesi_col < len(row) and row[sesi_col] else ""
            if not sesi_text:
                continue
            sesi_clean = sesi_text.replace(".", "").strip()
            if not sesi_clean.isdigit():
                continue
            pertemuan = int(sesi_clean)
            pokok = _get_cell(row, pokok_col)
            materi = _get_cell(row, materi_col_header)
            if not materi and pokok_col_header != materi_col_header:
                for ci in range(len(row) - 1, pokok_col, -1):
                    if _get_cell(row, ci):
                        materi = _get_cell(row, ci)
                        break
            if pokok or materi:
                all_results.append((pertemuan, pokok, materi))
    return all_results


def _parse_bap_from_tables(tables):
    KEYWORDS_SESI = ["pertemuan", "sesi"]
    KEYWORDS_TGL  = ["tanggal", "tgl"]
    KEYWORDS_POKOK = ["sub", "cp", "pokok", "bahasan"]
    KEYWORDS_MATERI = ["materi", "pembelajaran", "pustaka", "bahan"]
    all_results = []
    for table in tables:
        if not table or len(table) < 2:
            continue
        hr, header = _find_header_row(table, KEYWORDS_SESI)
        if hr is None:
            continue
        has_tgl = any(any(kw in h for kw in KEYWORDS_TGL) for h in header)
        has_konten = any(any(kw in h for kw in KEYWORDS_POKOK + KEYWORDS_MATERI) for h in header)
        if not (has_tgl and has_konten):
            continue
        sesi_col = _resolve_col_from_header(header, KEYWORDS_SESI, [0])
        tgl_col  = _resolve_col_from_header(header, KEYWORDS_TGL, [1])
        pokok_col_header = _resolve_col_from_header(header, KEYWORDS_POKOK, [2])
        materi_col_header = _resolve_col_from_header(header, KEYWORDS_MATERI, [3])
        skip = hr + 1
        data_start = _find_data_start(table, skip, sesi_col)
        if data_start is None:
            continue
        pokok_col = pokok_col_header
        sample = table[data_start]
        if pokok_col < len(sample) and not _get_cell(sample, pokok_col):
            for ci in range(pokok_col - 1, max(sesi_col, tgl_col), -1):
                if _get_cell(sample, ci):
                    pokok_col = ci
                    break
        for ri in range(data_start, len(table)):
            row = table[ri]
            if not row:
                continue
            sesi_text = str(row[sesi_col]).strip() if sesi_col < len(row) and row[sesi_col] else ""
            if not sesi_text:
                continue
            sesi_clean = sesi_text.replace(".", "").strip()
            if not sesi_clean.isdigit():
                continue
            pertemuan = int(sesi_clean)
            tanggal_raw = str(row[tgl_col]).strip() if tgl_col < len(row) and row[tgl_col] else ""
            tanggal = _normalize_date(tanggal_raw) if tanggal_raw else None
            pokok = _get_cell(row, pokok_col)
            materi = _get_cell(row, materi_col_header)
            if not materi and pokok_col_header != materi_col_header:
                for ci in range(len(row) - 1, max(pokok_col, tgl_col), -1):
                    if _get_cell(row, ci):
                        materi = _get_cell(row, ci)
                        break
            if pokok or materi or tanggal:
                all_results.append((pertemuan, tanggal, pokok, materi))
    return all_results


def _save_rps_to_db(sessions):
    if not sessions:
        return 0
    params = []
    for pertemuan, pokok, materi in sessions:
        pokok_s = _sanitasi_text(pokok)
        materi_s = _sanitasi_text(materi)
        params.append((pertemuan, pokok_s, materi_s, preprocess_and_stem(pokok_s), preprocess_and_stem(materi_s)))
    query = """
        INSERT INTO rps (pertemuan, pokok_raw, materi_raw, pokok_processed, materi_processed)
        VALUES (%s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            pokok_raw = VALUES(pokok_raw),
            materi_raw = VALUES(materi_raw),
            pokok_processed = VALUES(pokok_processed),
            materi_processed = VALUES(materi_processed)
    """
    return len(params) if execute_many(query, params) else 0


def _save_bap_to_db(sessions):
    if not sessions:
        return 0
    params = []
    today = datetime.date.today().strftime("%Y-%m-%d")
    for pertemuan, tanggal, pokok, materi in sessions:
        if not tanggal:
            tanggal = today
        pokok_s = _sanitasi_text(pokok)
        materi_s = _sanitasi_text(materi)
        params.append((pertemuan, tanggal, pokok_s, materi_s, preprocess_and_stem(pokok_s), preprocess_and_stem(materi_s)))
    query = """
        INSERT INTO bap (pertemuan, tanggal, pokok_raw, materi_raw, pokok_processed, materi_processed)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            tanggal = VALUES(tanggal),
            pokok_raw = VALUES(pokok_raw),
            materi_raw = VALUES(materi_raw),
            pokok_processed = VALUES(pokok_processed),
            materi_processed = VALUES(materi_processed)
    """
    return len(params) if execute_many(query, params) else 0


# ---------------------------------------------------------------------------
# PARSING LABEL-BASED (fallback untuk PDF dengan label eksplisit)
# ---------------------------------------------------------------------------

def _parse_rps_label_based(text):
    session_pattern = re.compile(
        r"(?:Pertemuan|Sesi)\s*(?:ke[- ]?)?(\d+)\s*[:\-]?",
        re.IGNORECASE
    )
    matches = list(session_pattern.finditer(text))
    if not matches:
        return []
    results = []
    for i, match in enumerate(matches):
        pertemuan = int(match.group(1))
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        block = text[start:end]
        pokok_pat = re.compile(
            r"(?:Pokok\s*Bahasan|Sub[- ]?CP[- ]?MK|CP[- ]?MK)\s*[:\-]\s*(.+)",
            re.IGNORECASE
        )
        pokok_match = pokok_pat.search(block)
        pokok_bahasan = pokok_match.group(1).splitlines()[0].strip() if pokok_match else ""
        materi_pat = re.compile(
            r"(?:Materi(?:\s*(?:RPS|Ajar|Pembelajaran(?:\s*[\(\[]Pustaka[\)\]])?)?)|Bahan\s*Ajar|Deskripsi\s*Materi)\s*[:\-]\s*(.+)",
            re.IGNORECASE | re.DOTALL
        )
        materi_match = materi_pat.search(block)
        materi_rps = materi_match.group(1).strip() if materi_match else ""
        materi_rps = re.sub(r"\n{2,}", "\n", materi_rps).strip()
        if pokok_bahasan or materi_rps:
            results.append((pertemuan, pokok_bahasan, materi_rps))
    return results


def _parse_bap_label_based(text):
    session_pattern = re.compile(
        r"(?:Pertemuan|Sesi)\s*(?:ke[- ]?)?(\d+)\s*[:\-]?",
        re.IGNORECASE
    )
    matches = list(session_pattern.finditer(text))
    if not matches:
        return []
    results = []
    for i, match in enumerate(matches):
        pertemuan = int(match.group(1))
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        block = text[start:end]
        tanggal_match = re.search(
            r"Tanggal\s*[:\-]\s*([0-9A-Za-z/\-\s]+)", block, re.IGNORECASE
        )
        tanggal_raw = tanggal_match.group(1).splitlines()[0].strip() if tanggal_match else ""
        tanggal = _normalize_date(tanggal_raw) if tanggal_raw else None
        pokok_pat = re.compile(
            r"(?:Pokok\s*Bahasan|Sub[- ]?CP[- ]?MK|CP[- ]?MK)\s*[:\-]\s*(.+)",
            re.IGNORECASE
        )
        pokok_match = pokok_pat.search(block)
        pokok_bahasan_bap = pokok_match.group(1).splitlines()[0].strip() if pokok_match else ""
        materi_pat = re.compile(
            r"(?:Materi(?:\s*(?:BAP|Ajar|Pembelajaran(?:\s*[\(\[]Pustaka[\)\]])?)?)|Bahan\s*Ajar|Deskripsi\s*Materi)\s*[:\-]\s*(.+)",
            re.IGNORECASE | re.DOTALL
        )
        materi_match = materi_pat.search(block)
        materi = materi_match.group(1).strip() if materi_match else ""
        materi = re.sub(r"\n{2,}", "\n", materi).strip()
        if pokok_bahasan_bap or materi or tanggal:
            results.append((pertemuan, tanggal, pokok_bahasan_bap, materi))
    return results


# ---------------------------------------------------------------------------
# FUNGSI 1: extract_rps_to_db
# ---------------------------------------------------------------------------

def extract_rps_to_db(file_path):
    tables = _get_tables(file_path)
    if tables:
        sessions = _parse_rps_from_tables(tables)
        if sessions:
            inserted = _save_rps_to_db(sessions)
            print(f"[INFO] extract_rps_to_db (table): {inserted} sesi RPS dari '{file_path}'.")
            return inserted
    try:
        text = _read_pdf_text(file_path)
    except RuntimeError as e:
        print(f"[ERROR] {e}")
        print(f"[WARN] Tidak ditemukan data RPS di '{file_path}'.")
        return 0
    sessions = _parse_rps_label_based(text)
    if sessions:
        inserted = _save_rps_to_db(sessions)
        print(f"[INFO] extract_rps_to_db (label): {inserted} sesi RPS dari '{file_path}'.")
        return inserted
    print(f"[WARN] Tidak ditemukan data RPS di '{file_path}'.")
    return 0


# ---------------------------------------------------------------------------
# FUNGSI 2: extract_bap_to_db
# ---------------------------------------------------------------------------

def extract_bap_to_db(file_path):
    tables = _get_tables(file_path)
    if tables:
        sessions = _parse_bap_from_tables(tables)
        if sessions:
            inserted = _save_bap_to_db(sessions)
            print(f"[INFO] extract_bap_to_db (table): {inserted} sesi BAP dari '{file_path}'.")
            return inserted
    try:
        text = _read_pdf_text(file_path)
    except RuntimeError as e:
        print(f"[ERROR] {e}")
        print(f"[WARN] Tidak ditemukan data BAP di '{file_path}'.")
        return 0
    sessions = _parse_bap_label_based(text)
    if sessions:
        inserted = _save_bap_to_db(sessions)
        print(f"[INFO] extract_bap_to_db (label): {inserted} sesi BAP dari '{file_path}'.")
        return inserted
    print(f"[WARN] Tidak ditemukan data BAP di '{file_path}'.")
    return 0


# ---------------------------------------------------------------------------
# FUNGSI 3: extract_info_rps — ekstrak metadata RPS (nama MK, dosen)
# ---------------------------------------------------------------------------

def extract_info_rps(file_path):
    try:
        text = _read_pdf_text(file_path)
    except RuntimeError:
        return {"course_name": "", "lecturer_name": ""}

    course_name = ""
    match = re.search(r'(?:Mata\s*Kuliah|Nama\s*Mata\s*Kuliah)\s*[:\-]?\s*(.+?)(?:\n|\r)', text, re.IGNORECASE)
    if match:
        course_name = match.group(1).strip()

    lecturer_name = ""
    match = re.search(r'(?:Dosen\s*Pengampu|Dosen)\s*[:\-]?\s*(.+?)(?:\n|\r)', text, re.IGNORECASE)
    if match:
        lecturer_name = match.group(1).strip()

    return {
        "course_name": _sanitasi_text(course_name),
        "lecturer_name": _sanitasi_text(lecturer_name),
    }


# ---------------------------------------------------------------------------
# PENGUJIAN MANDIRI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print(f"PDF Extractor siap digunakan. Engine aktif: {_PDF_ENGINE or 'Tidak ada engine PDF terpasang'}")
