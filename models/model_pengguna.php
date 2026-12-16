<?php
// ============================================================
// MODEL PENGGUNA / KASIR (tbluser) - MySQLi Prosedural
// Fungsi database untuk login, registrasi, profil, dan kasir
// ============================================================

// 1. Cari Pengguna Berdasarkan Username (untuk Login)
function user_find_by_username($koneksi, $username)
{
    $sql  = "SELECT * FROM tbluser WHERE Username = ? AND DeletedAt IS NULL";
    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 's', $username);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $data   = mysqli_fetch_assoc($result);
    mysqli_stmt_close($stmt);

    return $data;
}

// 2. Cari Pengguna Berdasarkan UserID
function user_find_by_id($koneksi, $user_id)
{
    $sql  = "SELECT * FROM tbluser WHERE UserID = ? AND DeletedAt IS NULL";
    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 's', $user_id);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $data   = mysqli_fetch_assoc($result);
    mysqli_stmt_close($stmt);

    return $data;
}

// 3. Verifikasi Akun Saat Lupa Password (berdasarkan Email & No HP)
function user_find_verify($koneksi, $email, $phone_number)
{
    $sql  = "SELECT * FROM tbluser WHERE Email = ? AND PhoneNumber = ? AND DeletedAt IS NULL";
    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'ss', $email, $phone_number);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $data   = mysqli_fetch_assoc($result);
    mysqli_stmt_close($stmt);

    return $data;
}

// 4. Ubah Password Pengguna (di-hash dengan password_hash)
function user_update_password($koneksi, $user_id, $new_password)
{
    $hash = password_hash($new_password, PASSWORD_DEFAULT);
    $sql  = "UPDATE tbluser SET Password = ? WHERE UserID = ? AND DeletedAt IS NULL";
    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'ss', $hash, $user_id);
    $ok   = mysqli_stmt_execute($stmt);
    mysqli_stmt_close($stmt);

    return $ok;
}

// 5. Ubah Status Aktif / Sedang Login Pengguna (1 = aktif, 0 = tidak aktif)
function user_set_active($koneksi, $user_id, $is_active)
{
    $is_active = (int)$is_active;
    $sql  = "UPDATE tbluser SET IsActive = ? WHERE UserID = ? AND DeletedAt IS NULL";
    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'is', $is_active, $user_id);
    $ok   = mysqli_stmt_execute($stmt);
    mysqli_stmt_close($stmt);

    return $ok;
}

// 6. Daftarkan Warung Baru Sekaligus Akun Owner (Transaksi Atomik)
function user_add_owner($koneksi, $store_name, $store_address, $fullname, $email, $phone_number, $username, $password)
{
    if (user_find_by_username($koneksi, $username)) {
        return false;
    }

    try {
        mysqli_begin_transaction($koneksi);

        // Langkah 1: Simpan Data Warung ke tblstore
        $store_id = generate_id($koneksi, 'tblstore', 'StoreID', 'STR-');
        $sql1     = "INSERT INTO tblstore (StoreID, StoreName, Address, CreatedAt) VALUES (?, ?, ?, NOW())";
        $stmt1    = mysqli_prepare($koneksi, $sql1);
        mysqli_stmt_bind_param($stmt1, 'sss', $store_id, $store_name, $store_address);
        mysqli_stmt_execute($stmt1);
        mysqli_stmt_close($stmt1);

        // Langkah 2: Simpan Data Owner ke tbluser
        $user_id = generate_id($koneksi, 'tbluser', 'UserID', 'USR-');
        $hash    = password_hash($password, PASSWORD_DEFAULT);
        $sql2    = "INSERT INTO tbluser (UserID, StoreID, Username, Email, Password, Fullname, PhoneNumber, Role, IsActive, CreatedAt)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 'owner', 0, NOW())";
        $stmt2   = mysqli_prepare($koneksi, $sql2);
        mysqli_stmt_bind_param($stmt2, 'sssssss', $user_id, $store_id, $username, $email, $hash, $fullname, $phone_number);
        mysqli_stmt_execute($stmt2);
        mysqli_stmt_close($stmt2);

        mysqli_commit($koneksi);
        return true;
    } catch (Exception $e) {
        mysqli_rollback($koneksi);
        return false;
    }
}

// 7. Ambil Daftar Semua Akun Kasir di Toko Ini
function user_get_by_store($koneksi, $store_id)
{
    $sql = "SELECT u.*,
                   COALESCE((SELECT COUNT(*) FROM tbltransaction t WHERE t.UserID = u.UserID), 0) AS TotalTransaksi
            FROM tbluser u
            WHERE u.StoreID = ? AND u.Role = 'kasir' AND u.DeletedAt IS NULL
            ORDER BY u.CreatedAt DESC";

    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 's', $store_id);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $data   = mysqli_fetch_all($result, MYSQLI_ASSOC);
    mysqli_stmt_close($stmt);

    return $data;
}

// 8. Hitung Ringkasan Jumlah Kasir & Transaksi Kasir Bulan Ini
function user_count_metrics($koneksi, $store_id)
{
    $sql = "SELECT COUNT(*) AS total_kasir,
                   COALESCE(SUM(IsActive = 1), 0) AS active_kasir,
                   COALESCE(SUM(IsActive = 0), 0) AS inactive_kasir,
                   COALESCE((SELECT COUNT(*) FROM tbltransaction t JOIN tbluser uk ON t.UserID = uk.UserID
                             WHERE t.StoreID = ? AND uk.Role = 'kasir'
                               AND YEAR(t.TransactionDate) = YEAR(CURDATE())
                               AND MONTH(t.TransactionDate) = MONTH(CURDATE())), 0) AS trx_bulan_ini
            FROM tbluser
            WHERE StoreID = ? AND Role = 'kasir' AND DeletedAt IS NULL";

    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'ss', $store_id, $store_id);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $data   = mysqli_fetch_assoc($result);
    mysqli_stmt_close($stmt);

    return $data;
}

// Helper: Pastikan Username & Nomor HP Belum Dipakai Akun Lain
function user_ensure_unique($koneksi, $store_id, $username, $phone_number, $exclude_user_id = '')
{
    $sql1  = "SELECT UserID FROM tbluser WHERE Username = ? AND UserID != ? AND DeletedAt IS NULL";
    $stmt1 = mysqli_prepare($koneksi, $sql1);
    mysqli_stmt_bind_param($stmt1, 'ss', $username, $exclude_user_id);
    mysqli_stmt_execute($stmt1);
    $res1 = mysqli_stmt_get_result($stmt1);
    $row1 = mysqli_fetch_assoc($res1);
    mysqli_stmt_close($stmt1);

    if (!empty($row1)) {
        throw new Exception('Gagal: Username sudah dipakai akun lain.');
    }

    if ($phone_number !== '') {
        $sql2  = "SELECT UserID FROM tbluser WHERE PhoneNumber = ? AND StoreID = ? AND UserID != ? AND DeletedAt IS NULL";
        $stmt2 = mysqli_prepare($koneksi, $sql2);
        mysqli_stmt_bind_param($stmt2, 'sss', $phone_number, $store_id, $exclude_user_id);
        mysqli_stmt_execute($stmt2);
        $res2 = mysqli_stmt_get_result($stmt2);
        $row2 = mysqli_fetch_assoc($res2);
        mysqli_stmt_close($stmt2);

        if (!empty($row2)) {
            throw new Exception('Gagal: Nomor telepon/WhatsApp sudah dipakai akun lain.');
        }
    }
}

// 9. Tambah Akun Kasir Baru (Password Awal = Nomor HP)
function user_add_cashier($koneksi, $store_id, $fullname, $username, $email, $phone_number)
{
    user_ensure_unique($koneksi, $store_id, $username, $phone_number);

    $user_id = generate_id($koneksi, 'tbluser', 'UserID', 'USR-');
    $sql     = "INSERT INTO tbluser (UserID, StoreID, Username, Email, Password, Fullname, PhoneNumber, Role, IsActive, CreatedAt)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'kasir', 0, NOW())";
    $stmt    = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'sssssss', $user_id, $store_id, $username, $email, $phone_number, $fullname, $phone_number);
    $ok      = mysqli_stmt_execute($stmt);
    mysqli_stmt_close($stmt);

    return $ok;
}

// 10. Perbarui Data Akun Kasir
function user_update_cashier($koneksi, $user_id, $store_id, $fullname, $username, $email, $phone_number)
{
    user_ensure_unique($koneksi, $store_id, $username, $phone_number, $user_id);

    $sql  = "UPDATE tbluser SET Fullname = ?, Username = ?, Email = ?, PhoneNumber = ?
             WHERE UserID = ? AND StoreID = ? AND Role = 'kasir' AND DeletedAt IS NULL";
    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'ssssss', $fullname, $username, $email, $phone_number, $user_id, $store_id);
    $ok   = mysqli_stmt_execute($stmt);
    mysqli_stmt_close($stmt);

    return $ok;
}

// 11. Hapus Akun Kasir (Soft Delete)
function user_delete($koneksi, $user_id, $store_id)
{
    $sql  = "UPDATE tbluser SET DeletedAt = NOW() WHERE UserID = ? AND StoreID = ? AND Role = 'kasir'";
    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'ss', $user_id, $store_id);
    $ok   = mysqli_stmt_execute($stmt);
    mysqli_stmt_close($stmt);

    return $ok;
}

// 12. Perbarui Profil Akun Sendiri (dan Password jika Diisi)
function user_update_profile($koneksi, $user_id, $store_id, $fullname, $username, $email, $phone_number, $new_password = '')
{
    user_ensure_unique($koneksi, $store_id, $username, $phone_number, $user_id);

    $sql  = "UPDATE tbluser SET Fullname = ?, Username = ?, Email = ?, PhoneNumber = ?
             WHERE UserID = ? AND StoreID = ? AND DeletedAt IS NULL";
    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'ssssss', $fullname, $username, $email, $phone_number, $user_id, $store_id);
    $ok   = mysqli_stmt_execute($stmt);
    mysqli_stmt_close($stmt);

    if ($ok && $new_password !== '') {
        return user_update_password($koneksi, $user_id, $new_password);
    }
    return $ok;
}
