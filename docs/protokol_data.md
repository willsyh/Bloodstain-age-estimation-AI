# Protokol pengumpulan data noda darah

Tujuan: mengumpulkan foto noda darah dengan usia yang diketahui, agar model bisa dilatih dan diuji pada kondisi yang lebih beragam dari dataset publik.

## Sebelum mulai

- Darah manusia memerlukan persetujuan etik dari institusi dan persetujuan tertulis dari donor. Pengambilan darah dilakukan petugas terlatih.
- Darah hewan dari rumah potong atau pemasok laboratorium lebih mudah didapat, tetapi catat spesiesnya. Jangan campurkan dengan data manusia tanpa label.
- Anggap semua sampel menular: gunakan sarung tangan, pelindung mata, kabinet keamanan hayati jika ada, dan pembuangan limbah klinis.
- Catat antikoagulan (EDTA, heparin, atau tidak ada). Zat ini bisa mengubah cara darah mengering dan menua.

## Rancangan minimum

| Faktor | Saran awal |
|---|---|
| Donor | 8 atau lebih |
| Substrat | katun putih, kayu, keramik, kertas |
| Volume | 50 µL |
| Suhu | 22 °C dan 30 °C |
| Kelembapan | 45% dan 75% |
| Replikasi | 3 untuk setiap kombinasi |

Jika sumber daya terbatas, kurangi kombinasi kondisi dulu. Pertahankan jumlah donor, karena akurasi harus diuji pada donor yang belum pernah dilihat model.

Jadwal foto: 0, 1, 2, 4, 6, 8, 12, 24, 36, dan 48 jam, lalu hari ke-3, 5, 7, 10, 14, 21, 30, 45, dan 60.

## Cara mengambil foto

1. Letakkan kartu acuan putih atau kartu warna pada bidang yang sama dengan noda darah.
2. Gunakan lampu putih yang tetap (CRI 95 atau lebih) pada sudut 45°. Hindari pantulan mengilap pada darah.
3. Kunci pencahayaan (exposure), ISO, dan white balance. Matikan HDR, mode malam, dan filter.
4. Simpan RAW jika bisa, beserta JPEG. Pastikan bidang putih tidak terlalu terang (nilai RGB di bawah 250).
5. Ambil 3 foto setiap kali. Simpan sampel dalam gelap di antara sesi, kecuali cahaya adalah faktor yang diteliti.

## Simpan setiap foto

1. Jalankan website dan pilih foto.
2. Tandai darah dan acuan putih.
3. Buka **Simpan foto ini ke dataset penelitian**, isi datanya, lalu simpan.

Foto asli dan `photos.csv` disimpan dalam `data/own/`. Folder ini tidak dimasukkan ke Git. Jika foto memuat lokasi GPS dalam EXIF, lokasi itu ikut tersimpan, jadi matikan lokasi pada kamera.

Gunakan kode donor, bukan nama. Periksa waktu "Foto diambil", karena nilai awalnya diambil dari tanggal berkas. Website menolak foto ganda, serta noda darah yang tercatat dengan donor atau waktu tetesan berbeda.

Setelah ada minimal 5 donor dan 100 foto:

```powershell
python scripts/train_own.py
```

Skrip ini menguji setiap donor secara terpisah dan menyimpan `reports/own_metrics.json`. Jalankan ulang website untuk memakai model baru pada foto.

## Aturan evaluasi

- Bagi data menurut donor, bukan menurut foto. Foto noda yang sama di set latihan dan uji akan membuat akurasi terlihat lebih baik dari sebenarnya.
- Sisihkan satu substrat dan satu ponsel sepenuhnya untuk uji akhir.
- Laporkan galat menurut rentang usia, dan persentase sampel yang benar-benar berada dalam rentang keyakinan.
