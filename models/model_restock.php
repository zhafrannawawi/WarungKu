<?php
// ============================================================
// MODEL RESTOCK (tblrestock) - MySQLi Prosedural
// Fungsi database untuk riwayat dan pencatatan restock barang
// ============================================================

// 1. Ambil Semua Riwayat Restock Milik Toko
function restock_get_all($koneksi, $store_id)
{
    $sql = "SELECT r.*, p.ProductName, p.Unit, u.Fullname AS CashierName
            FROM tblrestock r
            LEFT JOIN tblproduct p ON r.ProductID = p.ProductID
            LEFT JOIN tbluser u ON r.UserID = u.UserID
            WHERE r.StoreID = ?
            ORDER BY r.RestockDate DESC";

    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 's', $store_id);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $data   = mysqli_fetch_all($result, MYSQLI_ASSOC);
    mysqli_stmt_close($stmt);

    return $data;
}

// 2. Catat Restock Baru & Otomatis Tambah Stok Produk
function restock_add($koneksi, $store_id, $product_id, $user_id, $qty, $purchase_price, $note)
{
    $qty            = (int)$qty;
    $purchase_price = (float)$purchase_price;

    try {
        mysqli_begin_transaction($koneksi);

        // Langkah 1: Simpan riwayat restock (Contoh ID: RCK-20261124-001)
        $restock_id = generate_id($koneksi, 'tblrestock', 'RestockID', 'RCK-' . date('Ymd') . '-');
        $sql1 = "INSERT INTO tblrestock (RestockID, StoreID, ProductID, UserID, Quantity, PurchasePrice, RestockDate, Note)
                 VALUES (?, ?, ?, ?, ?, ?, NOW(), ?)";
        $stmt1 = mysqli_prepare($koneksi, $sql1);
        mysqli_stmt_bind_param($stmt1, 'ssssids', $restock_id, $store_id, $product_id, $user_id, $qty, $purchase_price, $note);
        mysqli_stmt_execute($stmt1);
        mysqli_stmt_close($stmt1);

        // Langkah 2: Tambah stok barang & perbarui harga beli terakhir di tabel produk
        $sql2 = "UPDATE tblproduct
                 SET Stock = Stock + ?, PurchasePrice = ?
                 WHERE ProductID = ? AND StoreID = ? AND DeletedAt IS NULL";
        $stmt2 = mysqli_prepare($koneksi, $sql2);
        mysqli_stmt_bind_param($stmt2, 'idss', $qty, $purchase_price, $product_id, $store_id);
        mysqli_stmt_execute($stmt2);
        mysqli_stmt_close($stmt2);

        mysqli_commit($koneksi);
        return true;
    } catch (Exception $e) {
        mysqli_rollback($koneksi);
        return false;
    }
}
