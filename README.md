<div align="center">

<img src="assets/hero-industrial.gif" alt="AI Industrial Operations animated hero" width="100%" />

# AI Industrial Operations
### Intelligent kWh Meter Monitoring · Energy Analytics · Power Quality

<p>
  <img src="https://img.shields.io/badge/PROJECT-INDUSTRIAL%20INTELLIGENCE-1d2a22?style=for-the-badge&logo=probot&logoColor=caff8a" alt="Industrial Intelligence" />
  <img src="https://img.shields.io/badge/DATA%20INTERVAL-5%20MIN-26362b?style=for-the-badge&logo=clockify&logoColor=caff8a" alt="5 minute data interval" />
  <img src="https://img.shields.io/badge/DEPLOYMENT-INTRANET-1d2a22?style=for-the-badge&logo=cloudflare&logoColor=caff8a" alt="Intranet deployment" />
  <img src="https://img.shields.io/badge/FOCUS-ENERGY%20VISIBILITY-26362b?style=for-the-badge&logo=homeassistant&logoColor=caff8a" alt="Energy visibility" />
</p>

**Mengubah data meter listrik menjadi visibilitas operasional yang lebih cepat, terukur, dan dapat ditindaklanjuti.**

</div>

---

## The control room for your electrical operations

AI Industrial Operations adalah platform pemantauan kelistrikan industri yang menyatukan data panel, konsumsi energi, kualitas daya, alarm, dan estimasi tren dalam satu dashboard. Sistem dirancang untuk membantu tim Engineering dan Utility melihat kondisi plant, menelusuri performa setiap panel, serta menemukan indikasi yang perlu diperiksa sebelum menjadi masalah operasional.

> **Bukan sekadar dashboard angka.** Platform ini menghubungkan data historis dan kondisi terbaru dengan analitik energi, indikator kualitas daya, serta prediksi berbasis model agar tim memiliki konteks yang lebih baik saat mengambil keputusan.

<div align="center">
  <img src="assets/dashboard-preview.gif" alt="Animated preview of plant overview, real-time monitoring, energy analytics, power quality and forecasts" width="100%" />
  <sub>Animated product tour · cuplikan antarmuka aplikasi</sub>
</div>

## Why it matters

| Tantangan operasional | Kapabilitas platform | Dampak yang dituju |
|---|---|---|
| Data meter tersebar di berbagai panel | Monitoring terpusat per panel dan per grup | Kondisi plant lebih mudah dipantau |
| Sulit melihat pola konsumsi | Analitik selisih counter kWh dan tren energi | Identifikasi konsumen energi utama |
| Alarm terlambat diketahui | Status panel, freshness, dan event alarm | Prioritas pemeriksaan lebih jelas |
| Angka listrik perlu konteks | Tegangan, arus, daya, PF, frekuensi, dan THD | Evaluasi kondisi kelistrikan lebih menyeluruh |
| Perlu gambaran kecenderungan beban | Forecast 2, 3, dan 4 jam | Dukungan perencanaan operasional berbasis data |

## Core capabilities

### 1. Plant overview

Ringkasan kondisi plant dalam satu layar: jumlah panel online, distribusi status normal/peringatan/kritis, daya aktif, frekuensi, faktor daya, energi, dan alarm terbuka. Grafik daya aktif membantu membaca pola beban dalam rentang waktu yang dipilih.

### 2. Real-time panel monitoring

Daftar panel menampilkan identitas perangkat, grup, status koneksi, daya aktif (kW), daya reaktif (kVAr), daya semu (kVA), counter energi kumulatif, serta waktu sampel terakhir. Pencarian dan filter membantu mempersempit panel berdasarkan nama, grup, atau status.

### 3. Detailed electrical panel view

Halaman detail panel menyajikan parameter listrik per perangkat, termasuk:

- Tegangan fasa-ke-netral dan fasa-ke-fasa.
- Arus tiap fasa, arus netral, dan arus grounding jika tersedia.
- Daya aktif, reaktif, dan semu per fasa maupun total.
- Power factor, frekuensi, dan THD.
- Counter kWh, kVArh, dan kVAh.
- Tren historis serta estimasi ke depan.

### 4. Energy analytics

Analitik konsumsi menggunakan **selisih counter kWh kumulatif**, bukan penjumlahan mentah seluruh sampel. Pendekatan ini membuat perhitungan energi lebih relevan untuk meter yang mengirim nilai counter berjalan. Sistem juga menampilkan kontribusi konsumsi per panel dan periode analisis.

### 5. Power quality

Indikator kualitas daya membantu tim mengevaluasi ketidakseimbangan tegangan dan arus, frekuensi, power factor, serta THD. Batas evaluasi ditampilkan sebagai parameter yang dapat dikonfigurasi dan perlu disetujui berdasarkan standar suplai, akurasi meter, dan kriteria Engineering perusahaan.

### 6. Predictive trend & AI insight

Antarmuka menampilkan pilihan horizon prediksi **2 jam, 3 jam, dan 4 jam**. Pada cuplikan aplikasi, model ditandai sebagai **ML Ridge (lag + ritme harian) · `ml-ridge-v1`**. Garis putus-putus oranye merepresentasikan estimasi model, bukan hasil pengukuran meter.

Prediksi dimaksudkan sebagai alat bantu membaca kecenderungan beban. Akurasi model harus terus dievaluasi menggunakan data aktual—misalnya MAE/RMSE—sebelum dipakai sebagai dasar keputusan kritis.

### 7. Alarm, event & system administration

Antarmuka menyediakan area untuk event alarm, kontrol scraper, backup database, ekspor data, pengelolaan pengguna dan peran, konfigurasi panel, aturan alarm, konfigurasi AI, kesehatan sistem, dan audit log. Ketersediaan menu pada UI tidak dengan sendirinya membuktikan seluruh integrasi backend telah diaktifkan; status implementasi perlu diverifikasi pada environment deployment.

---

## Application screenshots

<div align="center">

| Plant overview | Real-time monitoring |
|:---:|:---:|
| <img src="assets/screenshots/03-plant-overview.jpg" alt="Plant overview dashboard" width="100%" /> | <img src="assets/screenshots/06-realtime-monitoring.jpg" alt="Real-time monitoring table" width="100%" /> |
| **Ringkasan kondisi plant** | **Status dan parameter seluruh panel** |

| Energy analytics | Power quality |
|:---:|:---:|
| <img src="assets/screenshots/04-energy-analytics.jpg" alt="Energy analytics dashboard" width="100%" /> | <img src="assets/screenshots/05-power-quality.jpg" alt="Power quality dashboard" width="100%" /> |
| **Konsumsi energi berbasis delta counter** | **Indikator kualitas daya dan batas evaluasi** |

| Panel detail | Trend & forecast |
|:---:|:---:|
| <img src="assets/screenshots/01-detail-panel.jpg" alt="Detailed LVMDP panel view" width="100%" /> | <img src="assets/screenshots/02-trend-forecast.jpg" alt="Trend and forecast charts" width="100%" /> |
| **Parameter listrik per panel** | **Grafik aktual dan estimasi model** |

</div>

## Data flow & system architecture

Alur konseptual sistem berdasarkan lingkungan monitoring yang digunakan:

```mermaid
flowchart LR
    A[Power Meter / Electrical Panel] -->|Modbus RTU over RS-485| B[Data Collector / Scraper]
    B -->|Validated meter samples| C[(PostgreSQL)]
    C -->|Historical + latest data| D[Industrial Operations Dashboard]
    D --> E[Plant Overview & Real-time Monitoring]
    D --> F[Energy Analytics]
    D --> G[Power Quality]
    C --> H[Forecasting Pipeline]
    H --> I[2h / 3h / 4h Forecast]
    D --> J[Alarm & AI Insight]
```

### Monitoring cadence

| Layer | Interval / behavior |
|---|---|
| Pengambilan sampel meter | **5 menit** pada konfigurasi yang ditampilkan |
| Penyegaran antarmuka | **30 detik** pada halaman ikhtisar yang ditampilkan |
| Penyimpanan | PostgreSQL sebagai penyimpanan data monitoring |
| Forecast horizon | 2 jam, 3 jam, dan 4 jam |
| Deployment target | Jaringan lokal / intranet perusahaan |

**Ekosistem integrasi yang digunakan pada proyek:** meter melalui Modbus RTU/RS-485, collector berbasis Python `ModbusSerialClient` pada implementasi akuisisi yang ada, PostgreSQL, serta lapisan dashboard web. Framework dan perintah deployment sebaiknya disesuaikan dengan source code dan konfigurasi repository yang sebenarnya.

## Key metrics & calculation notes

| Parameter | Makna / pendekatan |
|---|---|
| Energi terpakai (kWh) | `counter_kWh_akhir - counter_kWh_awal` untuk rentang waktu terpilih |
| Daya aktif | Besaran daya yang dikonsumsi/digunakan beban, ditampilkan dalam kW |
| Daya reaktif | Komponen daya reaktif, ditampilkan dalam kVAr |
| Daya semu | Besaran daya semu, ditampilkan dalam kVA |
| Power factor | Rasio daya aktif terhadap daya semu; interpretasi mengikuti definisi meter |
| Frekuensi | Frekuensi suplai dalam Hz |
| THD | Total Harmonic Distortion sesuai nilai yang disediakan meter |
| Voltage/current unbalance | Deviasi maksimum fasa terhadap nilai rata-rata, sesuai metode evaluasi yang dikonfigurasi |

> **Penting untuk integritas data:** selisih counter perlu ditandai atau ditangani khusus ketika terjadi reset meter, rollover, pergantian perangkat, data hilang, atau pembacaan tidak berurutan. Jangan menganggap seluruh delta negatif sebagai konsumsi yang valid.

## Data quality, alarms & engineering governance

Dashboard dapat membantu menemukan kondisi yang perlu ditinjau, tetapi interpretasi Engineering tetap diperlukan. Beberapa prinsip implementasi yang disarankan:

1. **Validasi register map.** Cocokkan alamat register, skala, signed/unsigned, urutan fasa, unit, dan faktor CT/PT dengan dokumentasi meter serta hasil pengukuran lapangan.
2. **Bedakan status koneksi dan kualitas sampel.** Panel online belum tentu memiliki data yang valid; timestamp, freshness, nilai kosong, lonjakan, dan perubahan counter perlu diperiksa.
3. **Setujui threshold sebelum dipakai sebagai batas kepatuhan.** Batas PF, THD, frekuensi, dan unbalance harus mengikuti standar suplai serta kebijakan Engineering yang berlaku.
4. **Validasi prediksi dengan data aktual.** Tampilkan periode evaluasi, error model, dan perilaku saat data tidak cukup atau scraper berhenti.
5. **Jaga jejak audit.** Perubahan konfigurasi panel, alarm, pengguna, serta tindakan administratif sebaiknya tercatat.

## Security & deployment principles

- Tempatkan dashboard dan database pada jaringan intranet yang dikendalikan perusahaan.
- Terapkan autentikasi dan role-based access untuk Admin, Engineer, dan Viewer bila model peran tersebut diaktifkan pada aplikasi.
- Gunakan akun database dengan hak akses minimum; pisahkan kredensial collector dan dashboard.
- Simpan secret pada environment variable/secret manager, bukan di repository.
- Batasi akses database dan port Modbus hanya ke host yang membutuhkan.
- Jadwalkan backup PostgreSQL dan uji proses restore secara berkala.
- Gunakan HTTPS pada jaringan internal bila tersedia, serta simpan audit log untuk tindakan administratif.

## Operational boundaries

Platform ini ditujukan untuk **monitoring dan decision support**. Data prediksi bukan data ukur, dan alarm bukan pengganti inspeksi teknisi atau prosedur keselamatan. Sebelum nilai digunakan untuk keputusan operasional, pastikan meter, wiring, CT/PT ratio, register mapping, sinkronisasi waktu, dan kualitas data telah diverifikasi.

Tidak ada klaim bahwa seluruh panel telah tersertifikasi, bahwa prediksi selalu akurat, atau bahwa sistem menggantikan proteksi listrik dan prosedur keselamatan di lapangan.

## Project status & next engineering milestones

- [x] Dashboard ikhtisar plant dan status panel.
- [x] Tampilan monitoring real-time dan detail parameter panel.
- [x] Analitik energi berbasis selisih counter kWh.
- [x] Indikator kualitas daya dan visualisasi tren.
- [x] Tampilan horizon forecast 2/3/4 jam.
- [ ] Finalisasi dan verifikasi register map seluruh meter.
- [ ] Validasi kualitas timestamp, missing samples, reset, dan rollover counter.
- [ ] Backtest forecast dan publikasi metrik MAE/RMSE per panel/jenis beban.
- [ ] Persetujuan formal threshold kualitas daya oleh Engineering.
- [ ] Uji hak akses, backup-restore, audit trail, dan hardening intranet.

## Repository setup notes

README ini mendokumentasikan kapabilitas yang terlihat pada screenshot dan konteks integrasi monitoring proyek. Karena source code, file konfigurasi, dan struktur folder repository belum disertakan pada permintaan ini, perintah instalasi, nama service, port, environment variable, serta langkah deployment **belum ditulis secara spekulatif**. Tambahkan bagian tersebut setelah struktur aktual aplikasi dikonfirmasi.

## Screenshot reference

Seluruh screenshot pada folder `assets/screenshots/` merupakan cuplikan antarmuka yang diberikan untuk dokumentasi ini. Nilai dan status di dalam gambar adalah snapshot pada **8 Desember 2026**, bukan jaminan kondisi sistem saat README dibaca.

---

<div align="center">

### From meter readings to operational intelligence.

**AI INDUSTRIAL OPERATIONS · kWh METER MONITORING**

<sub>Built for visibility, traceability, and data-informed engineering decisions.</sub>

</div>
