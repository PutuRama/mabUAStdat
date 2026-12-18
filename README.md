# Chéri(e) Database System API

REST API sederhana untuk mendemonstrasikan penggunaan **MySQL dan MongoDB** dalam satu aplikasi. Versi ini mengikuti scope sederhana proyek Chéri(e): MySQL menyimpan data operasional, sedangkan MongoDB menyimpan snapshot analitik yang dihitung dari data transaksi MySQL.

> **Project scope:** 4 tabel MySQL, 1 collection MongoDB, dan 8 business CRUD endpoints (4 MySQL + 4 MongoDB). Endpoint health check dan root hanya untuk diagnostik, tidak dihitung sebagai endpoint bisnis.

## 1. Gambaran sistem

- **MySQL** menyimpan kategori, produk, pesanan, dan detail pesanan.
- **MongoDB** menyimpan dokumen hasil analisis penjualan pada collection `analytics_snapshots`.
- **FastAPI** menjadi satu backend yang menerima request dan mengakses kedua database.
- **Postman** digunakan untuk menguji delapan endpoint.

### Alur data

```mermaid
flowchart TD
    A[Postman / API Client] --> B[FastAPI]
    B --> C[Product CRUD Service]
    C --> D[(MySQL)]
    B --> E[Analytics Service]
    E --> D
    E --> F[Aggregation]
    F --> G[(MongoDB: analytics_snapshots)]
    B --> H[JSON Response]
```

Untuk analitik, data pesanan dibaca dari MySQL (`orders` dan `order_items`), diagregasi oleh backend, kemudian hasilnya disimpan sebagai dokumen di MongoDB. Tidak ada sinkronisasi otomatis atau background job; pembuatan dan pembaruan snapshot dilakukan melalui endpoint.

## 2. Teknologi

- Python 3.10+
- FastAPI
- Uvicorn
- SQLAlchemy ORM
- PyMySQL
- MongoDB + PyMongo
- Pydantic v2
- python-dotenv
- Postman untuk API testing
- DBeaver / phpMyAdmin untuk memeriksa MySQL

## 3. Struktur project

```text
cherie_api/
├── app/
│   ├── api/
│   │   └── v1/
│   │       ├── __init__.py
│   │       ├── health.py
│   │       ├── products.py
│   │       └── analytics.py
│   ├── core/
│   │   └── config.py
│   ├── db/
│   │   ├── mysql.py
│   │   └── mongodb.py
│   ├── models/
│   │   ├── __init__.py
│   │   ├── product.py
│   │   └── order.py
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── product.py
│   │   └── analytics.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── product_service.py
│   │   └── analytics_service.py
│   └── main.py
├── .env
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

**Tanggung jawab folder:**

| Folder/file | Fungsi |
|---|---|
| `api/v1/` | Route/endpoint HTTP versi 1, menerima request dan mengirim response. |
| `core/config.py` | Membaca konfigurasi aplikasi dari `.env`. |
| `db/mysql.py` | SQLAlchemy engine, `Base`, session factory, dan dependency `get_db()`. |
| `db/mongodb.py` | MongoDB client dan database handle. |
| `models/` | Definisi tabel MySQL menggunakan SQLAlchemy. |
| `schemas/` | Validasi request dan response menggunakan Pydantic. |
| `services/` | Logika bisnis, query, agregasi, serta operasi database. |
| `main.py` | Membuat aplikasi FastAPI dan mendaftarkan router. |

## 4. Database design

### 4.1 MySQL — database `cherie_db_lite`

MySQL menggunakan empat tabel berikut:

| Tabel | Fungsi | Relasi |
|---|---|---|
| `categories` | Master kategori produk (Bouquet, Accessory, Package). | Satu kategori memiliki banyak produk. |
| `products` | Data produk, kategori, harga, occasion, stok, dan status aktif. | `category_id` mengacu ke `categories`. |
| `orders` | Header transaksi dan informasi pelanggan pada transaksi. | Satu order memiliki banyak order items. |
| `order_items` | Rincian produk, jumlah, dan harga satuan saat transaksi. | `order_id` mengacu ke `orders`; `product_id` mengacu ke `products`. |

**Kolom utama:**

- `categories`: `category_id`, `name`, `description`, `created_at`, `updated_at`.
- `products`: `product_id`, `category_id`, `product_code`, `name`, `description`, `occasion`, `price`, `stock_qty`, `is_active`, `created_at`, `updated_at`.
- `orders`: `order_id`, `order_code`, `customer_name`, `customer_phone`, `ordered_at`, `status`, `completed_at`, `created_at`, `updated_at`.
- `order_items`: `item_id`, `order_id`, `product_id`, `quantity`, `unit_price`.

Nominal uang disimpan sebagai bilangan integer Rupiah. `order_items.unit_price` menyimpan harga pada saat transaksi agar perubahan harga produk tidak mengubah riwayat transaksi. Total order dihitung dari `SUM(quantity * unit_price)` dan tidak disimpan sebagai kolom.

**Relasi sederhana:**

```mermaid
erDiagram
    CATEGORIES ||--o{ PRODUCTS : categorizes
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    ORDERS ||--|{ ORDER_ITEMS : contains
```

### 4.2 MongoDB — database `cherie_analytics`

MongoDB menggunakan satu collection utama:

- `analytics_snapshots`

Satu dokumen snapshot menyimpan:

- `snapshot_type`: jenis snapshot, saat ini `sales_summary`.
- `period`: tanggal `from`, `to`, dan `date_basis` (`order_date` atau `completion_date`).
- `generated_at` dan `refreshed_at`: waktu pembuatan dan refresh snapshot.
- `status`: `active` atau `archived`.
- `source`: informasi sumber data, yaitu MySQL.
- `kpis`: jumlah order, order selesai, gross sales, dan unit terjual.
- `orders_by_status`: jumlah order pending, completed, dan cancelled.
- `best_selling_products`: ringkasan jumlah produk terjual dan nilai penjualannya.
- `sales_by_occasion`: ringkasan penjualan berdasarkan label occasion produk.
- `archived_at`: waktu snapshot diarsipkan.

Contoh bentuk dokumen (angka hanya ilustrasi):

```json
{
  "snapshot_type": "sales_summary",
  "period": {
    "from": "2026-12-01",
    "to": "2026-12-17",
    "date_basis": "completion_date"
  },
  "status": "active",
  "source": {
    "database": "mysql",
    "description": "Aggregated from Chéri(e) operational data"
  },
  "kpis": {
    "orders_created_in_period": 6,
    "completed_orders_in_period": 5,
    "gross_sales": 1850000,
    "units_sold": 14
  },
  "best_selling_products": [],
  "sales_by_occasion": []
}
```

MongoDB menyimpan hasil agregasi, bukan salinan seluruh tabel transaksi MySQL.

## 5. Business rules dan batasan scope

1. Produk harus mengacu ke kategori yang sudah ada.
2. `product_code` harus unik.
3. Harga dan stok produk tidak boleh negatif.
4. Produk yang dihapus melalui API **tidak dihapus secara fisik**; `is_active` diubah menjadi `false` agar referensi transaksi lama tetap terjaga.
5. Data analitik hanya menghitung order berstatus `completed` untuk KPI penjualan, best seller, dan sales by occasion.
6. `orders_by_status` menghitung seluruh order yang dibuat pada rentang tanggal yang dipilih.
7. `date_basis=order_date` menggunakan `orders.ordered_at`; `date_basis=completion_date` menggunakan `orders.completed_at` untuk perhitungan penjualan.
8. `gross_sales` dihitung dari `order_items.quantity * order_items.unit_price`. Versi sederhana ini tidak memiliki tabel biaya pengiriman.
9. Setiap produk mempunyai satu label occasion utama berupa teks.
10. POST analytics membuat snapshot baru. PUT menghitung ulang dan memperbarui dokumen snapshot yang sama. DELETE mengarsipkan snapshot dengan status `archived`, bukan menghapus dokumen secara permanen.
11. Tabel `orders` dan `order_items` menjadi sumber data analitik. Dalam scope delapan endpoint ini, data pesanan dimasukkan melalui SQL seed/manual; belum tersedia endpoint CRUD order.
12. Versi ini tidak mencakup login, frontend, payment gateway, pengelolaan pengiriman, maupun endpoint CRUD order.

## 6. Delapan business API endpoints

Base URL lokal: `http://127.0.0.1:8000`

### 6.1 MySQL — Products (4 endpoints)

| Method | Endpoint | Fungsi | Sukses |
|---|---|---|---:|
| `POST` | `/api/v1/products` | Membuat produk baru di MySQL. | 201 |
| `GET` | `/api/v1/products` | Membaca daftar produk dengan filter dan pagination. | 200 |
| `PUT` | `/api/v1/products/{product_id}` | Memperbarui field produk yang dikirim. | 200 |
| `DELETE` | `/api/v1/products/{product_id}` | Menonaktifkan produk (`is_active=false`). | 200 |

Contoh body `POST /api/v1/products`:

```json
{
  "category_id": 1,
  "product_code": "BQT-001",
  "name": "Bouquet Mawar",
  "description": "Red rose bouquet",
  "occasion": "Birthday",
  "price": 185000,
  "stock_qty": 12,
  "is_active": true
}
```

Parameter query untuk GET:

| Parameter | Default | Keterangan |
|---|---:|---|
| `skip` | 0 | Jumlah record yang dilewati. |
| `limit` | 20 | Maksimal 100 record per request. |
| `category_id` | — | Filter kategori. |
| `occasion` | — | Filter label occasion. |
| `search` | — | Mencari berdasarkan nama atau product code. |
| `active_only` | true | Jika true, hanya produk aktif yang ditampilkan. |

### 6.2 MongoDB — Analytics Snapshots (4 endpoints)

| Method | Endpoint | Fungsi | Sukses |
|---|---|---|---:|
| `POST` | `/api/v1/analytics/snapshots` | Mengagregasi data order MySQL dan membuat snapshot MongoDB. | 201 |
| `GET` | `/api/v1/analytics/snapshots` | Membaca daftar snapshot MongoDB. | 200 |
| `PUT` | `/api/v1/analytics/snapshots/{snapshot_id}` | Menghitung ulang snapshot aktif dan memperbarui dokumen yang sama. | 200 |
| `DELETE` | `/api/v1/analytics/snapshots/{snapshot_id}` | Mengarsipkan snapshot. | 200 |

Contoh body POST:

```json
{
  "from": "2026-12-01",
  "to": "2026-12-17",
  "date_basis": "completion_date"
}
```

Parameter query GET:

| Parameter | Default | Keterangan |
|---|---:|---|
| `skip` | 0 | Jumlah dokumen yang dilewati. |
| `limit` | 20 | Maksimal 100 dokumen per request. |
| `status` | `active` | Pilihan `active`, `archived`, atau `all`. |

`PUT` dan `DELETE` membutuhkan `snapshot_id` dari response POST atau GET sebelumnya.

### 6.3 Endpoint diagnostik tambahan

Endpoint berikut bukan bagian dari delapan business CRUD endpoints:

| Method | Endpoint | Fungsi |
|---|---|---|
| `GET` | `/` | Informasi dasar API. |
| `GET` | `/api/v1/health/mysql` | Memeriksa koneksi MySQL. |
| `GET` | `/api/v1/health/mongodb` | Memeriksa koneksi MongoDB. |

## 7. Instalasi dan menjalankan project

Instruksi berikut menggunakan Windows PowerShell. Pastikan Python, MySQL Server, dan MongoDB Server atau MongoDB Atlas tersedia.

### 7.1 Clone atau buka project

Buka terminal pada folder root project, yaitu folder yang berisi `app/` dan `requirements.txt`.

### 7.2 Buat dan aktifkan virtual environment

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Jika PowerShell memblokir aktivasi script pada sesi tersebut:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### 7.3 Konfigurasi environment

Salin file contoh konfigurasi:

```powershell
Copy-Item .env.example .env
```

Sesuaikan isi `.env`:

```env
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=
MYSQL_DATABASE=cherie_db_lite

MONGODB_URI=mongodb://127.0.0.1:27017/
MONGODB_DATABASE=cherie_analytics
```

Gunakan password MySQL lokal milikmu. Jika menggunakan MongoDB Atlas, ganti `MONGODB_URI` dengan connection string Atlas. **Jangan commit atau mengunggah `.env` ke GitHub.**

### 7.4 Buat database MySQL

Jalankan melalui DBeaver atau MySQL client:

```sql
CREATE DATABASE cherie_db_lite
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```

Pastikan `MYSQL_DATABASE` di `.env` sama dengan nama database tersebut.

### 7.5 Buat empat tabel

Dari root project, jalankan:

```powershell
python -c "import app.models; from app.db.mysql import Base, mysql_engine; Base.metadata.create_all(bind=mysql_engine); print('Created tables:', sorted(Base.metadata.tables.keys()))"
```

Hasil yang diharapkan: `categories`, `products`, `orders`, dan `order_items`.

> `create_all()` membuat tabel yang belum ada; perintah ini tidak mengubah atau menghapus tabel lama. Untuk perubahan struktur tabel setelah implementasi berjalan, gunakan migration atau perbarui database pengembangan secara terkontrol.

### 7.6 Masukkan data awal

Tambahkan minimal satu kategori sebelum membuat produk. Contoh:

```sql
INSERT INTO categories (name, description)
VALUES
  ('Bouquet', 'Handcrafted flower bouquets'),
  ('Accessory', 'Gift accessories'),
  ('Package', 'Ready-stock gift packages')
ON DUPLICATE KEY UPDATE description = VALUES(description);
```

Untuk hasil analytics yang tidak nol, isi juga `orders` dan `order_items` dengan transaksi contoh. Gunakan status `completed`, tanggal `completed_at` yang berada dalam periode analisis, dan `product_id` yang valid. Contoh verifikasi transaksi:

```sql
SELECT
    o.order_code,
    o.status,
    o.ordered_at,
    o.completed_at,
    SUM(oi.quantity * oi.unit_price) AS total_amount
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
GROUP BY o.order_id, o.order_code, o.status, o.ordered_at, o.completed_at
ORDER BY o.ordered_at;
```

### 7.7 Jalankan API

```powershell
python -m uvicorn app.main:app --reload
```

Alamat penting:

- Swagger UI: <http://127.0.0.1:8000/docs>
- Root: <http://127.0.0.1:8000/>
- MySQL health: <http://127.0.0.1:8000/api/v1/health/mysql>
- MongoDB health: <http://127.0.0.1:8000/api/v1/health/mongodb>

MongoDB database dan collection dapat dibuat otomatis oleh MongoDB ketika snapshot pertama berhasil ditulis.

## 8. Pengujian dengan Postman

File Postman yang disiapkan untuk project ini:

- `Cherie_Database_System.postman_collection.json`
- `Cherie_Local.postman_environment.json`

Import kedua file tersebut ke Postman, kemudian pilih environment **Cherie Local Environment**. Pastikan `baseUrl` bernilai `http://127.0.0.1:8000` dan `categoryId` mengarah ke kategori yang sudah ada.

Jalankan request sesuai urutan:

1. Create Product
2. Read Created Product
3. Update Product
4. Deactivate Product
5. Create Analytics Snapshot
6. Read Analytics Snapshots
7. Refresh Analytics Snapshot
8. Archive Analytics Snapshot

Collection menggunakan variable untuk menyimpan `productId` dan `snapshotId` dari response sebelumnya. Karena itu, jalankan request dalam urutan tersebut saat menggunakan Collection Runner.

**Catatan:** request DELETE produk melakukan soft-deactivate. Request DELETE analytics melakukan archive. Keduanya mempertahankan record agar riwayat dan referensi tetap tersedia.

## 9. Memahami hasil Analytics

Untuk snapshot dengan rentang `2026-12-01` sampai `2026-12-17` dan `date_basis=completion_date`:

- `orders_created_in_period` menghitung order berdasarkan `ordered_at` dalam periode tersebut.
- `completed_orders_in_period` menghitung order berstatus `completed` dengan `completed_at` dalam periode.
- `gross_sales` adalah jumlah `quantity * unit_price` dari seluruh order completed yang masuk periode analisis.
- `units_sold` adalah jumlah kuantitas item pada order completed tersebut.
- `best_selling_products` mengurutkan produk berdasarkan kuantitas terjual, lalu nilai penjualan.
- `sales_by_occasion` mengelompokkan produk berdasarkan satu label occasion di tabel `products`.
- `orders_by_status` menghitung semua order berdasarkan `ordered_at`, sehingga dapat mencakup pending, completed, dan cancelled.

Jika rentang tanggal tidak mencakup `completed_at` transaksi, KPI penjualan dapat bernilai nol walaupun MySQL berisi order. Periksa nilai `from`, `to`, dan `date_basis` pada request.

## 10. HTTP status dan error umum

| Status | Makna umum |
|---:|---|
| 200 | Request berhasil. |
| 201 | Resource berhasil dibuat. |
| 404 | Produk, kategori, atau snapshot tidak ditemukan. |
| 409 | Konflik aturan bisnis, misalnya product code duplikat atau snapshot sudah diarsipkan. |
| 422 | Request body atau parameter tidak valid. |
| 503 | Database atau layanan penyimpanan tidak tersedia. |

### Troubleshooting

- **`getaddrinfo ENOTFOUND api` di Postman:** URL harus memakai host lengkap, misalnya `http://127.0.0.1:8000/api/v1/products`, atau pilih environment lalu gunakan `{{baseUrl}}`.
- **Postman menampilkan `No Environment`:** pilih `Cherie Local Environment` dari dropdown kanan atas.
- **`Category with ID ... was not found`:** pastikan kategori sudah ada dan `category_id` di request benar.
- **`Product code already exists`:** gunakan `product_code` yang belum dipakai.
- **Analytics bernilai nol:** pastikan ada order completed dan periode snapshot mencakup `completed_at` (atau `ordered_at` jika `date_basis=order_date`).
- **MySQL `Access denied`:** periksa `MYSQL_USER` dan `MYSQL_PASSWORD` di `.env`.
- **MySQL `Unknown database`:** pastikan `cherie_db_lite` sudah dibuat dan sama dengan `MYSQL_DATABASE`.
- **MongoDB `ServerSelectionTimeoutError`:** pastikan MongoDB Server berjalan atau URI Atlas benar.
- **`ModuleNotFoundError`:** aktifkan virtual environment dan jalankan `pip install -r requirements.txt` dari root project.
- **Endpoint tidak muncul di Swagger:** periksa router yang di-include di `app/main.py`, lalu restart Uvicorn.

## 11. Batasan versi ini

Versi sederhana ini dibuat untuk demonstrasi tugas database dan delapan endpoint CRUD. Fitur autentikasi, otorisasi, endpoint pengelolaan order, pembayaran, delivery, UI frontend, scheduled sync, dan deployment production belum termasuk scope. Data order disediakan sebagai data seed agar proses agregasi MySQL ke MongoDB dapat didemonstrasikan.

---

**Project:** Chéri(e) Database System API  
**Scope:** Simplified database assignment — MySQL + MongoDB  
**API version:** 3.0.0
