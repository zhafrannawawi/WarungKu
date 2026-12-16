<?php
// ============================================================
// MODEL: Transaksi & Ringkasan Harian (tbltransaction) - MySQLi Prosedural
// ============================================================

// Helper: Ringkasan transaksi hari ini (seluruh toko atau khusus 1 kasir)
function transaction_get_today_metrics($koneksi, $store_id, $user_id = null)
{
    if ($user_id !== null) {
        $sql = "SELECT COUNT(*) AS total_trx,
                       COALESCE(SUM(TotalAmount), 0) AS omzet,
                       COALESCE(SUM(CASE WHEN PaymentMethod = 'cash' THEN TotalAmount ELSE 0 END), 0) AS tunai,
                       COALESCE(SUM(PaymentMethod = 'cash'), 0) AS jml_tunai,
                       COALESCE(SUM(CASE WHEN PaymentMethod = 'qris' THEN TotalAmount ELSE 0 END), 0) AS qris,
                       COALESCE(SUM(PaymentMethod = 'qris'), 0) AS jml_qris
                FROM tbltransaction
                WHERE StoreID = ? AND UserID = ? AND DATE(TransactionDate) = CURDATE()";
        $stmt = mysqli_prepare($koneksi, $sql);
        mysqli_stmt_bind_param($stmt, 'ss', $store_id, $user_id);
    } else {
        $sql = "SELECT COUNT(*) AS total_trx,
                       COALESCE(SUM(TotalAmount), 0) AS omzet,
                       COALESCE(SUM(CASE WHEN PaymentMethod = 'cash' THEN TotalAmount ELSE 0 END), 0) AS tunai,
                       COALESCE(SUM(PaymentMethod = 'cash'), 0) AS jml_tunai,
                       COALESCE(SUM(CASE WHEN PaymentMethod = 'qris' THEN TotalAmount ELSE 0 END), 0) AS qris,
                       COALESCE(SUM(PaymentMethod = 'qris'), 0) AS jml_qris
                FROM tbltransaction
                WHERE StoreID = ? AND DATE(TransactionDate) = CURDATE()";
        $stmt = mysqli_prepare($koneksi, $sql);
        mysqli_stmt_bind_param($stmt, 's', $store_id);
    }

    mysqli_stmt_execute($stmt);
    $result = mysqli_stmt_get_result($stmt);
    $data   = mysqli_fetch_assoc($result);
    mysqli_stmt_close($stmt);

    return $data;
}

// 1. Ringkasan Metrik Harian Owner (Omzet, Tunai, QRIS, Laba Bersih Hari Ini)
function transaction_get_today_summary($koneksi, $store_id)
{
    $summary = transaction_get_today_metrics($koneksi, $store_id);

    $sql_profit = "SELECT COALESCE(SUM((td.SellingPriceAtTransaction - td.PurchasePriceAtTransaction) * td.Quantity), 0) AS laba
                   FROM tbltransactiondetail td
                   JOIN tbltransaction t ON td.TransactionID = t.TransactionID
                   WHERE t.StoreID = ? AND DATE(t.TransactionDate) = CURDATE()";
    $stmt = mysqli_prepare($koneksi, $sql_profit);
    mysqli_stmt_bind_param($stmt, 's', $store_id);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $row    = mysqli_fetch_assoc($result);
    mysqli_stmt_close($stmt);

    $summary['laba_bersih'] = (float)($row['laba'] ?? 0);
    return $summary;
}

// 2. Ambil Transaksi Terbaru Hari Ini
function transaction_get_today_recent($koneksi, $store_id, $limit = 5)
{
    $limit = (int)$limit;
    $sql = "SELECT t.*, u.Fullname AS CashierName
            FROM tbltransaction t
            LEFT JOIN tbluser u ON t.UserID = u.UserID
            WHERE t.StoreID = ? AND DATE(t.TransactionDate) = CURDATE()
            ORDER BY t.TransactionDate DESC
            LIMIT ?";

    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'si', $store_id, $limit);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $data   = mysqli_fetch_all($result, MYSQLI_ASSOC);
    mysqli_stmt_close($stmt);

    return $data;
}

// 3. Top Produk Paling Laku Hari Ini
function transaction_get_today_top_products($koneksi, $store_id, $limit = 5)
{
    $today = date('Y-m-d');
    return transaction_get_top_products($koneksi, $store_id, $today, $today, $limit);
}

// 4. Ringkasan Kerja Harian Kasir Tertentu (F013)
function transaction_get_cashier_today_summary($koneksi, $store_id, $user_id)
{
    $summary = transaction_get_today_metrics($koneksi, $store_id, $user_id);
    $summary['total_penjualan'] = $summary['omzet'];
    return $summary;
}

// 5. Transaksi Terbaru Hari Ini Milik Kasir Tertentu (F013)
function transaction_get_cashier_today_recent($koneksi, $store_id, $user_id, $limit = 5)
{
    $limit = (int)$limit;
    $sql = "SELECT t.*,
                   COALESCE((SELECT SUM(td.Quantity) FROM tbltransactiondetail td WHERE td.TransactionID = t.TransactionID), 0) AS TotalItem
            FROM tbltransaction t
            WHERE t.StoreID = ? AND t.UserID = ? AND DATE(t.TransactionDate) = CURDATE()
            ORDER BY t.TransactionDate DESC
            LIMIT ?";

    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'ssi', $store_id, $user_id, $limit);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $data   = mysqli_fetch_all($result, MYSQLI_ASSOC);
    mysqli_stmt_close($stmt);

    return $data;
}

// 6. Riwayat Seluruh Transaksi Toko beserta Rincian Item (F009)
function transaction_get_history($koneksi, $store_id, $from_date, $to_date)
{
    $start = $from_date . ' 00:00:00';
    $end   = $to_date   . ' 23:59:59';

    $sql = "SELECT t.*, u.Fullname AS CashierName
            FROM tbltransaction t
            LEFT JOIN tbluser u ON t.UserID = u.UserID
            WHERE t.StoreID = ? AND t.TransactionDate BETWEEN ? AND ?
            ORDER BY t.TransactionDate DESC";

    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'sss', $store_id, $start, $end);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $list   = mysqli_fetch_all($result, MYSQLI_ASSOC);
    mysqli_stmt_close($stmt);

    if (empty($list)) {
        return [];
    }

    // Ambil semua rincian item untuk daftar transaksi di atas sekaligus
    $ids          = array_column($list, 'TransactionID');
    $placeholders = implode(',', array_fill(0, count($ids), '?'));
    $types        = str_repeat('s', count($ids));

    $sql_items = "SELECT td.*, p.ProductName, p.Unit
                  FROM tbltransactiondetail td
                  LEFT JOIN tblproduct p ON td.ProductID = p.ProductID
                  WHERE td.TransactionID IN ($placeholders)";
    $stmt2 = mysqli_prepare($koneksi, $sql_items);
    mysqli_stmt_bind_param($stmt2, $types, ...$ids);
    mysqli_stmt_execute($stmt2);

    $res2      = mysqli_stmt_get_result($stmt2);
    $all_items = mysqli_fetch_all($res2, MYSQLI_ASSOC);
    mysqli_stmt_close($stmt2);

    $grouped = [];
    foreach ($all_items as $item) {
        $grouped[$item['TransactionID']][] = $item;
    }

    foreach ($list as $i => $row) {
        $list[$i]['Items'] = $grouped[$row['TransactionID']] ?? [];
    }

    return $list;
}

// 7. Simpan Transaksi Kasir POS Baru secara Atomik (F008)
function transaction_create($koneksi, $store_id, $user_id, $payment_method, $amount_paid, $items)
{
    $amount_paid = (float)$amount_paid;

    if (empty($items)) {
        throw new Exception('Keranjang belanja masih kosong.');
    }
    if (!in_array($payment_method, ['cash', 'qris'], true)) {
        throw new Exception('Metode pembayaran tidak valid.');
    }

    mysqli_begin_transaction($koneksi);
    try {
        $total_amount  = 0.0;
        $prepared_rows = [];

        // Langkah 1: Validasi setiap produk & cek ketersediaan stok
        $sql_prod = "SELECT * FROM tblproduct WHERE ProductID = ? AND StoreID = ? AND DeletedAt IS NULL AND IsActive = 1 FOR UPDATE";
        foreach ($items as $it) {
            $pid = trim((string)($it['id'] ?? ''));
            $qty = (int)($it['qty'] ?? 0);
            if ($pid === '' || $qty <= 0) {
                continue;
            }

            $stmt_prod = mysqli_prepare($koneksi, $sql_prod);
            mysqli_stmt_bind_param($stmt_prod, 'ss', $pid, $store_id);
            mysqli_stmt_execute($stmt_prod);
            $res_prod = mysqli_stmt_get_result($stmt_prod);
            $prod     = mysqli_fetch_assoc($res_prod);
            mysqli_stmt_close($stmt_prod);

            if (!$prod) {
                throw new Exception("Produk tidak ditemukan atau non-aktif.");
            }
            if ((int)$prod['Stock'] < $qty) {
                throw new Exception("Stok {$prod['ProductName']} tidak mencukupi (tersisa {$prod['Stock']} {$prod['Unit']}).");
            }

            $sell_price    = (float)$prod['SellingPrice'];
            $buy_price     = (float)$prod['PurchasePrice'];
            $subtotal      = $sell_price * $qty;
            $total_amount += $subtotal;

            $prepared_rows[] = [
                'product_id' => $pid,
                'qty'        => $qty,
                'sell_price' => $sell_price,
                'buy_price'  => $buy_price,
                'subtotal'   => $subtotal,
            ];
        }

        if (empty($prepared_rows)) {
            throw new Exception('Tidak ada item valid di keranjang.');
        }

        if ($payment_method === 'qris') {
            $amount_paid = $total_amount;
        }
        if ($amount_paid < $total_amount) {
            throw new Exception('Nominal uang diterima kurang dari total tagihan.');
        }

        $change_amount = $amount_paid - $total_amount;
        $trx_id        = generate_id($koneksi, 'tbltransaction', 'TransactionID', 'TRX-' . date('Ymd') . '-');

        // Langkah 2: Simpan Header Transaksi ke tbltransaction
        $sql_trx  = "INSERT INTO tbltransaction (TransactionID, StoreID, UserID, TransactionDate, TotalAmount, AmountPaid, ChangeAmount, PaymentMethod)
                     VALUES (?, ?, ?, NOW(), ?, ?, ?, ?)";
        $stmt_trx = mysqli_prepare($koneksi, $sql_trx);
        mysqli_stmt_bind_param($stmt_trx, 'sssddds', $trx_id, $store_id, $user_id, $total_amount, $amount_paid, $change_amount, $payment_method);
        mysqli_stmt_execute($stmt_trx);
        mysqli_stmt_close($stmt_trx);

        // Langkah 3: Simpan Rincian Item & Kurangi Stok Produk
        $sql_detail = "INSERT INTO tbltransactiondetail (TransactionDetailID, TransactionID, ProductID, Quantity, SellingPriceAtTransaction, PurchasePriceAtTransaction, Subtotal)
                       VALUES (?, ?, ?, ?, ?, ?, ?)";
        $sql_stock  = "UPDATE tblproduct SET Stock = Stock - ? WHERE ProductID = ? AND StoreID = ?";

        foreach ($prepared_rows as $r) {
            $detail_id  = generate_id($koneksi, 'tbltransactiondetail', 'TransactionDetailID', 'TRD-');
            $p_id       = $r['product_id'];
            $p_qty      = $r['qty'];
            $p_sell     = $r['sell_price'];
            $p_buy      = $r['buy_price'];
            $p_subtotal = $r['subtotal'];

            $stmt_detail = mysqli_prepare($koneksi, $sql_detail);
            mysqli_stmt_bind_param($stmt_detail, 'sssiddd', $detail_id, $trx_id, $p_id, $p_qty, $p_sell, $p_buy, $p_subtotal);
            mysqli_stmt_execute($stmt_detail);
            mysqli_stmt_close($stmt_detail);

            $stmt_stock = mysqli_prepare($koneksi, $sql_stock);
            mysqli_stmt_bind_param($stmt_stock, 'iss', $p_qty, $p_id, $store_id);
            mysqli_stmt_execute($stmt_stock);
            mysqli_stmt_close($stmt_stock);
        }

        mysqli_commit($koneksi);
        return $trx_id;
    } catch (Exception $e) {
        mysqli_rollback($koneksi);
        throw $e;
    }
}

// 8. Ambil 1 Nota Struk Lengkap untuk Preview Cetak
function transaction_get_receipt($koneksi, $trx_id, $store_id)
{
    $sql = "SELECT t.*, u.Fullname AS CashierName
            FROM tbltransaction t
            LEFT JOIN tbluser u ON t.UserID = u.UserID
            WHERE t.TransactionID = ? AND t.StoreID = ?";
    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'ss', $trx_id, $store_id);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $trx    = mysqli_fetch_assoc($result);
    mysqli_stmt_close($stmt);

    if (!$trx) {
        return null;
    }

    $sql2 = "SELECT td.*, p.ProductName, p.Unit
             FROM tbltransactiondetail td
             LEFT JOIN tblproduct p ON td.ProductID = p.ProductID
             WHERE td.TransactionID = ?";
    $stmt2 = mysqli_prepare($koneksi, $sql2);
    mysqli_stmt_bind_param($stmt2, 's', $trx_id);
    mysqli_stmt_execute($stmt2);

    $res2         = mysqli_stmt_get_result($stmt2);
    $trx['Items'] = mysqli_fetch_all($res2, MYSQLI_ASSOC);
    mysqli_stmt_close($stmt2);

    return $trx;
}

// 9. Laporan Produk Terlaris per Periode (F014)
function transaction_get_top_products($koneksi, $store_id, $from_date, $to_date, $limit = null)
{
    $start     = $from_date . ' 00:00:00';
    $end       = $to_date   . ' 23:59:59';
    $limit_sql = $limit !== null ? " LIMIT " . (int)$limit : "";

    $sql = "SELECT p.ProductID, p.ProductName, p.Unit, p.Stock, p.MinimumStock,
                   COALESCE(c.CategoryName, 'Umum') AS CategoryName,
                   SUM(td.Quantity) AS Terjual,
                   SUM(td.Subtotal) AS TotalOmzet,
                   SUM((td.SellingPriceAtTransaction - td.PurchasePriceAtTransaction) * td.Quantity) AS TotalLaba
            FROM tbltransactiondetail td
            JOIN tbltransaction t ON td.TransactionID = t.TransactionID
            JOIN tblproduct p ON td.ProductID = p.ProductID
            LEFT JOIN tblcategory c ON p.CategoryID = c.CategoryID
            WHERE t.StoreID = ? AND t.TransactionDate BETWEEN ? AND ?
            GROUP BY p.ProductID
            ORDER BY Terjual DESC, TotalOmzet DESC{$limit_sql}";

    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'sss', $store_id, $start, $end);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $data   = mysqli_fetch_all($result, MYSQLI_ASSOC);
    mysqli_stmt_close($stmt);

    return $data;
}

// 10. Laporan Laba Rugi Harian per Periode (F014)
function transaction_get_profit_loss_report($koneksi, $store_id, $from_date, $to_date)
{
    $start = $from_date . ' 00:00:00';
    $end   = $to_date   . ' 23:59:59';

    $sql = "SELECT DATE(t.TransactionDate) AS Tanggal,
                   COUNT(DISTINCT t.TransactionID) AS JumlahTransaksi,
                   COALESCE(SUM(td.Subtotal), 0) AS TotalOmzet,
                   COALESCE(SUM(td.PurchasePriceAtTransaction * td.Quantity), 0) AS TotalModal,
                   COALESCE(SUM((td.SellingPriceAtTransaction - td.PurchasePriceAtTransaction) * td.Quantity), 0) AS LabaBersih
            FROM tbltransaction t
            JOIN tbltransactiondetail td ON t.TransactionID = td.TransactionID
            WHERE t.StoreID = ? AND t.TransactionDate BETWEEN ? AND ?
            GROUP BY DATE(t.TransactionDate)
            ORDER BY Tanggal DESC";

    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'sss', $store_id, $start, $end);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $data   = mysqli_fetch_all($result, MYSQLI_ASSOC);
    mysqli_stmt_close($stmt);

    return $data;
}
