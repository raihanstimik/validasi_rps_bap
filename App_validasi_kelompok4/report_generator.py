import datetime
import re
import traceback
from fpdf import FPDF


def _sanitasi(txt):
    if not isinstance(txt, str):
        return str(txt)
    txt = txt.replace("\u2014", "-").replace("\u2013", "-").replace("\u2022", "-")
    txt = txt.replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    txt = txt.replace("\ufffd", "").replace("\u0000", "")
    txt = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', txt)
    return txt.encode("cp1252", "replace").decode("cp1252")


def _kata_berbeda(teks1, teks2):
    if not teks1 or not teks2:
        return set(), set()
    def norm(t):
        return set(re.sub(r'[^\w\s]', '', t.lower()).split())
    s1 = norm(teks1)
    s2 = norm(teks2)
    return s1 - s2, s2 - s1


def _sani(val, fallback="-"):
    return _sanitasi(str(val)) if val else fallback


WARNA = {
    "header_bg": (30, 58, 138),
    "header_fg": (255, 255, 255),
    "baris_sesuai": (209, 250, 229),
    "baris_tidak": (254, 243, 199),
    "baris_hilang": (254, 226, 226),
    "garis": (180, 180, 180),
}

W = 190


class ReportGenerator:
    def export_pdf(self, file_path, results, persen, course_name="", lecturer_name=""):
        try:
            pdf = FPDF(orientation="P", unit="mm", format="A4")
            pdf.set_auto_page_break(auto=True, margin=12)
            pdf.add_page()
            self._cetak_header(pdf, persen, course_name, lecturer_name)
            self._cetak_tabel_rps(pdf, results)
            pdf.add_page()
            self._cetak_tabel_bap(pdf, results)
            pdf.add_page()
            self._cetak_detail(pdf, results)
            pdf.output(file_path)
            return True
        except Exception as e:
            print(f"[PDF ERROR] {e}")
            traceback.print_exc()
            raise

    def _cetak_header(self, pdf, persen, course_name="", lecturer_name=""):
        pdf.set_fill_color(*WARNA["header_bg"])
        pdf.rect(0, 0, 210, 16, "F")
        pdf.set_font("Arial", "B", 10)
        pdf.set_text_color(*WARNA["header_fg"])
        pdf.set_xy(10, 3)
        pdf.cell(W, 5, "LAPORAN EVALUASI KESESUAIAN MATERI KULIAH (RPS vs BAP)", align="C")
        pdf.set_font("Arial", "", 7)
        pdf.set_xy(10, 9)
        pdf.cell(W, 3, f"Dicetak: {datetime.datetime.now().strftime('%d/%m/%Y %H:%M')}", align="C")
        pdf.ln(18)
        if course_name or lecturer_name:
            pdf.set_font("Arial", "B", 8)
            pdf.set_text_color(30, 58, 138)
            if course_name:
                pdf.cell(W, 4, f"Mata Kuliah       : {_sani(course_name)}")
                pdf.ln(4.5)
            if lecturer_name:
                pdf.cell(W, 4, f"Dosen Pengampu  : {_sani(lecturer_name)}")
                pdf.ln(4.5)
        pdf.ln(2)
        warna_persen = (22, 163, 74) if persen >= 70 else (220, 38, 38)
        pdf.set_text_color(*warna_persen)
        pdf.set_font("Arial", "B", 11)
        pdf.cell(W, 7, f"Tingkat Kepatuhan: {persen}%", align="C")
        pdf.set_text_color(0, 0, 0)
        pdf.ln(10)

    def _row_val(self, row, keys, fallback="-"):
        for k in keys:
            v = row.get(k)
            if v:
                return _sani(v)
        return fallback

    def _cetak_tabel_rps(self, pdf, results):
        pdf.set_font("Arial", "B", 8)
        pdf.set_text_color(30, 58, 138)
        pdf.cell(W, 5, "TABEL RPS (Rencana Pembelajaran Semester)")
        pdf.ln(7)
        self._tbl_hdrs = ["SESI", "POKOK BAHASAN", "MATERI"]
        self._tbl_wids = [12,     84,              94]
        self._tbl_mid  = (0,)
        self._tbl_header(pdf, self._tbl_hdrs, self._tbl_wids)
        pdf.set_text_color(0, 0, 0)
        for row in results:
            cells = [
                self._row_val(row, ["no_sesi", "pert"]),
                self._row_val(row, ["pokok_rps", "rps_pokok"]),
                self._row_val(row, ["materi_rps", "rps_materi"]),
            ]
            if cells[1] in ("-", "—", ""):
                continue
            self._tbl_row(pdf, cells, self._tbl_wids, 3.2, y_max=275)

    def _cetak_tabel_bap(self, pdf, results):
        pdf.set_font("Arial", "B", 8)
        pdf.set_text_color(30, 58, 138)
        pdf.cell(W, 5, "TABEL BAP (Berita Acara Perkuliahan)")
        pdf.ln(7)
        self._tbl_hdrs = ["SESI", "TANGGAL", "POKOK BAHASAN", "MATERI"]
        self._tbl_wids = [12,     22,        78,              78]
        self._tbl_mid  = (0, 1)
        self._tbl_header(pdf, self._tbl_hdrs, self._tbl_wids)
        pdf.set_text_color(0, 0, 0)
        for row in results:
            cells = [
                self._row_val(row, ["no_sesi", "pert"]),
                self._row_val(row, ["tanggal", "tgl"]),
                self._row_val(row, ["pokok_bap", "bap_pokok"]),
                self._row_val(row, ["materi_bap", "bap_materi"]),
            ]
            if cells[2] in ("-", "—", ""):
                continue
            self._tbl_row(pdf, cells, self._tbl_wids, 3.2, y_max=275)

    def _tbl_header(self, pdf, headers, widths):
        pdf.set_fill_color(*WARNA["header_bg"])
        pdf.set_text_color(*WARNA["header_fg"])
        pdf.set_font("Arial", "B", 7)
        x0, y0 = pdf.get_x(), pdf.get_y()
        for j, h in enumerate(headers):
            pdf.set_xy(x0 + sum(widths[:j]), y0)
            pdf.cell(widths[j], 5, h, border=1, align="C", fill=True)
        pdf.set_xy(x0, y0 + 5)

    def _tbl_row(self, pdf, cells, widths, lh, y_max=275):
        max_h = self._h_tinggi(pdf, cells, widths, lh)
        if pdf.get_y() + max_h > y_max:
            pdf.add_page()
            self._tbl_header(pdf, self._tbl_hdrs, self._tbl_wids)
            pdf.set_text_color(0, 0, 0)
        x0, y0 = pdf.get_x(), pdf.get_y()
        pdf.set_fill_color(255, 255, 255)
        pdf.set_draw_color(*WARNA["garis"])
        for j, txt in enumerate(cells):
            x = x0 + sum(widths[:j])
            pdf.set_xy(x, y0)
            if j in self._tbl_mid:
                pdf.set_font("Arial", "", 7)
                pdf.cell(widths[j], max_h, txt, border=1, align="C", fill=True)
            else:
                pdf.set_font("Arial", "", 6.5)
                pdf.cell(widths[j], max_h, "", border=1, fill=True)
                pdf.set_xy(x + 0.5, y0 + 0.3)
                pdf.multi_cell(widths[j] - 1, lh, txt, align="L")
        pdf.set_xy(x0, y0 + max_h)

    def _cetak_detail(self, pdf, results):
        pdf.set_font("Arial", "B", 9)
        pdf.set_text_color(30, 58, 138)
        pdf.cell(W, 6, "DETAIL PERBANDINGAN PER SESI")
        pdf.ln(8)
        for row in results:
            no_sesi = _sani(row.get("no_sesi") or row.get("pert"), "?")
            status = _sani(row.get("status"), "-")
            score = float(row.get("score") or 0.0)
            ket = _sani(row.get("keterangan"), "-")
            pokok_rps = _sani(row.get("pokok_rps") or row.get("rps_pokok"), "")
            pokok_bap = _sani(row.get("pokok_bap") or row.get("bap_pokok"), "")
            materi_rps = _sani(row.get("materi_rps") or row.get("rps_materi"), "")
            materi_bap = _sani(row.get("materi_bap") or row.get("bap_materi"), "")

            yr = pdf.get_y()
            if yr + 35 > 280:
                pdf.add_page()
                pdf.set_font("Arial", "B", 9)
                pdf.set_text_color(30, 58, 138)
                pdf.cell(W, 6, "DETAIL PERBANDINGAN PER SESI (Lanjutan)")
                pdf.ln(8)

            wb = WARNA["baris_sesuai"] if status == "Sesuai" else (WARNA["baris_tidak"] if status == "Tidak Sesuai" else WARNA["baris_hilang"])
            pdf.set_fill_color(*wb)
            pdf.set_font("Arial", "B", 7.5)
            pdf.set_text_color(0, 0, 0)
            pdf.cell(W, 5, f"  Sesi {no_sesi}  |  Status: {status}  |  Score: {score*100:.1f}%", border=1, align="L", fill=True)
            pdf.ln(5.5)

            pdf.set_font("Arial", "", 6.5)
            pdf.set_text_color(30, 58, 138)
            pdf.cell(30, 3.5, "RPS Pokok:")
            pdf.set_text_color(0, 0, 0)
            pdf.cell(W - 30, 3.5, pokok_rps if pokok_rps else "-")
            pdf.ln(3.5)
            pdf.set_text_color(30, 58, 138)
            pdf.cell(30, 3.5, "BAP Pokok:")
            pdf.set_text_color(0, 0, 0)
            pdf.cell(W - 30, 3.5, pokok_bap if pokok_bap else "-")
            pdf.ln(3.5)
            pdf.set_text_color(30, 58, 138)
            pdf.cell(30, 3.5, "RPS Materi:")
            pdf.set_text_color(0, 0, 0)
            pdf.multi_cell(W - 30, 3.5, materi_rps if materi_rps else "-")
            pdf.set_text_color(30, 58, 138)
            pdf.cell(30, 3.5, "BAP Materi:")
            pdf.set_text_color(0, 0, 0)
            pdf.multi_cell(W - 30, 3.5, materi_bap if materi_bap else "-")

            only_rps, only_bap = _kata_berbeda(materi_rps, materi_bap)
            if only_rps or only_bap:
                pdf.set_text_color(220, 38, 38)
                pdf.set_font("Arial", "B", 6.5)
                if only_rps:
                    pdf.cell(30, 3.5, "Kata hanya di RPS:")
                    pdf.set_font("Arial", "", 6.5)
                    pdf.set_text_color(0, 0, 0)
                    pdf.multi_cell(W - 30, 3.5, ", ".join(sorted(only_rps)[:20]) + ("..." if len(only_rps) > 20 else ""))
                if only_bap:
                    pdf.set_text_color(220, 38, 38)
                    pdf.set_font("Arial", "B", 6.5)
                    pdf.cell(30, 3.5, "Kata hanya di BAP:")
                    pdf.set_font("Arial", "", 6.5)
                    pdf.set_text_color(0, 0, 0)
                    pdf.multi_cell(W - 30, 3.5, ", ".join(sorted(only_bap)[:20]) + ("..." if len(only_bap) > 20 else ""))

            pdf.set_text_color(30, 58, 138)
            pdf.set_font("Arial", "B", 6.5)
            pdf.cell(30, 3.5, "Keterangan:")
            pdf.set_font("Arial", "", 6.5)
            pdf.set_text_color(0, 0, 0)
            pdf.multi_cell(W - 30, 3.5, ket)
            pdf.ln(2)
            pdf.set_draw_color(*WARNA["garis"])
            pdf.line(10, pdf.get_y(), 200, pdf.get_y())
            pdf.ln(2)

    def _h_tinggi(self, pdf, cells, widths, lh):
        max_lines = 1
        for j, txt in enumerate(cells):
            if not txt:
                continue
            w = widths[j] - 1
            if w <= 0:
                continue
            lines = pdf.multi_cell(w, lh, txt, split_only=True)
            max_lines = max(max_lines, len(lines))
        return max(max_lines * lh + 0.5, 5)


def export_report(file_path, results, persen, course_name="", lecturer_name=""):
    gen = ReportGenerator()
    return gen.export_pdf(file_path, results, persen, course_name, lecturer_name)
