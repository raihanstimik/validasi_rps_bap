"""
models.py — Advanced NLP Matcher & Logic
Senior Python Developer, System Architect & NLP Expert Edition
"""

import re
import difflib

# Compiled regex patterns
_RE_CLEAN1 = re.compile(r'[/,\-.]')
_RE_CLEAN2 = re.compile(r'[^\w\s]')

try:
    from database import fetch_all
    _DB_TERSEDIA = True
except ImportError:
    _DB_TERSEDIA = False
    def fetch_all(q, p=None): return []


# ─────────────────────────────────────────────
# 1. INDONESIAN RULE-BASED STEMMER
# ─────────────────────────────────────────────

class IndonesianStemmer:
    def __init__(self):
        self._cache = {}

    def stem(self, word: str) -> str:
        word = word.lower().strip()
        if word in self._cache:
            return self._cache[word]
        if len(word) <= 3:
            self._cache[word] = word
            return word

        # Step 1: Remove particle/inflection suffixes: -kah, -lah, -pun, -ku, -mu, -nya
        word = self._remove_inflection_suffixes(word)

        # Step 2: Remove derivational suffix: -kan, -an, -i
        word = self._remove_derivational_suffix(word)

        # Step 3: Remove derivational prefix: me-, pe-, di-, te-, be-, ke-, se-
        word = self._remove_derivational_prefix(word)

        self._cache[word] = word
        return word

    def _remove_inflection_suffixes(self, word: str) -> str:
        for suffix in ['kah', 'lah', 'pun', 'ku', 'mu', 'nya']:
            if word.endswith(suffix) and len(word) > len(suffix) + 2:
                return word[:-len(suffix)]
        return word

    def _remove_derivational_suffix(self, word: str) -> str:
        if word.endswith('kan') and len(word) > 5:
            return word[:-3]
        if word.endswith('an') and len(word) > 4:
            return word[:-2]
        if word.endswith('i') and len(word) > 4 and not word.endswith('si'):
            return word[:-1]
        return word

    def _remove_derivational_prefix(self, word: str) -> str:
        # di- / ke- / se-
        for prefix in ['di', 'ke', 'se']:
            if word.startswith(prefix) and len(word) > len(prefix) + 2:
                return word[len(prefix):]
        
        # Sastrawi-like prefixes
        if word.startswith('meng') and len(word) > 6:
            rest = word[4:]
            if rest and rest[0] in 'aeiou':
                return 'k' + rest
            return rest
        if word.startswith('meny') and len(word) > 5:
            rest = word[4:]
            if rest and rest[0] in 'aeiou':
                return 's' + rest
            return rest
        if word.startswith('men') and len(word) > 5:
            rest = word[3:]
            if rest and rest[0] in 'aeiou':
                return 't' + rest
            return rest
        if word.startswith('mem') and len(word) > 5:
            rest = word[3:]
            if rest and rest[0] in 'aeiou':
                return 'p' + rest
            return rest
        if word.startswith('me') and len(word) > 4:
            return word[2:]
            
        if word.startswith('peng') and len(word) > 6:
            rest = word[4:]
            if rest and rest[0] in 'aeiou':
                return 'k' + rest
            return rest
        if word.startswith('peny') and len(word) > 5:
            rest = word[4:]
            if rest and rest[0] in 'aeiou':
                return 's' + rest
            return rest
        if word.startswith('pen') and len(word) > 5:
            rest = word[3:]
            if rest and rest[0] in 'aeiou':
                return 't' + rest
            return rest
        if word.startswith('pem') and len(word) > 5:
            rest = word[3:]
            if rest and rest[0] in 'aeiou':
                return 'p' + rest
            return rest
        if word.startswith('pe') and len(word) > 4:
            return word[2:]
            
        if word.startswith('ter') and len(word) > 5:
            return word[3:]
        if word.startswith('te') and len(word) > 4:
            return word[2:]
            
        if word.startswith('ber') and len(word) > 5:
            return word[3:]
        if word.startswith('be') and len(word) > 4:
            return word[2:]
            
        return word


stemmer = IndonesianStemmer()


# ─────────────────────────────────────────────
# 2. IT SYNONYM DICTIONARY
# ─────────────────────────────────────────────

IT_SYNONYMS = {
    'percabangan': ['if', 'else', 'switch', 'kondisional'],
    'perulangan': ['loop', 'for', 'while', 'do-while', 'iterasi'],
    'array': ['larik', 'vektor', 'list', 'indeks'],
    'variable': ['variabel', 'peubah'],
    'fungsi': ['function', 'method', 'prosedur', 'subrutin'],
    'kelas': ['class', 'objek', 'object'],
    'pewarisan': ['inheritance', 'turunan'],
    'enkapsulasi': ['encapsulation', 'modifier', 'private', 'public', 'protected'],
    'pemrograman': ['program', 'coding', 'developer']
}

SYNONYM_MAP = {}
for canonical, variants in IT_SYNONYMS.items():
    SYNONYM_MAP[canonical] = canonical
    for variant in variants:
        SYNONYM_MAP[variant] = canonical


# ─────────────────────────────────────────────
# 3. TEXT PREPROCESSING PIPELINE
# ─────────────────────────────────────────────

def preprocess_and_stem(text: str) -> str:
    if not text:
        return ""
    text = text.lower()
    text = _RE_CLEAN1.sub(' ', text)
    text = _RE_CLEAN2.sub(' ', text)
    words = text.split()
    processed = []
    for w in words:
        if w.isdigit():
            processed.append(w)
            continue
        stemmed = stemmer.stem(w)
        canonical = SYNONYM_MAP.get(stemmed, stemmed)
        processed.append(canonical)
    return " ".join(processed)


# ─────────────────────────────────────────────
# 4. FUZZY MATCHING ENGINE (Cached)
# ─────────────────────────────────────────────

_FUZZY_CACHE = {}

def word_similarity(w1: str, w2: str) -> float:
    if w1 == w2:
        return 1.0
    sm = difflib.SequenceMatcher(None, w1, w2)
    return sm.ratio()


def calculate_fuzzy_jaccard(set_a: set, set_b: set, word_threshold: float = 0.85) -> float:
    """
    Computes Jaccard Similarity with Fuzzy matching of individual words (Levenshtein/difflib ratio).
    Results are cached for repeated calls with identical inputs.
    """
    key = (frozenset(set_a), frozenset(set_b), word_threshold)
    cached = _FUZZY_CACHE.get(key)
    if cached is not None:
        return cached

    if not set_a and not set_b:
        result = 1.0
    elif not set_a or not set_b:
        result = 0.0
    else:
        intersection_count = 0
        matched_b = set()
        for wa in set_a:
            best_sim = 0.0
            best_wb = None
            for wb in set_b:
                if wb in matched_b:
                    continue
                sim = word_similarity(wa, wb)
                if sim > best_sim:
                    best_sim = sim
                    best_wb = wb
            if best_sim >= word_threshold:
                intersection_count += 1
                if best_wb:
                    matched_b.add(best_wb)
        union_count = len(set_a) + len(set_b) - intersection_count
        result = intersection_count / union_count if union_count else 0.0

    _FUZZY_CACHE[key] = result
    return result


# ─────────────────────────────────────────────
# 5. CORE VALIDATION ENGINE (With Manual Override Support)
# ─────────────────────────────────────────────

def validate(threshold: float = 0.3) -> tuple[list[dict], float]:
    """
    Advanced cross-session validation engine using fuzzy Jaccard matching on preprocessed data.
    """
    # 1. Load data from DB
    rps_rows = fetch_all("SELECT pertemuan, pokok_raw, materi_raw, pokok_processed, materi_processed FROM rps ORDER BY pertemuan")
    bap_rows = fetch_all("SELECT pertemuan, tanggal, pokok_raw, materi_raw, pokok_processed, materi_processed FROM bap ORDER BY pertemuan")
    override_rows = fetch_all("SELECT pertemuan, status_override, keterangan_override FROM validasi_overrides")
    
    overrides = {o["pertemuan"]: o for o in override_rows}
    
    if not rps_rows:
        return [], 0.0
        
    bap_lookup = {}
    for b in bap_rows:
        bap_lookup[b["pertemuan"]] = {
            "tanggal"          : str(b.get("tanggal", "")),
            "pokok_raw"        : b.get("pokok_raw", ""),
            "materi_raw"       : b.get("materi_raw", ""),
            "materi_words"     : set(b.get("materi_processed", "").split()),
        }
        
    hasil = []
    
    for rps in rps_rows:
        no_sesi = rps["pertemuan"]
        pokok_rps = rps.get("pokok_raw", "")
        materi_rps = rps.get("materi_raw", "")
        set_rps = set(rps.get("materi_processed", "").split())
        
        entry = {
            "no_sesi"   : no_sesi,
            "tanggal"   : "—",
            "pokok_rps" : pokok_rps,
            "materi_rps": materi_rps,
            "pokok_bap" : "—",
            "materi_bap": "—",
            "status"    : "Tidak Sesuai",
            "keterangan": "Materi tidak ditemukan di BAP manapun.",
            "score"     : 0.0,
            "pert"      : no_sesi,
            "tgl"       : "—",
            "rps_pokok" : pokok_rps,
            "rps_materi": materi_rps,
            "bap_pokok" : "—",
            "bap_materi": "—",
        }
        
        matched = False
        
        # Step A: Check same session
        if no_sesi in bap_lookup:
            bap_same = bap_lookup[no_sesi]
            score = calculate_fuzzy_jaccard(set_rps, bap_same["materi_words"])
            if score >= threshold:
                _isi_entry_sesuai(entry, bap_same, no_sesi, score, same_session=True)
                matched = True
                
        # Step B: Cross-Session Scanning
        if not matched:
            best_score = 0.0
            best_sesi = None
            best_bap = None
            for sesi_bap, bap_data in bap_lookup.items():
                if sesi_bap == no_sesi:
                    continue
                score = calculate_fuzzy_jaccard(set_rps, bap_data["materi_words"])
                if score > best_score:
                    best_score = score
                    best_sesi = sesi_bap
                    best_bap = bap_data
            if best_score >= threshold and best_sesi is not None:
                _isi_entry_sesuai(entry, best_bap, best_sesi, best_score, same_session=False)
                matched = True
                
        # Step C: Fallback fields if no match
        if not matched and no_sesi in bap_lookup:
            bap_same = bap_lookup[no_sesi]
            entry.update({
                "tanggal"   : bap_same["tanggal"],
                "pokok_bap" : bap_same["pokok_raw"],
                "materi_bap": bap_same["materi_raw"],
                "tgl"       : bap_same["tanggal"],
                "bap_pokok" : bap_same["pokok_raw"],
                "bap_materi": bap_same["materi_raw"],
            })
            
        # Step D: Apply Manual Override (Human-in-the-loop)
        if no_sesi in overrides:
            ovr = overrides[no_sesi]
            entry["status"] = ovr["status_override"]
            entry["keterangan"] = ovr["keterangan_override"]
            if no_sesi in bap_lookup:
                bap_same = bap_lookup[no_sesi]
                entry.update({
                    "tanggal"   : bap_same["tanggal"],
                    "pokok_bap" : bap_same["pokok_raw"],
                    "materi_bap": bap_same["materi_raw"],
                    "tgl"       : bap_same["tanggal"],
                    "bap_pokok" : bap_same["pokok_raw"],
                    "bap_materi": bap_same["materi_raw"],
                })
                
        hasil.append(entry)
        
    persen = calculate_compliance(hasil)
    return hasil, persen


def _isi_entry_sesuai(entry: dict, bap: dict, sesi_match: int, score: float, same_session: bool):
    tanggal = bap["tanggal"]
    pokok_bap = bap["pokok_raw"]
    materi_bap = bap["materi_raw"]
    
    if same_session:
        keterangan = f"Valid! Sesuai pada Sesi {sesi_match} (Match: {int(score*100)}%)."
    else:
        keterangan = f"Valid! Bergeser ke Sesi {sesi_match} (Match: {int(score*100)}%)."
        
    entry.update({
        "tanggal"   : tanggal,
        "pokok_bap" : pokok_bap,
        "materi_bap": materi_bap,
        "status"    : "Sesuai",
        "keterangan": keterangan,
        "tgl"       : tanggal,
        "bap_pokok" : pokok_bap,
        "bap_materi": materi_bap,
        "score"     : round(score, 4),
    })


def calculate_compliance(hasil: list[dict]) -> float:
    total = len(hasil)
    if total == 0:
        return 0.0
    sesuai = sum(1 for r in hasil if r.get("status") == "Sesuai")
    return round((sesuai / total) * 100, 2)


# ─────────────────────────────────────────────
# 6. ALL-PAIRS SIMILARITY MATRIX (Heatmap)
# ─────────────────────────────────────────────

def compute_all_pairs():
    matrix = []
    rps_labels = []
    bap_labels = []
    rps_rows = fetch_all("SELECT pertemuan, materi_processed, pokok_raw, materi_raw FROM rps ORDER BY pertemuan")
    bap_rows = fetch_all("SELECT pertemuan, materi_processed, pokok_raw, materi_raw, tanggal FROM bap ORDER BY pertemuan")
    if not rps_rows or not bap_rows:
        return matrix, rps_labels, bap_labels
    rps_labels = [r["pertemuan"] for r in rps_rows]
    bap_labels = [b["pertemuan"] for b in bap_rows]
    for rps in rps_rows:
        set_rps = set(rps.get("materi_processed", "").split())
        row = []
        for bap in bap_rows:
            set_bap = set(bap.get("materi_processed", "").split())
            row.append(calculate_fuzzy_jaccard(set_rps, set_bap))
        matrix.append(row)
    return matrix, rps_labels, bap_labels


def recommend_threshold_from_pairs(matrix):
    if not matrix:
        return 0.30
    all_scores = []
    for row in matrix:
        all_scores.extend(row)
    all_scores = [s for s in all_scores if 0 < s < 1]
    if not all_scores:
        return 0.30
    all_scores.sort()
    median = all_scores[len(all_scores) // 2]
    recommended = round(median * 20) / 20
    return max(0.05, min(1.0, recommended))


if __name__ == "__main__":
    test_rps = "Pengantar pemrograman berorientasi objek: kelas, objek, dan method"
    test_bap = "pemrogram objek: kelas dan variabel"
    
    words_rps = set(preprocess_and_stem(test_rps).split())
    words_bap = set(preprocess_and_stem(test_bap).split())
    
    print(f"RPS processed: {words_rps}")
    print(f"BAP processed: {words_bap}")
    
    score = calculate_fuzzy_jaccard(words_rps, words_bap)
    print(f"Fuzzy Jaccard Similarity Score: {score:.2f}")
