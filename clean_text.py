import os
import json
import re
from pathlib import Path

# Klasör yolları (Bağıl yollar)
JSON_DIR = Path("data/json")
CLEANED_DIR = Path("data/cleaned")


def clean_legal_text(text):
    """
    Hukuki metinleri temizlemek için özelleştirilmiş fonksiyon.
    """
    if not text: return ""

    # 1. Küçük harfe çevir (Türkçe karakter uyumlu)
    text = text.replace('İ', 'i').replace('I', 'ı').lower()

    # 2. Gereksiz gürültüleri temizle (Örn: "içtihat metni" başlığı)
    noise_patterns = [
        r"içtihat metni",
        r"t\.c\.",
        r"yargıtay",
        r"mahkemesi\s*:",
        r"\d{2}\.\d{2}\.\d{4}\s*tarihli"
    ]
    for pattern in noise_patterns:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE)

    # 3. Birden fazla boşluğu ve satır sonunu normalize et
    text = re.sub(r'\s+', ' ', text)

    return text.strip()


def process_cleaning():
    CLEANED_DIR.mkdir(parents=True, exist_ok=True)

    files = [f for f in os.listdir(JSON_DIR) if f.endswith(".json")]
    print(f"🧹 {len(files)} dosya temizlenmek üzere bulundu.")

    for filename in files:
        with open(JSON_DIR / filename, "r", encoding="utf-8") as f:
            data = json.load(f)
            raw_content = data.get("raw_text", "")

            if raw_content:
                cleaned_content = clean_legal_text(raw_content)

                # Temiz metni .txt olarak kaydet
                output_name = filename.replace(".json", ".txt")
                with open(CLEANED_DIR / output_name, "w", encoding="utf-8") as out:
                    out.write(cleaned_content)
                print(f"✅ Temizlendi: {output_name}")


if __name__ == "__main__":
    process_cleaning()