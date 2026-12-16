<?php
// ============================================================
// KONFIGURASI UTAMA & KONEKSI DATABASE (MySQLi Prosedural)
// ============================================================
date_default_timezone_set('Asia/Jakarta');
header('Cache-Control: no-store, no-cache, must-revalidate, max-age=0');
header('Pragma: no-cache');

// 1. Mulai Sesi Login
if (session_status() === PHP_SESSION_NONE) {
    session_start();
}

// 2. Pengaturan & Koneksi Database menggunakan MySQLi Prosedural
$host = 'localhost';
$user = 'root';
$pass = '';
$db   = 'warungku';

// Aktifkan laporan error MySQLi agar mudah ditangkap dengan try/catch
mysqli_report(MYSQLI_REPORT_ERROR | MYSQLI_REPORT_STRICT);

try {
    $koneksi = mysqli_connect($host, $user, $pass, $db);
    mysqli_set_charset($koneksi, 'utf8mb4');
    mysqli_query($koneksi, "SET time_zone = '+07:00'");
} catch (Exception $e) {
    die("Koneksi Database Gagal: " . $e->getMessage());
}

// 3. Panggil Semua File Model
require_once __DIR__ . '/../models/model_pengguna.php';
require_once __DIR__ . '/../models/model_toko.php';
require_once __DIR__ . '/../models/model_produk.php';
require_once __DIR__ . '/../models/model_kategori.php';
require_once __DIR__ . '/../models/model_restock.php';
require_once __DIR__ . '/../models/model_transaksi.php';

// 4. Fungsi Pembantu Sederhana

// Pindah ke halaman lain
function redirect($url)
{
    header("Location: $url");
    exit;
}

// Simpan pesan notifikasi sementara (alert) di session
function set_alert($type, $message)
{
    $_SESSION['alert'] = [
        'type'    => $type,
        'message' => $message
    ];
}

// Ambil lalu hapus pesan alert agar hanya tampil sekali
function get_alert()
{
    if (isset($_SESSION['alert'])) {
        $alert = $_SESSION['alert'];
        unset($_SESSION['alert']);
        return $alert;
    }
    return null;
}

// Generator ID Berurutan Ber-prefix (contoh: PRD-001, RCK-20261124-001)
function generate_id($koneksi, $table, $column, $prefix)
{
    $len  = strlen($prefix);
    $like = $prefix . '%';

    $sql  = "SELECT MAX(CAST(SUBSTRING($column, ? + 1) AS UNSIGNED)) AS max_num FROM $table WHERE $column LIKE ?";
    $stmt = mysqli_prepare($koneksi, $sql);
    mysqli_stmt_bind_param($stmt, 'is', $len, $like);
    mysqli_stmt_execute($stmt);

    $result = mysqli_stmt_get_result($stmt);
    $row    = mysqli_fetch_assoc($result);
    mysqli_stmt_close($stmt);

    $next = ((int)($row['max_num'] ?? 0)) + 1;
    return $prefix . str_pad((string)$next, 3, '0', STR_PAD_LEFT);
}

// Cek apakah pengguna sudah login, sesuai role, dan akunnya masih aktif
function require_auth($role = null)
{
    global $koneksi;

    if (empty($_SESSION['user_id']) || ($role !== null && ($_SESSION['role'] ?? '') !== $role)) {
        redirect('/login');
    }

    $active_user = user_find_by_id($koneksi, $_SESSION['user_id']);
    if (!$active_user || !(int)$active_user['IsActive']) {
        $_SESSION = [];
        session_destroy();
        redirect('/login');
    }

    return $_SESSION['store_id'] ?? '';
}

// Format tanggal dalam Bahasa Indonesia (contoh: Rabu, 25 November 2026)
function tanggal_id($timestamp = null)
{
    $ts    = $timestamp ?? time();
    $hari  = ['Minggu', 'Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu'];
    $bulan = [1 => 'Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember'];
    return $hari[(int)date('w', $ts)] . ', ' . date('d', $ts) . ' ' . $bulan[(int)date('n', $ts)] . ' ' . date('Y', $ts);
}

// Ambil rentang tanggal dari filter URL (?from=...&to=...)
function get_date_range()
{
    $from = $_GET['from'] ?? date('Y-m-01');
    $to   = $_GET['to'] ?? date('Y-m-d');
    if ($from > $to) {
        $temp = $from;
        $from = $to;
        $to   = $temp;
    }
    return [$from, $to];
}

// Amankan teks sebelum ditampilkan ke HTML (mencegah XSS)
function escape_html($text)
{
    return htmlspecialchars((string)($text ?? ''), ENT_QUOTES, 'UTF-8');
}

// Format angka ribuan Indonesia (contoh: 15.000)
function format_number($value)
{
    return number_format((float)$value, 0, ',', '.');
}

// Format mata uang Rupiah (contoh: Rp 15.000)
function format_rupiah($value)
{
    return 'Rp ' . format_number($value);
}

// Ubah data PHP menjadi JSON aman untuk atribut onclick HTML
function json_attr($data)
{
    return htmlspecialchars(json_encode($data), ENT_QUOTES, 'UTF-8');
}

// Tentukan URL dashboard sesuai role pengguna
function dashboard_url($role = null)
{
    $active_role = $role ?? ($_SESSION['role'] ?? '');
    return $active_role === 'owner' ? '/owner/dashboard' : '/cashier/dashboard';
}
