import pymysql
import pymysql.cursors
import datetime

_connection = None

def get_connection():
    global _connection
    if _connection is not None:
        try:
            _connection.ping()
            return _connection
        except pymysql.Error:
            _connection = None
    try:
        _connection = pymysql.connect(
            host='localhost',
            user='root',
            password='',
            database='pbo_rps_bap',
            connect_timeout=5,
            charset='utf8mb4',
        )
        return _connection
    except pymysql.Error as e:
        print(f"[DB ERROR] Gagal menghubungkan ke MySQL: {e}")
        return None

def close_connection():
    global _connection
    if _connection:
        _connection.close()
    _connection = None

def init_database():
    try:
        conn = pymysql.connect(
            host='localhost', user='root', password='',
            connect_timeout=5, charset='utf8mb4',
        )
        cursor = conn.cursor()
        cursor.execute("CREATE DATABASE IF NOT EXISTS pbo_rps_bap")
        cursor.close()
        conn.close()
    except pymysql.Error as e:
        print(f"[DB ERROR] Gagal menginisialisasi Database induk: {e}")
        return

    conn = get_connection()
    if conn is None:
        return

    try:
        cursor = conn.cursor()
        try:
            cursor.execute("DESCRIBE rps")
            cols = [col[0] for col in cursor.fetchall()]
            if 'pokok_raw' not in cols:
                print("[DB INFO] Skema lama terdeteksi. Melakukan migrasi ulang tabel...")
                cursor.execute("DROP TABLE IF EXISTS validasi_overrides")
                cursor.execute("DROP TABLE IF EXISTS bap")
                cursor.execute("DROP TABLE IF EXISTS rps")
        except pymysql.Error:
            pass

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS rps (
            pertemuan INT PRIMARY KEY,
            pokok_raw TEXT NOT NULL,
            materi_raw TEXT NOT NULL,
            pokok_processed TEXT NOT NULL,
            materi_processed TEXT NOT NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS bap (
            pertemuan INT PRIMARY KEY,
            tanggal DATE NOT NULL,
            pokok_raw TEXT NOT NULL,
            materi_raw TEXT NOT NULL,
            pokok_processed TEXT NOT NULL,
            materi_processed TEXT NOT NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS validasi_overrides (
            pertemuan INT PRIMARY KEY,
            status_override VARCHAR(50) NOT NULL,
            keterangan_override TEXT NOT NULL,
            FOREIGN KEY (pertemuan) REFERENCES rps(pertemuan) ON DELETE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS log_aktivitas (
            id INT AUTO_INCREMENT PRIMARY KEY,
            timestamp DATETIME NOT NULL,
            aksi VARCHAR(50) NOT NULL,
            detail TEXT NOT NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        """)
        conn.commit()
        print("[DB INFO] Database dan struktur tabel rps/bap/overrides berhasil diamankan.")
    except pymysql.Error as e:
        print(f"[DB ERROR] Gagal membuat struktur tabel: {e}")
    finally:
        if conn:
            cursor.close()

def execute_query(query, params=None, commit=True):
    conn = get_connection()
    if conn is None:
        return False
    try:
        cursor = conn.cursor()
        cursor.execute(query, params or ())
        if commit:
            conn.commit()
        return True
    except pymysql.Error as e:
        print(f"[DB ERROR] Eksekusi query gagal: {e}")
        return False

def execute_many(query, params_list, commit=True):
    conn = get_connection()
    if conn is None:
        return False
    try:
        cursor = conn.cursor()
        cursor.executemany(query, params_list)
        if commit:
            conn.commit()
        return True
    except pymysql.Error as e:
        print(f"[DB ERROR] Batch eksekusi gagal: {e}")
        return False

def fetch_all(query, params=None):
    conn = get_connection()
    if conn is None:
        return []
    try:
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        cursor.execute(query, params or ())
        return cursor.fetchall()
    except pymysql.Error as e:
        print(f"[DB ERROR] Gagal mengambil data (Fetch All): {e}")
        return []

def reset_all_data():
    conn = get_connection()
    if conn is None:
        return False
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM validasi_overrides")
        cursor.execute("DELETE FROM bap")
        cursor.execute("DELETE FROM rps")
        conn.commit()
        print("[DB INFO] Fitur Reset Sukses: Tabel rps, bap, dan overrides telah dikosongkan.")
        return True
    except pymysql.Error as e:
        print(f"[DB ERROR] Reset gagal: {e}")
        conn.rollback()
        return False

def catat_aktivitas(aksi, detail):
    conn = get_connection()
    if conn is None:
        return False
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO log_aktivitas (timestamp, aksi, detail) VALUES (%s, %s, %s)",
            (datetime.datetime.now(), aksi[:50], detail),
        )
        conn.commit()
        return True
    except pymysql.Error as e:
        print(f"[DB ERROR] Gagal mencatat aktivitas: {e}")
        return False

def fetch_aktivitas(search=None):
    conn = get_connection()
    if conn is None:
        return []
    try:
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        if search and search.strip():
            like = f"%{search.strip()}%"
            cursor.execute(
                "SELECT timestamp, aksi, detail FROM log_aktivitas "
                "WHERE aksi LIKE %s OR detail LIKE %s ORDER BY id DESC LIMIT 500",
                (like, like),
            )
        else:
            cursor.execute(
                "SELECT timestamp, aksi, detail FROM log_aktivitas ORDER BY id DESC LIMIT 500"
            )
        return cursor.fetchall()
    except pymysql.Error as e:
        print(f"[DB ERROR] Gagal mengambil log aktivitas: {e}")
        return []

def hapus_aktivitas():
    conn = get_connection()
    if conn is None:
        return False
    try:
        cursor = conn.cursor()
        cursor.execute("TRUNCATE TABLE log_aktivitas")
        conn.commit()
        return True
    except pymysql.Error as e:
        print(f"[DB ERROR] Gagal menghapus log aktivitas: {e}")
        return False

if __name__ == "__main__":
    init_database()
