import json
import os
import re
import hashlib
from pathlib import Path

import psycopg2
from sentence_transformers import SentenceTransformer

from clean_text import extract_decision_outcome
from config import Config, JSON_DIR, CLEANED_DIR, RAW_DIR


class CaseRepository:
    def __init__(self):
        try:
            self.conn = psycopg2.connect(
                host=Config.DB_HOST,
                port=Config.DB_PORT,
                database=Config.DB_NAME,
                user=Config.DB_USER,
                password=Config.DB_PASSWORD,
            )
            print("Veritabanı bağlantısı başarılı.")
        except Exception as e:
            print(f"Bağlantı hatası: {e}")
            raise SystemExit(1)

        print(f"Model yükleniyor: {Config.MODEL_NAME}")
        self.model = SentenceTransformer(Config.MODEL_NAME)
        print("Model hazır.")

    def reset_cases_table(self):
        cursor = self.conn.cursor()
        cursor.execute("TRUNCATE TABLE cases RESTART IDENTITY;")
        self.conn.commit()
        cursor.close()
        print("Eski cases verileri temizlendi.")

    @staticmethod
    def build_metadata(meta):
        return {
            "source": meta.get("source", "Yargıtay Karar Arama"),
            "query": meta.get("query", ""),
            "topic": meta.get("topic", meta.get("query", "Yargıtay Kararı")),
            "court": meta.get("court", "Bilinmeyen Mahkeme"),
            "case_no": meta.get("case_no", ""),
            "decision_no": meta.get("decision_no", ""),
            "decision_date": meta.get("decision_date", ""),
            "row_text": meta.get("row_text", ""),
            "raw_file": meta.get("raw_file", ""),
        }

    @staticmethod
    def normalize_for_key(text):
        text = re.sub(r"\s+", " ", text or "").strip().casefold()
        text = re.sub(r"\d+", "#", text)
        return text

    @classmethod
    def metadata_key(cls, meta):
        metadata_parts = [
            meta.get("court") or "",
            meta.get("case_no") or "",
            meta.get("decision_no") or "",
            meta.get("decision_date") or "",
        ]

        metadata_key = "|".join(part.strip().casefold() for part in metadata_parts if part)

        return metadata_key or ""

    @classmethod
    def content_key(cls, content):
        normalized_content = cls.normalize_for_key(content)
        return hashlib.sha256(normalized_content.encode("utf-8")).hexdigest()

    @classmethod
    def decision_keys(cls, meta, content):
        return {
            "metadata": cls.metadata_key(meta),
            "content": cls.content_key(content),
        }

    @staticmethod
    def chunk_text(text, max_chars=1400, min_chars=250):
        paragraphs = [
            re.sub(r"\s+", " ", paragraph).strip()
            for paragraph in re.split(r"\n\s*\n+", text or "")
            if paragraph.strip()
        ]

        chunks = []
        current = ""

        for paragraph in paragraphs:
            if not current:
                current = paragraph
                continue

            if len(current) + len(paragraph) + 2 <= max_chars:
                current = f"{current}\n\n{paragraph}"
            else:
                if len(current) >= min_chars:
                    chunks.append(current)
                current = paragraph

        if len(current) >= min_chars:
            chunks.append(current)

        if not chunks and text:
            compact = re.sub(r"\s+", " ", text).strip()
            chunks = [compact[:max_chars]]

        return chunks[:12]

    def build_search_embedding_payload(self, cleaned_content):
        chunks = self.chunk_text(cleaned_content)
        document_embedding = self.model.encode(cleaned_content, normalize_embeddings=True).tolist()

        if not chunks:
            return {
                "version": 2,
                "document": document_embedding,
                "chunks": [],
            }

        chunk_embeddings = self.model.encode(chunks, normalize_embeddings=True)

        return {
            "version": 2,
            "document": document_embedding,
            "chunks": [
                {
                    "text": chunk,
                    "embedding": embedding.tolist(),
                }
                for chunk, embedding in zip(chunks, chunk_embeddings)
            ],
        }

    @staticmethod
    def read_raw_text(meta):
        raw_text = (meta.get("raw_text") or "").strip()
        if raw_text:
            return raw_text

        raw_file = meta.get("raw_file")
        if not raw_file:
            return ""

        raw_path = Path(raw_file)

        if raw_path.exists():
            return raw_path.read_text(encoding="utf-8").strip()

        fallback_path = RAW_DIR / Path(raw_file).name
        if fallback_path.exists():
            return fallback_path.read_text(encoding="utf-8").strip()

        return ""

    def get_json_files(self):
        if not JSON_DIR.exists():
            print(f"HATA: JSON klasörü bulunamadı: {JSON_DIR}")
            return []

        start_id = int(os.getenv("INSERT_START_ID", "1"))
        end_id = int(os.getenv("INSERT_END_ID", "0"))

        files = sorted(
            [
                file
                for file in JSON_DIR.iterdir()
                if file.suffix.lower() == ".json"
                and file.name != "all_decisions.json"
                and int(file.stem.split("_")[-1]) >= start_id
                and (end_id <= 0 or int(file.stem.split("_")[-1]) <= end_id)
            ]
        )

        return files

    def insert_cases(self):
        if not CLEANED_DIR.exists():
            print(f"HATA: Cleaned klasörü bulunamadı: {CLEANED_DIR}")
            print("Önce clean_text.py çalıştırılmış olmalı.")
            return

        files = self.get_json_files()

        if not files:
            print("Aktarılacak JSON dosyası bulunamadı.")
            return

        reset_db = os.getenv("RESET_CASES_TABLE", "1").strip().lower() not in {"0", "false", "no"}

        if reset_db:
            self.reset_cases_table()
        else:
            print("Append modu: mevcut cases verileri korunuyor.")

        cursor = self.conn.cursor()

        total = len(files)
        inserted_count = 0
        skipped_count = 0
        duplicate_count = 0
        seen_metadata_keys = set()
        seen_content_keys = set()

        print(f"İşlenecek {total} adet karar dosyası bulundu.")

        for index, json_path in enumerate(files, 1):
            cleaned_filename = json_path.name.replace(".json", "_cleaned.txt")
            cleaned_path = CLEANED_DIR / cleaned_filename

            if not cleaned_path.exists():
                print(f"[{index}/{total}] Atlandı: {cleaned_filename} bulunamadı.")
                skipped_count += 1
                continue

            try:
                meta = json.loads(json_path.read_text(encoding="utf-8"))
            except Exception as e:
                print(f"[{index}/{total}] Atlandı: JSON okunamadı -> {json_path.name}")
                print(f"Hata: {e}")
                skipped_count += 1
                continue

            cleaned_content = cleaned_path.read_text(encoding="utf-8").strip()

            if not cleaned_content:
                print(f"[{index}/{total}] Atlandı: cleaned text boş -> {cleaned_filename}")
                skipped_count += 1
                continue

            raw_text = self.read_raw_text(meta)
            keys = self.decision_keys(meta, cleaned_content or raw_text)
            metadata_key = keys["metadata"]
            content_key = keys["content"]

            if metadata_key and metadata_key in seen_metadata_keys:
                print(f"[{index}/{total}] Duplicate metadata atlandı: {json_path.name}")
                duplicate_count += 1
                skipped_count += 1
                continue

            if content_key in seen_content_keys:
                print(f"[{index}/{total}] Duplicate içerik atlandı: {json_path.name}")
                duplicate_count += 1
                skipped_count += 1
                continue

            if metadata_key:
                seen_metadata_keys.add(metadata_key)
            seen_content_keys.add(content_key)

            title_parts = []

            if meta.get("court"):
                title_parts.append(meta.get("court"))

            if meta.get("case_no"):
                title_parts.append(f"E. {meta.get('case_no')}")

            if meta.get("decision_no"):
                title_parts.append(f"K. {meta.get('decision_no')}")

            title = " - ".join(title_parts) if title_parts else "Bilinmeyen Mahkeme"

            metadata = self.build_metadata(meta)
            metadata.update(extract_decision_outcome(raw_text or cleaned_content))

            print(f"[{index}/{total}] Vektör üretiliyor: {cleaned_filename}")

            try:
                embedding_payload = self.build_search_embedding_payload(cleaned_content)
            except Exception as e:
                print(f"[{index}/{total}] Atlandı: embedding üretilemedi.")
                print(f"Hata: {e}")
                skipped_count += 1
                continue

            try:
                cursor.execute(
                    """
                    INSERT INTO cases (title, content, raw_text, metadata, embedding)
                    VALUES (%s, %s, %s, %s::jsonb, %s::jsonb)
                    """,
                    (
                        title,
                        cleaned_content,
                        raw_text,
                        json.dumps(metadata, ensure_ascii=False),
                        json.dumps(embedding_payload, ensure_ascii=False),
                    ),
                )

                inserted_count += 1

            except Exception as e:
                self.conn.rollback()
                print(f"[{index}/{total}] DB insert hatası: {json_path.name}")
                print(f"Hata: {e}")
                skipped_count += 1
                continue

        self.conn.commit()
        cursor.close()
        self.conn.close()

        print("İşlem tamamlandı.")
        print(f"Eklenen karar sayısı: {inserted_count}")
        print(f"Atlanan karar sayısı: {skipped_count}")
        print(f"Duplicate atlanan karar sayısı: {duplicate_count}")


if __name__ == "__main__":
    repo = CaseRepository()
    repo.insert_cases()
