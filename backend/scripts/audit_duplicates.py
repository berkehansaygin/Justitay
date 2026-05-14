import hashlib
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from config import RAW_DIR


def normalize(text):
    text = text.casefold().replace("i̇", "i")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def fingerprint(text):
    normalized = normalize(text)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def main():
    files = []

    for path in sorted(RAW_DIR.glob("*.txt")):
        text = path.read_text(encoding="utf-8")
        normalized = normalize(text)
        files.append((path.name, normalized, fingerprint(text)))

    exact_groups = {}

    for name, normalized, key in files:
        exact_groups.setdefault(key, []).append(name)

    print("Exact duplicate groups:")
    found_exact = False

    for names in exact_groups.values():
        if len(names) > 1:
            found_exact = True
            print(" - " + ", ".join(names))

    if not found_exact:
        print(" - Yok")

    print("\nNear duplicate pairs (ratio >= 0.70):")
    found_near = False

    for index, (name_a, text_a, _) in enumerate(files):
        for name_b, text_b, _ in files[index + 1:]:
            ratio = SequenceMatcher(None, text_a, text_b).ratio()

            if ratio >= 0.70:
                found_near = True
                print(f" - {name_a} <-> {name_b}: {ratio:.2f}")

    if not found_near:
        print(" - Yok")


if __name__ == "__main__":
    main()
