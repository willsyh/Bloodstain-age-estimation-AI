# Taksiran usia noda darah

Menaksir sudah berapa lama noda darah ada berdasarkan warnanya. Hasilnya adalah taksiran usia, rentang keyakinan 90%, dan peringatan jika warnanya tidak mirip data latihan.

Prototipe penelitian. Jangan gunakan untuk kasus nyata atau bukti pengadilan.

## Mulai di sini

Buka [bloodstain_age_estimation.ipynb](bloodstain_age_estimation.ipynb). Notebook ini berdiri sendiri: data, latihan, evaluasi, uji luar, dan prediksi foto ada di dalamnya.

Berkas `.py` hanya diperlukan untuk website.

## Jalankan website

```powershell
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --port 8321
```

Buka http://localhost:8321. Tampilannya HTML, CSS, dan JavaScript biasa dalam `app/static/`. Semua berkas ada di folder proyek, jadi website berjalan tanpa internet.

Untuk melatih ulang:

```powershell
python scripts/prepare_marrone.py
python scripts/train.py
python -m pytest
```

## Data

| Dataset | Kegunaan | Sumber |
|---|---|---|
| Marrone dkk. 2021 | Latihan: 496 pengukuran CIELAB, 8 donor, 0 jam sampai 60 hari, katun putih | [PMC8540217](https://pmc.ncbi.nlm.nih.gov/articles/PMC8540217/), berkas tambahan |
| HyperBlood 2020 | Uji luar: gambar hiperspektral, 1 jam 20 menit sampai 21 hari, CC BY 4.0 | [Zenodo 3984905](https://zenodo.org/records/3984905) |
| BloodNet 2023 | Studi foto terpisah: 48.042 foto darah kelinci, kira-kira hari ke-1 sampai 28 | [Figshare 21291825](https://figshare.com/articles/dataset/21291825), lisensi tidak dicantumkan |

Minta izin penulis BloodNet sebelum menyebarkan fotonya, termasuk `reports/figures/bloodnet_same_stains.png` dan gambar di Bagian 7 notebook.

Letakkan `data.zip` dan `bloodstain_information.csv` BloodNet di `data/raw/bloodnet/`. Letakkan `molecules-26-06272-s001.zip` di `data/raw/marrone/s001.zip` dan `HyperBlood.zip` di `data/raw/hyperblood/`.

## Metode

Hemoglobin dalam darah kering berubah dari HbO2 menjadi metHb, lalu hemikrom, dan warnanya bergeser dari merah ke cokelat ([Bremmer dkk. 2011](https://pmc.ncbi.nlm.nih.gov/articles/PMC3137592/)). Model memprediksi log usia dari L*, a*, b*, kroma, dan sudut rona.

- **Model spektrofotometer:** regresi ridge kuadratik.
- **Model foto:** SVR pada a* dan b*, dilatih dengan derau warna simulasi (simpangan baku 3 satuan CIELAB).

Model dipilih dari enam konfigurasi. Setiap donor diuji dengan model yang dipilih, dilatih, dan dikalibrasi tanpa darahnya. Rentang 90% dihitung dengan metode conformal.

## Hasil

| Usia sebenarnya | Spektrofotometer: galat median | Dalam rentang | Foto simulasi: galat median | Dalam rentang |
|---|---|---|---|---|
| 0-6 jam | 0,75 jam | 91% | 2,5 jam | 89% |
| 7-24 jam | 2,1 jam | 86% | 12 jam | 83% |
| 2-7 hari | 15 jam | 90% | 6,2 hari | 52% |
| 8-30 hari | 1,8 hari | 88% | 9,7 hari | 97% |
| 31-60 hari | 5,4 hari | 86% | 12,8 hari | 92% |

### Uji luar: HyperBlood

Model gagal dipindahkan ke dataset ini tanpa kalibrasi ulang.

| | Spektrofotometer | Foto |
|---|---|---|
| Area darah yang diuji | 196 | 196 |
| Ditolak karena di luar data latihan | 196 | 195 |
| Usia sebenarnya dalam rentang | 0% | 29% |

Pemeriksaan domain menolak hampir semuanya, jadi pengguna mendapat peringatan. b* dalam HyperBlood sekitar 13 sampai 15 satuan lebih rendah (gambar F) dari data latihan, meskipun kain putihnya netral. Alat, suhu, kain, dan penyiapan sampelnya berbeda. Sinyal penuaan tetap ada: dalam gambar F, a* turun pada setiap langkah dari 39,7 (1 jam 20 menit) menjadi 13,2 (21 hari), tetapi itu hanya satu noda darah dengan 6 titik waktu.

Jalankan ulang dengan `python scripts/extract_hyperblood.py` dan `python scripts/external_test.py`.

### Studi foto: BloodNet

| Masukan CNN | Noda baru, sesi sama | Noda baru, sesi lain |
|---|---|---|
| Foto utuh | 57% | 49% |
| Darah saja | 54% | 42% |
| Latar saja, tanpa darah | 49% | 41% |

Akurasi seimbang untuk 5 kelompok usia, rata-rata 5 model. Tebakan acak mendapat 20%.

- Warna latar saja sudah membawa informasi usia. Tiga angka warna latar mendapat 62% (sesi sama) dan 54% (sesi lain) pada folder asli dataset, setara dengan CNN foto utuh pada folder yang sama.
- Noda darah yang sama muncul di folder latihan, validasi, dan uji dengan ID kelinci berbeda. Jangan gunakan ID kelinci untuk memisahkan data.
- CNN ini kecil dan tidak mereplikasi model dalam makalah asli.

Model BloodNet tidak dipakai di website. Jalankan ulang dengan `prepare_bloodnet.py`, `group_bloodnet.py`, `train_bloodnet.py`, dan `summarise_bloodnet.py` dalam `scripts/`.

## Batasan

- Model belum terbukti pada alat apa pun selain spektrofotometer dalam studi aslinya. Model perlu dikalibrasi dengan kamera yang akan dipakai.
- Kolom foto bukan uji foto ponsel asli. Itu data spektrofotometer yang diberi derau, dan besar derau itu adalah asumsi.
- Model spektrofotometer sangat peka. Galat warna 1 satuan menurunkan cakupan rentang dari 87% menjadi 42%.
- Untuk foto darah berusia 2-7 hari, rentang "90%" hanya benar 52% dari waktu.
- Hanya 8 donor. Cakupan model spektrofotometer untuk donor 2 cuma 60%.
- Data latihan hanya mencakup katun putih dalam ruangan ber-AC sekitar 25 °C. Suhu, kelembapan, sinar matahari, dan permukaan lain tidak dimodelkan.

## Bagian 3D di website

- **Cerita pembuka:** saat digulir, kamera bergerak dari delapan noda di kain katun, ke serat kapas dan sel darah merah, lalu ke molekul heme yang berubah dari oksihemoglobin menjadi methemoglobin dan hemikrom. Warna noda dan latar molekul berasal dari data ukur donor. Bentuk, ukuran, dan gerakannya ilustrasi, tidak sesuai skala.
- **Ruang warna:** 496 pengukuran latihan dan 196 area HyperBlood dalam CIELAB. Setelah menguji foto, hasil Anda ikut ditampilkan.
- **Lawan AI:** prediksi AI berasal dari model yang tidak pernah melihat donor itu.

Model 3D dibuat di Blender 5.3 dan bisa diedit di `assets/3d/adegan.blend`. Setelah mengubahnya, ekspor koleksi `props`, `mikro`, dan `molekul` ke `app/static/models/adegan.glb` tanpa mengganti nama objek, dengan semua objek induk di posisi 0. Adegannya digambar dengan [three.js](https://threejs.org) 0.188 (lisensi MIT), yang disimpan di `app/static/vendor/three/`.

Jika komputer tidak mendukung WebGL, cerita pembuka memakai tampilan datar. Untuk memaksanya, buka `http://localhost:8321/?flat`.

## Tambah data sendiri

Simpan foto lewat formulir **Simpan foto ini ke dataset penelitian** di website, mengikuti [protokol data](docs/protokol_data.md). Setelah ada 5 donor dan 100 foto:

```powershell
python scripts/train_own.py
```

Model baru diuji pada donor yang tidak dilihat, lalu dipakai untuk foto setelah website dijalankan ulang.
