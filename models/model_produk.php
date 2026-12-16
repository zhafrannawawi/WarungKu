<?php
// ============================================================
// MODEL: Produk (tblproduct) - MySQLi Prosedural
// Fungsi database untuk mengelola katalog produk & laporan stok
// ============================================================

// 1. Ambil Semua Produk Milik Toko (Belum Dihapus)
function product_get_all($koneksi, $store_id, $only_active = false)
{
    $active_filter = $only_active ? " AND p.IsActive = 1" : "";
    $sql = "SELECT p.*, c.CategoryName
            FROM tblproduct p
            LEFT JOIN tblcategory c ON p.CategoryID = c.CategoryID
            WHERE p.StoreID = ? AND p.DeletedAt IS NULL{$active_filter}
            ORDER BY p.ProductName ASC";

    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 's', $store_id);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $data   = mysqli_fetch_all($result, MYSQLI_ASSOC);
    mysqli_stmt_close($stmt);

    return $data;
}

// Helper: Cek apakah nama produk sudah dipakai di toko ini
function product_name_exists($koneksi, $store_id, $name, $exclude_id = '')
{
    $sql = "SELECT ProductID FROM tblproduct
            WHERE StoreID = ? AND LOWER(ProductName) = LOWER(?) AND ProductID != ? AND DeletedAt IS NULL";

    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'sss', $store_id, $name, $exclude_id);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $row    = mysqli_fetch_assoc($result);
    mysqli_stmt_close($stmt);

    return !empty($row);
}

// 2. Tambah Produk Baru
function product_add($koneksi, $store_id, $data)
{
    $category_id    = $data['category_id'];
    $name           = $data['name'];
    $unit           = $data['unit'];
    $purchase_price = (float)$data['purchase_price'];
    $selling_price  = (float)$data['selling_price'];
    $stock          = (int)$data['stock'];
    $min_stock      = (int)$data['min_stock'];
    $location       = $data['location'];

    // Pastikan kategori yang dipilih masih ada
    $sql_cat  = "SELECT CategoryID FROM tblcategory WHERE CategoryID = ? AND StoreID = ? AND DeletedAt IS NULL";
    $stmt_cat = mysqli_prepare($koneksi, $sql_cat);
    mysqli_stmt_bind_param($stmt_cat, 'ss', $category_id, $store_id);
    mysqli_stmt_execute($stmt_cat);
    $res_cat  = mysqli_stmt_get_result($stmt_cat);
    $row_cat  = mysqli_fetch_assoc($res_cat);
    mysqli_stmt_close($stmt_cat);

    if (empty($row_cat)) {
        throw new Exception('Gagal: Kategori tidak ditemukan atau sudah dihapus.');
    }

    if (product_name_exists($koneksi, $store_id, $name)) {
        throw new Exception('Gagal: Nama produk sudah ada.');
    }

    $id   = generate_id($koneksi, 'tblproduct', 'ProductID', 'PRD-');
    $sql  = "INSERT INTO tblproduct (ProductID, StoreID, CategoryID, ProductName, Unit, PurchasePrice, SellingPrice, Stock, MinimumStock, Location, IsActive, CreatedAt)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, NOW())";
    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'sssssddiis', $id, $store_id, $category_id, $name, $unit, $purchase_price, $selling_price, $stock, $min_stock, $location);
    $ok   = mysqli_stmt_execute($stmt);
    mysqli_stmt_close($stmt);

    return $ok;
}

// 3. Perbarui / Edit Data Produk
function product_update($koneksi, $product_id, $store_id, $data, $is_active = 1)
{
    $category_id    = $data['category_id'];
    $name           = $data['name'];
    $unit           = $data['unit'];
    $purchase_price = (float)$data['purchase_price'];
    $selling_price  = (float)$data['selling_price'];
    $stock          = (int)$data['stock'];
    $min_stock      = (int)$data['min_stock'];
    $location       = $data['location'];
    $is_active      = (int)$is_active;

    if (product_name_exists($koneksi, $store_id, $name, $product_id)) {
        throw new Exception('Gagal: Nama produk sudah dipakai.');
    }

    $sql  = "UPDATE tblproduct
             SET CategoryID = ?, ProductName = ?, Unit = ?, PurchasePrice = ?, SellingPrice = ?, Stock = ?, MinimumStock = ?, Location = ?, IsActive = ?
             WHERE ProductID = ? AND StoreID = ? AND DeletedAt IS NULL";
    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'sssddiisiss', $category_id, $name, $unit, $purchase_price, $selling_price, $stock, $min_stock, $location, $is_active, $product_id, $store_id);
    $ok   = mysqli_stmt_execute($stmt);
    mysqli_stmt_close($stmt);

    return $ok;
}

// 4. Hapus Produk (Soft Delete)
function product_delete($koneksi, $product_id, $store_id)
{
    $sql  = "UPDATE tblproduct SET DeletedAt = NOW() WHERE ProductID = ? AND StoreID = ?";
    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'ss', $product_id, $store_id);
    $ok   = mysqli_stmt_execute($stmt);
    mysqli_stmt_close($stmt);

    return $ok;
}

// 5. Ambil Data Laporan Stok & Perputaran Barang per Periode
function product_get_stock_report($koneksi, $store_id, $from_date, $to_date)
{
    $start = $from_date . ' 00:00:00';
    $end   = $to_date   . ' 23:59:59';

    $sql = "SELECT p.*, c.CategoryName,
                   COALESCE((SELECT SUM(r.Quantity) FROM tblrestock r WHERE r.ProductID = p.ProductID AND r.RestockDate BETWEEN ? AND ?), 0) AS Masuk,
                   COALESCE((SELECT SUM(td.Quantity) FROM tbltransactiondetail td JOIN tbltransaction t ON td.TransactionID = t.TransactionID WHERE td.ProductID = p.ProductID AND t.TransactionDate BETWEEN ? AND ?), 0) AS Keluar,
                   COALESCE((SELECT SUM(r.Quantity) FROM tblrestock r WHERE r.ProductID = p.ProductID AND r.RestockDate > ?), 0) AS masuk_setelah,
                   COALESCE((SELECT SUM(td.Quantity) FROM tbltransactiondetail td JOIN tbltransaction t ON td.TransactionID = t.TransactionID WHERE td.ProductID = p.ProductID AND t.TransactionDate > ?), 0) AS keluar_setelah
            FROM tblproduct p
            LEFT JOIN tblcategory c ON p.CategoryID = c.CategoryID
            WHERE p.StoreID = ? AND p.DeletedAt IS NULL
            ORDER BY p.ProductName ASC";

    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'sssssss', $start, $end, $start, $end, $end, $end, $store_id);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $rows   = mysqli_fetch_all($result, MYSQLI_ASSOC);
    mysqli_stmt_close($stmt);

    // Hitung valuasi aset & stok awal (stok sekarang dikurangi mutasi setelah dan selama periode)
    foreach ($rows as $i => $row) {
        $stok_awal = (int)$row['Stock']
            - (int)$row['masuk_setelah'] + (int)$row['keluar_setelah']
            - (int)$row['Masuk']         + (int)$row['Keluar'];

        $rows[$i]['Valuasi']  = (float)$row['Stock'] * (float)$row['PurchasePrice'];
        $rows[$i]['StokAwal'] = max(0, $stok_awal);
    }

    return $rows;
}

// 6. Ambil Produk dengan Stok Menipis / Habis (F011: Stock <= MinimumStock)
function product_get_low_stock($koneksi, $store_id)
{
    $sql = "SELECT ProductID, ProductName, Stock, MinimumStock, Unit, Location
            FROM tblproduct
            WHERE StoreID = ? AND DeletedAt IS NULL AND IsActive = 1 AND Stock <= MinimumStock
            ORDER BY Stock ASC, ProductName ASC";

    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 's', $store_id);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $data   = mysqli_fetch_all($result, MYSQLI_ASSOC);
    mysqli_stmt_close($stmt);

    return $data;
}
