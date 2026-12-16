<?php
// ============================================================
// MODEL: Kategori Produk (tblcategory) - MySQLi Prosedural
// Fungsi database untuk mengelola data kategori
// ============================================================

// 1. Ambil Semua Kategori Milik Toko (Belum Dihapus)
function category_get_all($koneksi, $store_id, $only_active = false)
{
    $active_filter = $only_active ? " AND c.IsActive = 1" : "";
    $sql = "SELECT c.*, COUNT(p.ProductID) AS ProductCount
            FROM tblcategory c
            LEFT JOIN tblproduct p ON c.CategoryID = p.CategoryID AND p.DeletedAt IS NULL
            WHERE c.StoreID = ? AND c.DeletedAt IS NULL{$active_filter}
            GROUP BY c.CategoryID
            ORDER BY c.CategoryName ASC";

    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 's', $store_id);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $data   = mysqli_fetch_all($result, MYSQLI_ASSOC);
    mysqli_stmt_close($stmt);

    return $data;
}

// Helper: Cek apakah nama kategori sudah dipakai di toko ini
function category_name_exists($koneksi, $store_id, $category_name, $exclude_id = '')
{
    $sql = "SELECT CategoryID FROM tblcategory
            WHERE StoreID = ? AND LOWER(CategoryName) = LOWER(?) AND CategoryID != ? AND DeletedAt IS NULL";

    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'sss', $store_id, $category_name, $exclude_id);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $row    = mysqli_fetch_assoc($result);
    mysqli_stmt_close($stmt);

    return !empty($row);
}

// 2. Tambah Kategori Baru
function category_add($koneksi, $store_id, $category_name)
{
    if (category_name_exists($koneksi, $store_id, $category_name)) {
        throw new Exception('Gagal: Nama kategori sudah ada.');
    }

    $id   = generate_id($koneksi, 'tblcategory', 'CategoryID', 'CAT-');
    $sql  = "INSERT INTO tblcategory (CategoryID, StoreID, CategoryName, IsActive, CreatedAt) VALUES (?, ?, ?, 1, NOW())";
    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'sss', $id, $store_id, $category_name);
    $ok   = mysqli_stmt_execute($stmt);
    mysqli_stmt_close($stmt);

    return $ok;
}

// 3. Perbarui / Edit Nama & Status Kategori
function category_update($koneksi, $category_id, $store_id, $category_name, $is_active = 1)
{
    if (category_name_exists($koneksi, $store_id, $category_name, $category_id)) {
        throw new Exception('Gagal: Nama kategori sudah dipakai.');
    }

    $is_active = (int)$is_active;
    $sql  = "UPDATE tblcategory SET CategoryName = ?, IsActive = ? WHERE CategoryID = ? AND StoreID = ? AND DeletedAt IS NULL";
    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'siss', $category_name, $is_active, $category_id, $store_id);
    $ok   = mysqli_stmt_execute($stmt);
    mysqli_stmt_close($stmt);

    return $ok;
}

// 4. Hapus Kategori (Soft Delete)
function category_delete($koneksi, $category_id, $store_id)
{
    $sql  = "UPDATE tblcategory SET DeletedAt = NOW() WHERE CategoryID = ? AND StoreID = ?";
    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'ss', $category_id, $store_id);
    $ok   = mysqli_stmt_execute($stmt);
    mysqli_stmt_close($stmt);

    return $ok;
}
