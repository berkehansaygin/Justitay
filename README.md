# Justitay

Yapay zekâ destekli semantik arama ve Yargıtay kararları için araştırma asistanı.

## Hızlı başlangıç (Docker: PostgreSQL + pgAdmin)

1. [Docker Desktop](https://www.docker.com/products/docker-desktop/) kurulu olsun.
2. Repo kökünde ortam dosyasını oluşturun:

   ```bash
   cp .env.docker.example .env.docker
   ```

   Windows PowerShell:

   ```powershell
   Copy-Item .env.docker.example .env.docker
   ```

   Üretimde `POSTGRES_PASSWORD` ve `PGADMIN_DEFAULT_PASSWORD` değerlerini mutlaka değiştirin.

3. Konteynerleri başlatın:

   ```bash
   docker compose --env-file .env.docker up -d
   ```

4. **pgAdmin:** tarayıcıda `http://localhost:50580` — giriş e-posta ve şifre `.env.docker` içindeki `PGADMIN_*` değerleri (örnek: `admin@justitay.local` / `admin`).
5. pgAdmin’de **Register → Server**:
   - **General → Name:** `Justitay` (istediğiniz isim)
   - **Connection → Host:** `postgres` (Docker ağındaki servis adı)
   - **Port:** `5432`
   - **Maintenance database:** `justitay`
   - **Username / Password:** `.env.docker` içindeki `POSTGRES_USER` / `POSTGRES_PASSWORD`

   Veritabanı ve `cases` tablosu ilk `postgres` kurulumunda `backend/schema.sql` ile otomatik oluşur; pgAdmin ile ekstra “CREATE DATABASE” gerekmez (ilk kez volume boşken).

6. Backend `.env`: `backend/.env.example` dosyasını `backend/.env` yapın; Docker ile aynı kullanıcı/şifre/veritabanı adını kullanın (`DB_HOST=localhost`, `DB_PORT` dışarıdan map edilen port).

7. Backend ve frontend’i yerelde çalıştırmak için: `backend/README.md`, `frontend/README.md` veya `markdowns/README_WINDOWS.md`.

## Klasik kurulum (PostgreSQL bilgisayarda)

Docker kullanmıyorsanız PostgreSQL’i yerel kurup `schema.sql` çalıştırın; ayrıntılar `markdowns/README_WINDOWS.md`.

## Eski notlar

- `scraper.py`, `clean_text.py`, `insert_data.py` ile veri çekme ve yükleme.
- Mac’te `5000` portu AirPlay ile çakışabildiği için Flask varsayılanı `5050` civarında tutulmuştur.
