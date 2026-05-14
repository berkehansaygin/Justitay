import json
import psycopg2
from flask import Flask, request, jsonify
from flask_cors import CORS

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
        top_k = int(data.get("top_k", 100))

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
            "raw_text": row[3] or metadata.get("raw_text", ""),
            "cleaned_text": row[2] or "",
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
    app.run(host="127.0.0.1", debug=True, port=Config.FLASK_PORT)
