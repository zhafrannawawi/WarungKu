# ============================================================
# WARUNGKU — APLIKASI WEB PYTHON FLASK SEDERHANA
# Menu: Login/Register, Transaksi (Kasir & Riwayat), Produk (Daftar Produk & Kategori)
# Menjalankan: python app.py -> http://localhost:5000
# ============================================================
import json
import re
from datetime import date
from flask import Flask, render_template, request, redirect, session

import db

# Inisialisasi Flask (static_folder diarahkan ke assets/ agar CSS/JS/logo tetap sama)
app = Flask(__name__, static_folder="assets", static_url_path="/assets")
app.secret_key = "warungku-rahasia-sederhana-2026"

# Daftarkan fungsi helper ke Jinja2 agar bisa langsung dipanggil di template HTML
app.jinja_env.globals.update(
    format_rupiah=db.format_rupiah,
    format_number=db.format_number,
    format_tgl_singkat=db.format_tgl_singkat,
    format_jam=db.format_jam,
    fmt_date=db.fmt_date,
    to_json_safe=db.to_json_safe,
    round=round,
    ucfirst=lambda s: str(s or "").capitalize(),
    strtolower=lambda s: str(s or "").lower(),
    strtoupper=lambda s: str(s or "").upper(),
)


# ============================================================
# HELPER SESSION, ALERT, & CEK LOGIN
# ============================================================

def set_alert(alert_type, message):
    session["alert"] = {"type": alert_type, "message": message}


def get_alert():
    return session.pop("alert", None)


def home_page_url(role=None):
    active_role = role if role else session.get("role", "")
    return "/owner/kasir" if active_role == "owner" else "/cashier/kasir"


def get_date_range():
    today = date.today()
    from_date = request.args.get("from", today.strftime("%Y-%m-01"))
    to_date = request.args.get("to", today.strftime("%Y-%m-%d"))
    if from_date > to_date:
        from_date, to_date = to_date, from_date
    return from_date, to_date


def cek_login(conn, role=None):
    """Cek apakah user sudah login, sesuai role, dan IsActive == 1."""
    user_id = session.get("user_id")
    if not user_id or (role is not None and session.get("role") != role):
        return None
    active_user = db.user_find_by_id(conn, user_id)
    if not active_user or int(active_user["IsActive"]) != 1:
        session.clear()
        return None
    return session.get("store_id", "")


def global_context(conn, page_title, page_name):
    """Data global untuk header, sidebar, dan modal."""
    role = session.get("role", "owner")
    user_id = session.get("user_id", "")
    store_id = session.get("store_id", "")
    store_info = db.store_get(conn, store_id) or {} if store_id else {}
    user_info = db.user_find_by_id(conn, user_id) or {} if user_id else {}
    notif_low_stock = db.product_get_low_stock(conn, store_id) if store_id else []

    return {
        "page_title": page_title,
        "page_name": page_name,
        "role": role,
        "role_prefix": "/owner" if role == "owner" else "/cashier",
        "home_url": home_page_url(role),
        "username": session.get("user_name", "User"),
        "store_name": session.get("store_name", "WarungKu"),
        "store_info": store_info,
        "user_info": user_info,
        "notif_low_stock": notif_low_stock,
        "notif_count": len(notif_low_stock),
        "alert": get_alert(),
    }


@app.after_request
def no_cache(response):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    return response


# ============================================================
# ROUTE UTAMA & AUTENTIKASI (LOGIN, REGISTER, LOGOUT, PROFIL)
# ============================================================

@app.route("/")
def home():
    if session.get("user_id"):
        return redirect(home_page_url())
    return redirect("/login")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(home_page_url())

    error_text = ""
    success_text = "Registrasi berhasil, silakan masuk." if request.args.get("registered") else ""
    modal_error = ""
    reset_user_id = None

    if request.method == "POST":
        action = request.form.get("action", "login")
        conn = db.get_db()
        try:
            # 1. Login Biasa
            if action == "login":
                username = request.form.get("user_name", "").strip()
                password = request.form.get("user_password", "")
                user_data = db.user_find_by_username(conn, username)

                if not user_data:
                    error_text = "Username atau password salah."
                elif db.cek_password(password, user_data["Password"]):
                    session["user_id"] = user_data["UserID"]
                    session["user_name"] = user_data["Username"]
                    session["full_name"] = user_data["Fullname"]
                    session["role"] = user_data["Role"]
                    session["store_id"] = user_data["StoreID"]

                    db.user_set_active(conn, user_data["UserID"], 1)
                    store = db.store_get(conn, user_data["StoreID"])
                    session["store_name"] = store["StoreName"] if store else "WarungKu"

                    return redirect(home_page_url(user_data["Role"]))
                elif password != "" and password == (user_data["PhoneNumber"] or "") and user_data["Password"] == user_data["PhoneNumber"]:
                    reset_user_id = user_data["UserID"]
                else:
                    error_text = "Username atau password salah."

            # 2. Verifikasi Lupa Password
            elif action == "verify_reset":
                email = request.form.get("reset_email", "").strip()
                phone = request.form.get("reset_phone", "").strip()
                user_data = db.user_find_verify(conn, email, phone)
                if user_data:
                    reset_user_id = user_data["UserID"]
                else:
                    modal_error = "Email atau No. WhatsApp tidak cocok dengan akun manapun."

            # 3. Simpan Password Baru
            elif action == "save_new_password":
                uid = request.form.get("reset_user_id", "").strip()
                new_pass = request.form.get("new_password", "")
                pass_again = request.form.get("confirm_new_password", "")

                if uid == "":
                    modal_error = "Sesi reset tidak valid."
                elif len(new_pass) < 6:
                    modal_error = "Password baru minimal 6 karakter."
                    reset_user_id = uid
                elif new_pass != pass_again:
                    modal_error = "Konfirmasi password baru tidak cocok."
                    reset_user_id = uid
                else:
                    db.user_update_password(conn, uid, new_pass)
                    success_text = "Password berhasil diubah! Silakan masuk dengan password baru."
        finally:
            conn.close()

    return render_template(
        "auth/login.html",
        page_title="Masuk",
        error_text=error_text,
        success_text=success_text,
        modal_error=modal_error,
        reset_user_id=reset_user_id,
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(home_page_url())

    error_text = ""
    old_input = {}

    if request.method == "POST":
        store_name = request.form.get("store_name", "").strip()
        store_address = request.form.get("store_address", "").strip()
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        phone_number = request.form.get("phone_number", "").strip()
        user_name = request.form.get("user_name", "").strip()
        password = request.form.get("user_password", "")
        pass_again = request.form.get("password_again", "")

        old_input = {
            "store_name": store_name, "store_address": store_address, "full_name": full_name,
            "email": email, "phone_number": phone_number, "user_name": user_name,
        }

        if not all([store_name, full_name, user_name, email, phone_number]):
            error_text = "Semua data bertanda bintang (*) wajib diisi."
        elif len(password) < 6:
            error_text = "Password minimal 6 karakter."
        elif password != pass_again:
            error_text = "Konfirmasi password tidak cocok."
        else:
            conn = db.get_db()
            try:
                saved = db.user_add_owner(conn, store_name, store_address, full_name, email, phone_number, user_name, password)
                if saved:
                    return redirect("/login?registered=1")
                error_text = "Gagal mendaftar. Username mungkin sudah dipakai."
            finally:
                conn.close()

    return render_template("auth/register.html", page_title="Daftar Warung Baru", error_text=error_text, old_input=old_input)


@app.route("/logout")
def logout():
    if session.get("user_id"):
        conn = db.get_db()
        try:
            db.user_set_active(conn, session["user_id"], 0)
        finally:
            conn.close()
    session.clear()
    return redirect("/login")


@app.route("/profile/update", methods=["POST"])
def profile_update():
    conn = db.get_db()
    try:
        store_id = cek_login(conn)
        if not store_id:
            return redirect("/login")

        user_id = session["user_id"]
        fullname = request.form.get("full_name", "").strip()
        username = request.form.get("user_name", "").strip()
        email = request.form.get("email", "").strip()
        phone_number = request.form.get("phone_number", "").strip()
        old_password = request.form.get("old_password", "")
        new_password = request.form.get("new_password", "")

        if fullname == "" or username == "":
            raise ValueError("Nama lengkap dan username wajib diisi.")

        if new_password != "":
            if len(new_password) < 6:
                raise ValueError("Password baru minimal 6 karakter.")
            current = db.user_find_by_id(conn, user_id)
            if not current or not db.cek_password(old_password, current["Password"]):
                raise ValueError("Password saat ini tidak sesuai.")

        db.user_update_profile(conn, user_id, store_id, fullname, username, email, phone_number, new_password)
        session["full_name"] = fullname
        session["user_name"] = username
        set_alert("success", "Profil akun berhasil diperbarui!")
    except Exception as e:
        set_alert("danger", str(e))
    finally:
        conn.close()

    return redirect(request.referrer or home_page_url())


@app.route("/owner/store", methods=["POST"])
def owner_store_update():
    conn = db.get_db()
    try:
        store_id = cek_login(conn, "owner")
        if not store_id:
            return redirect("/login")

        store_name = request.form.get("store_name", "").strip()
        address = request.form.get("address", "").strip()
        if store_name == "":
            raise ValueError("Nama toko tidak boleh kosong.")

        db.store_update(conn, store_id, store_name, address)
        session["store_name"] = store_name
        set_alert("success", "Profil toko berhasil diperbarui!")
    except Exception as e:
        set_alert("danger", str(e))
    finally:
        conn.close()

    return redirect(request.referrer or "/owner/kasir")


# ============================================================
# MENU PRODUK: KATEGORI & DAFTAR PRODUK
# ============================================================

@app.route("/owner/kategori", methods=["GET", "POST"])
def owner_kategori():
    conn = db.get_db()
    try:
        store_id = cek_login(conn, "owner")
        if not store_id:
            return redirect("/login")

        if request.method == "POST":
            action = request.form.get("action", "").strip()
            try:
                if action == "tambah":
                    name = request.form.get("category_name", "").strip()
                    if name == "":
                        raise ValueError("Nama kategori tidak boleh kosong.")
                    db.category_add(conn, store_id, name)
                    set_alert("success", "Kategori baru berhasil ditambahkan!")
                elif action == "edit":
                    cid = request.form.get("category_id", "").strip()
                    name = request.form.get("category_name", "").strip()
                    is_active = int(request.form.get("is_active", 1))
                    if cid == "" or name == "":
                        raise ValueError("Data kategori tidak lengkap.")
                    db.category_update(conn, cid, store_id, name, is_active)
                    set_alert("success", "Kategori berhasil diperbarui!")
                elif action == "hapus":
                    cid = request.form.get("category_id", "").strip()
                    if cid == "":
                        raise ValueError("ID kategori tidak valid.")
                    db.category_delete(conn, cid, store_id)
                    set_alert("success", "Kategori berhasil dihapus!")
            except Exception as e:
                set_alert("danger", str(e))
            return redirect("/owner/kategori")

        category_list = db.category_get_all(conn, store_id)
        total_produk_terdaftar = sum(int(c["ProductCount"]) for c in category_list)
        kategori_terbanyak = "-"
        max_produk = 0
        for c in category_list:
            if int(c["ProductCount"]) > max_produk:
                max_produk = int(c["ProductCount"])
                kategori_terbanyak = c["CategoryName"]

        ctx = global_context(conn, "Kategori Produk", "kategori")
        ctx.update({
            "category_list": category_list,
            "total_kategori": len(category_list),
            "total_produk_terdaftar": total_produk_terdaftar,
            "kategori_terbanyak": kategori_terbanyak,
            "max_produk": max_produk,
        })
        return render_template("owner/kategori.html", **ctx)
    finally:
        conn.close()


@app.route("/owner/produk", methods=["GET", "POST"])
@app.route("/cashier/produk", methods=["GET", "POST"])
def shared_daftar_produk():
    conn = db.get_db()
    try:
        store_id = cek_login(conn)
        if not store_id:
            return redirect("/login")

        is_owner = session.get("role") == "owner"

        if request.method == "POST":
            if not is_owner:
                return redirect("/cashier/produk")

            action = request.form.get("action", "").strip()
            try:
                if action in ("tambah", "edit"):
                    data = {
                        "category_id": request.form.get("category_id", "").strip(),
                        "name": request.form.get("name", "").strip(),
                        "unit": request.form.get("unit", "").strip(),
                        "purchase_price": float(request.form.get("purchase_price", 0) or 0),
                        "selling_price": float(request.form.get("selling_price", 0) or 0),
                        "stock": int(request.form.get("stock", 0) or 0),
                        "min_stock": int(request.form.get("min_stock", 0) or 0),
                        "location": request.form.get("location", "").strip(),
                    }
                    if data["name"] == "":
                        raise ValueError("Nama produk wajib diisi.")
                    if data["unit"] == "":
                        raise ValueError("Satuan produk wajib diisi.")
                    if data["purchase_price"] < 0 or data["selling_price"] < 0:
                        raise ValueError("Harga tidak boleh bernilai negatif.")
                    if data["stock"] < 0 or data["min_stock"] < 0:
                        raise ValueError("Stok tidak boleh bernilai negatif.")
                    if data["category_id"] == "":
                        raise ValueError("Kategori wajib dipilih.")

                    if action == "tambah":
                        db.product_add(conn, store_id, data)
                        set_alert("success", "Produk baru berhasil ditambahkan!")
                    else:
                        pid = request.form.get("product_id", "").strip()
                        is_active = int(request.form.get("is_active", 1))
                        if pid == "":
                            raise ValueError("Data produk tidak valid.")
                        db.product_update(conn, pid, store_id, data, is_active)
                        set_alert("success", "Data produk berhasil diperbarui!")
                elif action == "hapus":
                    pid = request.form.get("product_id", "").strip()
                    if pid == "":
                        raise ValueError("ID produk tidak valid.")
                    db.product_delete(conn, pid, store_id)
                    set_alert("success", "Produk berhasil dihapus!")
            except Exception as e:
                set_alert("danger", str(e))
            return redirect("/owner/produk")

        product_list = db.product_get_all(conn, store_id)
        category_list = db.category_get_all(conn, store_id)

        total_nilai_stok = sum(float(p["Stock"]) * float(p["PurchasePrice"]) for p in product_list)
        low_items = [p for p in product_list if int(p["Stock"]) <= int(p["MinimumStock"])]

        ctx = global_context(conn, "Daftar Produk", "product")
        ctx.update({
            "is_owner": is_owner,
            "product_list": product_list,
            "category_list": category_list,
            "total_produk": len(product_list),
            "total_nilai_stok": total_nilai_stok,
            "stok_menipis": len(low_items),
            "produk_kritis_nama": low_items[0]["ProductName"] if low_items else "-",
            "total_kategori": len(category_list),
        })
        return render_template("shared/daftar_produk.html", **ctx)
    finally:
        conn.close()


# ============================================================
# MENU TRANSAKSI: KASIR (POS) & RIWAYAT TRANSAKSI
# ============================================================

@app.route("/owner/kasir", methods=["GET", "POST"])
@app.route("/cashier/kasir", methods=["GET", "POST"])
def shared_kasir():
    conn = db.get_db()
    try:
        store_id = cek_login(conn)
        if not store_id:
            return redirect("/login")

        role = session.get("role", "kasir")
        kasir_url = "/owner/kasir" if role == "owner" else "/cashier/kasir"

        if request.method == "POST":
            try:
                items = json.loads(request.form.get("cart_items", "[]"))
                payment_method = request.form.get("payment_method", "cash").strip()
                amount_str = re.sub(r"\D", "", request.form.get("amount_paid", "0"))
                amount_paid = float(amount_str or 0)

                if not isinstance(items, list) or len(items) == 0:
                    raise ValueError("Keranjang belanja masih kosong.")

                new_trx_id = db.transaction_create(conn, store_id, session["user_id"], payment_method, amount_paid, items)
                return redirect(f"{kasir_url}?receipt={new_trx_id}")
            except Exception as e:
                set_alert("danger", str(e))
                return redirect(kasir_url)

        product_list = db.product_get_all(conn, store_id, True)
        category_list = db.category_get_all(conn, store_id, True)
        receipt_id = request.args.get("receipt", "").strip()
        receipt_data = db.transaction_get_receipt(conn, receipt_id, store_id) if receipt_id else None

        ctx = global_context(conn, "Kasir", "kasir")
        ctx.update({
            "kasir_url": kasir_url,
            "product_list": product_list,
            "category_list": category_list,
            "receipt_data": receipt_data,
            "tanggal_hari_ini": db.tanggal_id(),
        })
        return render_template("shared/kasir.html", **ctx)
    finally:
        conn.close()


@app.route("/owner/transaksi")
@app.route("/cashier/transaksi")
def shared_transaksi():
    conn = db.get_db()
    try:
        store_id = cek_login(conn)
        if not store_id:
            return redirect("/login")

        from_date, to_date = get_date_range()
        trx_list = db.transaction_get_history(conn, store_id, from_date, to_date)

        total_omzet = sum(float(t["TotalAmount"]) for t in trx_list)
        total_tunai = sum(float(t["TotalAmount"]) for t in trx_list if t["PaymentMethod"] == "cash")
        total_qris = sum(float(t["TotalAmount"]) for t in trx_list if t["PaymentMethod"] == "qris")

        ctx = global_context(conn, "Riwayat Transaksi", "transaksi")
        ctx.update({
            "from_date": from_date, "to_date": to_date,
            "trx_list": trx_list, "total_trx": len(trx_list),
            "total_omzet": total_omzet, "total_tunai": total_tunai, "total_qris": total_qris,
        })
        return render_template("shared/transaksi.html", **ctx)
    finally:
        conn.close()


@app.errorhandler(404)
def page_not_found(e):
    return render_template("404.html", home_url=home_page_url() if session.get("user_id") else "/login"), 404


if __name__ == "__main__":
    print("Menjalankan WarungKu (Python Flask) di http://localhost:5000 ...")
    app.run(debug=True, host="127.0.0.1", port=5000)
