# ============================================================
# WARUNGKU — APLIKASI WEB PYTHON FLASK SEDERHANA
# Menjalankan: python app.py -> http://localhost:5000
# ============================================================
import json
import re
from datetime import date, datetime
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


def dashboard_url(role=None):
    active_role = role if role else session.get("role", "")
    return "/owner/dashboard" if active_role == "owner" else "/cashier/dashboard"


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
    """Data global untuk header, sidebar, dan modal (notifikasi, profil warung & akun)."""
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
        "home_url": dashboard_url(role),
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
# ROUTE UTAMA & AUTENTIKASI (F001, F002, F003)
# ============================================================

@app.route("/")
def home():
    if session.get("user_id"):
        return redirect(dashboard_url())
    return redirect("/login")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(dashboard_url())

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

                    return redirect(dashboard_url(user_data["Role"]))
                elif password != "" and password == (user_data["PhoneNumber"] or "") and user_data["Password"] == user_data["PhoneNumber"]:
                    # Login pertama kasir pakai nomor HP -> munculkan modal buat password baru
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
        return redirect(dashboard_url())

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

    return redirect(request.referrer or dashboard_url())


# ============================================================
# ROUTE KHUSUS OWNER (F004, F005, F010, F012, F014)
# ============================================================

@app.route("/owner/dashboard")
def owner_dashboard():
    conn = db.get_db()
    try:
        store_id = cek_login(conn, "owner")
        if not store_id:
            return redirect("/login")

        summary = db.transaction_get_today_summary(conn, store_id)
        recent_trx = db.transaction_get_today_recent(conn, store_id, 5)
        top_today = db.transaction_get_today_top_products(conn, store_id, 5)

        omzet = float(summary["omzet"] or 0)
        total_trx = int(summary["total_trx"] or 0)
        rata_trx = omzet / total_trx if total_trx > 0 else 0
        margin_pct = round((float(summary["laba_bersih"]) / omzet) * 100) if omzet > 0 else 0

        all_products = db.product_get_all(conn, store_id)
        low_stock_list = [p for p in all_products if int(p["Stock"]) <= int(p["MinimumStock"])][:5]

        ctx = global_context(conn, "Dashboard Harian", "dashboard")
        ctx.update({
            "summary": summary,
            "recent_trx": recent_trx,
            "top_today": top_today,
            "rata_trx": rata_trx,
            "margin_pct": margin_pct,
            "total_katalog": len(all_products),
            "low_stock_list": low_stock_list,
            "tanggal_hari_ini": db.tanggal_id(),
        })
        return render_template("owner/dashboard.html", **ctx)
    finally:
        conn.close()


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

    return redirect(request.referrer or "/owner/dashboard")


@app.route("/owner/akun-kasir", methods=["GET", "POST"])
def owner_akun_kasir():
    conn = db.get_db()
    try:
        store_id = cek_login(conn, "owner")
        if not store_id:
            return redirect("/login")

        if request.method == "POST":
            action = request.form.get("action", "").strip()
            try:
                if action in ("tambah", "edit"):
                    full_name = request.form.get("full_name", "").strip()
                    user_name = request.form.get("user_name", "").strip()
                    email = request.form.get("email", "").strip()
                    phone_number = request.form.get("phone_number", "").strip()
                    if full_name == "" or user_name == "":
                        raise ValueError("Nama lengkap dan username wajib diisi.")

                    if action == "tambah":
                        db.user_add_cashier(conn, store_id, full_name, user_name, email, phone_number)
                        set_alert("success", "Akun kasir berhasil ditambahkan!")
                    else:
                        uid = request.form.get("user_id", "").strip()
                        if uid == "":
                            raise ValueError("Data kasir tidak lengkap.")
                        db.user_update_cashier(conn, uid, store_id, full_name, user_name, email, phone_number)
                        set_alert("success", "Data akun kasir berhasil diperbarui!")
                elif action == "hapus":
                    uid = request.form.get("user_id", "").strip()
                    if uid == "":
                        raise ValueError("ID kasir tidak valid.")
                    db.user_delete(conn, uid, store_id)
                    set_alert("success", "Akun kasir berhasil dihapus!")
            except Exception as e:
                set_alert("danger", str(e))
            return redirect("/owner/akun-kasir")

        user_list = db.user_get_by_store(conn, store_id)
        count_user = db.user_count_metrics(conn, store_id)
        ctx = global_context(conn, "Manajemen Akun Kasir", "akun-kasir")
        ctx.update({"user_list": user_list, "count_user": count_user})
        return render_template("owner/akun_kasir.html", **ctx)
    finally:
        conn.close()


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


@app.route("/owner/restock", methods=["GET", "POST"])
def owner_restock():
    conn = db.get_db()
    try:
        store_id = cek_login(conn, "owner")
        if not store_id:
            return redirect("/login")

        if request.method == "POST":
            try:
                product_id = request.form.get("product_id", "").strip()
                qty = int(request.form.get("quantity", 0) or 0)
                price = float(request.form.get("purchase_price", 0) or 0)
                note = request.form.get("note", "").strip()
                if product_id == "" or qty <= 0:
                    raise ValueError("Pilih produk dan masukkan jumlah barang yang valid.")
                if not db.restock_add(conn, store_id, product_id, session["user_id"], qty, price, note):
                    raise ValueError("Gagal mencatat restock.")
                set_alert("success", "Restock barang berhasil dicatat dan stok fisik bertambah!")
            except Exception as e:
                set_alert("danger", str(e))
            return redirect("/owner/restock")

        restock_list = db.restock_get_all(conn, store_id)
        product_list = db.product_get_all(conn, store_id)

        today_str = date.today().strftime("%Y-%m-%d")
        month_str = date.today().strftime("%Y-%m")
        today_list = []
        total_beli_hr = 0.0
        unit_masuk_hr = 0
        jml_bulan_ini = 0

        for r in restock_list:
            rdate = r["RestockDate"].strftime("%Y-%m-%d") if isinstance(r["RestockDate"], datetime) else str(r["RestockDate"])[:10]
            if rdate == today_str:
                today_list.append(r)
                total_beli_hr += float(r["PurchasePrice"]) * int(r["Quantity"])
                unit_masuk_hr += int(r["Quantity"])
            if rdate[:7] == month_str:
                jml_bulan_ini += 1

        low_stock = [p for p in product_list if int(p["Stock"]) <= int(p["MinimumStock"])]

        ctx = global_context(conn, "Restock Barang", "restock")
        ctx.update({
            "restock_list": restock_list,
            "product_list": product_list,
            "today_list": today_list,
            "total_beli_hr": total_beli_hr,
            "unit_masuk_hr": unit_masuk_hr,
            "jml_bulan_ini": jml_bulan_ini,
            "low_stock": low_stock,
            "bulan_tahun_ini": db.BULAN_SINGKAT[date.today().month] + " " + str(date.today().year),
        })
        return render_template("owner/restock.html", **ctx)
    finally:
        conn.close()


@app.route("/owner/laporan/laba-rugi")
def owner_laporan_laba_rugi():
    conn = db.get_db()
    try:
        store_id = cek_login(conn, "owner")
        if not store_id:
            return redirect("/login")

        from_date, to_date = get_date_range()
        daily_report = db.transaction_get_profit_loss_report(conn, store_id, from_date, to_date)

        total_trx = sum(int(r["JumlahTransaksi"]) for r in daily_report)
        total_omzet = sum(float(r["TotalOmzet"]) for r in daily_report)
        total_modal = sum(float(r["TotalModal"]) for r in daily_report)
        total_laba = sum(float(r["LabaBersih"]) for r in daily_report)
        margin_pct = round((total_laba / total_omzet) * 100, 1) if total_omzet > 0 else 0

        ctx = global_context(conn, "Laporan Laba Rugi", "laporan-laba-rugi")
        ctx.update({
            "from_date": from_date, "to_date": to_date, "daily_report": daily_report,
            "total_trx": total_trx, "total_omzet": total_omzet, "total_modal": total_modal,
            "total_laba": total_laba, "margin_pct": margin_pct,
        })
        return render_template("owner/laporan_laba_rugi.html", **ctx)
    finally:
        conn.close()


@app.route("/owner/laporan/stok")
def owner_laporan_stok():
    conn = db.get_db()
    try:
        store_id = cek_login(conn, "owner")
        if not store_id:
            return redirect("/login")

        from_date, to_date = get_date_range()
        product_list = db.product_get_stock_report(conn, store_id, from_date, to_date)
        category_list = db.category_get_all(conn, store_id)

        total_nilai = sum(float(p["Valuasi"]) for p in product_list)
        total_fisik = sum(int(p["Stock"]) for p in product_list)
        total_keluar = sum(int(p["Keluar"]) for p in product_list)
        stok_menipis = sum(1 for p in product_list if int(p["Stock"]) <= int(p["MinimumStock"]))

        ctx = global_context(conn, "Laporan Stok & Inventaris", "laporan-stok")
        ctx.update({
            "from_date": from_date, "to_date": to_date,
            "product_list": product_list, "category_list": category_list,
            "total_nilai": total_nilai, "total_fisik": total_fisik,
            "total_keluar": total_keluar, "stok_menipis": stok_menipis,
        })
        return render_template("owner/laporan_stok.html", **ctx)
    finally:
        conn.close()


@app.route("/owner/laporan/terlaris")
def owner_laporan_terlaris():
    conn = db.get_db()
    try:
        store_id = cek_login(conn, "owner")
        if not store_id:
            return redirect("/login")

        from_date, to_date = get_date_range()
        top_products = db.transaction_get_top_products(conn, store_id, from_date, to_date)
        category_list = db.category_get_all(conn, store_id)

        total_terjual = sum(int(tp["Terjual"]) for tp in top_products)
        total_omzet = sum(float(tp["TotalOmzet"]) for tp in top_products)
        produk_juara = top_products[0] if top_products else None

        cat_totals = {}
        for tp in top_products:
            cat_totals[tp["CategoryName"]] = cat_totals.get(tp["CategoryName"], 0) + int(tp["Terjual"])
        if cat_totals:
            kategori_juara = max(cat_totals, key=cat_totals.get)
            kategori_juara_qty = cat_totals[kategori_juara]
        else:
            kategori_juara = "-"
            kategori_juara_qty = 0

        ctx = global_context(conn, "Laporan Terlaris", "laporan-terlaris")
        ctx.update({
            "from_date": from_date, "to_date": to_date,
            "top_products": top_products, "category_list": category_list,
            "total_terjual": total_terjual, "total_omzet": total_omzet,
            "produk_juara": produk_juara,
            "kategori_juara": kategori_juara, "kategori_juara_qty": kategori_juara_qty,
        })
        return render_template("owner/laporan_terlaris.html", **ctx)
    finally:
        conn.close()


# ============================================================
# ROUTE KHUSUS KASIR (F013)
# ============================================================

@app.route("/cashier/dashboard")
def cashier_dashboard():
    conn = db.get_db()
    try:
        store_id = cek_login(conn, "kasir")
        if not store_id:
            return redirect("/login")

        user_id = session["user_id"]
        summary = db.transaction_get_cashier_today_summary(conn, store_id, user_id)
        recent_trx = db.transaction_get_cashier_today_recent(conn, store_id, user_id, 5)

        ctx = global_context(conn, "Dashboard Kerja Kasir", "dashboard")
        ctx.update({
            "summary": summary,
            "recent_trx": recent_trx,
            "tanggal_hari_ini": db.tanggal_id(),
        })
        return render_template("cashier/dashboard.html", **ctx)
    finally:
        conn.close()


# ============================================================
# ROUTE BERSAMA OWNER & KASIR (F006/F007, F008, F009)
# ============================================================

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
    return render_template("404.html", home_url=dashboard_url() if session.get("user_id") else "/login"), 404


if __name__ == "__main__":
    print("Menjalankan WarungKu (Python Flask) di http://localhost:5000 ...")
    app.run(debug=True, host="127.0.0.1", port=5000)
