# Perubahan Penyesuaian Dataset

Versi ini disesuaikan dengan `Data Kuesioner WP Pembelajaran Online.xlsx`.

- Alternatif diperluas dari 4 menjadi 25, yaitu A1 Zoom sampai A25 Skype.
- Kolom penilaian diperluas menjadi 125 kolom, yaitu A1_C1 sampai A25_C5.
- Judul pertanyaan panjang Google Forms dipetakan otomatis.
- Spasi tambahan pada kolom A4 dan salah ketik `Goggle Classroom` pada A3 tetap dapat dibaca.
- C3 diubah menjadi `Efisiensi Penggunaan Data Internet` dengan atribut benefit karena pertanyaan menilai kehematan kuota.
- Grafik dan laporan PDF disesuaikan agar dapat menampilkan 25 alternatif.
- Tampilan topbar diperbaiki agar logo dan judul tidak bertumpuk.
- Dataset XLSX asli dan versi CSV disertakan pada folder `data`.


## Perbaikan Laporan Resmi

- Menambahkan kop Universitas Indraprasta PGRI pada seluruh laporan PDF.
- Menambahkan Fakultas Teknik dan Ilmu Komputer serta Program Studi Teknik Informatika.
- Menambahkan hari dan tanggal otomatis dalam bahasa Indonesia.
- Menggunakan zona waktu Asia/Jakarta agar tanggal dan waktu sesuai WIB.
- Menambahkan blok tanda tangan penanggung jawab/peneliti pada akhir setiap laporan PDF.
- Menambahkan logo resmi Unindra dari dokumen tugas akhir ke `static/assets/logo_unindra.png`.
- Identitas laporan dapat diubah melalui `REPORT_IDENTITY` pada `config.py`.
