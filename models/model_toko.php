<?php
// ============================================================
// MODEL TOKO (tblstore) - MySQLi Prosedural
// Fungsi database untuk melihat & mengubah profil warung
// ============================================================

// 1. Ambil Data Profil Warung berdasarkan StoreID
function store_get($koneksi, $store_id)
{
    $sql  = "SELECT StoreID, StoreName, Address, CreatedAt FROM tblstore WHERE StoreID = ?";
    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 's', $store_id);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $data   = mysqli_fetch_assoc($result);
    mysqli_stmt_close($stmt);

    return $data;
}

// 2. Perbarui Nama dan Alamat Warung
function store_update($koneksi, $store_id, $store_name, $address)
{
    $sql  = "UPDATE tblstore SET StoreName = ?, Address = ? WHERE StoreID = ?";
    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'sss', $store_name, $address, $store_id);
    $ok   = mysqli_stmt_execute($stmt);
    mysqli_stmt_close($stmt);

    return $ok;
}
