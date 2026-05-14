# Justitay Windows Kurulum ve Çalıştırma

Bu paket Windows için temizlenmiştir. Mac'e ait `.venv`, `.git`, `__MACOSX`, `__pycache__` ve `node_modules` klasörleri pakete dahil edilmemiştir. Windows'ta bağımlılıklar yeniden kurulmalıdır.

## 1. Gerekli programlar

- Python 3.12
- Node.js LTS veya güncel Node.js
- PostgreSQL
- pgvector eklentisi
- Google Chrome

## 2. Backend kurulumu

PowerShell'i backend klasöründe açın:

```powershell
cd backend
copy .env.example .env
notepad .env
```

`.env` içindeki şu alanları kendi bilgisayarınıza göre düzenleyin:

```env
DB_USER=postgres
DB_PASSWORD=POSTGRES_SIFRENIZ
DB_NAME=justitay
```

Sanal ortamı kurup backend'i çalıştırmak için:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\run_backend_windows.ps1
```

Backend çalışınca şu adresler açılmalıdır:

```text
http://127.0.0.1:5050/
http://127.0.0.1:5050/health
```

## 3. Database tablo kurulumu

PostgreSQL'de `justitay` veritabanını oluşturun. Sonra backend klasöründeki `schema.sql` dosyasını çalıştırın.

Örnek:

```powershell
psql -U postgres -d justitay -f schema.sql
```

DBeaver kullanıyorsanız `schema.sql` içeriğini SQL Editor'e yapıştırıp çalıştırabilirsiniz.

## 4. Scraper + cleaning + insert pipeline

Backend klasöründe:

```powershell
.\.venv\Scripts\Activate.ps1
python scraper.py
python clean_text.py
python insert_data.py
```

Alternatif olarak:

```powershell
.\run_pipeline_windows.ps1
```

Üretilen dosyalar proje içinde tutulur:

```text
backend/data/raw
backend/data/json
backend/data/cleaned
```

## 5. Frontend kurulumu

Yeni bir PowerShell penceresinde frontend klasörüne girin:

```powershell
cd frontend
copy .env.example .env
npm install
npm run dev
```

Frontend varsayılan olarak şu adreste çalışır:

```text
http://localhost:5173
```

## 6. Önemli Windows notları

- Eski Mac `.venv` kullanılmaz. Windows'ta yeni `.venv` kurulur.
- Eski Mac `node_modules` kullanılmaz. Windows'ta `npm install` yeniden çalıştırılır.
- Backend portu `5050` olarak ayarlandı.
- Frontend API adresi `.env` içindeki `VITE_API_BASE_URL` ile değiştirilebilir.
- PostgreSQL kullanıcı adı artık koda gömülü değildir; `.env` üzerinden okunur.
- Dosya yolları `pathlib` ile düzenlendiği için Windows path ayracı problemi azaltıldı.
