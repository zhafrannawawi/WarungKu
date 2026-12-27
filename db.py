# ============================================================
# DATABASE & HELPER SEDERHANA (PyMySQL + Query SQL Polos)
# Khusus menu: Login/Register, Transaksi (Kasir & Riwayat), Produk (Produk & Kategori)
# ============================================================
import json
from datetime import datetime, date
import bcrypt
import pymysql

# Pengaturan koneksi MySQL (sama dengan XAMPP)
DB_HOST = "localhost"
DB_USER = "root"
DB_PASS = ""
DB_NAME = "warungku"


def get_db():
    """Membuka koneksi baru ke database MySQL warungku."""
    conn = pymysql.connect(
        host=DB_HOST,
        user=DB_USER,
        password=DB_PASS,
        database=DB_NAME,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
    )
    with conn.cursor() as cur:
        cur.execute("SET time_zone = '+07:00'")
    return conn


# ============================================================
# HELPER PASSWORD (Kompatibel dengan bcrypt PHP $2y$ dan $2b$)
# ============================================================

def hash_password(password):
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def cek_password(password, hashed):
    if not hashed or not password:
        return False
    try:
        if hashed.startswith("$2y$"):
            hashed = "$2b$" + hashed[4:]
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


# ============================================================
# HELPER FORMAT TANGGAL, ANGKA, RUPIAH, & GENERATOR ID
# ============================================================

HARI_ID = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
BULAN_ID = [
    "", "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember"
]
BULAN_SINGKAT = [
    "", "Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
    "Jul", "Agu", "Sep", "Okt", "Nov", "Des"
]


def tanggal_id(dt=None):
    if dt is None:
        dt = datetime.now()
    return f"{HARI_ID[dt.weekday()]}, {dt.day:02d} {BULAN_ID[dt.month]} {dt.year}"


def format_tgl_singkat(val):
    if not val:
        return "-"
    if isinstance(val, str):
        val = datetime.strptime(val[:10], "%Y-%m-%d")
    return f"{val.day:02d} {BULAN_SINGKAT[val.month]} {val.year}"


def format_jam(val):
    if not val:
        return "-"
    if isinstance(val, str):
        val = datetime.strptime(val[:19], "%Y-%m-%d %H:%M:%S")
    return val.strftime("%H:%M WIB")


def fmt_date(val, php_fmt):
    if val is None:
        dt = datetime.now()
    elif isinstance(val, datetime):
        dt = val
    elif isinstance(val, date):
        dt = datetime(val.year, val.month, val.day)
    else:
        s = str(val).strip()
        if len(s) >= 19:
            dt = datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S")
        elif len(s) >= 10:
            dt = datetime.strptime(s[:10], "%Y-%m-%d")
        else:
            return s
    py_fmt = (
        php_fmt.replace("Y", "%Y")
        .replace("m", "%m")
        .replace("d", "%d")
        .replace("H", "%H")
        .replace("i", "%M")
        .replace("s", "%S")
        .replace("M", BULAN_SINGKAT[dt.month])
    )
    return dt.strftime(py_fmt)


def format_number(value):
    angka = int(round(float(value or 0)))
    return f"{angka:,}".replace(",", ".")


def format_rupiah(value):
    return "Rp " + format_number(value)


def to_json_safe(data):
    def default_converter(obj):
        if isinstance(obj, (datetime, date)):
            return obj.strftime("%Y-%m-%d %H:%M:%S") if isinstance(obj, datetime) else obj.strftime("%Y-%m-%d")
        return float(obj)
    return json.dumps(data, default=default_converter)


def generate_id(cur, table, column, prefix):
    panjang = len(prefix)
    sql = f"SELECT MAX(CAST(SUBSTRING({column}, %s + 1) AS UNSIGNED)) AS max_num FROM {table} WHERE {column} LIKE %s"
    cur.execute(sql, (panjang, prefix + "%"))
    row = cur.fetchone()
    next_num = int((row["max_num"] if row and row["max_num"] else 0)) + 1
    return f"{prefix}{next_num:03d}"


# ============================================================
# QUERY TOKO (tblstore)
# ============================================================

def store_get(conn, store_id):
    with conn.cursor() as cur:
        cur.execute("SELECT StoreID, StoreName, Address, CreatedAt FROM tblstore WHERE StoreID = %s", (store_id,))
        return cur.fetchone()


def store_update(conn, store_id, store_name, address):
    with conn.cursor() as cur:
        cur.execute("UPDATE tblstore SET StoreName = %s, Address = %s WHERE StoreID = %s", (store_name, address, store_id))
    conn.commit()


# ============================================================
# QUERY PENGGUNA (tbluser — Login, Register, Profil)
# ============================================================

def user_find_by_username(conn, username):
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM tbluser WHERE Username = %s AND DeletedAt IS NULL", (username,))
        return cur.fetchone()


def user_find_by_id(conn, user_id):
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM tbluser WHERE UserID = %s AND DeletedAt IS NULL", (user_id,))
        return cur.fetchone()


def user_find_verify(conn, email, phone_number):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM tbluser WHERE Email = %s AND PhoneNumber = %s AND DeletedAt IS NULL",
            (email, phone_number),
        )
        return cur.fetchone()


def user_update_password(conn, user_id, new_password):
    hashed = hash_password(new_password)
    with conn.cursor() as cur:
        cur.execute("UPDATE tbluser SET Password = %s WHERE UserID = %s AND DeletedAt IS NULL", (hashed, user_id))
    conn.commit()


def user_set_active(conn, user_id, is_active):
    with conn.cursor() as cur:
        cur.execute("UPDATE tbluser SET IsActive = %s WHERE UserID = %s AND DeletedAt IS NULL", (int(is_active), user_id))
    conn.commit()


def user_add_owner(conn, store_name, store_address, fullname, email, phone_number, username, password):
    if user_find_by_username(conn, username):
        return False
    try:
        with conn.cursor() as cur:
            store_id = generate_id(cur, "tblstore", "StoreID", "STR-")
            cur.execute(
                "INSERT INTO tblstore (StoreID, StoreName, Address, CreatedAt) VALUES (%s, %s, %s, NOW())",
                (store_id, store_name, store_address),
            )
            user_id = generate_id(cur, "tbluser", "UserID", "USR-")
            hashed = hash_password(password)
            cur.execute(
                """INSERT INTO tbluser (UserID, StoreID, Username, Email, Password, Fullname, PhoneNumber, Role, IsActive, CreatedAt)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, 'owner', 0, NOW())""",
                (user_id, store_id, username, email, hashed, fullname, phone_number),
            )
        conn.commit()
        return True
    except Exception:
        conn.rollback()
        return False


def user_ensure_unique(conn, store_id, username, phone_number, exclude_user_id=""):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT UserID FROM tbluser WHERE Username = %s AND UserID != %s AND DeletedAt IS NULL",
            (username, exclude_user_id),
        )
        if cur.fetchone():
            raise ValueError("Gagal: Username sudah dipakai akun lain.")

        if phone_number != "":
            cur.execute(
                "SELECT UserID FROM tbluser WHERE PhoneNumber = %s AND StoreID = %s AND UserID != %s AND DeletedAt IS NULL",
                (phone_number, store_id, exclude_user_id),
            )
            if cur.fetchone():
                raise ValueError("Gagal: Nomor telepon/WhatsApp sudah dipakai akun lain.")


def user_update_profile(conn, user_id, store_id, fullname, username, email, phone_number, new_password=""):
    user_ensure_unique(conn, store_id, username, phone_number, user_id)
    with conn.cursor() as cur:
        cur.execute(
            """UPDATE tbluser SET Fullname = %s, Username = %s, Email = %s, PhoneNumber = %s
               WHERE UserID = %s AND StoreID = %s AND DeletedAt IS NULL""",
            (fullname, username, email, phone_number, user_id, store_id),
        )
    conn.commit()
    if new_password != "":
        user_update_password(conn, user_id, new_password)


# ============================================================
# QUERY KATEGORI (tblcategory)
# ============================================================

def category_get_all(conn, store_id, only_active=False):
    active_filter = " AND c.IsActive = 1" if only_active else ""
    sql = f"""SELECT c.*, COUNT(p.ProductID) AS ProductCount
              FROM tblcategory c
              LEFT JOIN tblproduct p ON c.CategoryID = p.CategoryID AND p.DeletedAt IS NULL
              WHERE c.StoreID = %s AND c.DeletedAt IS NULL{active_filter}
              GROUP BY c.CategoryID
              ORDER BY c.CategoryName ASC"""
    with conn.cursor() as cur:
        cur.execute(sql, (store_id,))
        return cur.fetchall()


def category_name_exists(conn, store_id, category_name, exclude_id=""):
    with conn.cursor() as cur:
        cur.execute(
            """SELECT CategoryID FROM tblcategory
               WHERE StoreID = %s AND LOWER(CategoryName) = LOWER(%s) AND CategoryID != %s AND DeletedAt IS NULL""",
            (store_id, category_name, exclude_id),
        )
        return cur.fetchone() is not None


def category_add(conn, store_id, category_name):
    if category_name_exists(conn, store_id, category_name):
        raise ValueError("Gagal: Nama kategori sudah ada.")
    with conn.cursor() as cur:
        cat_id = generate_id(cur, "tblcategory", "CategoryID", "CAT-")
        cur.execute(
            "INSERT INTO tblcategory (CategoryID, StoreID, CategoryName, IsActive, CreatedAt) VALUES (%s, %s, %s, 1, NOW())",
            (cat_id, store_id, category_name),
        )
    conn.commit()


def category_update(conn, category_id, store_id, category_name, is_active=1):
    if category_name_exists(conn, store_id, category_name, category_id):
        raise ValueError("Gagal: Nama kategori sudah dipakai.")
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE tblcategory SET CategoryName = %s, IsActive = %s WHERE CategoryID = %s AND StoreID = %s AND DeletedAt IS NULL",
            (category_name, int(is_active), category_id, store_id),
        )
    conn.commit()


def category_delete(conn, category_id, store_id):
    with conn.cursor() as cur:
        cur.execute("UPDATE tblcategory SET DeletedAt = NOW() WHERE CategoryID = %s AND StoreID = %s", (category_id, store_id))
    conn.commit()


# ============================================================
# QUERY PRODUK (tblproduct)
# ============================================================

def product_get_all(conn, store_id, only_active=False):
    active_filter = " AND p.IsActive = 1" if only_active else ""
    sql = f"""SELECT p.*, c.CategoryName
              FROM tblproduct p
              LEFT JOIN tblcategory c ON p.CategoryID = c.CategoryID
              WHERE p.StoreID = %s AND p.DeletedAt IS NULL{active_filter}
              ORDER BY p.ProductName ASC"""
    with conn.cursor() as cur:
        cur.execute(sql, (store_id,))
        return cur.fetchall()


def product_name_exists(conn, store_id, name, exclude_id=""):
    with conn.cursor() as cur:
        cur.execute(
            """SELECT ProductID FROM tblproduct
               WHERE StoreID = %s AND LOWER(ProductName) = LOWER(%s) AND ProductID != %s AND DeletedAt IS NULL""",
            (store_id, name, exclude_id),
        )
        return cur.fetchone() is not None


def product_add(conn, store_id, data):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT CategoryID FROM tblcategory WHERE CategoryID = %s AND StoreID = %s AND DeletedAt IS NULL",
            (data["category_id"], store_id),
        )
        if not cur.fetchone():
            raise ValueError("Gagal: Kategori tidak ditemukan atau sudah dihapus.")

        if product_name_exists(conn, store_id, data["name"]):
            raise ValueError("Gagal: Nama produk sudah ada.")

        prod_id = generate_id(cur, "tblproduct", "ProductID", "PRD-")
        cur.execute(
            """INSERT INTO tblproduct (ProductID, StoreID, CategoryID, ProductName, Unit, PurchasePrice, SellingPrice, Stock, MinimumStock, Location, IsActive, CreatedAt)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 1, NOW())""",
            (
                prod_id, store_id, data["category_id"], data["name"], data["unit"],
                data["purchase_price"], data["selling_price"], data["stock"], data["min_stock"], data["location"],
            ),
        )
    conn.commit()


def product_update(conn, product_id, store_id, data, is_active=1):
    if product_name_exists(conn, store_id, data["name"], product_id):
        raise ValueError("Gagal: Nama produk sudah dipakai.")
    with conn.cursor() as cur:
        cur.execute(
            """UPDATE tblproduct
               SET CategoryID = %s, ProductName = %s, Unit = %s, PurchasePrice = %s, SellingPrice = %s,
                   Stock = %s, MinimumStock = %s, Location = %s, IsActive = %s
               WHERE ProductID = %s AND StoreID = %s AND DeletedAt IS NULL""",
            (
                data["category_id"], data["name"], data["unit"], data["purchase_price"], data["selling_price"],
                data["stock"], data["min_stock"], data["location"], int(is_active), product_id, store_id,
            ),
        )
    conn.commit()


def product_delete(conn, product_id, store_id):
    with conn.cursor() as cur:
        cur.execute("UPDATE tblproduct SET DeletedAt = NOW() WHERE ProductID = %s AND StoreID = %s", (product_id, store_id))
    conn.commit()


def product_get_low_stock(conn, store_id):
    sql = """SELECT ProductID, ProductName, Stock, MinimumStock, Unit, Location
             FROM tblproduct
             WHERE StoreID = %s AND DeletedAt IS NULL AND IsActive = 1 AND Stock <= MinimumStock
             ORDER BY Stock ASC, ProductName ASC"""
    with conn.cursor() as cur:
        cur.execute(sql, (store_id,))
        return cur.fetchall()


# ============================================================
# QUERY TRANSAKSI (tbltransaction & tbltransactiondetail)
# ============================================================

def transaction_get_history(conn, store_id, from_date, to_date):
    start = from_date + " 00:00:00"
    end = to_date + " 23:59:59"
    sql = """SELECT t.*, u.Fullname AS CashierName
             FROM tbltransaction t
             LEFT JOIN tbluser u ON t.UserID = u.UserID
             WHERE t.StoreID = %s AND t.TransactionDate BETWEEN %s AND %s
             ORDER BY t.TransactionDate DESC"""
    with conn.cursor() as cur:
        cur.execute(sql, (store_id, start, end))
        trx_list = cur.fetchall()

        if not trx_list:
            return []

        ids = [t["TransactionID"] for t in trx_list]
        placeholders = ",".join(["%s"] * len(ids))
        cur.execute(
            f"""SELECT td.*, p.ProductName, p.Unit
                FROM tbltransactiondetail td
                LEFT JOIN tblproduct p ON td.ProductID = p.ProductID
                WHERE td.TransactionID IN ({placeholders})""",
            ids,
        )
        all_items = cur.fetchall()

    grouped = {}
    for item in all_items:
        grouped.setdefault(item["TransactionID"], []).append(item)

    for trx in trx_list:
        trx["Items"] = grouped.get(trx["TransactionID"], [])
    return trx_list


def transaction_create(conn, store_id, user_id, payment_method, amount_paid, items):
    if not items:
        raise ValueError("Keranjang belanja masih kosong.")
    if payment_method not in ("cash", "qris"):
        raise ValueError("Metode pembayaran tidak valid.")

    try:
        with conn.cursor() as cur:
            total_amount = 0.0
            prepared_rows = []

            for it in items:
                pid = str(it.get("id", "")).strip()
                qty = int(it.get("qty", 0))
                if pid == "" or qty <= 0:
                    continue

                cur.execute(
                    "SELECT * FROM tblproduct WHERE ProductID = %s AND StoreID = %s AND DeletedAt IS NULL AND IsActive = 1 FOR UPDATE",
                    (pid, store_id),
                )
                prod = cur.fetchone()
                if not prod:
                    raise ValueError("Produk tidak ditemukan atau non-aktif.")
                if int(prod["Stock"]) < qty:
                    raise ValueError(f"Stok {prod['ProductName']} tidak mencukupi (tersisa {prod['Stock']} {prod['Unit']}).")

                sell_price = float(prod["SellingPrice"])
                buy_price = float(prod["PurchasePrice"])
                subtotal = sell_price * qty
                total_amount += subtotal

                prepared_rows.append({
                    "product_id": pid,
                    "qty": qty,
                    "sell_price": sell_price,
                    "buy_price": buy_price,
                    "subtotal": subtotal,
                })

            if not prepared_rows:
                raise ValueError("Tidak ada item valid di keranjang.")

            amount_paid = total_amount if payment_method == "qris" else float(amount_paid)
            if amount_paid < total_amount:
                raise ValueError("Nominal uang diterima kurang dari total tagihan.")

            change_amount = amount_paid - total_amount
            trx_id = generate_id(cur, "tbltransaction", "TransactionID", "TRX-" + datetime.now().strftime("%Y%m%d") + "-")

            cur.execute(
                """INSERT INTO tbltransaction (TransactionID, StoreID, UserID, TransactionDate, TotalAmount, AmountPaid, ChangeAmount, PaymentMethod)
                   VALUES (%s, %s, %s, NOW(), %s, %s, %s, %s)""",
                (trx_id, store_id, user_id, total_amount, amount_paid, change_amount, payment_method),
            )

            for r in prepared_rows:
                detail_id = generate_id(cur, "tbltransactiondetail", "TransactionDetailID", "TRD-")
                cur.execute(
                    """INSERT INTO tbltransactiondetail (TransactionDetailID, TransactionID, ProductID, Quantity, SellingPriceAtTransaction, PurchasePriceAtTransaction, Subtotal)
                       VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                    (detail_id, trx_id, r["product_id"], r["qty"], r["sell_price"], r["buy_price"], r["subtotal"]),
                )
                cur.execute(
                    "UPDATE tblproduct SET Stock = Stock - %s WHERE ProductID = %s AND StoreID = %s",
                    (r["qty"], r["product_id"], store_id),
                )

        conn.commit()
        return trx_id
    except Exception:
        conn.rollback()
        raise


def transaction_get_receipt(conn, trx_id, store_id):
    with conn.cursor() as cur:
        cur.execute(
            """SELECT t.*, u.Fullname AS CashierName
               FROM tbltransaction t
               LEFT JOIN tbluser u ON t.UserID = u.UserID
               WHERE t.TransactionID = %s AND t.StoreID = %s""",
            (trx_id, store_id),
        )
        trx = cur.fetchone()
        if not trx:
            return None

        cur.execute(
            """SELECT td.*, p.ProductName, p.Unit
               FROM tbltransactiondetail td
               LEFT JOIN tblproduct p ON td.ProductID = p.ProductID
               WHERE td.TransactionID = %s""",
            (trx_id,),
        )
        trx["Items"] = cur.fetchall()
    return trx
