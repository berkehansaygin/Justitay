import os
import json
import psycopg2
from pathlib import Path
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv

load_dotenv()


class CaseRepository:
    def __init__(self):
        try:
            self.conn = psycopg2.connect(
                host=os.getenv("DB_HOST", "localhost"),
                port=os.getenv("DB_PORT", "5433"),
                database=os.getenv("DB_NAME", "justitay"),
                user=os.getenv("DB_USER", "postgres"),
                password=os.getenv("DB_PASSWORD", "1205")
            )
            print("🚀 Veritabanı bağlantısı başarılı.")
        except Exception as e:
            print(f"❌ Bağlantı hatası: {e}")
            exit()

        model_name = os.getenv("MODEL_NAME", "msbayindir/turkish-legal-bert-base-uncased-stsb-v1-sts")
        print(f"⏳ {model_name} yükleniyor...")
        self.model = SentenceTransformer(model_name)
        print("✅ Model hazır.")

    def insert_cases(self):
        JSON_DIR = Path("data/json")
        CLEANED_DIR = Path("data/cleaned")

        if not JSON_DIR.exists():
            print("❌ HATA: 'data/json' klasörü bulunamadı!")
            return

        cursor = self.conn.cursor()

        # Filtreleme: Sadece .json ile biten ve 'all_decisions' olmayan dosyalar
        files = [f for f in os.listdir(JSON_DIR) if f.endswith(".json") and "all_decisions" not in f]

        total = len(files)
        print(f"📂 İşlenecek {total} adet karar dosyası bulundu.")

        inserted_count = 0
        for index, filename in enumerate(files, 1):
            txt_name = filename.replace(".json", "_cleaned.txt")
            txt_path = CLEANED_DIR / txt_name

            if txt_path.exists():
                with open(JSON_DIR / filename, "r", encoding="utf-8") as f:
                    meta = json.load(f)

                with open(txt_path, "r", encoding="utf-8") as f:
                    content = f.read()

                # Vektör üretimi
                print(f"[{index}/{total}] 🧠 Vektör üretiliyor: {txt_name}")
                embedding = self.model.encode(content).tolist()

                insert_query = """
                               INSERT INTO cases (title, content, raw_text, metadata, embedding)
                               VALUES (%s, %s, %s, %s, %s) \
                               """
                cursor.execute(insert_query, (
                    meta.get("court", "Bilinmeyen Mahkeme"),
                    content,
                    meta.get("raw_text", ""),
                    json.dumps(meta),
                    embedding
                ))
                inserted_count += 1
            else:
                print(f"⚠️ Atlandı: {filename} (Temizlenmiş metni bulunamadı)")

        self.conn.commit()
        cursor.close()
        print(f"✨ İşlem tamamlandı! {inserted_count} adet veri veritabanına aktarıldı.")


if __name__ == "__main__":
    repo = CaseRepository()
    repo.insert_cases()