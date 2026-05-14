import json
import os
import re
from pathlib import Path

from config import JSON_DIR, CLEANED_DIR


DECISION_START_MARKERS = [
    '"İçtihat Metni"',
    "İçtihat Metni",
    "MAHKEMESİ",
    "Mahkemesi",
    "DAVA",
    "Dava",
]

PAGE_END_MARKERS = [
    "Önceki Karar",
    "Sonraki Karar",
    "PDF Olarak Kaydet",
    "Yazdır",
    "Yargıtay Bilgi İşlem",
    "Yargıtay İçtihat Merkezi",
]

MAX_CLEANED_CHARS = 2800
HEAD_CHARS = 1300
TAIL_CHARS = 1200


def normalize_whitespace(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def crop_to_decision_body(text: str) -> str:
    if not text:
        return ""

    start_indexes = [
        text.find(marker)
        for marker in DECISION_START_MARKERS
        if text.find(marker) != -1
    ]

    if start_indexes:
        text = text[min(start_indexes):]

    end_indexes = [
        text.find(marker)
        for marker in PAGE_END_MARKERS
        if text.find(marker) != -1
    ]

    if end_indexes:
        text = text[:min(end_indexes)]

    return text.strip()


def remove_header_noise(text: str) -> str:
    noise_patterns = [
        r"^\s*T\.?\s*C\.?\s*",
        r"^\s*YARGITAY\s*",
        r"^\s*İÇTİHAT METNİ\s*",
        r"^\s*İçtihat Metni\s*",
        r"^\s*Y\s*A\s*R\s*G\s*I\s*T\s*A\s*Y\s*K\s*A\s*R\s*A\s*R\s*I\s*",
        r"^\s*\"İçtihat Metni\"\s*",
        r"^\s*\"içtihat metni\"\s*",
    ]

    for pattern in noise_patterns:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE | re.MULTILINE)

    return text


def remove_metadata_lines(text: str) -> str:
    lines = text.splitlines()
    cleaned_lines = []

    metadata_prefixes = [
        "MAHKEMESİ",
        "MAHKEMESI",
        "TARİHİ",
        "TARIHI",
        "NUMARASI",
        "ESAS NO",
        "KARAR NO",
        "DAVA TÜRÜ",
        "DAVA TURU",
    ]

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        upper_line = stripped.upper()
        if any(upper_line.startswith(prefix) for prefix in metadata_prefixes):
            continue

        cleaned_lines.append(stripped)

    return "\n".join(cleaned_lines)


def remove_search_result_noise(text: str) -> str:
    cleaned_lines = []

    for line in text.splitlines():
        stripped = line.strip()

        if not stripped:
            cleaned_lines.append("")
            continue

        lowered = stripped.lower()

        if "adet karar bulundu" in lowered:
            continue
        if "kayıt göster" in lowered or "kayıt arasından" in lowered:
            continue
        if stripped in {"10", "25", "50", "100"}:
            continue
        if stripped.startswith("Sıra No Daire Esas Karar Karar Tarihi"):
            continue
        if re.match(r"^\d+\s+.*\d{4}/\d+\s+\d{4}/\d+\s+\d{2}\.\d{2}\.\d{4}$", stripped):
            continue

        cleaned_lines.append(stripped)

    return "\n".join(cleaned_lines)


def remove_common_boilerplate(text: str) -> str:
    patterns = [
        r"Mahalli mahkemesinden verilmiş bulunan.*?gereği görüşülüp düşünüldü\.?",
        r"Taraflar arasındaki.*?gereği düşünüldü:?",
        r"Dosyadaki bütün kağıtlar okunup gereği görüşülüp düşünüldü\.?",
        r"Dosya içerisindeki bütün kağıtlar okunup gereği düşünüldü\.?",
        r"Temyiz dilekçesinin kabulüne karar verildikten sonra.*?gereği düşünüldü:?",
    ]

    for pattern in patterns:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE | re.DOTALL)

    return text.strip()


def strip_dissenting_opinion(text: str) -> str:
    markers = [
        "KARŞI OY",
        "KARSI OY",
        "MUHALEFET ŞERHİ",
        "MUHALEFET SERHI",
    ]
    indexes = [text.find(marker) for marker in markers if text.find(marker) != -1]

    if indexes:
        return text[:min(indexes)].strip()

    return text


def compact_long_text(text: str) -> str:
    if len(text) <= MAX_CLEANED_CHARS:
        return text

    tail_markers = [
        "V. KARAR",
        "IV. KARAR",
        "III. KARAR",
        "\nKARAR",
        "Açıklanan sebeplerle",
        "Açıklanan nedenlerle",
        "SONUÇ",
        "S O N U Ç",
    ]
    tail_start = max(text.rfind(marker) for marker in tail_markers)

    if tail_start == -1:
        tail_start = max(len(text) - TAIL_CHARS, HEAD_CHARS)
    else:
        tail_start = max(tail_start, HEAD_CHARS)

    head_end = max(text.rfind("\n", 0, HEAD_CHARS), text.rfind(".", 0, HEAD_CHARS))
    if head_end < HEAD_CHARS // 2:
        head_end = HEAD_CHARS

    head = text[:head_end].rstrip()
    tail = text[tail_start:].lstrip()
    return f"{head}\n\n[...]\n\n{tail}".strip()


def extract_decision_outcome(text: str) -> dict:
    if not text:
        return {
            "outcome": "unknown",
            "outcome_label": "Tespit edilemedi",
        }

    text_without_dissent = strip_dissenting_opinion(text)
    result_start = max(text_without_dissent.rfind("SONUÇ"), text_without_dissent.rfind("S O N U Ç"))
    result_text = text_without_dissent[result_start:] if result_start != -1 else text_without_dissent[-3000:]
    normalized = result_text.upper()

    if ("DÜZELT" in normalized or "DUZELT" in normalized) and "ONAN" in normalized:
        return {
            "outcome": "corrected_affirmed",
            "outcome_label": "Düzeltilerek onandı",
        }

    if "BOZUL" in normalized:
        return {
            "outcome": "reversed",
            "outcome_label": "Bozuldu",
        }

    if "ONAN" in normalized:
        return {
            "outcome": "affirmed",
            "outcome_label": "Onandı",
        }

    if "REDD" in normalized or "RED" in normalized:
        return {
            "outcome": "rejected",
            "outcome_label": "Reddedildi",
        }

    return {
        "outcome": "unknown",
        "outcome_label": "Tespit edilemedi",
    }


def remove_duplicate_blocks(text: str) -> str:
    paragraphs = re.split(r"\n\s*\n", text)
    seen = set()
    unique = []

    for paragraph in paragraphs:
        normalized = re.sub(r"\s+", " ", paragraph).strip().casefold()

        if not normalized:
            continue

        if len(normalized) >= 100 and normalized in seen:
            continue

        seen.add(normalized)
        unique.append(paragraph.strip())

    return "\n\n".join(unique).strip()


def improve_section_breaks(text: str) -> str:
    section_words = ["Dava,", "Davacı", "Davalı", "Mahkemece", "Olayımıza gelince;", "SONUÇ:"]

    for word in section_words:
        text = text.replace(word, f"\n\n{word}")

    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def clean_legal_text(text: str) -> str:
    if not text:
        return ""

    text = crop_to_decision_body(text)
    text = normalize_whitespace(text)
    text = remove_header_noise(text)
    text = remove_search_result_noise(text)
    text = remove_metadata_lines(text)
    text = remove_common_boilerplate(text)
    text = strip_dissenting_opinion(text)
    text = remove_duplicate_blocks(text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    text = text.replace("Sonuç:", "SONUÇ:")
    text = text.replace("SONUÇ:", "\n\nSONUÇ:")
    text = improve_section_breaks(text)
    text = compact_long_text(text)
    return text.strip()


def process_cleaning():
    CLEANED_DIR.mkdir(parents=True, exist_ok=True)

    if not JSON_DIR.exists():
        print(f"HATA: {JSON_DIR} klasörü bulunamadı.")
        return

    start_id = int(os.getenv("CLEAN_START_ID", "1"))
    end_id = int(os.getenv("CLEAN_END_ID", "0"))

    files = sorted([
        f for f in JSON_DIR.iterdir()
        if f.suffix == ".json"
        and "all_decisions" not in f.name
        and int(f.stem.split("_")[-1]) >= start_id
        and (end_id <= 0 or int(f.stem.split("_")[-1]) <= end_id)
    ])

    print(f"{len(files)} dosya temizlenmek üzere bulundu.")

    for json_path in files:
        data = json.loads(json_path.read_text(encoding="utf-8"))
        raw_content = data.get("raw_text", "")

        if not raw_content and data.get("raw_file"):
            raw_path = Path(data["raw_file"])
            if not raw_path.is_absolute():
                raw_path = JSON_DIR.parent.parent / raw_path
            if raw_path.exists():
                raw_content = raw_path.read_text(encoding="utf-8")

        if not raw_content:
            print(f"Atlandı: {json_path.name} raw_text yok.")
            continue

        cleaned_content = clean_legal_text(raw_content)
        output_path = CLEANED_DIR / json_path.name.replace(".json", "_cleaned.txt")
        output_path.write_text(cleaned_content, encoding="utf-8")

        print(f"Temizlendi: {output_path.name}")


if __name__ == "__main__":
    process_cleaning()
