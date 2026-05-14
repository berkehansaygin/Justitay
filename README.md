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

4. **pgAdmin (tarayıcı, Docker):** `http://localhost:50580` — giriş: `.env.docker` içindeki `PGADMIN_DEFAULT_EMAIL` / `PGADMIN_DEFAULT_PASSWORD` (örnek: `admin@example.com` / `admin`).
5. **Veritabanına bağlanma**

   **A) Tarayıcıdaki pgAdmin (önerilen)**  
   Sol panelde **Justitay PostgreSQL (Docker)** sunucusu `docker/pgadmin/servers.json` ile gelir; şifre: `.env.docker` içindeki `POSTGRES_PASSWORD` (varsayılan `justitay_dev`). **Save password** işaretleyebilirsiniz.  
   **Sorgu çalıştırırken:** Sol ağaçta **Databases → justitay** üzerinde sağ tık → **Query Tool**. Sunucuya veya `postgres` sistem veritabanına tıklayıp açılan Query Tool’da `cases` tablosu görünmez; hep **`justitay`** seçili olmalı.  
   Bağlantıyı doğrulamak için Query Tool’da:

   ```sql
   SELECT current_database() AS su_an_aktif_db;
   SELECT datname FROM pg_database WHERE datistemplate = false ORDER BY 1;
   SELECT table_schema, table_name
   FROM information_schema.tables
   WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
   ORDER BY 2;
   SELECT COUNT(*) AS cases_satir_sayisi FROM public.cases;
   ```

   Tablo adı **`cases`** (çoğul); `case` ayrılmış kelimedir ve yanlış sorgu verir. **`COUNT(*)`** sonuç ızgarasında her zaman **tek satır** görünür; toplam kayıt sayısı o satırdaki **`cases_satir_sayisi`** hücresindedir (alt durum çubuğundaki “1 rows affected” = sonuç kümesinde bir satır). 50 satırın kendisini listelemek için: `SELECT * FROM public.cases ORDER BY id LIMIT 50;`

   **B) Windows’a kurulu pgAdmin masaüstü uygulaması**  
   `postgres` host adı Windows’ta çözülmez. **Register → Server → Connection** alanları:

   | Alan | Değer |
   |------|--------|
   | Host | `127.0.0.1` |
   | Port | `.env.docker` içindeki `POSTGRES_PORT` (varsayılan `5432`) |
   | Maintenance database | `justitay` |
   | Username | `postgres` (veya `POSTGRES_USER`) |
   | Password | `POSTGRES_PASSWORD` (varsayılan `justitay_dev`) |

   `docker compose ... up -d` her çalıştığında `servers.json` yeniden uygulanır (`PGADMIN_REPLACE_SERVERS_ON_STARTUP`).

   Veritabanı ve `cases` tablosu ilk Postgres kurulumunda `backend/schema.sql` ile oluşur (volume ilk kez boşken).

6. Backend `.env`: `backend/.env.example` dosyasını `backend/.env` yapın. Docker’daki Postgres’e yerel Flask’tan bağlanırken **`DB_HOST=127.0.0.1`** ve **`DB_PORT`**, `.env.docker` ile aynı map port (varsayılan `5432`) kullanın.

7. Backend ve frontend’i yerelde çalıştırmak için: `backend/README.md`, `frontend/README.md` veya `markdowns/README_WINDOWS.md`.

## Klasik kurulum (PostgreSQL bilgisayarda)

Docker kullanmıyorsanız PostgreSQL’i yerel kurup `schema.sql` çalıştırın; ayrıntılar `markdowns/README_WINDOWS.md`.

## Eski notlar

- `scraper.py`, `clean_text.py`, `insert_data.py` ile veri çekme ve yükleme.
- Mac’te `5000` portu AirPlay ile çakışabildiği için Flask varsayılanı `5050` civarında tutulmuştur.
