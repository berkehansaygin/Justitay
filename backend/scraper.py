import base64
import hashlib
import html
import json
import os
import re
import time

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

from config import JSON_DIR, RAW_DIR

BASE_URL = "https://karararama.yargitay.gov.tr"
SEARCH_KEYWORD = "kira"
MAX_DECISIONS = int(os.getenv("MAX_DECISIONS", "200"))
WAIT_SECONDS = 20
DOC_DELAY_SECONDS = 6
PAGE_DELAY_SECONDS = 10
PAGE_FETCH_RETRIES = 5

for folder in [RAW_DIR, JSON_DIR]:
    folder.mkdir(parents=True, exist_ok=True)

SEEN_DECISION_KEYS = set()
SEEN_CONTENT_KEYS = set()
SEEN_DOCUMENT_IDS = set()


def load_existing_state():
    max_id = 0

    for json_path in sorted(JSON_DIR.glob("decision_*.json")):
        try:
            data = json.loads(json_path.read_text(encoding="utf-8"))
        except Exception:
            continue

        try:
            max_id = max(max_id, int(data.get("id") or 0))
        except Exception:
            pass

        raw_text = data.get("raw_text") or ""
        document_id = data.get("document_id")
        metadata_key = decision_key(
            {
                "court": data.get("court"),
                "case_no": data.get("case_no"),
                "decision_no": data.get("decision_no"),
                "decision_date": data.get("decision_date"),
            },
            raw_text,
        )

        if metadata_key:
            SEEN_DECISION_KEYS.add(metadata_key)
        if raw_text:
            SEEN_CONTENT_KEYS.add(content_key(raw_text))
        if document_id:
            SEEN_DOCUMENT_IDS.add(str(document_id))

    return max_id + 1


def setup_driver():
    chrome_options = Options()
    chrome_options.add_argument("--start-maximized")
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option("useAutomationExtension", False)
    chrome_options.set_capability("goog:loggingPrefs", {"performance": "ALL"})

    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=chrome_options,
    )
    driver.set_script_timeout(WAIT_SECONDS)
    driver.execute_cdp_cmd("Network.enable", {})
    return driver


def wait(driver, seconds=WAIT_SECONDS):
    return WebDriverWait(driver, seconds)


def safe_filename(decision_id, suffix):
    return f"decision_{decision_id:06d}_{suffix}.txt"


def normalize_raw_text(raw_text):
    if not raw_text:
        return ""

    end_keywords = [
        "Önceki Karar",
        "Sonraki Karar",
        "PDF Olarak Kaydet",
        "Yazdır",
        "2022 ©",
        "Yargıtay Bilgi İşlem",
        "Yargıtay İçtihat Merkezi",
        "Erişim Sınırı Aşıldı",
    ]

    for keyword in end_keywords:
        index = raw_text.find(keyword)
        if index != -1:
            raw_text = raw_text[:index]
            break

    lines = raw_text.replace("\r\n", "\n").replace("\r", "\n").splitlines()
    cleaned_lines = [line.strip() for line in lines if line.strip() and len(line.strip()) > 2]
    text = "\n".join(cleaned_lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def normalize_for_fingerprint(text):
    text = re.sub(r"\s+", " ", text or "").strip().casefold()
    text = re.sub(r"\d+", "#", text)
    return text


def content_key(text):
    fingerprint = normalize_for_fingerprint(text)
    return hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()


def is_rate_limit_page(text):
    if not text:
        return False

    lowered = text.casefold()
    return (
        "erişim sınırı" in lowered
        or "erişim sınırı" in lowered
        or "yoğun istek" in lowered
        or "yogun istek" in lowered
    )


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


def find_search_results_in_logs(driver):
    for entry in get_performance_logs(driver):
        try:
            message = json.loads(entry["message"])["message"]
            if message.get("method") != "Network.responseReceived":
                continue

            params = message.get("params", {})
            response = params.get("response", {})
            url = response.get("url", "")

            if "/aramalist" not in url:
                continue

            body_obj = driver.execute_cdp_cmd(
                "Network.getResponseBody",
                {"requestId": params.get("requestId")},
            )
            body = body_obj.get("body", "")

            if body_obj.get("base64Encoded"):
                body = base64.b64decode(body).decode("utf-8", errors="ignore")

            parsed = json.loads(body)
            data = parsed.get("data", {}).get("data", [])

            if data:
                return data
        except Exception:
            continue

    return []


def wait_for_search_results(driver, timeout=15):
    start = time.time()

    while time.time() - start < timeout:
        rows = find_search_results_in_logs(driver)
        if rows:
            return rows
        time.sleep(0.3)

    return []


def fetch_search_page(driver, page_number, page_size=10):
    script = """
        const url = arguments[0];
        const payload = arguments[1];
        const done = arguments[arguments.length - 1];
        fetch(url, {
            method: "POST",
            credentials: "include",
            headers: {
                "Content-Type": "application/json; charset=UTF-8",
                "X-Requested-With": "XMLHttpRequest"
            },
            body: JSON.stringify(payload)
        })
            .then((response) => response.json())
            .then((json) => done({ ok: true, json }))
            .catch((error) => done({ ok: false, error: String(error) }));
    """
    payload = {
        "data": {
            "aranan": SEARCH_KEYWORD,
            "arananKelime": SEARCH_KEYWORD,
            "pageSize": page_size,
            "pageNumber": page_number,
        }
    }
    try:
        result = driver.execute_async_script(script, f"{BASE_URL}/aramalist", payload)
    except Exception as exc:
        print(f"Arama sayfası zaman aşımına uğradı: {page_number} ({exc.__class__.__name__})")
        return []

    if not result or not result.get("ok"):
        print(f"Arama sayfası alınamadı: {page_number}")
        return []

    response_data = (result.get("json") or {}).get("data") or {}

    if not isinstance(response_data, dict):
        return []

    return response_data.get("data", []) or []


def is_document_url(url):
    if not url:
        return False

    lower = url.casefold()

    if any(ext in lower for ext in [".js", ".css", ".png", ".jpg", ".jpeg", ".svg", ".woff", ".ico"]):
        return False

    return any(keyword in lower for keyword in ["getdokuman", "dokuman", "document", "karar", "detay"])


def find_decision_string(obj):
    if isinstance(obj, str):
        lowered = obj.casefold()
        if (
            "içtihat metni" in lowered
            or "ictihat metni" in lowered
            or "mahkemesi" in lowered
            or "<html" in lowered
            or "<body" in lowered
        ):
            return obj
        return None

    if isinstance(obj, dict):
        for key in ["data", "dokuman", "document", "html", "content", "metin", "text", "result"]:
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


def extract_text_from_document_response(response_text):
    if not response_text:
        return ""

    text = response_text.strip()

    if is_rate_limit_page(text):
        return ""

    try:
        parsed = json.loads(text)
        found = find_decision_string(parsed)
        if found:
            text = found
    except Exception:
        pass

    for marker in ['","metadata"', ',"metadata"', '"metadata":', 'metadata":{"FMTY"']:
        index = text.find(marker)
        if index != -1:
            text = text[:index]
            break

    text = re.sub(r'^\s*\{\s*"(data|dokuman|html|content|metin|text|result)"\s*:\s*"', "", text)
    text = text.strip()

    if text.startswith('"'):
        text = text[1:]
    if text.endswith('"'):
        text = text[:-1]
    if text.endswith("}"):
        text = text[:-1]

    text = text.replace('\\"', '"').replace("\\/", "/")
    text = text.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\t", "\t")
    text = html.unescape(text)
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</(p|div|tr|li)\s*>", "\n", text)
    text = re.sub(r"(?is)<script.*?>.*?</script>", " ", text)
    text = re.sub(r"(?is)<style.*?>.*?</style>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = re.sub(r'"metadata"\s*:\s*\{.*$', " ", text, flags=re.DOTALL)
    text = text.replace("\\", "")

    text = normalize_raw_text(text)

    if is_rate_limit_page(text):
        return ""

    return text


def click_row(driver, row):
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", row)
    time.sleep(0.3)

    try:
        ActionChains(driver).move_to_element(row).double_click(row).perform()
    except Exception:
        driver.execute_script("arguments[0].click();", row)


def extract_document_id(url):
    if not url:
        return None

    match = re.search(r"[?&]id=([^&]+)", url)
    if match:
        return match.group(1)

    return None


def wait_for_document_response_body(driver, timeout=10):
    start = time.time()

    while time.time() - start < timeout:
        for entry in get_performance_logs(driver):
            try:
                message = json.loads(entry["message"])["message"]
                if message.get("method") != "Network.responseReceived":
                    continue

                params = message.get("params", {})
                response = params.get("response", {})
                url = response.get("url")

                if not is_document_url(url):
                    continue

                body_obj = driver.execute_cdp_cmd(
                    "Network.getResponseBody",
                    {"requestId": params.get("requestId")},
                )
                body = body_obj.get("body", "")

                if body_obj.get("base64Encoded"):
                    body = base64.b64decode(body).decode("utf-8", errors="ignore")

                if body:
                    return url, extract_document_id(url), body
            except Exception:
                continue

        time.sleep(0.3)

    return None, None, None


def get_raw_by_click_and_network(driver, row, retry_count=2):
    for attempt in range(1, retry_count + 1):
        clear_performance_logs(driver)
        click_row(driver, row)
        url, document_id, body = wait_for_document_response_body(driver)

        if not url or not body:
            time.sleep(1)
            continue

        text = extract_text_from_document_response(body)

        if len(text) < 300:
            time.sleep(1)
            continue

        return text, document_id

    return "", None


def get_raw_by_document_id(driver, document_id, retry_count=5):
    if not document_id:
        return ""

    script = """
        const url = arguments[0];
        const done = arguments[arguments.length - 1];
        fetch(url, { credentials: "include" })
            .then((response) => response.text())
            .then((text) => done({ ok: true, text }))
            .catch((error) => done({ ok: false, error: String(error) }));
    """

    for attempt in range(1, retry_count + 1):
        try:
            result = driver.execute_async_script(script, f"{BASE_URL}/getDokuman?id={document_id}")
        except Exception as exc:
            print(f"Doküman isteği zaman aşımına uğradı: {document_id} ({exc.__class__.__name__})")
            result = None

        if result and result.get("ok"):
            text = extract_text_from_document_response(result.get("text", ""))

            if len(text) >= 300:
                return text

        print(f"Doküman metni alınamadı: {document_id} (deneme {attempt}/{retry_count})")
        time.sleep(6)

    return ""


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

    date_match = re.search(r"\d{2}\.\d{2}\.\d{4}", row_text)
    if date_match:
        metadata["decision_date"] = date_match.group(0)

    numbers = re.findall(r"\d{4}/\d+", row_text)
    if len(numbers) >= 1:
        metadata["case_no"] = numbers[0]
    if len(numbers) >= 2:
        metadata["decision_no"] = numbers[1]

    court_match = re.search(
        r"((?:\d+\.\s*)?(?:Hukuk|Ceza)\s+Dairesi|Hukuk Genel Kurulu|Ceza Genel Kurulu)",
        row_text,
        re.IGNORECASE,
    )
    if court_match:
        metadata["court"] = court_match.group(1).strip()

    return metadata


def metadata_from_search_item(item):
    return {
        "court": item.get("daire"),
        "case_no": item.get("esasNo"),
        "decision_no": item.get("kararNo"),
        "decision_date": item.get("kararTarihi"),
        "row_text": (
            f"{item.get('siraNo', '')} {item.get('daire', '')} "
            f"{item.get('esasNo', '')} {item.get('kararNo', '')} "
            f"{item.get('kararTarihi', '')}"
        ).strip(),
    }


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


def save_decision(decision_id, metadata, raw_text, document_id=None):
    raw_text = normalize_raw_text(raw_text)
    raw_filename = safe_filename(decision_id, "raw")
    raw_path = RAW_DIR / raw_filename
    raw_path.write_text(raw_text, encoding="utf-8")

    decision_json = {
        "id": decision_id,
        "source": "Yargıtay Karar Arama",
        "query": SEARCH_KEYWORD,
        "topic": SEARCH_KEYWORD,
        "court": metadata.get("court"),
        "decision_date": metadata.get("decision_date"),
        "case_no": metadata.get("case_no"),
        "decision_no": metadata.get("decision_no"),
        "row_text": metadata.get("row_text", ""),
        "document_id": document_id,
        "raw_file": str(raw_path.relative_to(RAW_DIR.parent.parent)),
        "raw_text": raw_text,
    }

    json_path = JSON_DIR / f"decision_{decision_id:06d}.json"
    json_path.write_text(json.dumps(decision_json, ensure_ascii=False, indent=2), encoding="utf-8")
    return decision_json


def get_result_rows(driver):
    rows = driver.find_elements(By.CSS_SELECTOR, "table tbody tr")
    return [row for row in rows if row.text.strip()]


def first_row_signature(driver):
    rows = get_result_rows(driver)
    if not rows:
        return ""
    return re.sub(r"\s+", " ", rows[0].text).strip()


def go_next_page(driver):
    before_signature = first_row_signature(driver)
    possible_next_selectors = [
        (By.CSS_SELECTOR, "#detayAramaSonuclar_next a"),
        (By.CSS_SELECTOR, "#detayAramaSonuclar_next"),
        (By.CSS_SELECTOR, ".paginate_button.next:not(.disabled) a"),
        (By.CSS_SELECTOR, ".paginate_button.next:not(.disabled)"),
        (By.CSS_SELECTOR, "li.next:not(.disabled) a"),
        (By.XPATH, "//a[contains(text(), 'Sonraki')]"),
        (By.XPATH, "//button[contains(text(), 'Sonraki')]"),
    ]

    for by, selector in possible_next_selectors:
        try:
            next_button = driver.find_element(by, selector)
            classes = next_button.get_attribute("class") or ""

            if "disabled" in classes:
                return False

            driver.execute_script("arguments[0].click();", next_button)

            wait(driver, 10).until(
                lambda current_driver: first_row_signature(current_driver)
                and first_row_signature(current_driver) != before_signature
            )
            time.sleep(1)
            return True
        except Exception:
            continue

    return False


def scrape_decisions():
    driver = setup_driver()
    decision_id = load_existing_state()
    page_number = int(os.getenv("SCRAPER_START_PAGE", "1"))

    try:
        driver.get(BASE_URL)
        time.sleep(5)

        search_box = wait(driver).until(EC.presence_of_element_located((By.ID, "aranan")))
        search_box.clear()
        search_box.send_keys(SEARCH_KEYWORD)
        search_box.send_keys(Keys.ENTER)
        time.sleep(3)

        while decision_id <= MAX_DECISIONS:
            page_items = []

            for attempt in range(1, PAGE_FETCH_RETRIES + 1):
                page_items = fetch_search_page(driver, page_number)

                if page_items:
                    break

                print(f"Sayfa {page_number} alinamadi, tekrar deneniyor ({attempt}/{PAGE_FETCH_RETRIES}).")
                time.sleep(PAGE_DELAY_SECONDS)

            if not page_items:
                print("Sonuç satırı bulunamadı.")
                break

            print(f"\n=== Sayfa {page_number} işleniyor ({len(page_items)} satır) ===")

            for item in page_items:
                if decision_id > MAX_DECISIONS:
                    break

                document_id = item.get("id")
                metadata = metadata_from_search_item(item)
                raw_text = get_raw_by_document_id(driver, document_id)
                normalized_text = normalize_raw_text(raw_text)

                if not normalized_text:
                    print(f"Karar {decision_id} metni alınamadı.")
                    time.sleep(6)
                    continue

                key = decision_key(metadata, normalized_text)
                text_key = content_key(normalized_text)

                if document_id and document_id in SEEN_DOCUMENT_IDS:
                    print(f"Duplicate doküman id atlandı: {document_id}")
                    time.sleep(3)
                    continue

                if key in SEEN_DECISION_KEYS or text_key in SEEN_CONTENT_KEYS:
                    print(f"Duplicate karar atlandı: {key}")
                    time.sleep(3)
                    continue

                SEEN_DECISION_KEYS.add(key)
                SEEN_CONTENT_KEYS.add(text_key)
                if document_id:
                    SEEN_DOCUMENT_IDS.add(document_id)
                save_decision(decision_id, metadata, normalized_text, document_id)
                print(f"Karar {decision_id} kaydedildi.")
                decision_id += 1
                time.sleep(DOC_DELAY_SECONDS)

            if decision_id > MAX_DECISIONS:
                break

            page_number += 1
            time.sleep(PAGE_DELAY_SECONDS)

        print("\nScraping tamamlandı!")

    finally:
        driver.quit()


if __name__ == "__main__":
    scrape_decisions()
