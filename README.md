# WarungKu — Daftar Link Halaman & Modal (Flow 01–40)

## 1. Autentikasi & Error (01–03)
- `01` Login: `/auth/login.html`
- `02` Register Warung Baru: `/auth/register.html`
- `03` Halaman 404: `/404.html`

## 2. Tampilan Owner (04–13)
- `04` Dashboard Harian: `/owner/dashboard.html`
- `05` Kasir (POS): `/owner/kasir.html`
- `06` Riwayat Transaksi: `/owner/transaksi.html`
- `07` Daftar Produk (Owner): `/owner/daftar-produk.html`
- `08` Restock Barang: `/owner/restock-barang.html`
- `09` Kategori Produk: `/owner/kategori.html`
- `10` Laporan Laba Rugi: `/owner/laporan-laba-rugi.html`
- `11` Laporan Stok & Inventaris: `/owner/laporan-stok.html`
- `12` Laporan Produk Terlaris: `/owner/laporan-terlaris.html`
- `13` Manajemen Akun Kasir: `/owner/akun-kasir.html`

## 3. Tampilan Cashier (14–17)
- `14` Dashboard Kerja Harian: `/cashier/dashboard.html`
- `15` Kasir (POS): `/cashier/kasir.html`
- `16` Riwayat Transaksi: `/cashier/transaksi.html`
- `17` Daftar Produk (Kasir): `/cashier/daftar-produk.html`

## 4. Modal Tersendiri (18–36)
- `18` Auth — Atur Ulang Password: `/modals/auth/reset-password.html` — *Tombol **"Lupa password?"** di halaman Login (`01`)*
- `19` Auth — Buat Password Baru: `/modals/auth/new-password.html` — *Otomatis muncul setelah klik **"Verifikasi Identitas"** di modal `18`*
- `20` Global — Notifikasi Stok (Owner): `/modals/global/notifikasi-owner.html` — *Ikon **Lonceng (Bell)** di topbar kanan atas (halaman Owner `04`–`13`)*
- `21` Global — Notifikasi Stok (Kasir): `/modals/global/notifikasi-cashier.html` — *Ikon **Lonceng (Bell)** di topbar kanan atas (halaman Cashier `14`–`17`)*
- `22` Global — Profil Warung: `/modals/global/profil-warung.html` — *Tombol **"Warung"** di sidebar kiri bawah (halaman Owner `04`–`13`)*
- `23` Global — Pengaturan Akun: `/modals/global/profil-akun.html` — *Tombol **"Akun"** di sidebar kiri bawah (semua halaman Owner & Cashier)*
- `24` Global — Konfirmasi Keluar (Owner): `/modals/global/logout-owner.html` — *Ikon **Logout** merah di sidebar kiri bawah (halaman Owner)*
- `25` Global — Konfirmasi Keluar (Kasir): `/modals/global/logout-cashier.html` — *Ikon **Logout** merah di sidebar kiri bawah (halaman Cashier)*
- `26` Global — Konfirmasi Hapus Data: `/modals/global/hapus.html` — *Ikon **Hapus (Tong Sampah)** di tabel Produk (`07`), Kategori (`09`), & Akun Kasir (`13`)*
- `27` Shared — Struk Kasir (Transaksi Berhasil): `/modals/shared/struk-kasir.html` — *Otomatis muncul setelah klik tombol **"Transaksi"** di halaman Kasir (`05` / `15`)*
- `28` Shared — Batas Stok Tercapai: `/modals/shared/batas-stok.html` — *Otomatis muncul saat klik produk / tombol **"+"** melebihi stok di halaman Kasir (`05` / `15`)*
- `29` Shared — Detail Nota Transaksi: `/modals/shared/detail-transaksi.html` — *Ikon **Mata (Lihat Nota)** pada baris tabel Riwayat Transaksi (`06` / `16`)*
- `30` Owner — Tambah Produk Baru: `/modals/owner/tambah-produk.html` — *Tombol **"Tambah Produk"** di kanan atas halaman Daftar Produk Owner (`07`)*
- `31` Owner — Edit Data Produk: `/modals/owner/edit-produk.html` — *Ikon **Edit (Pensil)** pada baris tabel Daftar Produk Owner (`07`)*
- `32` Owner — Catat Restock Barang: `/modals/owner/restock-barang.html` — *Tombol **"Catat Restock Baru"** di kanan atas halaman Restock Barang (`08`)*
- `33` Owner — Tambah Kategori Baru: `/modals/owner/tambah-kategori.html` — *Tombol **"Tambah Kategori"** di kanan atas halaman Kategori Produk (`09`)*
- `34` Owner — Edit Data Kategori: `/modals/owner/edit-kategori.html` — *Ikon **Edit (Pensil)** pada baris tabel Kategori Produk (`09`)*
- `35` Owner — Tambah Akun Kasir: `/modals/owner/tambah-akun-kasir.html` — *Tombol **"Tambah Kasir"** di kanan atas halaman Manajemen Akun Kasir (`13`)*
- `36` Owner — Edit Akun Kasir: `/modals/owner/edit-akun-kasir.html` — *Ikon **Edit (Pensil)** pada baris tabel Manajemen Akun Kasir (`13`)*

## 5. Alert Tersendiri (37–40)
- `37` Toast Alert Sukses: `/alerts/toast-success.html` — *Muncul di kanan atas setelah simpan / edit / hapus data berhasil*
- `38` Toast Alert Error: `/alerts/toast-danger.html` — *Muncul di kanan atas saat simpan / validasi data gagal*
- `39` Inline Auth Alert Sukses: `/alerts/auth-success.html` — *Muncul di atas form Login (`01`) setelah daftar warung atau reset password berhasil*
- `40` Inline Auth Alert Error: `/alerts/auth-danger.html` — *Muncul di atas form Login (`01`) atau Register (`02`) saat kredensial / input salah*
