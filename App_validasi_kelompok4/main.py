import os
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import datetime

try:
    from tkcalendar import DateEntry
    _TKCAL_TERSEDIA = True
except ImportError:
    _TKCAL_TERSEDIA = False
    class DateEntry(tk.Entry):
        def __init__(self, *a, **kw):
            for k in ("date_pattern", "background", "foreground", "borderwidth"):
                kw.pop(k, None)
            super().__init__(*a, **kw)
            self.insert(0, datetime.date.today().strftime("%Y-%m-%d"))
        def get_date(self):
            try:
                return datetime.datetime.strptime(self.get(), "%Y-%m-%d").date()
            except ValueError:
                return datetime.date.today()
        def set_date(self, d):
            self.delete(0, "end")
            self.insert(0, d.strftime("%Y-%m-%d"))

try:
    from database import init_database, execute_query, execute_many, fetch_all, reset_all_data, close_connection, catat_aktivitas, fetch_aktivitas, hapus_aktivitas, get_connection
    _DB_TERSEDIA = True
except ImportError:
    _DB_TERSEDIA = False
    def init_database(): pass
    def execute_query(q, p=None): return True
    def execute_many(q, p=None): return True
    def fetch_all(q, p=None): return []
    def reset_all_data(): return True
    def close_connection(): pass
    def catat_aktivitas(a, d): return False
    def fetch_aktivitas(s=None): return []
    def hapus_aktivitas(): return False
    def get_connection(): return None

try:
    from models import validate, preprocess_and_stem, compute_all_pairs, recommend_threshold_from_pairs
    _MODELS_TERSEDIA = True
except ImportError:
    _MODELS_TERSEDIA = False
    def validate(t=0.3): return ([], 0.0)
    def preprocess_and_stem(t): return t
    def compute_all_pairs(): return [], [], []
    def recommend_threshold_from_pairs(m): return 0.30

try:
    from pdf_extractor import extract_rps_to_db, extract_bap_to_db, extract_info_rps
    _PDF_TERSEDIA = True
except ImportError:
    _PDF_TERSEDIA = False
    def extract_rps_to_db(file_path): return False
    def extract_bap_to_db(file_path): return False
    def extract_info_rps(file_path): return {"course_name": "", "lecturer_name": ""}

try:
    from report_generator import export_report
    _REPORT_TERSEDIA = True
except ImportError:
    _REPORT_TERSEDIA = False
    def export_report(file_path, results, persen, course_name="", lecturer_name=""): return False


WARNA = {
    "bg_utama"         : "#F3F4F6",
    "header_bg"        : "#1E3A8A",
    "header_fg"        : "#FFFFFF",
    "header_sub"       : "#93C5FD",
    "btn_hijau"        : "#16A34A",
    "btn_merah"        : "#DC2626",
    "btn_biru"         : "#2563EB",
    "btn_ungu"         : "#7C3AED",
    "btn_abu"          : "#475569",
    "btn_rst"          : "#374151",
    "btn_fg"           : "#FFFFFF",
    "btn_rst_fg"       : "#D1D5DB",
    "panel_bg"         : "#FFFFFF",
    "tabel_heading_bg" : "#1E3A8A",
    "tabel_heading_fg" : "#FFFFFF",
    "tabel_bg"         : "#FFFFFF",
    "baris_sesuai"     : "#DCFCE7",
    "baris_tidak"      : "#FEF9C3",
    "baris_hilang"     : "#FFE4E6",
    "log_bg"           : "#FFFBEB",
    "log_fg"           : "#1E3A8A",
    "log_sukses"       : "#15803D",
    "log_warn"         : "#B45309",
    "log_error"        : "#B91C1C",
    "db_online"        : "#16A34A",
    "db_offline"       : "#DC2626",
    "db_na"            : "#6B7280",
}

FONT = {
    "judul"  : ("Segoe UI", 15, "bold"),
    "sub"    : ("Segoe UI", 9),
    "label"  : ("Segoe UI", 9),
    "labelb" : ("Segoe UI", 9, "bold"),
    "tombol" : ("Segoe UI", 9, "bold"),
    "tabel"  : ("Segoe UI", 9),
    "log"    : ("Segoe UI", 9),
    "logb"   : ("Segoe UI", 9, "bold"),
}

KOLOM_TABEL = (
    "no_sesi", "tanggal",
    "pokok_rps", "materi_rps",
    "pokok_bap", "materi_bap",
    "status", "keterangan",
)
LABEL_KOLOM = {
    "no_sesi"   : "NO SESI",
    "tanggal"   : "TANGGAL",
    "pokok_rps" : "POKOK BAHASAN (RPS)",
    "materi_rps": "MATERI (RPS)",
    "pokok_bap" : "POKOK BAHASAN (BAP)",
    "materi_bap": "MATERI (BAP)",
    "status"    : "STATUS",
    "keterangan": "KETERANGAN",
}
LEBAR_KOLOM = {
    "no_sesi"   : 55,
    "tanggal"   : 95,
    "pokok_rps" : 220,
    "materi_rps": 240,
    "pokok_bap" : 220,
    "materi_bap": 240,
    "status"    : 115,
    "keterangan": 280,
}


def _darken(hex_color: str, factor: float = 0.82) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i+2], 16) for i in (0, 2, 4))
    return "#{:02X}{:02X}{:02X}".format(int(r*factor), int(g*factor), int(b*factor))

_DARKEN_CACHE = {}

def _darken_cached(hex_color: str, factor: float = 0.82) -> str:
    key = (hex_color, factor)
    if key not in _DARKEN_CACHE:
        _DARKEN_CACHE[key] = _darken(hex_color, factor)
    return _DARKEN_CACHE[key]

_LOG_PREFIX = {"info": "[INFO]", "sukses": "[OK  ]",
               "warn": "[WARN]", "error": "[ERR ]"}


class AplikasiValidasiRPS:

    def __init__(self, root: tk.Tk):
        self.root = root
        self._setup_window()

        self.hasil_validasi  = []
        self.persen_validasi = 0.0
        self._db_connected   = False
        self._validating     = False
        self.course_name     = ""
        self.lecturer_name   = ""
        self._all_results    = []
        self._search_after_id = None
        self._build_header()
        self._build_body()
        self._build_statusbar()

        self._inisialisasi_db()
        self.log("Aplikasi siap.", level="info")
        if not _TKCAL_TERSEDIA:
            self.log("tkcalendar tidak ditemukan — jalankan: pip install tkcalendar", level="warn")

    def _setup_window(self):
        self.root.title("Validasi Kesesuaian RPS vs BAP — PBO Python")
        self.root.geometry("1400x720")
        self.root.minsize(1000, 600)
        self.root.configure(bg=WARNA["bg_utama"])
        self.root.resizable(True, True)
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=0)
        self.root.rowconfigure(1, weight=1)
        self.root.rowconfigure(2, weight=0)
        self.root.protocol("WM_DELETE_WINDOW", self._tutup_aplikasi)

    def _tutup_aplikasi(self):
        if _DB_TERSEDIA and self._db_connected:
            self.log("Menutup aplikasi — menghapus semua data...", level="info")
            if reset_all_data():
                self.log("Semua data berhasil dihapus.", level="sukses")
            else:
                self.log("Gagal menghapus data.", level="warn")
            close_connection()
        self.root.destroy()

    def _build_header(self):
        frm = tk.Frame(self.root, bg=WARNA["header_bg"], pady=10)
        frm.grid(row=0, column=0, sticky="ew")
        frm.columnconfigure(0, weight=1)

        tk.Label(frm, text="🎓  Sistem Validasi Kesesuaian RPS vs BAP",
                 font=FONT["judul"], bg=WARNA["header_bg"], fg=WARNA["header_fg"],
                 anchor="w", padx=16).grid(row=0, column=0, sticky="w")

        tk.Label(frm, text="Praktikum Pemrograman Berorientasi Objek — Pengolahan Teks",
                 font=FONT["sub"], bg=WARNA["header_bg"], fg=WARNA["header_sub"],
                 anchor="w", padx=16).grid(row=1, column=0, sticky="w")

        db_frm = tk.Frame(frm, bg=WARNA["header_bg"])
        db_frm.grid(row=0, column=1, rowspan=2, sticky="e", padx=16)
        tk.Label(db_frm, text="Database MySQL", font=FONT["sub"],
                 bg=WARNA["header_bg"], fg=WARNA["header_sub"]).pack(anchor="e")
        self.lbl_db = tk.Label(db_frm, text="● Menghubungkan...",
                               font=("Segoe UI", 8, "bold"),
                               bg=WARNA["header_bg"], fg=WARNA["db_na"])
        self.lbl_db.pack(anchor="e")

    def _build_body(self):
        body = tk.Frame(self.root, bg=WARNA["bg_utama"])
        body.grid(row=1, column=0, sticky="nsew", padx=10, pady=8)
        body.columnconfigure(0, weight=0)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        self._build_left_panel(body)
        self._build_right_panel(body)

    def _build_left_panel(self, parent):
        frm = tk.LabelFrame(
            parent, text="  📝  Input Manual BAP  ",
            font=FONT["labelb"], bg=WARNA["panel_bg"], fg="#1E3A8A",
            relief="solid", bd=1, padx=12, pady=10,
        )
        frm.grid(row=0, column=0, sticky="ns", padx=(0, 8))
        frm.columnconfigure(0, weight=1)
        frm.columnconfigure(1, weight=1)

        # Info Mata Kuliah & Dosen dari RPS (bisa diedit)
        info_frm = tk.Frame(frm, bg=WARNA["panel_bg"])
        info_frm.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        tk.Label(info_frm, text="Mata Kuliah:", font=FONT["labelb"],
                 bg=WARNA["panel_bg"], fg="#1E3A8A").grid(row=0, column=0, sticky="w")
        self.entry_course = tk.Entry(info_frm, font=FONT["label"],
                                     bg="white", fg="#374151", relief="solid", bd=1)
        self.entry_course.grid(row=0, column=1, sticky="ew", padx=(4, 0))
        self.entry_course.insert(0, "—")
        self.entry_course.bind("<FocusOut>", lambda e: self._sync_metadata())
        tk.Label(info_frm, text="Dosen Pengampu:", font=FONT["labelb"],
                 bg=WARNA["panel_bg"], fg="#1E3A8A").grid(row=1, column=0, sticky="w")
        self.entry_lecturer = tk.Entry(info_frm, font=FONT["label"],
                                       bg="white", fg="#374151", relief="solid", bd=1)
        self.entry_lecturer.grid(row=1, column=1, sticky="ew", padx=(4, 0))
        self.entry_lecturer.insert(0, "—")
        self.entry_lecturer.bind("<FocusOut>", lambda e: self._sync_metadata())
        info_frm.columnconfigure(1, weight=1)

        tk.Label(frm, text="No. Sesi / Pertemuan", font=FONT["label"],
                 bg=WARNA["panel_bg"], anchor="w"
                 ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(0, 2))
        self.entry_sesi = tk.Entry(frm, font=FONT["label"], width=28, relief="solid", bd=1)
        self.entry_sesi.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(0, 10))

        tk.Label(frm, text="Tanggal Sesi Perkuliahan", font=FONT["label"],
                 bg=WARNA["panel_bg"], anchor="w"
                 ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(0, 2))
        self.entry_tanggal = DateEntry(
            frm, font=FONT["label"], width=26,
            date_pattern="yyyy-mm-dd",
            background="#1E3A8A", foreground="white", borderwidth=1,
        )
        self.entry_tanggal.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(0, 10))

        tk.Label(frm, text="Pokok Bahasan BAP", font=FONT["label"],
                 bg=WARNA["panel_bg"], anchor="w"
                 ).grid(row=6, column=0, columnspan=2, sticky="w", pady=(0, 2))
        self.entry_pokok = tk.Entry(frm, font=FONT["label"], width=28, relief="solid", bd=1)
        self.entry_pokok.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(0, 10))

        tk.Label(frm, text="Materi BAP", font=FONT["label"],
                 bg=WARNA["panel_bg"], anchor="w"
                 ).grid(row=8, column=0, columnspan=2, sticky="w", pady=(0, 2))
        self.text_materi = tk.Text(frm, font=FONT["label"], width=28, height=6,
                                   relief="solid", bd=1, wrap="word")
        self.text_materi.grid(row=9, column=0, columnspan=2, sticky="ew", pady=(0, 12))

        ttk.Separator(frm, orient="horizontal").grid(
            row=10, column=0, columnspan=2, sticky="ew", pady=(0, 10))

        self._btn_panel(frm, "➕  Tambahkan BAP", WARNA["btn_hijau"],
                        self._aksi_tambah_bap, row=11, col=0, px=(0, 3))
        self._btn_panel(frm, "🧹  Bersihkan Form", WARNA["btn_abu"],
                        self._aksi_bersihkan_form, row=11, col=1, px=(3, 0))

        ttk.Separator(frm, orient="horizontal").grid(
            row=12, column=0, columnspan=2, sticky="ew", pady=(10, 8))

        self._btn_panel(frm, "📄  Upload RPS (PDF)",   WARNA["btn_biru"],  self._aksi_load_rps,    row=13, col=0, px=(0, 5), py=(0, 10))
        self._btn_panel(frm, "📋  Upload BAP (PDF)", WARNA["btn_biru"],  self._aksi_upload_bap,  row=13, col=1, px=(5, 0), py=(0, 10))

        self._btn_full(frm, "🔍  Proses Validasi",   WARNA["btn_ungu"],  self._aksi_validasi,       row=14)
        self._btn_full(frm, "📥  Cetak Laporan PDF", WARNA["btn_merah"], self._aksi_cetak_laporan,  row=15)
        self._btn_full(frm, "💥  Reset Semua Data",  WARNA["btn_rst"],   self._aksi_reset_data,     row=16,
                       fg=WARNA["btn_rst_fg"], pady=(0, 0))

    def _btn_full(self, parent, teks, warna, callback, row, fg=None, pady=(0, 4)):
        """Tombol full-width (columnspan=2)."""
        b = tk.Button(
            parent, text=teks, font=FONT["tombol"],
            bg=warna, fg=fg or WARNA["btn_fg"],
            activebackground=_darken_cached(warna), activeforeground=fg or WARNA["btn_fg"],
            relief="flat", cursor="hand2", bd=0, padx=10, pady=7, command=callback,
        )
        b.grid(row=row, column=0, columnspan=2, sticky="ew", pady=pady)
        b.bind("<Enter>", lambda e: b.configure(bg=_darken_cached(warna)))
        b.bind("<Leave>", lambda e: b.configure(bg=warna))
        return b

    def _btn_panel(self, parent, teks, warna, callback, row, col, px=(0, 0), py=(0, 4)):
        """Tombol setengah lebar (1 kolom)."""
        b = tk.Button(
            parent, text=teks, font=FONT["tombol"],
            bg=warna, fg=WARNA["btn_fg"],
            activebackground=_darken_cached(warna), activeforeground=WARNA["btn_fg"],
            relief="flat", cursor="hand2", bd=0, padx=6, pady=7, command=callback,
        )
        b.grid(row=row, column=col, sticky="ew", padx=px, pady=py)
        b.bind("<Enter>", lambda e: b.configure(bg=_darken_cached(warna)))
        b.bind("<Leave>", lambda e: b.configure(bg=warna))
        return b

    def _build_right_panel(self, parent):
        frm = tk.Frame(parent, bg=WARNA["bg_utama"])
        frm.grid(row=0, column=1, sticky="nsew")
        frm.columnconfigure(0, weight=1)
        frm.rowconfigure(0, weight=3)
        frm.rowconfigure(1, weight=1)
        self._build_tabel(frm)
        self._build_log(frm)

    def _build_tabel(self, parent):
        wrap = tk.Frame(parent, bg=WARNA["bg_utama"])
        wrap.grid(row=0, column=0, sticky="nsew", pady=(0, 6))
        wrap.columnconfigure(0, weight=1)
        wrap.rowconfigure(3, weight=1)

        hdr_tabel = tk.Frame(wrap, bg=WARNA["bg_utama"])
        hdr_tabel.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        hdr_tabel.columnconfigure(0, weight=1)
        tk.Label(hdr_tabel, text="📊  Matriks Hasil Validasi", font=FONT["labelb"],
                 bg=WARNA["bg_utama"], fg="#374151", anchor="w"
                 ).grid(row=0, column=0, sticky="w")
        btn_frm = tk.Frame(hdr_tabel, bg=WARNA["bg_utama"])
        btn_frm.grid(row=0, column=1, sticky="e")
        self._refresh_btn = tk.Button(
            btn_frm, text="🔄 Refresh", font=("Segoe UI", 8, "bold"),
            bg="#E0E7FF", fg="#3730A3", relief="flat", cursor="hand2",
            padx=8, command=self._aksi_refresh
        )
        self._refresh_btn.pack(side="right", padx=(4, 0))
        tk.Button(btn_frm, text="🔍 Preview Full", font=("Segoe UI", 8, "bold"),
                  bg="#E0E7FF", fg="#3730A3", relief="flat", cursor="hand2",
                  padx=8, command=self._preview_full_tabel
                  ).pack(side="right", padx=(4, 0))
        tk.Button(btn_frm, text="📐 Rapihkan Tabel", font=("Segoe UI", 8, "bold"),
                  bg="#D1FAE5", fg="#065F46", relief="flat", cursor="hand2",
                  padx=8, command=self._sesuaikan_lebar_kolom
                  ).pack(side="right")

        # Search bar tabel
        srch_frm = tk.Frame(wrap, bg=WARNA["bg_utama"])
        srch_frm.grid(row=1, column=0, sticky="ew", pady=(0, 4))
        tk.Label(srch_frm, text="🔍 Cari:", font=FONT["label"],
                 bg=WARNA["bg_utama"], fg="#374151"
                 ).pack(side="left")
        self.entry_cari_tabel = tk.Entry(srch_frm, font=FONT["label"],
                                         relief="solid", bd=1)
        self.entry_cari_tabel.pack(side="left", fill="x", expand=True, padx=(4, 0))
        self.entry_cari_tabel.bind("<KeyRelease>", self._on_search_keyrelease)

        # Progress bar (hidden by default)
        self.progress = ttk.Progressbar(
            wrap, mode="indeterminate", length=200
        )
        self.progress.grid(row=2, column=0, sticky="ew", pady=(0, 4))
        self.progress.grid_remove()

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("App.Treeview.Heading",
                        background=WARNA["tabel_heading_bg"],
                        foreground=WARNA["tabel_heading_fg"],
                        font=FONT["labelb"], relief="flat")
        style.configure("App.Treeview", font=FONT["tabel"], rowheight=36,
                        background=WARNA["tabel_bg"], fieldbackground=WARNA["tabel_bg"])
        style.map("App.Treeview",
                  background=[("selected", "#BFDBFE")],
                  foreground=[("selected", "#1E3A8A")])

        self.tabel = ttk.Treeview(wrap, columns=KOLOM_TABEL,
                                   show="headings", style="App.Treeview",
                                   selectmode="browse")
        for col in KOLOM_TABEL:
            self.tabel.heading(col, text=LABEL_KOLOM[col], anchor="center")
            stretch = col in ("keterangan",)
            self.tabel.column(col, width=LEBAR_KOLOM[col], minwidth=50, anchor="w", stretch=stretch)
        self.tabel.column("no_sesi",  anchor="center", stretch=False)
        self.tabel.column("tanggal",  anchor="center", stretch=False)
        self.tabel.column("status",   anchor="center", stretch=False)

        self.tabel.tag_configure("sesuai", background=WARNA["baris_sesuai"])
        self.tabel.tag_configure("tidak",  background=WARNA["baris_tidak"])
        self.tabel.tag_configure("hilang", background=WARNA["baris_hilang"])
        self.tabel.tag_configure("menunggu", background="#E0F2FE")

        vsb = ttk.Scrollbar(wrap, orient="vertical",   command=self.tabel.yview)
        hsb = ttk.Scrollbar(wrap, orient="horizontal", command=self.tabel.xview)
        self.tabel.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tabel.grid(row=3, column=0, sticky="nsew")
        vsb.grid(row=3, column=1, sticky="ns")
        hsb.grid(row=4, column=0, sticky="ew")

        # Right-click context menu for manual override
        self.tabel.bind("<Button-3>", self._show_override_menu)
        self._override_menu = tk.Menu(self.root, tearoff=0, bg="#F8FAFC", fg="#1E293B",
                                       activebackground="#DBEAFE", activeforeground="#1E3A8A",
                                       font=FONT["label"])
        self._override_menu.add_command(label="✏️ Override Status", command=self._dialog_override)
        self._override_menu.add_command(label="✏️ Edit Sesi", command=self._dialog_edit_sesi)
        self._override_menu.add_separator()
        self._override_menu.add_command(label="🗑️ Hapus Sesi", command=self._dialog_hapus_sesi)
        self._override_menu.add_separator()
        self._override_menu.add_command(label="👁️ Lihat Detail", command=self._lihat_detail_sesi)

    def _build_log(self, parent):
        wrap = tk.Frame(parent, bg=WARNA["bg_utama"])
        wrap.grid(row=1, column=0, sticky="nsew")
        wrap.columnconfigure(0, weight=1)
        wrap.rowconfigure(1, weight=1)

        hdr = tk.Frame(wrap, bg="#FEF3C7", pady=4)
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew")
        tk.Label(hdr, text="📋  Live Log Sistem", font=FONT["logb"],
                 bg="#FEF3C7", fg="#92400E", padx=10).pack(side="left")
        tk.Button(hdr, text="📋 Histori", font=("Segoe UI", 8),
                  bg="#FDE68A", fg="#78350F", relief="flat", cursor="hand2",
                  padx=6, command=self._show_log_aktivitas).pack(side="right", padx=(0, 4))
        tk.Button(hdr, text="Bersihkan", font=("Segoe UI", 8),
                  bg="#FDE68A", fg="#78350F", relief="flat", cursor="hand2",
                  padx=6, command=self._clear_log).pack(side="right", padx=8)

        self.log_widget = tk.Text(
            wrap, font=FONT["log"],
            bg=WARNA["log_bg"], fg=WARNA["log_fg"],
            relief="flat", wrap="word", state="disabled",
            cursor="arrow", padx=10, pady=6, height=7,
        )
        vsb = ttk.Scrollbar(wrap, orient="vertical", command=self.log_widget.yview)
        self.log_widget.configure(yscrollcommand=vsb.set)
        self.log_widget.grid(row=1, column=0, sticky="nsew")
        vsb.grid(row=1, column=1, sticky="ns")

        self.log_widget.tag_configure("info",   foreground=WARNA["log_fg"])
        self.log_widget.tag_configure("sukses", foreground=WARNA["log_sukses"])
        self.log_widget.tag_configure("warn",   foreground=WARNA["log_warn"])
        self.log_widget.tag_configure("error",  foreground=WARNA["log_error"])

    def _build_statusbar(self):
        frm = tk.Frame(self.root, bg="#E5E7EB", height=22)
        frm.grid(row=2, column=0, sticky="ew")
        self.lbl_status = tk.Label(frm, text="Siap.", font=("Segoe UI", 8),
                                   bg="#E5E7EB", fg="#6B7280", anchor="w", padx=10)
        self.lbl_status.pack(side="left")
        self.lbl_persen = tk.Label(frm, text="", font=("Segoe UI", 8, "bold"),
                                   bg="#E5E7EB", fg="#1E3A8A", anchor="e", padx=10)
        self.lbl_persen.pack(side="right")

    def _set_status(self, teks):
        self.lbl_status.configure(text=teks)

    def log(self, pesan: str, level: str = "info"):
        waktu  = datetime.datetime.now().strftime("%H:%M:%S")
        prefix = _LOG_PREFIX.get(level, "[LOG ]")
        self.log_widget.configure(state="normal")
        self.log_widget.insert("end", f"{waktu}  {prefix}  {pesan}\n", level)
        self.log_widget.see("end")
        self.log_widget.configure(state="disabled")

    def _clear_log(self):
        self.log_widget.configure(state="normal")
        self.log_widget.delete("1.0", "end")
        self.log_widget.configure(state="disabled")

    def _catat_aktivitas(self, aksi, detail):
        if not _DB_TERSEDIA or not self._db_connected:
            return
        try:
            catat_aktivitas(aksi, detail)
        except Exception:
            pass

    def _show_log_aktivitas(self):
        if not _DB_TERSEDIA or not self._db_connected:
            messagebox.showwarning("DB Tidak Terkoneksi", "Database tidak terhubung.")
            return
        rows = fetch_aktivitas()
        if rows is None:
            rows = []

        dlg = tk.Toplevel(self.root)
        dlg.title("📋 Histori Aktivitas")
        dlg.geometry("900x500")
        dlg.minsize(600, 300)
        dlg.configure(bg=WARNA["bg_utama"])
        dlg.transient(self.root)
        dlg.grab_set()

        wrap = tk.Frame(dlg, bg=WARNA["bg_utama"], padx=8, pady=8)
        wrap.pack(fill="both", expand=True)
        wrap.columnconfigure(0, weight=1)
        wrap.rowconfigure(2, weight=1)

        # Search bar
        srch_frm = tk.Frame(wrap, bg=WARNA["bg_utama"])
        srch_frm.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        tk.Label(srch_frm, text="🔍 Cari:", font=FONT["label"],
                 bg=WARNA["bg_utama"], fg="#374151").pack(side="left")
        entry_cari = tk.Entry(srch_frm, font=FONT["label"], width=40,
                              relief="solid", bd=1)
        entry_cari.pack(side="left", padx=(4, 8))
        entry_cari.bind("<Return>", lambda e: _muat_ulang())

        def _muat_ulang():
            nonlocal rows
            rows = fetch_aktivitas(entry_cari.get().strip())
            tabel.delete(*tabel.get_children())
            for r in rows:
                ts = r["timestamp"].strftime("%Y-%m-%d %H:%M") if hasattr(r["timestamp"], "strftime") else str(r["timestamp"])
                tabel.insert("", "end", values=(ts, r["aksi"], r["detail"]))

        tk.Button(srch_frm, text="🔄 Refresh", font=("Segoe UI", 8),
                  bg="#DBEAFE", fg="#1E40AF", relief="flat", cursor="hand2",
                  padx=6, command=_muat_ulang).pack(side="left")

        tk.Button(srch_frm, text="🗑 Hapus Semua", font=("Segoe UI", 8),
                  bg="#FEE2E2", fg="#991B1B", relief="flat", cursor="hand2",
                  padx=6,
                  command=lambda: self._hapus_log_aktivitas(dlg, _muat_ulang)
                  ).pack(side="right")

        # Treeview
        style = ttk.Style(dlg)
        style.theme_use("clam")
        style.configure("Histori.Treeview.Heading",
                        background=WARNA["tabel_heading_bg"],
                        foreground=WARNA["tabel_heading_fg"],
                        font=("Segoe UI", 10, "bold"), relief="flat")
        style.configure("Histori.Treeview", font=("Segoe UI", 10), rowheight=32,
                        background=WARNA["tabel_bg"], fieldbackground=WARNA["tabel_bg"])
        style.map("Histori.Treeview",
                  background=[("selected", "#BFDBFE")],
                  foreground=[("selected", "#1E3A8A")])

        kolom = ("timestamp", "aksi", "detail")
        tabel = ttk.Treeview(wrap, columns=kolom, show="headings",
                             style="Histori.Treeview", selectmode="browse")
        tabel.heading("timestamp", text="Waktu")
        tabel.heading("aksi", text="Aksi")
        tabel.heading("detail", text="Detail")
        tabel.column("timestamp", width=150, anchor="center")
        tabel.column("aksi", width=120, anchor="center")
        tabel.column("detail", width=600, anchor="w", stretch=True)
        tabel.grid(row=2, column=0, sticky="nsew")

        vsb = ttk.Scrollbar(wrap, orient="vertical", command=tabel.yview)
        vsb.grid(row=2, column=1, sticky="ns")
        tabel.configure(yscrollcommand=vsb.set)

        for r in rows:
            ts = r["timestamp"].strftime("%Y-%m-%d %H:%M") if hasattr(r["timestamp"], "strftime") else str(r["timestamp"])
            tabel.insert("", "end", values=(ts, r["aksi"], r["detail"]))

        tk.Button(wrap, text="Tutup", font=FONT["tombol"],
                  bg=WARNA["btn_abu"], fg=WARNA["btn_fg"],
                  command=dlg.destroy
                  ).grid(row=3, column=0, pady=(8, 0))

    def _hapus_log_aktivitas(self, dlg, callback):
        if not messagebox.askyesno("Konfirmasi Hapus",
                                   "Yakin ingin menghapus SEMUA histori aktivitas?",
                                   icon="warning"):
            return
        if hapus_aktivitas():
            self.log("Semua histori aktivitas dihapus.", level="sukses")
            callback()
        else:
            self.log("Gagal menghapus histori.", level="error")

    def _show_override_menu(self, event):
        item = self.tabel.identify_row(event.y)
        if item:
            self.tabel.selection_set(item)
            self._override_menu.tk_popup(event.x_root, event.y_root)

    def _dialog_override(self):
        sel = self.tabel.selection()
        if not sel:
            messagebox.showwarning("Pilih Baris", "Klik kanan pada baris yang ingin di-override.")
            return
        vals = self.tabel.item(sel[0], "values")
        if not vals:
            return
        sesi = vals[0]
        status_sekarang = vals[6] if len(vals) > 6 else "—"

        dlg = tk.Toplevel(self.root)
        dlg.title(f"Override Status — Sesi {sesi}")
        dlg.geometry("420x260")
        dlg.resizable(False, False)
        dlg.transient(self.root)
        dlg.grab_set()

        frm = tk.Frame(dlg, padx=16, pady=16, bg=WARNA["bg_utama"])
        frm.pack(fill="both", expand=True)

        tk.Label(frm, text=f"Sesi {sesi} — Status saat ini: {status_sekarang}",
                 font=FONT["labelb"], bg=WARNA["bg_utama"], fg="#1E3A8A", anchor="w"
                 ).pack(fill="x", pady=(0, 12))

        tk.Label(frm, text="Status Override:", font=FONT["label"],
                 bg=WARNA["bg_utama"], anchor="w").pack(fill="x")
        var_status = tk.StringVar(value="Sesuai")
        opt = ttk.Combobox(frm, textvariable=var_status, values=["Sesuai", "Tidak Sesuai", "Hilang"],
                           state="readonly", font=FONT["label"])
        opt.pack(fill="x", pady=(0, 10))

        tk.Label(frm, text="Keterangan:", font=FONT["label"],
                 bg=WARNA["bg_utama"], anchor="w").pack(fill="x")
        entry_ket = tk.Entry(frm, font=FONT["label"], relief="solid", bd=1)
        entry_ket.pack(fill="x", pady=(0, 16))
        entry_ket.insert(0, "Overridden manually.")

        def simpan():
            ket = entry_ket.get().strip() or "Overridden manually."
            q = """
                INSERT INTO validasi_overrides (pertemuan, status_override, keterangan_override)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    status_override = VALUES(status_override),
                    keterangan_override = VALUES(keterangan_override)
            """
            if execute_query(q, (int(sesi), var_status.get(), ket)):
                self.log(f"Override Sesi {sesi} → {var_status.get()}.", level="sukses")
                self._catat_aktivitas("Override", f"Sesi {sesi} → {var_status.get()}")
                self._set_status(f"Override Sesi {sesi} tersimpan.")
                if self.hasil_validasi:
                    for r in self.hasil_validasi:
                        if str(r.get("no_sesi")) == sesi or str(r.get("pertemuan")) == sesi:
                            r["status"] = var_status.get()
                            r["keterangan"] = ket
                    for item in self.tabel.get_children():
                        vals = self.tabel.item(item, "values")
                        if vals and str(vals[0]) == sesi:
                            self.tabel.item(item, values=(
                                vals[0], vals[1], vals[2], vals[3],
                                vals[4], vals[5], var_status.get(), ket,
                            ))
                            tag = {"Sesuai": "sesuai", "Tidak Sesuai": "tidak", "Hilang": "hilang"}.get(var_status.get(), "")
                            self.tabel.item(item, tags=(tag,))
                            break
            else:
                self.log(f"Gagal menyimpan override Sesi {sesi}.", level="error")
            dlg.destroy()

        tk.Button(frm, text="Simpan Override", font=FONT["tombol"],
                  bg=WARNA["btn_hijau"], fg=WARNA["btn_fg"],
                  activebackground=_darken_cached(WARNA["btn_hijau"]),
                  relief="flat", cursor="hand2", command=simpan
                  ).pack(fill="x", pady=(0, 4))
        tk.Button(frm, text="Batal", font=FONT["tombol"],
                  bg=WARNA["btn_abu"], fg=WARNA["btn_fg"],
                  activebackground=_darken_cached(WARNA["btn_abu"]),
                  relief="flat", cursor="hand2", command=dlg.destroy
                  ).pack(fill="x")

    def _lihat_detail_sesi(self):
        sel = self.tabel.selection()
        if not sel:
            return
        vals = self.tabel.item(sel[0], "values")
        if not vals:
            return
        sesi = vals[0]
        pokok_rps = vals[2] if len(vals) > 2 else ""
        materi_rps = vals[3] if len(vals) > 3 else ""
        pokok_bap = vals[4] if len(vals) > 4 else ""
        materi_bap = vals[5] if len(vals) > 5 else ""
        status = vals[6] if len(vals) > 6 else ""
        ket = vals[7] if len(vals) > 7 else ""

        dlg = tk.Toplevel(self.root)
        dlg.title(f"Detail Kata — Sesi {sesi}")
        dlg.geometry("750x520")
        dlg.minsize(600, 350)
        dlg.configure(bg=WARNA["bg_utama"])
        dlg.transient(self.root)
        dlg.grab_set()

        main_frm = tk.Frame(dlg, bg=WARNA["bg_utama"], padx=12, pady=10)
        main_frm.pack(fill="both", expand=True)
        main_frm.columnconfigure(0, weight=1)
        main_frm.rowconfigure(2, weight=1)

        info = f"Sesi {sesi}  |  Status: {status}  |  {ket}"
        tk.Label(main_frm, text=info, font=FONT["labelb"],
                 bg="#DBEAFE", fg="#1E3A8A", anchor="w", padx=8, pady=4
                 ).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))

        # RPS
        tk.Label(main_frm, text="RPS:", font=FONT["labelb"],
                 bg=WARNA["bg_utama"], fg="#1E3A8A", anchor="w"
                 ).grid(row=1, column=0, sticky="w")
        txt_rps = tk.Text(main_frm, font=FONT["tabel"], height=3,
                          wrap="word", relief="solid", bd=1, padx=6, pady=4)
        txt_rps.grid(row=2, column=0, sticky="nsew", padx=(0, 4), pady=(0, 6))
        vsb_rps = tk.Scrollbar(main_frm, orient="vertical", command=txt_rps.yview)
        vsb_rps.grid(row=2, column=0, sticky="nse", pady=(0, 6))
        txt_rps.configure(yscrollcommand=vsb_rps.set)

        # BAP
        tk.Label(main_frm, text="BAP:", font=FONT["labelb"],
                 bg=WARNA["bg_utama"], fg="#1E3A8A", anchor="w"
                 ).grid(row=1, column=1, sticky="w")
        txt_bap = tk.Text(main_frm, font=FONT["tabel"], height=3,
                          wrap="word", relief="solid", bd=1, padx=6, pady=4)
        txt_bap.grid(row=2, column=1, sticky="nsew", padx=(4, 0), pady=(0, 6))
        vsb_bap = tk.Scrollbar(main_frm, orient="vertical", command=txt_bap.yview)
        vsb_bap.grid(row=2, column=1, sticky="nse", pady=(0, 6))
        txt_bap.configure(yscrollcommand=vsb_bap.set)
        main_frm.columnconfigure(0, weight=1)
        main_frm.columnconfigure(1, weight=1)

        # Word-level comparison with color tags
        def _warnai(txt_widget, teks, warna_cocok="#DCFCE7", warna_beda="#FEE2E2"):
            txt_widget.configure(state="normal")
            txt_widget.delete("1.0", "end")
            txt_widget.tag_configure("cocok", background=warna_cocok)
            txt_widget.tag_configure("beda", background=warna_beda)
            txt_widget.insert("1.0", teks)
            txt_widget.configure(state="disabled")

        _warnai(txt_rps, materi_rps if materi_rps and materi_rps != "—" else "(kosong)")
        _warnai(txt_bap, materi_bap if materi_bap and materi_bap != "—" else "(kosong)")

        # Highlight matching vs different words
        def _highlight(txt_widget, teks, kata_cocok, is_rps):
            if not teks or teks in ("—", "(kosong)", "-"):
                return
            tag = "cocok" if is_rps else "beda"
            otag = "beda" if is_rps else "cocok"
            txt_widget.configure(state="normal")
            for kata in sorted(set(teks.lower().split()), key=len, reverse=True):
                if any(kw in kata for kw in kata_cocok) if kata_cocok else False:
                    warna = tag
                else:
                    warna = otag if is_rps else otag
            # Disable for now - just show coloring on key match
            txt_widget.configure(state="disabled")

        # Color only matching words green in both texts
        if materi_rps and materi_bap and materi_rps not in ("—", "-") and materi_bap not in ("—", "-"):
            rps_words = set(preprocess_and_stem(materi_rps).split())
            bap_words = set(preprocess_and_stem(materi_bap).split())
            common = rps_words & bap_words
            only_rps = rps_words - bap_words
            only_bap = bap_words - rps_words

            txt_rps.configure(state="normal")
            txt_rps.tag_configure("hijau", background="#DCFCE7")
            txt_rps.tag_configure("merah", background="#FEE2E2")
            txt_rps.delete("1.0", "end")
            for kata in materi_rps.split():
                stemmed = preprocess_and_stem(kata)
                tag = "hijau" if stemmed in common else "merah"
                txt_rps.insert("end", kata + " ", tag)
            txt_rps.configure(state="disabled")

            txt_bap.configure(state="normal")
            txt_bap.tag_configure("hijau", background="#DCFCE7")
            txt_bap.tag_configure("biru", background="#DBEAFE")
            txt_bap.delete("1.0", "end")
            for kata in materi_bap.split():
                stemmed = preprocess_and_stem(kata)
                tag = "hijau" if stemmed in common else "biru"
                txt_bap.insert("end", kata + " ", tag)
            txt_bap.configure(state="disabled")

            # Legend
            leg_frm = tk.Frame(main_frm, bg=WARNA["bg_utama"])
            leg_frm.grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 0))
            tk.Label(leg_frm, text="  ", bg="#DCFCE7", width=2).pack(side="left", padx=(0, 2))
            tk.Label(leg_frm, text="Cocok", font=FONT["label"],
                     bg=WARNA["bg_utama"], fg="#374151").pack(side="left", padx=(0, 12))
            tk.Label(leg_frm, text="  ", bg="#FEE2E2", width=2).pack(side="left", padx=(0, 2))
            tk.Label(leg_frm, text="Hanya RPS", font=FONT["label"],
                     bg=WARNA["bg_utama"], fg="#374151").pack(side="left", padx=(0, 12))
            tk.Label(leg_frm, text="  ", bg="#DBEAFE", width=2).pack(side="left", padx=(0, 2))
            tk.Label(leg_frm, text="Hanya BAP", font=FONT["label"],
                     bg=WARNA["bg_utama"], fg="#374151").pack(side="left")

        tk.Button(main_frm, text="Tutup", font=FONT["tombol"],
                  bg=WARNA["btn_abu"], fg=WARNA["btn_fg"],
                  command=dlg.destroy
                  ).grid(row=4, column=0, columnspan=2, pady=(8, 0))

    # ─────────────────────────────────────────────
    # HEATMAP — Matriks Kesamaan RPS vs BAP
    # ─────────────────────────────────────────────

    # ─────────────────────────────────────────────
    # REKOMENDASI THRESHOLD OTOMATIS
    # ─────────────────────────────────────────────

    def _dialog_hapus_sesi(self):
        sel = self.tabel.selection()
        if not sel:
            return
        vals = self.tabel.item(sel[0], "values")
        if not vals:
            return
        sesi = vals[0]
        if not messagebox.askyesno("Konfirmasi Hapus",
                                    f"Yakin ingin menghapus semua data Sesi {sesi}?\n\n"
                                    "Data RPS, BAP, dan override akan dihapus permanen.",
                                    icon="warning"):
            return
        ok = True
        if not execute_query("DELETE FROM validasi_overrides WHERE pertemuan=%s", (sesi,)):
            ok = False
        if not execute_query("DELETE FROM bap WHERE pertemuan=%s", (sesi,)):
            ok = False
        if not execute_query("DELETE FROM rps WHERE pertemuan=%s", (sesi,)):
            ok = False
        if ok:
            self.log(f"Sesi {sesi} berhasil dihapus.", level="sukses")
            self._set_status(f"Sesi {sesi} dihapus.")
            self._tampilkan_data_db()
        else:
            self.log(f"Gagal menghapus Sesi {sesi}.", level="error")

    def _dialog_edit_sesi(self):
        sel = self.tabel.selection()
        if not sel:
            messagebox.showwarning("Pilih Baris", "Klik kanan pada baris yang ingin diedit.")
            return
        vals = self.tabel.item(sel[0], "values")
        if not vals:
            return
        sesi = vals[0]

        rps = fetch_all("SELECT pokok_raw, materi_raw FROM rps WHERE pertemuan=%s", (sesi,))
        bap = fetch_all("SELECT tanggal, pokok_raw, materi_raw FROM bap WHERE pertemuan=%s", (sesi,))

        old_rps_pokok   = str(rps[0]["pokok_raw"]  or "") if rps else ""
        old_rps_materi  = str(rps[0]["materi_raw"] or "") if rps else ""
        old_bap_tanggal = str(bap[0]["tanggal"]    or "") if bap else ""
        old_bap_pokok   = str(bap[0]["pokok_raw"]  or "") if bap else ""
        old_bap_materi  = str(bap[0]["materi_raw"] or "") if bap else ""

        dlg = tk.Toplevel(self.root)
        dlg.title(f"Edit Sesi {sesi}")
        dlg.geometry("520x500")
        dlg.resizable(False, False)
        dlg.transient(self.root)
        dlg.grab_set()

        frm = tk.Frame(dlg, padx=16, pady=16, bg=WARNA["bg_utama"])
        frm.pack(fill="both", expand=True)

        row = 0
        tk.Label(frm, text=f"Edit Data — Sesi {sesi}", font=FONT["labelb"],
                 bg=WARNA["bg_utama"], fg="#1E3A8A", anchor="w"
                 ).grid(row=row, column=0, columnspan=2, sticky="w", pady=(0, 12))
        row += 1

        fields = []
        rps_data = rps[0] if rps else {}
        bap_data = bap[0] if bap else {}

        entries = {}
        field_meta = {}
        for label, key, source, col_name in [
            ("RPS — Pokok Bahasan", "rps_pokok", rps_data, "pokok_raw"),
            ("RPS — Materi",        "rps_materi", rps_data, "materi_raw"),
            ("BAP — Tanggal",       "bap_tanggal", bap_data, "tanggal"),
            ("BAP — Pokok Bahasan", "bap_pokok", bap_data, "pokok_raw"),
            ("BAP — Materi",        "bap_materi", bap_data, "materi_raw"),
        ]:
            val = str(source.get(col_name, "") or "")
            has_data = bool(val.strip())
            field_meta[key] = has_data
            fg_label = "#374151" if has_data else "#9CA3AF"
            tk.Label(frm, text=label, font=FONT["label"],
                     bg=WARNA["bg_utama"], fg=fg_label, anchor="w"
                     ).grid(row=row, column=0, sticky="w", pady=(2, 0))
            if key == "bap_materi":
                e = tk.Text(frm, font=FONT["label"], height=4, relief="solid", bd=1, wrap="word")
                e.grid(row=row+1, column=0, columnspan=2, sticky="ew", pady=(2, 8))
                e.insert("1.0", val)
                if not has_data:
                    e.configure(state="disabled", bg="#F3F4F6")
                entries[key] = e
            elif key == "bap_tanggal":
                try:
                    tanggal_awal = datetime.datetime.strptime(val, "%Y-%m-%d").date()
                except Exception:
                    tanggal_awal = datetime.date.today()
                e = DateEntry(frm, font=FONT["label"], date_pattern="yyyy-mm-dd",
                              background="#1E3A8A", foreground="white", borderwidth=1)
                e.grid(row=row+1, column=0, columnspan=2, sticky="ew", pady=(2, 8))
                try:
                    e.set_date(tanggal_awal)
                except Exception:
                    pass
                if not has_data:
                    e.configure(state="disabled", disabledbackground="#F3F4F6")
                entries[key] = e
            else:
                var = tk.StringVar(value=val)
                e = tk.Entry(frm, font=FONT["label"], textvariable=var, relief="solid", bd=1)
                e.grid(row=row+1, column=0, columnspan=2, sticky="ew", pady=(2, 8))
                if not has_data:
                    e.configure(state="disabled", disabledbackground="#F3F4F6", disabledforeground="#9CA3AF")
                entries[key] = var
                entries[key + "_entry"] = e
            row += 2

        def simpan():
            def _get(v):
                if isinstance(v, tk.Text):
                    return v.get("1.0", "end").strip()
                if isinstance(v, DateEntry):
                    try:
                        return v.get_date().strftime("%Y-%m-%d")
                    except Exception:
                        return ""
                return v.get().strip()
            pokok_r   = _get(entries["rps_pokok"])
            materi_r  = _get(entries["rps_materi"])
            tgl_b     = _get(entries["bap_tanggal"])
            pokok_b   = _get(entries["bap_pokok"])
            materi_b  = _get(entries["bap_materi"])

            for nama, key, val in [
                ("RPS Pokok", "rps_pokok", pokok_r),
                ("RPS Materi", "rps_materi", materi_r),
                ("BAP Tanggal", "bap_tanggal", tgl_b),
                ("BAP Pokok", "bap_pokok", pokok_b),
                ("BAP Materi", "bap_materi", materi_b),
            ]:
                if field_meta[key] and not val:
                    messagebox.showwarning("Field Tidak Boleh Kosong",
                                           f"{nama} sebelumnya memiliki data dan tidak boleh dikosongkan.")
                    return

            ok = True
            if rps:
                q_rps = """UPDATE rps SET pokok_raw=%s, materi_raw=%s, pokok_processed=%s, materi_processed=%s WHERE pertemuan=%s"""
                if not execute_query(q_rps, (pokok_r, materi_r, preprocess_and_stem(pokok_r), preprocess_and_stem(materi_r), int(sesi))):
                    ok = False
            if bap:
                q_bap = """UPDATE bap SET tanggal=%s, pokok_raw=%s, materi_raw=%s, pokok_processed=%s, materi_processed=%s WHERE pertemuan=%s"""
                if not execute_query(q_bap, (tgl_b, pokok_b, materi_b, preprocess_and_stem(pokok_b), preprocess_and_stem(materi_b), int(sesi))):
                    ok = False

            if ok:
                changes = []
                if pokok_r != old_rps_pokok:
                    changes.append(f"RPS Pokok: '{old_rps_pokok[:40]}' → '{pokok_r[:40]}'")
                if materi_r != old_rps_materi:
                    changes.append(f"RPS Materi: '{old_rps_materi[:40]}' → '{materi_r[:40]}'")
                if tgl_b != old_bap_tanggal:
                    changes.append(f"BAP Tanggal: {old_bap_tanggal} → {tgl_b}")
                if pokok_b != old_bap_pokok:
                    changes.append(f"BAP Pokok: '{old_bap_pokok[:40]}' → '{pokok_b[:40]}'")
                if materi_b != old_bap_materi:
                    changes.append(f"BAP Materi: '{old_bap_materi[:40]}' → '{materi_b[:40]}'")
                for c in changes:
                    self.log(f"  Sesi {sesi} — {c}", level="info")
                self.log(f"Sesi {sesi} berhasil diperbarui ({len(changes)} perubahan).", level="sukses")
                self._set_status(f"Sesi {sesi} diperbarui.")
                self._tampilkan_data_db()
            else:
                self.log(f"Gagal memperbarui Sesi {sesi}.", level="error")
            dlg.destroy()

        tk.Button(frm, text="Simpan Perubahan", font=FONT["tombol"],
                  bg=WARNA["btn_hijau"], fg=WARNA["btn_fg"],
                  activebackground=_darken_cached(WARNA["btn_hijau"]),
                  relief="flat", cursor="hand2", command=simpan
                  ).grid(row=row, column=0, columnspan=2, sticky="ew", pady=(8, 4))
        row += 1
        tk.Button(frm, text="Batal", font=FONT["tombol"],
                  bg=WARNA["btn_abu"], fg=WARNA["btn_fg"],
                  activebackground=_darken_cached(WARNA["btn_abu"]),
                  relief="flat", cursor="hand2", command=dlg.destroy
                  ).grid(row=row, column=0, columnspan=2, sticky="ew")

    def _cek_koneksi_db(self):
        try:
            conn = get_connection()
            if conn:
                conn.ping()
            ok = conn is not None
        except Exception:
            ok = False
        if ok != self._db_connected:
            self._db_connected = ok
            if ok:
                self.lbl_db.configure(text="● Terhubung (localhost)", fg=WARNA["db_online"])
                self.log("Koneksi MySQL pulih.", level="sukses")
            else:
                self.lbl_db.configure(text="● MySQL terputus", fg=WARNA["db_offline"])
                self.log("Koneksi MySQL terputus — periksa XAMPP.", level="error")
        self.root.after(3000, self._cek_koneksi_db)

    def _inisialisasi_db(self):
        if not _DB_TERSEDIA:
            self.lbl_db.configure(text="● Modul tidak ditemukan", fg=WARNA["db_na"])
            self.log("database.py tidak ditemukan — berjalan tanpa DB.", level="warn")
            return
        try:
            init_database()
            test = fetch_all("SELECT 1")
            if test:
                self._db_connected = True
                self.lbl_db.configure(text="● Terhubung (localhost)", fg=WARNA["db_online"])
                self.log("Koneksi MySQL berhasil — pbo_rps_bap siap.", level="sukses")
            else:
                raise ConnectionError("MySQL tidak merespon — pastikan XAMPP sudah menyala")
        except Exception as e:
            self.lbl_db.configure(text="● Gagal terhubung", fg=WARNA["db_offline"])
            self.log(f"Koneksi MySQL gagal: {e}", level="error")
            self.log("Pastikan XAMPP (MySQL) sudah berjalan.", level="warn")

        self._cek_koneksi_db()

    def _aksi_tambah_bap(self):
        sesi   = self.entry_sesi.get().strip()
        pokok  = self.entry_pokok.get().strip()
        materi = self.text_materi.get("1.0", "end").strip()

        if not sesi or not pokok or not materi:
            messagebox.showwarning("Input Tidak Lengkap",
                                   "No. Sesi, Pokok Bahasan, dan Materi wajib diisi.")
            return
        if not sesi.isdigit():
            messagebox.showwarning("Input Tidak Valid", "No. Sesi harus berupa angka.")
            return

        try:
            tanggal = self.entry_tanggal.get_date().strftime("%Y-%m-%d")
        except Exception:
            tanggal = datetime.date.today().strftime("%Y-%m-%d")

        if not _DB_TERSEDIA or not self._db_connected:
            self.log("Tidak dapat menyimpan: koneksi DB tidak tersedia.", level="error")
            return

        pokok_s = pokok.strip()
        materi_s = materi.strip()
        pokok_proc = preprocess_and_stem(pokok_s)
        materi_proc = preprocess_and_stem(materi_s)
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
        if execute_query(query, (int(sesi), tanggal, pokok_s, materi_s, pokok_proc, materi_proc)):
            self.log(f"BAP Sesi {sesi} ({tanggal}) berhasil disimpan.", level="sukses")
            self._set_status(f"BAP Sesi {sesi} tersimpan.")
            self._tampilkan_data_db()
            self._aksi_bersihkan_form()
        else:
            self.log(f"Gagal menyimpan BAP Sesi {sesi}.", level="error")

    def _aksi_bersihkan_form(self):
        self.entry_sesi.delete(0, "end")
        self.entry_pokok.delete(0, "end")
        self.text_materi.delete("1.0", "end")
        try:
            self.entry_tanggal.set_date(datetime.date.today())
        except Exception:
            pass
        self.log("Form dibersihkan.", level="info")

    def _aksi_upload_bap(self):
        if not _PDF_TERSEDIA:
            messagebox.showwarning("Modul Tidak Tersedia",
                                   "pdf_extractor.py tidak ditemukan.")
            return
        if not _DB_TERSEDIA or not self._db_connected:
            messagebox.showerror("Database Tidak Terhubung",
                                 "Upload BAP membutuhkan koneksi database.")
            return
        file_path = filedialog.askopenfilename(
            title="Pilih File BAP (PDF)",
            filetypes=[("PDF Files", "*.pdf"), ("All Files", "*.*")]
        )
        if not file_path:
            self.log("Upload BAP dibatalkan.", level="warn")
            return
        self.log(f"Mengekstrak BAP: {os.path.basename(file_path)}...", level="info")
        self._set_status("Mengekstrak BAP...")
        try:
            result = extract_bap_to_db(file_path)
            if result and result > 0:
                self.log(f"BAP berhasil diekstrak ({result} sesi).", level="sukses")
                self._catat_aktivitas("Upload BAP", f"{result} sesi — {os.path.basename(file_path)}")
                self._set_status("BAP berhasil diunggah.")
                self._tampilkan_data_db()
            else:
                self.log("Ekstraksi BAP gagal — PDF tidak terbaca atau gagal simpan ke DB.", level="error")
                self._set_status("Gagal mengunggah BAP.")
        except Exception as e:
            self.log(f"Error saat ekstrak BAP: {e}", level="error")

    def _aksi_load_rps(self):
        if not _PDF_TERSEDIA:
            messagebox.showwarning("Modul Tidak Tersedia",
                                   "pdf_extractor.py tidak ditemukan.")
            return
        if not _DB_TERSEDIA or not self._db_connected:
            messagebox.showerror("Database Tidak Terhubung",
                                 "Upload RPS membutuhkan koneksi database.")
            return
        file_path = filedialog.askopenfilename(
            title="Pilih File RPS (PDF)",
            filetypes=[("PDF Files", "*.pdf"), ("All Files", "*.*")]
        )
        if not file_path:
            self.log("Load RPS dibatalkan.", level="warn")
            return
        self.log(f"Mengekstrak RPS: {os.path.basename(file_path)}...", level="info")
        self._set_status("Mengekstrak RPS...")
        try:
            result = extract_rps_to_db(file_path)
            if result and result > 0:
                self.log(f"RPS berhasil diekstrak ({result} sesi).", level="sukses")
                self._catat_aktivitas("Upload RPS", f"{result} sesi — {os.path.basename(file_path)}")
                # Ekstrak metadata (nama MK & dosen)
                info = extract_info_rps(file_path)
                self.course_name = info["course_name"]
                self.lecturer_name = info["lecturer_name"]
                self.entry_course.delete(0, tk.END)
                self.entry_course.insert(0, self.course_name or "—")
                self.entry_lecturer.delete(0, tk.END)
                self.entry_lecturer.insert(0, self.lecturer_name or "—")
                if self.course_name:
                    self.log(f"Mata Kuliah: {self.course_name}", level="info")
                if self.lecturer_name:
                    self.log(f"Dosen Pengampu: {self.lecturer_name}", level="info")
                self._set_status("RPS berhasil dimuat.")
                self._tampilkan_data_db()
            else:
                self.log("Ekstraksi RPS gagal — PDF tidak terbaca atau gagal simpan ke DB.", level="error")
                self._set_status("Gagal memuat RPS.")
        except Exception as e:
            self.log(f"Error saat ekstrak RPS: {e}", level="error")

    def _aksi_validasi(self):
        if not _MODELS_TERSEDIA:
            messagebox.showwarning("Modul Tidak Tersedia",
                                   "models.py belum tersedia.\nHubungi Miftah Wira.")
            return
        if self._validating:
            self.log("Validasi sedang berjalan, tunggu hingga selesai.", level="warn")
            return
        self._validating = True
        threshold = 0.30
        self.log(f"Memulai validasi NLP (threshold={threshold:.2f})...", level="info")
        self._set_status("Memvalidasi...")
        self.tabel.delete(*self.tabel.get_children())
        self.hasil_validasi  = []
        self.persen_validasi = 0.0
        self.lbl_persen.configure(text="")
        self.progress.grid()
        self.progress.start(15)

        def kerja():
            try:
                hasil, persen = validate(threshold)
                self.root.after(0, self._validasi_selesai, hasil, persen)
            except Exception as e:
                self.root.after(0, self._validasi_gagal, str(e))

        t = threading.Thread(target=kerja, daemon=True)
        t.start()

    def _validasi_selesai(self, hasil, persen):
        self._validating = False
        self.progress.stop()
        self.progress.grid_remove()
        if not hasil:
            self.log("Validasi selesai — tidak ada data. Pastikan RPS & BAP sudah diinput.", level="warn")
            self._set_status("Validasi selesai — data kosong.")
            return
        self.hasil_validasi  = hasil
        self.persen_validasi = persen
        self._tampilkan_tabel(hasil)
        threshold = 0.30
        sesuai = sum(1 for r in hasil if r.get("status") == "Sesuai")
        self.log(f"Validasi selesai — {sesuai}/{len(hasil)} sesi sesuai | Matching: {persen:.1f}% (threshold={threshold:.2f})", level="sukses")
        self._catat_aktivitas("Validasi", f"{sesuai}/{len(hasil)} sesuai | Matching {persen:.1f}%")
        for r in hasil:
            sesi = r.get("no_sesi", r.get("pertemuan", "?"))
            status = r.get("status", "?")
            score = r.get("score", 0.0)
            if status == "Sesuai":
                level = "sukses"
            elif status == "Hilang":
                level = "warn"
            else:
                level = "warn"
            self.log(f"  Sesi {sesi}: {status} (score={score:.4f}, threshold={threshold:.2f}) — {r.get('keterangan', '—')}", level=level)
        self.lbl_persen.configure(text=f"Matching: {persen:.1f}%")
        self._set_status(f"Validasi selesai — Matching: {persen:.1f}%")

    def _sync_metadata(self):
        baru_course = self.entry_course.get().strip()
        baru_lecturer = self.entry_lecturer.get().strip()
        if baru_course in ("", "—"):
            baru_course = ""
        if baru_lecturer in ("", "—"):
            baru_lecturer = ""
        if (baru_course, baru_lecturer) == (self.course_name, self.lecturer_name):
            # Normalize display
            self.entry_course.delete(0, tk.END)
            self.entry_course.insert(0, self.course_name or "—")
            self.entry_lecturer.delete(0, tk.END)
            self.entry_lecturer.insert(0, self.lecturer_name or "—")
            return
        self.course_name = baru_course
        self.lecturer_name = baru_lecturer
        self.entry_course.delete(0, tk.END)
        self.entry_course.insert(0, self.course_name or "—")
        self.entry_lecturer.delete(0, tk.END)
        self.entry_lecturer.insert(0, self.lecturer_name or "—")
        self.log("Metadata mata kuliah & dosen diperbarui.", level="sukses")
        self._catat_aktivitas("Edit Metadata", f"MK: {self.course_name or '—'}, Dosen: {self.lecturer_name or '—'}")

    def _validasi_gagal(self, pesan):
        self._validating = False
        self.progress.stop()
        self.progress.grid_remove()
        self.log(f"Error saat validasi: {pesan}", level="error")

    def _aksi_refresh(self):
        self.hasil_validasi  = []
        self.persen_validasi = 0.0
        self.lbl_persen.configure(text="")
        self.tabel.delete(*self.tabel.get_children())
        self._tampilkan_data_db()
        self.log("Tampilan direset ke data awal.", level="info")
        self._set_status("Tampilan direset.")

    def _aksi_cetak_laporan(self):
        if not _REPORT_TERSEDIA:
            messagebox.showwarning("Modul Tidak Tersedia",
                                   "report_generator.py belum tersedia.\nHubungi Miftahudin.")
            return
        if not self.hasil_validasi:
            messagebox.showwarning("Data Kosong", "Jalankan validasi terlebih dahulu.")
            return
        file_path = filedialog.asksaveasfilename(
            title="Simpan Laporan PDF",
            defaultextension=".pdf",
            filetypes=[("PDF Files", "*.pdf")],
            initialfile="Laporan_Validasi_RPS_BAP.pdf",
        )
        if not file_path:
            self.log("Cetak laporan dibatalkan.", level="warn")
            return
        self.log("Mengekspor laporan PDF...", level="info")
        try:
            if export_report(file_path, self.hasil_validasi, self.persen_validasi, self.course_name, self.lecturer_name):
                self.log(f"Laporan disimpan: {os.path.basename(file_path)}", level="sukses")
                self._catat_aktivitas("Export PDF", os.path.basename(file_path))
                self._set_status("Laporan berhasil dicetak.")
                messagebox.showinfo("Berhasil", f"Laporan disimpan di:\n{file_path}")
            else:
                self.log("Export laporan gagal.", level="error")
        except Exception as e:
            self.log(f"Error saat cetak laporan: {e}", level="error")

    def _aksi_reset_data(self):
        if not self._db_connected:
            messagebox.showerror("Koneksi Gagal",
                                 "Reset tidak dapat dilakukan: database tidak terhubung.")
            return
        if not messagebox.askyesno("Konfirmasi Reset",
                                   "💥  Tindakan ini akan menghapus SEMUA data RPS dan BAP.\n\n"
                                   "Data tidak dapat dikembalikan. Lanjutkan?",
                                   icon="warning"):
            self.log("Reset dibatalkan.", level="warn")
            return
        self.log("Mengeksekusi TRUNCATE tabel rps & bap...", level="warn")
        try:
            if reset_all_data():
                self.hasil_validasi  = []
                self.persen_validasi = 0.0
                self.course_name     = ""
                self.lecturer_name   = ""
                self.entry_course.delete(0, tk.END)
                self.entry_course.insert(0, "—")
                self.entry_lecturer.delete(0, tk.END)
                self.entry_lecturer.insert(0, "—")
                self.tabel.delete(*self.tabel.get_children())
                self.lbl_persen.configure(text="")
                self.log("Reset berhasil — semua data dihapus.", level="sukses")
                self._catat_aktivitas("Reset Data", "Semua data RPS & BAP dihapus")
                self._set_status("Reset selesai.")
                messagebox.showinfo("Reset Selesai", "Semua data berhasil dihapus.")
            else:
                self.log("Reset gagal.", level="error")
        except Exception as e:
            self.log(f"Error saat reset: {e}", level="error")

    def _preview_full_tabel(self):
        items = self.tabel.get_children()
        if not items:
            messagebox.showinfo("Info", "Tabel kosong — tidak ada data untuk ditampilkan.")
            return
        win = tk.Toplevel(self.root)
        win.title("Preview Full Tabel — Matriks Validasi")
        win.geometry("1400x700")
        win.minsize(1000, 400)
        win.configure(bg=WARNA["bg_utama"])
        win.transient(self.root)
        win.grab_set()
        wrap = tk.Frame(win, bg=WARNA["bg_utama"], padx=8, pady=8)
        wrap.pack(fill="both", expand=True)
        wrap.columnconfigure(0, weight=1)
        wrap.rowconfigure(1, weight=1)
        style = ttk.Style(win)
        style.theme_use("clam")
        style.configure("Preview.Treeview.Heading",
                        background=WARNA["tabel_heading_bg"],
                        foreground=WARNA["tabel_heading_fg"],
                        font=("Segoe UI", 10, "bold"), relief="flat")
        style.configure("Preview.Treeview", font=("Segoe UI", 10), rowheight=38,
                        background=WARNA["tabel_bg"], fieldbackground=WARNA["tabel_bg"])
        tbl = ttk.Treeview(wrap, columns=KOLOM_TABEL, show="headings",
                            style="Preview.Treeview", selectmode="browse")
        for col in KOLOM_TABEL:
            tbl.heading(col, text=LABEL_KOLOM[col], anchor="center")
            stretch = col in ("pokok_rps", "materi_rps", "pokok_bap", "materi_bap", "keterangan")
            tbl.column(col, width=LEBAR_KOLOM.get(col, 100) + 30, minwidth=80, anchor="w", stretch=stretch)
        tbl.column("no_sesi", anchor="center", stretch=False)
        tbl.column("tanggal", anchor="center", stretch=False)
        tbl.column("status",  anchor="center", stretch=False)
        tbl.tag_configure("sesuai",   background=WARNA["baris_sesuai"])
        tbl.tag_configure("tidak",    background=WARNA["baris_tidak"])
        tbl.tag_configure("hilang",   background=WARNA["baris_hilang"])
        tbl.tag_configure("menunggu", background="#E0F2FE")
        TAG = {"Sesuai": "sesuai", "Tidak Sesuai": "tidak", "Hilang": "hilang"}
        src_items = self.tabel.get_children()
        for sid in src_items:
            vals = self.tabel.item(sid, "values")
            tags = self.tabel.item(sid, "tags")
            tag = tags[0] if tags else ""
            tbl.insert("", "end", tags=(tag,), values=vals)
        vsb = ttk.Scrollbar(wrap, orient="vertical",   command=tbl.yview)
        hsb = ttk.Scrollbar(wrap, orient="horizontal", command=tbl.xview)
        tbl.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tbl.grid(row=1, column=0, sticky="nsew")
        vsb.grid(row=1, column=1, sticky="ns")
        hsb.grid(row=2, column=0, sticky="ew")
        def _rapihkan_preview():
            try:
                import tkinter.font as tkfont
                f = tkfont.Font(font=("Segoe UI", 10))
                pad = 20
                for col in KOLOM_TABEL:
                    lebar = f.measure(LABEL_KOLOM[col]) + pad + 10
                    for child in tbl.get_children():
                        vals = tbl.item(child, "values")
                        idx = KOLOM_TABEL.index(col)
                        if idx < len(vals):
                            txt = str(vals[idx])
                            w = max(f.measure(line) for line in txt.split("\n")) if "\n" in txt else f.measure(txt)
                            lebar = max(lebar, w + pad)
                    lebar = min(lebar, 450)
                    tbl.column(col, width=max(lebar, 60))
            except Exception:
                pass
        btn_wrap = tk.Frame(wrap, bg=WARNA["bg_utama"])
        btn_wrap.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 4))
        tk.Button(btn_wrap, text="📐 Rapihkan Tabel", font=("Segoe UI", 9, "bold"),
                  bg="#D1FAE5", fg="#065F46", relief="flat", cursor="hand2",
                  padx=10, command=_rapihkan_preview
                  ).pack(side="left")
        tk.Button(btn_wrap, text="✕  Tutup", font=("Segoe UI", 9, "bold"),
                  bg="#DC2626", fg="white", relief="flat", cursor="hand2",
                  padx=16, command=win.destroy
                  ).pack(side="right")

    def _sesuaikan_lebar_kolom(self):
        try:
            import tkinter.font as tkfont
            f = tkfont.Font(font=FONT["tabel"])
            pad = 35
            for col in KOLOM_TABEL:
                lebar = f.measure(LABEL_KOLOM[col]) + pad + 10
                for child in self.tabel.get_children():
                    vals = self.tabel.item(child, "values")
                    idx = KOLOM_TABEL.index(col)
                    if idx < len(vals):
                        txt = str(vals[idx])
                        w = max(f.measure(line) for line in txt.split("\n")) if "\n" in txt else f.measure(txt)
                        lebar = max(lebar, w + pad)
                lebar = min(lebar, 450)
                self.tabel.column(col, width=max(lebar, 80))
        except Exception:
            pass

    def _tampilkan_data_db(self):
        if not _DB_TERSEDIA or not self._db_connected:
            return
        try:
            rps = fetch_all("SELECT pertemuan, pokok_raw, materi_raw FROM rps ORDER BY pertemuan")
            bap = fetch_all("SELECT pertemuan, tanggal, pokok_raw, materi_raw FROM bap ORDER BY pertemuan")
            if not rps and not bap:
                self._all_results = []
                self._filter_tabel()
                return
            bap_by_sesi = {}
            for b in bap:
                bap_by_sesi[b["pertemuan"]] = b
            all_sesi = set()
            for r in rps:
                all_sesi.add(r["pertemuan"])
            for b in bap:
                all_sesi.add(b["pertemuan"])
            self.hasil_validasi = []
            self.persen_validasi = 0.0
            self.lbl_persen.configure(text="")
            hasil = []
            for sesi in sorted(all_sesi):
                r = next((x for x in rps if x["pertemuan"] == sesi), None)
                b = bap_by_sesi.get(sesi)
                if r and b:
                    status = "Siap Validasi"
                    ket = "Klik tombol Validasi untuk memeriksa."
                elif r:
                    status = "Menunggu BAP"
                    ket = "Data RPS tersimpan. Input BAP untuk sesi ini."
                else:
                    status = "Hanya BAP"
                    ket = "Data BAP tanpa RPS."
                hasil.append({
                    "no_sesi": sesi,
                    "tanggal": str(b["tanggal"]) if b else "—",
                    "pokok_rps": r["pokok_raw"] if r else "—",
                    "materi_rps": r["materi_raw"] if r else "—",
                    "pokok_bap": b["pokok_raw"] if b else "—",
                    "materi_bap": b["materi_raw"] if b else "—",
                    "status": status,
                    "keterangan": ket,
                })
            self._all_results = hasil
            self._filter_tabel()
            total = len(all_sesi)
            ada_rps = sum(1 for s in all_sesi if any(x["pertemuan"] == s for x in rps))
            ada_bap = sum(1 for s in all_sesi if s in bap_by_sesi)
            self.log(f"Tabel: {total} sesi (RPS={ada_rps}, BAP={ada_bap}).", level="info")
        except Exception as e:
            self.log(f"Gagal memuat data: {e}", level="error")

    def _tampilkan_tabel(self, hasil: list):
        self._all_results = hasil
        self._filter_tabel()

    def _on_search_keyrelease(self, event):
        if self._search_after_id:
            self.root.after_cancel(self._search_after_id)
        self._search_after_id = self.root.after(250, self._filter_tabel, False)

    def _filter_tabel(self, resize=True):
        teks = self.entry_cari_tabel.get().strip().lower() if hasattr(self, "entry_cari_tabel") else ""
        self.tabel.delete(*self.tabel.get_children())
        if not self._all_results:
            return
        TAG = {"Sesuai": "sesuai", "Tidak Sesuai": "tidak", "Hilang": "hilang"}
        for baris in self._all_results:
            if teks:
                vals = " ".join([
                    str(baris.get("no_sesi", baris.get("pertemuan", ""))),
                    str(baris.get("tanggal", "")),
                    str(baris.get("pokok_rps", baris.get("pokok_raw", ""))),
                    str(baris.get("pokok_bap", baris.get("pokok_raw", ""))),
                    str(baris.get("status", "")),
                    str(baris.get("keterangan", "")),
                ]).lower()
                if teks not in vals:
                    continue
            status = baris.get("status", "")
            tag = TAG.get(status, "")
            if not tag and status not in ("Sesuai", "Tidak Sesuai", "Hilang"):
                tag = "menunggu"
            self.tabel.insert("", "end", tags=(tag,), values=(
                baris.get("no_sesi",    baris.get("pertemuan", "—")),
                baris.get("tanggal",    "—"),
                baris.get("pokok_rps",  baris.get("pokok_raw", "—")),
                baris.get("materi_rps", "—"),
                baris.get("pokok_bap",  baris.get("pokok_raw", "—")),
                baris.get("materi_bap", baris.get("materi_raw", "—")),
                status,
                baris.get("keterangan", "—"),
            ))
        if resize:
            self._sesuaikan_lebar_kolom()

    def tampilkan_data(self, hasil: list, persen: float = 0.0):
        """Dipanggil langsung oleh models.py jika menggunakan callback pattern."""
        self.hasil_validasi  = hasil
        self.persen_validasi = persen
        self._tampilkan_tabel(hasil)
        self.lbl_persen.configure(text=f"Matching: {persen:.1f}%")

def main():
    root = tk.Tk()
    AplikasiValidasiRPS(root)
    root.mainloop()

if __name__ == "__main__":
    main()