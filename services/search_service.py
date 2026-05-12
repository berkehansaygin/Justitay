import os
import psycopg2
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv

load_dotenv()


class SearchService:
    def __init__(self):
        try:
            self.conn = psycopg2.connect(
                host=os.getenv("DB_HOST", "localhost"),
                port=os.getenv("DB_PORT", "5433"),
                database=os.getenv("DB_NAME", "justitay"),
                user=os.getenv("DB_USER", "postgres"),
                password=os.getenv("DB_PASSWORD", "1205")
            )
        except Exception as e:
            print(f"❌ DB Bağlantı Hatası: {e}")
            exit()

        # Arama yaparken de aynı modele ihtiyacımız var
        model_name = os.getenv("MODEL_NAME", "msbayindir/turkish-legal-bert-base-uncased-stsb-v1-sts")
        self.model = SentenceTransformer(model_name)

    def search(self, query, top_k=5):
        """
        Kullanıcıdan gelen metni vektöre çevirip veritabanında anlamsal arama yapar.
        """
        print(f"🔍 Aranan kavram: '{query}'")

        # 1. Kullanıcının aramasını vektöre çevir
        query_embedding = self.model.encode(query).tolist()

        # 2. pgvector ile Kosinüs Uzaklığı (<=>) hesapla ve en yakınları getir
        search_sql = """
                     SELECT id, title, content, metadata, (embedding <=> %s::vector) AS distance
                     FROM cases
                     ORDER BY distance ASC
                         LIMIT %s; \
                     """

        cursor = self.conn.cursor()
        cursor.execute(search_sql, (query_embedding, top_k))
        results = cursor.fetchall()
        cursor.close()

        # 3. Sonuçları düzenli bir sözlük (dictionary) listesine çevir
        formatted_results = []
        for row in results:
            formatted_results.append({
                "id": row[0],
                "mahkeme": row[1],
                "metin_ozeti": row[2][:250] + "...",  # Ekrana basmak için ilk 250 karakter
                "metadata": row[3],
                "benzerlik_skoru": round(1 - row[4], 4)  # Uzaklığı benzerlik yüzdesine çeviriyoruz (1 - distance)
            })

        return formatted_results

    def __del__(self):
        if hasattr(self, 'conn'):
            self.conn.close()


# --- TEST KISMI ---
if __name__ == "__main__":
    service = SearchService()

    # Buraya içinde hırsızlık/kira/tahliye geçmeyen ama anlamsal olarak o kapıya çıkan bir şey yaz
    test_query = "ev sahibinin kiracıyı haksız yere evden çıkarması ve sözleşmeyi bozması"

    print("\nSonuçlar getiriliyor...\n" + "=" * 50)

    results = service.search(test_query, top_k=3)

    for i, res in enumerate(results, 1):
        print(f"{i}. Sonuç (Skor: {res['benzerlik_skoru']}) - {res['mahkeme']}")
        print(f"Özet: {res['metin_ozeti']}")
        print("-" * 50)