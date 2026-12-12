# Wireless Dual Test — UNESA

Pengukuran Wi-Fi 2.4 GHz dan Bluetooth Low Energy secara paralel antara Lenovo LOQ (Windows) dan MacBook Air M4 (macOS). Satu sesi per meter; tidak ada repetitions atau rata-rata antar sesi. LoRa tidak digunakan.

## Persiapan

1. Di Lenovo LOQ, aktifkan Mobile Hotspot Wi-Fi dengan band 2.4 GHz dan Bluetooth. Hubungkan MacBook hanya ke hotspot tersebut. Matikan VPN dan jaringan lain yang dapat mengalihkan rute. Pastikan MacBook tidak sleep. Internet tidak diperlukan saat pengujian.
2. MacBook: pasang Python 3 dan Xcode Command Line Tools (`xcode-select --install`, sekali saja). Di Terminal, masuk folder proyek dan jalankan `bash start_mac.sh`. Izinkan akses Bluetooth dan koneksi jaringan masuk jika diminta. Tunggu pesan Wi-Fi receiver ready dan BLE receiver ready. Lihat IPv4 Wi-Fi di System Settings > Wi-Fi > Details > TCP/IP.
3. Windows: gunakan Python 3.11–3.13. Dari folder proyek jalankan `py -m pip install -r requirements.txt`. Bluetooth harus aktif. Tidak perlu memasangkan perangkat lewat Settings.
4. Windows: jalankan `py windows_test.py --ip 192.168.137.2` (ganti IP dengan IPv4 MacBook). Masukkan 1, lalu pindahkan MacBook ke 2 m setelah hasil disimpan; ulangi hingga keduanya gagal. Ketik q untuk keluar. CSV otomatis `results.csv`. Untuk eksperimen baru gunakan `--output hasil_baru.csv`.

Default transfer masing-masing 10.000.000 byte. BLE dapat sangat lambat; timeout default 1800 detik per transfer. Untuk tes awal cepat pakai `--wifi-bytes 100000 --ble-bytes 100000 --output pilot.csv`. Jangan mencampur pilot dengan eksperimen utama. BLE packet payload menyesuaikan MTU (minimal 12 byte untuk MTU 23); `--ble-interval` mengatur jeda penulisan (default 0,005 s). Ukuran, interval dan timeout harus konsisten sepanjang eksperimen.

## Metode

- Wi-Fi: UDP payload hingga 1000 byte/paket, nomor sesi dan urutan di header; HTTP hanya kontrol dan laporan. RTT satu echo UDP sebelum transfer. RSSI asli MacBook CoreWLAN pada jaringan yang terhubung, sesudah transfer; kosong jika tidak tersedia.
- BLE: Windows central mengirim GATT write-without-response ke MacBook peripheral, dengan header sesi dan nomor urut. Receiver menghitung paket unik. RTT satu GATT write-with-response untuk perintah start. RSSI asli iklan BLE yang diterima Windows sebelum koneksi; arah RSSI terbalik dari payload BLE dan berbeda dari RSSI Wi-Fi. Jangan mengklaim sebagai RSSI penerima MacBook. Jika iklan tidak ditemukan, hasil kosong dengan alasan. BLE scan dapat dibatasi via `--ble-address`.
- Kedua transfer menunggu persiapan link lainnya (maksimum 45 detik); kemudian berjalan paralel. Link yang gagal tidak menghentikan link lain. Akhir transfer tidak harus bersamaan karena kecepatan berbeda.
- Throughput aplikasi = byte payload unik yang benar-benar diterima × 8 / rentang waktu antara paket pertama dan terakhir diterima / 1.000.000. Jika kurang dari dua paket, durasi dan throughput tidak dapat diukur. Header tidak dihitung. Ini throughput dengan pacing program, bukan kapasitas maksimal perangkat.
- Packet loss aplikasi = (paket yang diserahkan ke API pengiriman − paket unik diterima) / paket yang diserahkan × 100%. BLE link-layer dapat retransmit: hasil bukan kehilangan frame radio mentah. Jika laporan receiver tidak bisa diperoleh, nilai dikosongkan agar tidak mengarang 100% loss. Kolom status/error menjelaskan kegagalan.
- RTT Wi-Fi dan BLE memakai protokol berbeda dan bukan delay satu arah. Hasil merepresentasikan kondisi coexistence radio dan beban program; bukan benchmark radio terisolasi.
- Satu baris CSV per jarak berisi kedua teknologi. Jarak yang sudah tercatat tidak bisa dimasukkan ulang dalam CSV yang sama. Jika kedua koneksi gagal, cek alasan dan konfirmasi eksperimen berakhir.

Lakukan uji coba dekat sebelum eksperimen resmi; radio fisik dan izin OS harus diperiksa di perangkat. Program tidak membuat data pengukuran sintetis.
