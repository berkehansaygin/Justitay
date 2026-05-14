import base64
import hashlib
import html
import json
import re
import time
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from webdriver_manager.chrome import ChromeDriverManager


BASE_URL = "https://karararama.yargitay.gov.tr"
SEARCH_KEYWORD = "kira"

# Önce 1 yapıp endpoint çalışıyor mu test et. Düzgünse 20 / 100 yap.
MAX_DECISIONS = 1

RAW_DIR = Path(r"C:\Users\berka\Desktop\python_data\bitirme\raw")
JSON_DIR = Path(r"C:\Users\berka\Desktop\python_data\bitirme\json")
SEEN_DECISION_KEYS = set()
SEEN_CONTENT_KEYS = set()

for folder in [RAW_DIR, JSON_DIR]:
    folder.mkdir(parents=True, exist_ok=True)


def setup_driver():
    chrome_options = Options()
    chrome_options.add_argument("--start-maximized")
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")

    # Network response yakalamak için
    chrome_options.set_capability("goog:loggingPrefs", {"performance": "ALL"})

    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=chrome_options
    )

    # CDP Network aktif olsun
    driver.execute_cdp_cmd("Network.enable", {})

    return driver


def wait(driver, seconds=20):
    return WebDriverWait(driver, seconds)


def safe_filename(decision_id, suffix):
    return f"decision_{decision_id:06d}_{suffix}.txt"


def clear_performance_logs(driver):
    try:
        driver.get_log("performance")
    except Exception:
        pass


def get_performance_logs(driver):
    try:
        return driver.get_log("performance")
    except Exception:
        return []


def is_rate_limit_page(text):
    if not text:
        return False

    limit_phrases = [
        "Erişim Sınırı Aşıldı",
        "kısa süre içerisinde gerçekleştirilen yoğun istek",
        "erişiminiz geçici olarak kısıtlanmıştır",
    ]

    return any(phrase in text for phrase in limit_phrases)


def is_html_error_page(text):
    if not text:
        return False

    lowered = text.lower()

    if "<!doctype html" in lowered and "erişim sınırı" in lowered:
        return True

    if "<html" in lowered and "erişim sınırı" in lowered:
        return True

    return False


def find_decision_string(obj):
    """
    JSON içinde karar metni hangi key'deyse onu bulur.
    """
    if isinstance(obj, str):
        if (
            "İçtihat Metni" in obj
            or "MAHKEMESİ" in obj
            or "Mahkemesi" in obj
            or "<html" in obj.lower()
            or "<body" in obj.lower()
        ):
            return obj
        return None

    if isinstance(obj, dict):
        priority_keys = [
            "data",
            "dokuman",
            "document",
            "html",
            "content",
            "metin",
            "text",
            "result",
        ]

        for key in priority_keys:
            if key in obj:
                found = find_decision_string(obj[key])
                if found:
                    return found

        for value in obj.values():
            found = find_decision_string(value)
            if found:
                return found

    if isinstance(obj, list):
        for item in obj:
            found = find_decision_string(item)
            if found:
                return found

    return None


def extract_text_from_getdokuman_response(response_text):
    """
    getDokuman cevabından sadece karar metnini çıkarır.
    Cevap bazen JSON, bazen HTML string + metadata karışımı geliyor.
    """

    if not response_text:
        return None

    text = response_text.strip()

    if is_rate_limit_page(text) or is_html_error_page(text):
        return None

    # 1) JSON parse dene
    try:
        parsed = json.loads(text)
        found = find_decision_string(parsed)

        if found:
            text = found
    except Exception:
        pass

    # 2) Metadata kısmı yapışmışsa kes
    metadata_markers = [
        '","metadata"',
        ',"metadata"',
        '"metadata":',
        'metadata":{"FMTY"',
    ]

    for marker in metadata_markers:
        idx = text.find(marker)
        if idx != -1:
            text = text[:idx]
            break

    # 3) Başta JSON alan adı kaldıysa temizle
    data_prefix_patterns = [
        r'^\s*\{\s*"data"\s*:\s*"',
        r'^\s*\{\s*"dokuman"\s*:\s*"',
        r'^\s*\{\s*"html"\s*:\s*"',
        r'^\s*\{\s*"content"\s*:\s*"',
        r'^\s*\{\s*"metin"\s*:\s*"',
        r'^\s*\{\s*"text"\s*:\s*"',
        r'^\s*\{\s*"result"\s*:\s*"',
    ]

    for pattern in data_prefix_patterns:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE)

    text = text.strip()

    # Baştaki/sondaki tırnak ve kapanış kalıntıları
    if text.startswith('"'):
        text = text[1:]

    if text.endswith('"'):
        text = text[:-1]

    if text.endswith("}"):
        text = text[:-1]

    # JSON escape temizliği
    text = text.replace('\\"', '"')
    text = text.replace("\\/", "/")
    text = text.replace("\\r\\n", "\n")
    text = text.replace("\\n", "\n")
    text = text.replace("\\t", "\t")

    # HTML entity çöz
    text = html.unescape(text)

    # HTML satır sonlarını gerçek satıra çevir
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</p\s*>", "\n", text)
    text = re.sub(r"(?i)</div\s*>", "\n", text)
    text = re.sub(r"(?i)</tr\s*>", "\n", text)
    text = re.sub(r"(?i)</li\s*>", "\n", text)

    # Script/style temizle
    text = re.sub(r"(?is)<script.*?>.*?</script>", " ", text)
    text = re.sub(r"(?is)<style.*?>.*?</style>", " ", text)

    # Kalan HTML etiketlerini sil
    text = re.sub(r"(?s)<[^>]+>", " ", text)

    # Metadata kalıntıları
    text = re.sub(r'"metadata"\s*:\s*\{.*$', " ", text, flags=re.DOTALL)
    text = re.sub(r'"FMTY"\s*:\s*"[^"]*"', " ", text)
    text = re.sub(r'"FMC"\s*:\s*"[^"]*"', " ", text)
    text = re.sub(r'"FMTE"\s*:\s*"[^"]*"', " ", text)
    text = re.sub(r'"FMU"\s*:\s*"[^"]*"', " ", text)
    text = re.sub(r'"PTID"\s*:\s*[^,}]+', " ", text)
    text = re.sub(r'"TID"\s*:\s*"[^"]*"', " ", text)
    text = re.sub(r'"SID"\s*:\s*"[^"]*"', " ", text)

    # Fazla kaçış karakterleri
    text = text.replace("\\", "")

    # Boşluk düzeni
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s+\n", "\n\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    text = text.strip()

    if is_rate_limit_page(text) or is_html_error_page(text):
        return None

    return text


def remove_page_noise(text):
    if not text:
        return ""

    end_keywords = [
        "Önceki Karar",
        "Sonraki Karar",
        "2022 ©",
        "Yargıtay Bilgi İşlem Müdürlüğü",
        "Emsal Karar Arama",
        "Yargıtay İçtihat Merkezi",
    ]

    earliest_end = len(text)

    for keyword in end_keywords:
        index = text.find(keyword)
        if index != -1 and index < earliest_end:
            earliest_end = index

    text = text[:earliest_end]

    noise_lines = [
        "Önceki Karar",
        "Sonraki Karar",
        "Yazdır",
        "PDF Olarak Kaydet",
        "Emsal Karar Arama",
        "Yargıtay İçtihat Merkezi",
        "Yargıtay Bilgi İşlem Müdürlüğü",
        "Ara",
        "DETAYLI ARAMA YARDIM",
    ]

    cleaned_lines = []

    for line in text.splitlines():
        stripped = line.strip()

        if not stripped:
            cleaned_lines.append(line)
            continue

        if stripped in noise_lines:
            continue

        if stripped.startswith("2022 ©"):
            continue

        if "adet karar bulundu" in stripped:
            continue

        if "kayıt göster" in stripped:
            continue

        if "kayıt arasından" in stripped:
            continue

        if stripped.startswith("<<<Sayfa/"):
            continue

        if stripped in ["10", "25", "50", "100"]:
            continue

        if stripped.startswith("Sıra No Daire Esas Karar Karar Tarihi"):
            continue

        # Arama sonuç tablosundan sızan satır
        if re.match(
            r"^\d+\s+.*\d{4}/\d+\s+\d{4}/\d+\s+\d{2}\.\d{2}\.\d{4}$",
            stripped
        ):
            continue

        cleaned_lines.append(line)

    text = "\n".join(cleaned_lines)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def remove_duplicate_paragraphs(text):
    if not text:
        return ""

    paragraphs = re.split(r"\n\s*\n", text)
    seen_paragraphs = set()
    unique_paragraphs = []

    for paragraph in paragraphs:
        normalized = re.sub(r"\s+", " ", paragraph).strip().lower()

        if not normalized:
            continue

        if len(normalized) >= 120:
            if normalized in seen_paragraphs:
                continue
            seen_paragraphs.add(normalized)

        unique_paragraphs.append(paragraph.strip())

    text = "\n\n".join(unique_paragraphs)

    lines = text.splitlines()
    seen_lines = set()
    unique_lines = []

    for line in lines:
        stripped = line.strip()
        normalized = re.sub(r"\s+", " ", stripped).strip().lower()

        if not normalized:
            unique_lines.append("")
            continue

        if len(normalized) >= 120:
            if normalized in seen_lines:
                continue
            seen_lines.add(normalized)

        unique_lines.append(stripped)

    text = "\n".join(unique_lines)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def crop_to_decision_text(text):
    start_keywords = [
        '"İçtihat Metni"',
        "İçtihat Metni",
        "MAHKEMESİ",
        "Mahkemesi",
        "BÖLGE ADLİYE MAHKEMESİ",
        "DAVA",
        "Dava",
    ]

    start_index = -1

    for keyword in start_keywords:
        index = text.find(keyword)
        if index != -1:
            start_index = index
            break

    if start_index != -1:
        return text[start_index:].strip()

    return text.strip()


def normalize_raw_text(raw_text):
    raw_text = crop_to_decision_text(raw_text)
    raw_text = remove_page_noise(raw_text)
    raw_text = remove_duplicate_paragraphs(raw_text)

    raw_text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    raw_text = re.sub(r"\n{3,}", "\n\n", raw_text)
    raw_text = re.sub(r"[ \t]+", " ", raw_text)

    return raw_text.strip()


def normalize_for_fingerprint(text):
    text = re.sub(r"\s+", " ", text or "").strip().casefold()
    text = re.sub(r"\d+", "#", text)
    return text


def content_key(text):
    fingerprint = normalize_for_fingerprint(text)
    return hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()


def decision_key(metadata, raw_text):
    parts = [
        metadata.get("court") or "",
        metadata.get("case_no") or "",
        metadata.get("decision_no") or "",
        metadata.get("decision_date") or "",
    ]
    key = "|".join(part.strip().casefold() for part in parts if part)

    if key:
        return f"metadata:{key}"

    return f"content:{content_key(raw_text)}"


def find_search_box(driver):
    possible_selectors = [
        (By.ID, "aranan"),
        (By.NAME, "aranan"),
        (By.CSS_SELECTOR, "input[type='text']"),
        (By.XPATH, "//input[contains(@placeholder, 'Ara')]"),
        (By.XPATH, "//input[contains(@placeholder, 'aranacak')]"),
        (By.XPATH, "//textarea"),
    ]

    for by, selector in possible_selectors:
        try:
            element = wait(driver, 5).until(
                EC.presence_of_element_located((by, selector))
            )
            return element
        except Exception:
            continue

    raise Exception("Arama kutusu bulunamadı.")


def click_search_button(driver):
    possible_buttons = [
        (By.XPATH, "//button[contains(text(), 'Ara')]"),
        (By.XPATH, "//input[@type='submit']"),
        (By.CSS_SELECTOR, "button[type='submit']"),
        (By.XPATH, "//*[contains(text(), 'Ara')]"),
    ]

    for by, selector in possible_buttons:
        try:
            button = wait(driver, 5).until(
                EC.element_to_be_clickable((by, selector))
            )
            driver.execute_script("arguments[0].click();", button)
            return
        except Exception:
            continue

    search_box = find_search_box(driver)
    search_box.send_keys(Keys.ENTER)


def search_keyword(driver, keyword):
    driver.get(BASE_URL)
    time.sleep(3)

    search_box = find_search_box(driver)
    search_box.clear()
    search_box.send_keys(keyword)

    click_search_button(driver)
    time.sleep(5)


def get_result_rows(driver):
    possible_row_selectors = [
        "table tbody tr",
        ".table tbody tr",
        "tbody tr",
        "tr",
    ]

    for selector in possible_row_selectors:
        rows = driver.find_elements(By.CSS_SELECTOR, selector)
        rows = [row for row in rows if row.text.strip()]

        if rows:
            return rows

    return []


def extract_metadata_from_row(row_text):
    metadata = {
        "court": None,
        "case_no": None,
        "decision_no": None,
        "decision_date": None,
        "row_text": row_text,
    }

    if not row_text:
        return metadata

    lines = [line.strip() for line in row_text.split("\n") if line.strip()]
    joined = " ".join(lines)

    joined_clean = re.sub(r"^\d+\s+", "", joined).strip()

    date_match = re.search(r"\d{2}\.\d{2}\.\d{4}", joined_clean)
    if date_match:
        metadata["decision_date"] = date_match.group(0)

    numbers = re.findall(r"\d{4}/\d+", joined_clean)

    if len(numbers) >= 1:
        metadata["case_no"] = numbers[0]

    if len(numbers) >= 2:
        metadata["decision_no"] = numbers[1]

    if metadata["case_no"]:
        before_case_no = joined_clean.split(metadata["case_no"])[0].strip()
        before_case_no = re.sub(r"^\d+\s+", "", before_case_no).strip()

        if before_case_no:
            metadata["court"] = before_case_no

    if not metadata["court"]:
        court_match = re.search(
            r"((\d+\.\s*)?(Hukuk|Ceza)\s+Dairesi|"
            r"Hukuk Genel Kurulu|"
            r"Ceza Genel Kurulu|"
            r"Büyük Genel Kurul|"
            r"İçtihadı Birleştirme Büyük Genel Kurulu|"
            r"İçtihadı Birleştirme Hukuk Genel Kurulu|"
            r"İçtihadı Birleştirme Ceza Genel Kurulu|"
            r"Hukuk Daireleri Başkanlar Kurulu|"
            r"Ceza Daireleri Başkanlar Kurulu)",
            joined_clean,
            re.IGNORECASE,
        )

        if court_match:
            metadata["court"] = court_match.group(0)

    return metadata


def fill_missing_metadata_from_raw(metadata, raw_text):
    if metadata is None:
        metadata = {
            "court": None,
            "case_no": None,
            "decision_no": None,
            "decision_date": None,
            "row_text": None,
        }

    if not raw_text:
        return metadata

    first_lines = "\n".join(raw_text.splitlines()[:25])

    if not metadata.get("court"):
        court_match = re.search(
            r"((\d+\.\s*)?(Hukuk|Ceza)\s+Dairesi|"
            r"Hukuk Genel Kurulu|"
            r"Ceza Genel Kurulu|"
            r"Büyük Genel Kurul|"
            r"İçtihadı Birleştirme Büyük Genel Kurulu|"
            r"İçtihadı Birleştirme Hukuk Genel Kurulu|"
            r"İçtihadı Birleştirme Ceza Genel Kurulu|"
            r"Hukuk Daireleri Başkanlar Kurulu|"
            r"Ceza Daireleri Başkanlar Kurulu)",
            first_lines,
            re.IGNORECASE,
        )

        if court_match:
            metadata["court"] = court_match.group(0).strip()

    if not metadata.get("case_no"):
        case_match = re.search(r"(\d{4}/\d+)\s*E\.?", first_lines, re.IGNORECASE)
        if case_match:
            metadata["case_no"] = case_match.group(1).strip()

    if not metadata.get("decision_no"):
        decision_match = re.search(r"(\d{4}/\d+)\s*K\.?", first_lines, re.IGNORECASE)
        if decision_match:
            metadata["decision_no"] = decision_match.group(1).strip()

    if not metadata.get("decision_date"):
        date_match = re.search(r"\d{2}\.\d{2}\.\d{4}", first_lines)
        if date_match:
            metadata["decision_date"] = date_match.group(0).strip()

    return metadata


def click_row(driver, row):
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", row)
    time.sleep(0.4)

    try:
        ActionChains(driver).move_to_element(row).double_click(row).perform()
    except Exception:
        driver.execute_script("arguments[0].click();", row)

    time.sleep(1)


def is_document_url(url):
    if not url:
        return False

    lower = url.lower()

    if any(ext in lower for ext in [".js", ".css", ".png", ".jpg", ".jpeg", ".svg", ".woff", ".ico"]):
        return False

    keywords = [
        "getdokuman",
        "dokuman",
        "document",
        "karar",
        "detay",
    ]

    return any(keyword in lower for keyword in keywords)


def wait_for_document_response_body(driver, timeout=10):
    """
    Satıra tıkladıktan sonra oluşan network response body'yi CDP ile alır.
    Ekstra fetch atmaz. Böylece gereksiz ikinci istek oluşmaz.
    """

    start = time.time()
    debug_urls = []

    while time.time() - start < timeout:
        logs = get_performance_logs(driver)

        for entry in logs:
            try:
                message = json.loads(entry["message"])["message"]
                method = message.get("method")
                params = message.get("params", {})

                if method != "Network.responseReceived":
                    continue

                response = params.get("response", {})
                url = response.get("url")
                request_id = params.get("requestId")

                if url:
                    debug_urls.append(url)

                if not is_document_url(url):
                    continue

                try:
                    body_obj = driver.execute_cdp_cmd(
                        "Network.getResponseBody",
                        {"requestId": request_id}
                    )

                    body = body_obj.get("body", "")

                    if body_obj.get("base64Encoded"):
                        body = base64.b64decode(body).decode("utf-8", errors="ignore")

                    if body:
                        Path("network_debug_urls.txt").write_text(
                            "\n".join(debug_urls),
                            encoding="utf-8"
                        )
                        return url, body

                except Exception:
                    continue

            except Exception:
                continue

        time.sleep(0.4)

    try:
        Path("network_debug_urls.txt").write_text(
            "\n".join(debug_urls),
            encoding="utf-8"
        )
    except Exception:
        pass

    return None, None


def get_raw_by_click_and_network(driver, row):
    clear_performance_logs(driver)

    click_row(driver, row)

    url, response_body = wait_for_document_response_body(driver, timeout=10)

    if not url or not response_body:
        print("Doküman response yakalanamadı. network_debug_urls.txt dosyasını kontrol et.")
        return None

    print(f"Yakalanan URL: {url}")

    if is_rate_limit_page(response_body) or is_html_error_page(response_body):
        print("Erişim sınırı sayfası döndü. Bu metin raw olarak kaydedilmeyecek.")
        return None

    decision_text = extract_text_from_getdokuman_response(response_body)

    if not decision_text:
        return None

    if len(decision_text.strip()) < 300:
        print("Ayıklanan karar metni çok kısa.")
        print(decision_text[:300])
        return None

    raw_text = normalize_raw_text(decision_text)

    return raw_text


def save_decision(decision_id, metadata, raw_text):
    raw_text = normalize_raw_text(raw_text)
    metadata = fill_missing_metadata_from_raw(metadata, raw_text)

    raw_filename = safe_filename(decision_id, "raw")
    raw_path = RAW_DIR / raw_filename

    raw_path.write_text(raw_text, encoding="utf-8")

    decision_json = {
        "id": decision_id,
        "source": "Yargıtay Karar Arama",
        "query": SEARCH_KEYWORD,
        "court": metadata.get("court"),
        "decision_date": metadata.get("decision_date"),
        "case_no": metadata.get("case_no"),
        "decision_no": metadata.get("decision_no"),
        "topic": SEARCH_KEYWORD,
        "raw_text": raw_text,
        "raw_file": str(raw_path),
        "row_text": metadata.get("row_text"),
    }

    json_path = JSON_DIR / f"decision_{decision_id:06d}.json"

    json_path.write_text(
        json.dumps(decision_json, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return decision_json


def go_next_page(driver):
    possible_next_selectors = [
        (By.XPATH, "//a[contains(text(), 'Sonraki')]"),
        (By.XPATH, "//button[contains(text(), 'Sonraki')]"),
        (By.XPATH, "//a[contains(text(), 'Next')]"),
        (By.CSS_SELECTOR, ".paginate_button.next"),
        (By.CSS_SELECTOR, "li.next a"),
    ]

    for by, selector in possible_next_selectors:
        try:
            next_button = driver.find_element(by, selector)

            classes = next_button.get_attribute("class") or ""

            if "disabled" in classes:
                return False

            driver.execute_script("arguments[0].click();", next_button)
            time.sleep(5)
            return True

        except Exception:
            continue

    return False


def scrape_decisions():
    driver = setup_driver()
    all_decisions = []
    decision_id = 1

    try:
        search_keyword(driver, SEARCH_KEYWORD)

        while decision_id <= MAX_DECISIONS:
            rows = get_result_rows(driver)

            if not rows:
                print("Sonuç satırı bulunamadı.")
                break

            print(f"\nBu sayfada {len(rows)} satır bulundu.")

            row_index = 0

            while row_index < len(rows) and decision_id <= MAX_DECISIONS:
                rows = get_result_rows(driver)

                if row_index >= len(rows):
                    break

                row = rows[row_index]
                row_text = row.text.strip()

                if not row_text:
                    row_index += 1
                    continue

                print(f"\n=== {decision_id}. karar işleniyor ===")
                print(row_text)

                metadata = extract_metadata_from_row(row_text)

                raw_text = get_raw_by_click_and_network(driver, row)

                if not raw_text or len(raw_text) < 300:
                    print(f"{decision_id}. karar için metin alınamadı.")
                    print("15 saniye bekleniyor...")
                    time.sleep(15)
                    row_index += 1
                    continue

                key = decision_key(metadata, raw_text)
                text_key = content_key(raw_text)

                if key in SEEN_DECISION_KEYS or text_key in SEEN_CONTENT_KEYS:
                    print(f"Duplicate karar atlandı: {key}")
                    row_index += 1
                    time.sleep(2)
                    continue

                SEEN_DECISION_KEYS.add(key)
                SEEN_CONTENT_KEYS.add(text_key)

                decision_json = save_decision(decision_id, metadata, raw_text)
                all_decisions.append(decision_json)

                print(f"Kaydedildi: decision_{decision_id:06d}_raw.txt")

                if decision_json.get("court"):
                    print(f"Mahkeme/Daire: {decision_json.get('court')}")
                else:
                    print("Mahkeme/Daire bulunamadı.")

                decision_id += 1
                row_index += 1

                time.sleep(6)

            if decision_id > MAX_DECISIONS:
                break

            moved = go_next_page(driver)

            if not moved:
                print("Sonraki sayfa bulunamadı. Scraping tamamlandı.")
                break

            time.sleep(6)

        all_json_path = JSON_DIR / "all_decisions.json"

        all_json_path.write_text(
            json.dumps(all_decisions, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        print("\nScraping tamamlandı.")
        print(f"Toplam kaydedilen karar sayısı: {len(all_decisions)}")
        print(f"Toplu JSON dosyası: {all_json_path}")

    finally:
        driver.quit()


if __name__ == "__main__":
    scrape_decisions()
