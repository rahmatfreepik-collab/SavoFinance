# Pembaruan kalender ekonomi Farrsal

GitHub Actions mengambil data publik di Linux, membandingkan seri yang tersedia di dua sumber, lalu menyimpan hasil yang lolos pemeriksaan ke Turso. Penjadwal ini berdiri sendiri. Situs Astro membaca tabel `farrsal_calendar_v1` dari database yang sama. Proyek website dan komputer pribadi tidak diperlukan saat jadwal berjalan.

## Mengaktifkan

1. Gabungkan perubahan ini ke branch default. Pastikan GitHub Actions aktif. Jadwal harian sekitar pukul 05.17 dan 17.17 WIB serta impor manual hanya berlaku pada branch default. Push perubahan kalender ke branch `calendar/**` menjalankan tes tanpa langkah impor dan tanpa secret Turso. GitHub bisa menunda eksekusi.
2. Buka **Actions → Farrsal Calendar → Run workflow**. Biarkan **Test only** dicentang. Periksa jumlah rilis, tanggal data, dan hasil tes libSQL lokal. Uji ini tidak memerlukan kredensial Turso.
3. Di **Settings → Secrets and variables → Actions**, buat dua repository secrets untuk database kalender yang dibaca website. Gunakan `TURSO_DATABASE_URL` untuk alamat database dan `TURSO_AUTH_TOKEN` untuk token yang dapat membaca dan menulis. Batasi izin token sesuai kebutuhan. Jangan unggah file .env, token, database, atau hasil pengumpulan ke repositori.
4. Jalankan lagi secara manual dengan **Test only** dimatikan. Status `verified` berarti data tersimpan dan dibaca kembali. Status `unchanged` berarti isinya sama. Jadwal otomatis mencoba melakukan impor sejak workflow berada di branch default. Jika secret belum ada, impor gagal tanpa menulis.
5. Gunakan satu penjadwal saja. Jika penjadwal Mac versi lama pernah diaktifkan, hentikan dari proyek lokal dengan `bash calendar/schedule-mac.sh stop` setelah uji cloud berhasil.

## Pemeriksaan data

- Kalender menggunakan arsip BLS, Federal Reserve, ECB, EIA, Census dan BEA. Tanggal rilis BLS dicocokkan dengan jadwal tahunannya. Jadwal mendatang hanya mencakup kategori yang memiliki waktu rilis dari BLS dan BEA.
- Harga energi dari EIA, CPI dari BLS dan imbal hasil Treasury dibandingkan dengan seri FRED untuk tanggal yang sama. Kurs EUR/IDR dan EUR/USD berasal dari ECB. Inflasi tahunan Indonesia menggunakan dua permintaan ke World Bank, yang tetap merupakan satu penyedia. Harga emas opsional dari NBP dalam PLN per gram tidak diaktifkan di workflow.
- `verify.py` menguji ulang hitungan historis arah pergerakan minyak WTI dan bensin AS sampai November 2026. Hubungan historis tidak membuktikan sebab akibat atau memprediksi pengeluaran seseorang.
- Tes libSQL memakai database sementara. Pemeriksaan gagal bila data wajib hilang, berbeda antarsumber, atau kedaluwarsa. Saat impor, arsip yang menyusut dan versi yang lebih lama ditolak. Slot 1 menyimpan versi aktif dan slot 2 menyimpan versi sebelumnya.

## Jika pembaruan gagal

Periksa langkah yang gagal di Actions. Bila sumber lambat, jalankan ulang uji manual. Bila sumber mengubah format atau merevisi sejarah, periksa datanya sebelum mengubah parser atau patokan uji. Jika pembacaan ulang Turso gagal setelah penulisan, cek kedua slot sebelum mencoba lagi. Untuk menghentikan jadwal pilih **Actions → Farrsal Calendar → … → Disable workflow**.
