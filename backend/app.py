import json
import os
import re
import psycopg2
from flask import Flask, request, jsonify
from flask_cors import CORS

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from config import Config
from services.search_service import SearchService

app = Flask(__name__)

CORS(
    app,
    resources={
        r"/api/*": {
            "origins": [
                Config.FRONTEND_ORIGIN,
                "http://localhost:5173",
                "http://127.0.0.1:5173",
            ]
        }
    },
)

search_service = SearchService()


def get_db_connection():
    return psycopg2.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        database=Config.DB_NAME,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
    )


def normalize_metadata(metadata):
    if metadata is None:
        return {}
    if isinstance(metadata, dict):
        return metadata
    if isinstance(metadata, str):
        try:
            return json.loads(metadata)
        except json.JSONDecodeError:
            return {}
    return {}


def compact_sentence(value, max_length=420):
    if not value:
        return ""

    value = re.sub(r"\s+", " ", value).strip()
    if len(value) <= max_length:
        return value

    shortened = value[:max_length].rsplit(" ", 1)[0].strip()
    return f"{shortened}..."


def split_sentences(text):
    normalized = re.sub(r"\s+", " ", text or "").strip()
    if not normalized:
        return []

    return [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+", normalized)
        if sentence.strip()
    ]


def find_sentence(sentences, include_terms, outcome_terms=None, exclude_terms=None):
    outcome_terms = outcome_terms or []
    exclude_terms = exclude_terms or []

    for sentence in sentences:
        lowered = sentence.casefold()

        if exclude_terms and any(term in lowered for term in exclude_terms):
            continue

        if not all(term in lowered for term in include_terms):
            continue

        if outcome_terms and not any(term in lowered for term in outcome_terms):
            continue

        return compact_sentence(sentence)

    return ""


def find_text_window(text, markers, max_length=520):
    lowered = (text or "").casefold()

    for marker in markers:
        index = lowered.find(marker)
        if index == -1:
            continue

        end_candidates = [
            position
            for position in [
                text.find("\n", index + 80),
                text.find(".", index + 120),
                text.find(";", index + 120),
            ]
            if position != -1
        ]
        end = min(end_candidates) + 1 if end_candidates else index + max_length
        return compact_sentence(text[index:end], max_length)

    return ""


def infer_decision_status(sentence, default_status):
    lowered = (sentence or "").casefold()

    if any(term in lowered for term in ["bozulmas", "bozuldu", "bozma"]):
        return f"{default_status} bozulmuş"
    if any(term in lowered for term in ["ortadan kaldirilmas", "ortadan kaldırılmas", "kaldirilmas", "kaldırılmas"]):
        return f"{default_status} ortadan kaldırılmış"
    if any(term in lowered for term in ["onanmas", "onandı", "onandi", "onama"]):
        return f"{default_status} onanmış"
    if any(term in lowered for term in ["davanın kabul", "davanin kabul", "kabulüne", "kabulune"]):
        return "Dava kabul edilmiş"
    if any(term in lowered for term in ["davanın redd", "davanin redd", "davanın red", "davanin red", "reddine", "redine"]):
        return "Dava reddedilmiş"

    return default_status


def find_result_sentence(sentences, include_any, outcome_terms):
    for sentence in reversed(sentences):
        lowered = sentence.casefold()

        if not any(term in lowered for term in include_any):
            continue
        if not any(term in lowered for term in outcome_terms):
            continue

        return compact_sentence(sentence)

    return ""


def infer_trial_decision(text, sentences):
    decision = find_sentence(
        sentences,
        ["mahkemece"],
        ["karar veril", "kabul", "redd", "red", "hüküm", "hukum"],
    )

    if not decision:
        decision = find_sentence(
            sentences,
            ["ilk derece mahkemesince"],
            ["karar veril", "kabul", "redd", "red", "hüküm", "hukum"],
        )

    if not decision:
        decision = find_sentence(
            sentences,
            ["mahkemesince"],
            ["davanın kabul", "davanin kabul", "davanın redd", "davanin redd", "karar veril"],
        )

    if not decision:
        decision = find_result_sentence(
            sentences,
            [
                "ilk derece mahkemesi karar",
                "mahalli mahkeme karar",
                "yerel mahkeme karar",
            ],
            [
                "bozulmas",
                "onanmas",
                "ortadan kald",
                "kaldirilmas",
                "kaldırılmas",
            ],
        )

    if not decision:
        decision = find_text_window(
            text,
            [
                "ilk derece mahkemesi",
                "mahkemece",
                "mahalli mahkeme",
                "yerel mahkeme",
            ],
        )

    if decision:
        return {
            "status": infer_decision_status(decision, "İlk derece kararı bulundu"),
            "summary": decision,
        }

    return {
        "status": "Tespit edilemedi",
        "summary": "İlk derece mahkemesinin verdiği karar metinden otomatik olarak ayrıştırılamadı.",
    }


def infer_appeal_decision(text, sentences):
    appeal_sentence = find_sentence(
        sentences,
        ["istinaf"],
        ["redd", "red", "kabul", "kaldır", "kaldir", "esastan", "boz", "onan"],
    )

    if not appeal_sentence:
        appeal_sentence = find_sentence(
            sentences,
            ["bölge adliye"],
            ["redd", "red", "kabul", "kaldır", "kaldir", "esastan", "boz", "onan"],
        )

    if not appeal_sentence:
        appeal_sentence = find_sentence(
            sentences,
            ["bolge adliye"],
            ["redd", "red", "kabul", "kaldır", "kaldir", "esastan", "boz", "onan"],
        )

    if not appeal_sentence:
        appeal_sentence = find_result_sentence(
            sentences,
            [
                "bölge adliye mahkemesi karar",
                "bolge adliye mahkemesi karar",
                "istinaf başvuru",
                "istinaf basvuru",
            ],
            [
                "esastan redd",
                "esastan red",
                "ortadan kald",
                "kaldirilmas",
                "kaldırılmas",
                "bozulmas",
                "onanmas",
            ],
        )

    if not appeal_sentence:
        appeal_sentence = find_text_window(
            text,
            [
                "istinaf",
                "bölge adliye",
                "bolge adliye",
                "bölge adliye mahkemesince",
                "bolge adliye mahkemesince",
            ],
        )

    if not appeal_sentence:
        return {
            "status": "Yok veya tespit edilemedi",
            "summary": "Metinde istinaf/Bölge Adliye Mahkemesi aşaması otomatik olarak bulunamadı.",
        }

    lowered = appeal_sentence.casefold()
    if "esastan redd" in lowered or "esastan red" in lowered or "redd" in lowered:
        status = "İstinaf reddedilmiş"
    elif "kaldır" in lowered or "kaldir" in lowered or "kabul" in lowered:
        status = "İstinaf kabul/kaldırma yönünde"
    elif "onan" in lowered:
        status = "İstinaf onama yönünde"
    elif "boz" in lowered:
        status = "İstinaf bozma yönünde"
    else:
        status = "İstinaf aşaması bulundu"

    return {
        "status": status,
        "summary": appeal_sentence,
    }


def infer_need_sincerity(sentences):
    sentence = find_sentence(
        sentences,
        ["samimi"],
        ["ihtiya", "gereksinim", "zorunlu"],
    )

    if not sentence:
        sentence = find_sentence(sentences, ["ihtiya"], ["samimi", "gerçek", "gercek"])

    if not sentence:
        return {
            "status": "Değerlendirme bulunamadı",
            "summary": "Metinde ihtiyaç iddiasının samimi olup olmadığına dair açık bir değerlendirme yakalanamadı.",
        }

    lowered = sentence.casefold()
    if any(term in lowered for term in ["samimi olduğu", "samimi oldugu", "gerçek olduğu", "gercek oldugu", "kanıtlan", "kanitlan"]):
        status = "Samimi kabul edilmiş olabilir"
    elif any(term in lowered for term in ["samimi olmadığı", "samimi olmadigi", "kanıtlanamad", "kanitlanamad"]):
        status = "Samimi kabul edilmemiş olabilir"
    else:
        status = "Samimiyet tartışılmış"

    return {
        "status": status,
        "summary": sentence,
    }


def infer_supreme_court_reason(sentences, outcome):
    reason_terms = [
        "doğru görülmemiştir",
        "dogru gorulmemistir",
        "bozmayı gerektirmiştir",
        "bozmayi gerektirmistir",
        "isabetsizlik görülmemiştir",
        "isabetsizlik gorulmemistir",
        "yerinde görülmemiştir",
        "yerinde gorulmemistir",
        "açıklanan nedenlerle",
        "aciklanan nedenlerle",
        "açıklanan sebeplerle",
        "aciklanan sebeplerle",
    ]

    if outcome == "reversed":
        reason = find_sentence(sentences, [], ["doğru görülmemiş", "dogru gorulmemis", "bozmayı", "bozmayi"])
        status = "Yargıtay bozmuş"
    elif outcome in {"affirmed", "corrected_affirmed"}:
        reason = find_sentence(sentences, [], ["isabetsizlik görülmemiş", "isabetsizlik gorulmemis", "onama", "onan"])
        status = "Yargıtay onamış"
    else:
        reason = ""
        status = "Yargıtay sonucu tespit edilemedi"

    if not reason:
        for sentence in reversed(sentences[-35:]):
            lowered = sentence.casefold()
            if any(term in lowered for term in reason_terms):
                reason = compact_sentence(sentence)
                break

    if not reason:
        reason = "Bozma/onama gerekçesi metinden otomatik olarak ayrıştırılamadı; karar metninin sonuçtan önceki bölümüne bakılmalı."

    return {
        "status": status,
        "reason": reason,
    }


def build_procedural_summary(raw_text, cleaned_text, outcome, outcome_label):
    text = raw_text or cleaned_text or ""
    sentences = split_sentences(text)

    return {
        "title": "Yargılama Özeti",
        "first_instance": infer_trial_decision(text, sentences),
        "appeal": infer_appeal_decision(text, sentences),
        "need_sincerity": infer_need_sincerity(sentences),
        "supreme_court": {
            "result": outcome_label or "Tespit edilemedi",
            **infer_supreme_court_reason(sentences, outcome),
        },
    }


@app.route("/")
def home():
    return jsonify({"message": "Justitay Backend is running"})


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/api/v1/search", methods=["POST"])
def search():
    try:
        data = request.get_json()

        if not data:
            return jsonify({"error": "Request body is required."}), 400

        query = (data.get("query") or "").strip()
        top_k = data.get("top_k")
        top_k = int(top_k) if top_k is not None else None

        if not query:
            return jsonify({"error": "Query is required."}), 400

        results = search_service.search(query, top_k)

        return jsonify({
            "query": query,
            "total_results": len(results),
            "results": results,
        }), 200

    except Exception as e:
        return jsonify({
            "error": "Search failed",
            "message": str(e),
            "code": 500,
        }), 500


@app.route("/api/v1/cases/<int:case_id>", methods=["GET"])
def get_case_detail(case_id):
    conn = None
    cursor = None

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id, title, content, raw_text, metadata
            FROM cases
            WHERE id = %s;
            """,
            (case_id,),
        )

        row = cursor.fetchone()

        if not row:
            return jsonify({
                "error": "Case not found",
                "message": "Bu id ile karar bulunamadı.",
                "code": 404,
            }), 404

        metadata = normalize_metadata(row[4])

        case_no = metadata.get("case_no", "")
        decision_no = metadata.get("decision_no", "")
        decision_date = metadata.get("decision_date", "-")
        court = metadata.get("court") or row[1] or "Bilinmeyen Mahkeme"
        topic = metadata.get("topic") or metadata.get("query") or "Yargıtay Kararı"
        outcome = metadata.get("outcome", "unknown")
        outcome_label = metadata.get("outcome_label", "Tespit edilemedi")
        raw_text = row[3] or metadata.get("raw_text", "")
        cleaned_text = row[2] or ""

        if case_no and decision_no:
            case_number = f"{case_no} E. / {decision_no} K."
        elif case_no:
            case_number = f"{case_no} E."
        elif decision_no:
            case_number = f"{decision_no} K."
        else:
            case_number = f"Karar ID: {row[0]}"

        return jsonify({
            "id": row[0],
            "case_number": case_number,
            "court_name": court,
            "date": decision_date,
            "topic": topic,
            "raw_text": raw_text,
            "cleaned_text": cleaned_text,
            "outcome": outcome,
            "outcome_label": outcome_label,
            "procedural_summary": build_procedural_summary(
                raw_text,
                cleaned_text,
                outcome,
                outcome_label,
            ),
            "metadata": metadata,
            "relevant_keywords": [topic, case_no, decision_no],
        }), 200

    except Exception as e:
        return jsonify({
            "error": "Detail failed",
            "message": str(e),
            "code": 500,
        }), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


if __name__ == "__main__":
    app.run(host="127.0.0.1", debug=False, port=Config.FLASK_PORT, use_reloader=False)
