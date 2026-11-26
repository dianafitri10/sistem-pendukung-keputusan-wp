# Sistem Pendukung Keputusan Metode Pembelajaran Online

Aplikasi web tugas akhir untuk memilih alternatif pembelajaran online terbaik menggunakan metode **Weighted Product**. Versi ini telah disesuaikan dengan dataset `Data Kuesioner WP Pembelajaran Online.xlsx` yang berisi 38 responden, 25 alternatif, dan 5 kriteria.

## Fitur utama

- Autentikasi masuk, daftar, lupa kata sandi, atur ulang kata sandi, dan keluar.
- Input data melalui Google Sheets, CSV, XLSX, atau XLS.
- Pembacaan langsung judul pertanyaan panjang dari Google Forms.
- Transformasi skala Likert menjadi angka 1 sampai 5.
- Pemeriksaan data kosong, duplikat, nilai hilang, dan nilai tidak valid.
- Pembentukan matriks keputusan 25 alternatif × 5 kriteria.
- Normalisasi bobot, vektor S, vektor V, dan pemeringkatan.
- Grafik matriks keputusan dan nilai preferensi.
- Empat laporan PDF formal dengan kop Universitas Indraprasta PGRI, hari dan tanggal berbahasa Indonesia, serta blok tanda tangan penanggung jawab.
- Ekspor data pendukung dalam CSV dan XLSX.

## Alternatif dalam dataset

A1 Zoom, A2 Google Meet, A3 Google Classroom, A4 Microsoft Teams, A5 Edmodo, A6 LMS, A7 YouTube, A8 Discord, A9 WhatsApp, A10 Ruang Guru, A11 Zenius, A12 Quipper School, A13 Quizizz, A14 Kahoot!, A15 Google Forms, A16 School Box, A17 Open edX, A18 Whereby, A19 Nearpod, A20 Kelas Pintar, A21 Mentimeter, A22 Jitsi Meet, A23 Moodle, A24 Coursera, dan A25 Skype.

## Kriteria

| Kode | Kriteria | Atribut |
|---|---|---|
| C1 | Kemudahan Penggunaan | Benefit |
| C2 | Interaktivitas | Benefit |
| C3 | Efisiensi Penggunaan Data Internet | Benefit |
| C4 | Fleksibilitas Waktu | Benefit |
| C5 | Kapasitas Pengguna | Benefit |

C3 menggunakan atribut **benefit** karena pertanyaan dataset berbunyi “hemat penggunaan kuota internet”. Skor tinggi berarti alternatif semakin hemat dan semakin baik.

## Struktur proyek

```text
spk-pembelajaran-online-wp/
├── app.py
├── config.py
├── wp_engine.py
├── pdf_reports.py
├── requirements.txt
├── README.md
├── render.yaml
├── data/
│   ├── users.json
│   ├── sample_kuesioner.csv
│   └── Data Kuesioner WP Pembelajaran Online.xlsx
├── uploads/
├── static/
│   ├── assets/
│   ├── css/style.css
│   └── js/auth.js
└── templates/
```

## Menjalankan di Windows

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
$env:SECRET_KEY="ganti-dengan-secret-key-yang-panjang-dan-acak"
python app.py
```

Buka:

```text
http://127.0.0.1:5000
```

Buat akun melalui halaman **Daftar**, lalu masuk.

## Menguji dengan dataset yang disertakan

1. Pilih sumber **Unggah File**.
2. Pilih `data/Data Kuesioner WP Pembelajaran Online.xlsx` atau `data/sample_kuesioner.csv`.
3. Isi bobot C1 sampai C5.
4. Klik **Proses Weighted Product**.

Contoh bobot untuk pengujian sistem:

```text
C1 = 5
C2 = 4
C3 = 3
C4 = 4
C5 = 5
```

Bobot tersebut hanya contoh pengujian. Gunakan bobot penelitian yang telah ditetapkan untuk hasil akhir tugas akhir.

## Format laporan PDF formal

Setiap laporan PDF memuat:

- Kop Universitas Indraprasta PGRI.
- Fakultas Teknik dan Ilmu Komputer.
- Program Studi Teknik Informatika.
- Alamat kampus.
- Hari dan tanggal dalam bahasa Indonesia, misalnya `Senin, 24 Juli 2023`.
- Waktu cetak dalam WIB.
- Nama peneliti dan NPM.
- Blok tanda tangan penanggung jawab pada bagian akhir laporan.

Identitas kop dan penanda tangan dapat diubah melalui `REPORT_IDENTITY` pada `config.py`. Zona waktu laporan diatur melalui `REPORT_TIMEZONE`.

## Google Sheets

Spreadsheet harus dapat dilihat oleh siapa saja yang memiliki tautan. Sistem menerima judul kolom seperti:

```text
A1 - Zoom [Zoom mudah digunakan]
A1 - Zoom [Zoom memiliki interaktivitas yang baik]
A1 - Zoom [Zoom hemat penggunaan kuota internet]
A1 - Zoom [Zoom fleksibel digunakan kapan saja]
A1 - Zoom [Zoom mampu menampung banyak peserta]
```

Pola yang sama berlaku sampai A25. Sistem juga menerima nama kolom standar `A1_C1` sampai `A25_C5`.

## Skala Likert

| Jawaban | Nilai |
|---|---:|
| Sangat Tidak Setuju | 1 |
| Tidak Setuju | 2 |
| Netral | 3 |
| Setuju | 4 |
| Sangat Setuju | 5 |

## Rumus Weighted Product

Normalisasi bobot:

```text
Wj = wj / Σwj
```

Vektor S:

```text
Si = ∏(xij ^ wj)
```

Vektor V:

```text
Vi = Si / ΣSi
```

Alternatif dengan nilai V terbesar menjadi peringkat pertama.

## Laporan

1. Ringkasan hasil keputusan dalam PDF.
2. Preprocessing data dalam PDF, CSV, dan XLSX.
3. Perhitungan Weighted Product dalam PDF, CSV, dan XLSX.
4. Visualisasi dan pemeringkatan dalam PDF.

## Deploy ke Render

```text
Build command: pip install -r requirements.txt
Start command: gunicorn app:app
```

Isi environment variable `SECRET_KEY`. Gunakan `SESSION_COOKIE_SECURE=true` saat aplikasi berjalan melalui HTTPS.
