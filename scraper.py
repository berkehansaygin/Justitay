import json
import re
import time
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from webdriver_manager.chrome import ChromeDriverManager

# --- YAPILANDIRMA ---
BASE_URL = "https://karararama.yargitay.gov.tr"
SEARCH_KEYWORD = "kira"
MAX_DECISIONS = 20

# ARTIK MASAÜSTÜNE DEĞİL, PROJE İÇİNE BAKIYORUZ
# Path(".") mevcut klasörü (Justitay) temsil eder.
DATA_BASE_DIR = Path("data")
RAW_DIR = DATA_BASE_DIR / "raw"
JSON_DIR = DATA_BASE_DIR / "json"

# Klasörler yoksa otomatik oluşturulur
for folder in [RAW_DIR, JSON_DIR]:
    folder.mkdir(parents=True, exist_ok=True)

SEEN_DECISION_KEYS = set()


# --- DRIVER AYARLARI ---
def setup_driver():
    chrome_options = Options()
    chrome_options.add_argument("--start-maximized")
    # Otomasyon olduğumuzu gizlemek için
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")

    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=chrome_options
    )
    return driver


def wait(driver, seconds=20):
    return WebDriverWait(driver, seconds)


# --- TEMİZLEME VE DOSYA YÖNETİMİ ---
def safe_filename(decision_id, suffix):
    return f"decision_{decision_id:06d}_{suffix}.txt"


def normalize_raw_text(raw_text):
    """
    Site arayüz gürültüsünü (butonlar, footer vb.) temizler.
    """
    if not raw_text: return ""

    # Gereksiz site alt bilgilerini kes
    end_keywords = ["Önceki Karar", "Sonraki Karar", "2022 ©", "Yargıtay Bilgi İşlem"]
    for keyword in end_keywords:
        index = raw_text.find(keyword)
        if index != -1:
            raw_text = raw_text[:index]
            break

    # Satır satır temizlik
    lines = raw_text.splitlines()
    cleaned_lines = [line.strip() for line in lines if line.strip() and len(line.strip()) > 2]

    text = "\n".join(cleaned_lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_metadata_from_row(row_text):
    metadata = {"court": None, "case_no": None, "decision_no": None, "decision_date": None, "row_text": row_text}
    if not row_text: return metadata

    # Tarih bulma
    date_match = re.search(r"\d{2}\.\d{2}\.\d{4}", row_text)
    if date_match: metadata["decision_date"] = date_match.group(0)

    # Esas/Karar No bulma (2023/123 gibi)
    numbers = re.findall(r"\d{4}/\d+", row_text)
    if len(numbers) >= 1: metadata["case_no"] = numbers[0]
    if len(numbers) >= 2: metadata["decision_no"] = numbers[1]

    # Mahkeme adı tahmini
    court_match = re.search(r"(\d+\.\s*)?(Hukuk|Ceza)\s+Dairesi", row_text, re.IGNORECASE)
    if court_match: metadata["court"] = court_match.group(0)

    return metadata


def save_decision(decision_id, metadata, raw_text):
    raw_text = normalize_raw_text(raw_text)

    # Kayıt yolları
    raw_filename = safe_filename(decision_id, "raw")
    raw_path = RAW_DIR / raw_filename
    raw_path.write_text(raw_text, encoding="utf-8")

    decision_json = {
        "id": decision_id,
        "court": metadata.get("court"),
        "decision_date": metadata.get("decision_date"),
        "case_no": metadata.get("case_no"),
        "decision_no": metadata.get("decision_no"),
        "raw_file": str(raw_path)
    }

    json_path = JSON_DIR / f"decision_{decision_id:06d}.json"
    json_path.write_text(json.dumps(decision_json, ensure_ascii=False, indent=2), encoding="utf-8")

    return decision_json


# --- ANA SCRAPING MANTIĞI ---
def scrape_decisions():
    driver = setup_driver()
    decision_id = 1

    try:
        driver.get(BASE_URL)
        time.sleep(5)

        # Arama kutusunu bul ve yaz
        search_box = wait(driver).until(EC.presence_of_element_located((By.ID, "aranan")))
        search_box.send_keys(SEARCH_KEYWORD)
        search_box.send_keys(Keys.ENTER)
        time.sleep(5)

        while decision_id <= MAX_DECISIONS:
            rows = driver.find_elements(By.CSS_SELECTOR, "table tbody tr")

            for i in range(len(rows)):
                if decision_id > MAX_DECISIONS: break

                # Sayfa yenilenmiş olabileceği için satırları tekrar buluyoruz
                current_rows = driver.find_elements(By.CSS_SELECTOR, "table tbody tr")
                row = current_rows[i]
                metadata = extract_metadata_from_row(row.text)

                # Detaya tıkla
                driver.execute_script("arguments[0].click();", row)
                time.sleep(3)

                # Metni çek (Yargıtay sitesindeki spesifik id'ye göre)
                try:
                    content_element = driver.find_element(By.ID, "kararMetni")
                    raw_text = content_element.text
                    save_decision(decision_id, metadata, raw_text)
                    print(f"✅ Karar {decision_id} kaydedildi.")
                    decision_id += 1
                except:
                    print(f"⚠️ Karar {decision_id} metni alınamadı.")

                # Kapat veya Geri dön
                driver.back()
                time.sleep(2)

        print("\n🚀 Scraping başarıyla tamamlandı!")

    finally:
        driver.quit()


if __name__ == "__main__":
    scrape_decisions()