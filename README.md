# Chéri(e) Database System API — Starter

Starter ini hanya menyiapkan project FastAPI dan pemeriksaan koneksi database. Belum berisi tabel bisnis, collection analitik, atau endpoint CRUD.

## Stack
- FastAPI + Uvicorn
- MySQL melalui SQLAlchemy + PyMySQL
- MongoDB melalui PyMongo

## 1. Prasyarat
- Python 3.10 atau lebih baru
- MySQL Server aktif
- MongoDB Community Server aktif, atau URI MongoDB Atlas yang valid

Pastikan service database berjalan sebelum menguji endpoint health check.

## 2. Buat virtual environment (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Jika PowerShell memblokir aktivasi script untuk sesi saat ini, jalankan:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## 3. Siapkan konfigurasi

Salin `.env.example` menjadi `.env`, lalu sesuaikan username dan password MySQL serta URI MongoDB.

```powershell
Copy-Item .env.example .env
```

Jangan mengunggah `.env` ke GitHub karena berisi kredensial lokal.

## 4. Buat database MySQL

Masuk ke MySQL client atau phpMyAdmin, lalu jalankan:

```sql
CREATE DATABASE cherie_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```

MongoDB akan menggunakan database `cherie_analytics`. Database/collection MongoDB baru benar-benar muncul setelah dokumen pertama ditulis.

## 5. Jalankan API

Dari folder yang berisi `app/`:

```powershell
python -m uvicorn app.main:app --reload
```

Buka:
- Swagger UI: http://127.0.0.1:8000/docs
- Root: http://127.0.0.1:8000/
- MySQL health check: http://127.0.0.1:8000/api/v1/health/mysql
- MongoDB health check: http://127.0.0.1:8000/api/v1/health/mongodb

## 6. Hasil yang diharapkan

Jika database terhubung, masing-masing endpoint health check mengembalikan HTTP 200 dan JSON dengan `"status": "ok"`.

Contoh:

```json
{
  "status": "ok",
  "database": "mysql",
  "message": "MySQL connection successful"
}
```

Endpoint health check hanya untuk pemeriksaan koneksi dan **tidak dihitung** sebagai endpoint bisnis CRUD untuk ketentuan tugas.

## Struktur folder

```text
cherie_api/
├── app/
│   ├── core/
│   │   └── config.py
│   ├── db/
│   │   ├── mysql.py
│   │   └── mongodb.py
│   ├── routers/
│   │   └── health.py
│   └── main.py
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Troubleshooting singkat
- `Access denied`: cek `MYSQL_USER` dan `MYSQL_PASSWORD` di `.env`.
- `Unknown database 'cherie_db'`: buat database MySQL sesuai langkah 4.
- `Can't connect to MySQL server`: pastikan MySQL Server aktif dan port sesuai.
- MongoDB `ServerSelectionTimeoutError`: pastikan `mongod` aktif atau URI Atlas benar.
- `ModuleNotFoundError`: pastikan virtual environment aktif dan `pip install -r requirements.txt` berhasil.
