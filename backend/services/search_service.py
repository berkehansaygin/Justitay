import json
import math
import re
import psycopg2
from sentence_transformers import SentenceTransformer

from config import Config


MIN_SEMANTIC_ONLY_SCORE = 0.34
MIN_PARTIAL_MATCH_SEMANTIC_SCORE = 0.18
MIN_RANKING_SCORE = 0.25

STOPWORDS = {
    "ve",
    "veya",
    "ile",
    "icin",
    "için",
    "bir",
    "bu",
    "su",
    "şu",
    "olan",
    "olarak",
    "hakkinda",
    "hakkında",
}

TURKISH_SUFFIXES = [
    "ılmasının",
    "ilmesinin",
    "ulmasının",
    "ülmesinin",
    "larının",
    "lerinin",
    "larinin",
    "lerinin",
    "ılması",
    "ilmesi",
    "ulması",
    "ülmesi",
    "ından",
    "inden",
    "undan",
    "ünden",
    "dan",
    "den",
    "tan",
    "ten",
    "ının",
    "inin",
    "unun",
    "ünün",
    "nin",
    "nın",
    "nun",
    "nün",
    "ları",
    "leri",
    "lari",
    "leri",
    "ılma",
    "ilme",
    "ulma",
    "ülme",
    "ması",
    "mesi",
    "mak",
    "mek",
    "ma",
    "me",
    "lar",
    "ler",
    "da",
    "de",
    "ta",
    "te",
    "ı",
    "i",
    "u",
    "ü",
]


class SearchService:
    def __init__(self):
        model_name = Config.MODEL_NAME
        print(f"Model yükleniyor: {model_name}")
        self.model = SentenceTransformer(model_name)
        print("Model hazır.")

    def get_connection(self):
        return psycopg2.connect(
            host=Config.DB_HOST,
            port=Config.DB_PORT,
            database=Config.DB_NAME,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
        )

    @staticmethod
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

    @staticmethod
    def normalize_embedding(embedding):
        if embedding is None:
            return []
        if isinstance(embedding, dict):
            return embedding
        if isinstance(embedding, list):
            return embedding
        if isinstance(embedding, str):
            try:
                return json.loads(embedding)
            except json.JSONDecodeError:
                return []
        return []

    @staticmethod
    def cosine_similarity(vec1, vec2):
        if not vec1 or not vec2:
            return 0.0

        dot = sum(a * b for a, b in zip(vec1, vec2))
        norm1 = math.sqrt(sum(a * a for a in vec1))
        norm2 = math.sqrt(sum(b * b for b in vec2))

        if norm1 == 0 or norm2 == 0:
            return 0.0

        return dot / (norm1 * norm2)

    @staticmethod
    def normalize_text(text):
        return (text or "").casefold().replace("i̇", "i")

    @staticmethod
    def fold_turkish(text):
        translation = str.maketrans({
            "ç": "c",
            "ğ": "g",
            "ı": "i",
            "ö": "o",
            "ş": "s",
            "ü": "u",
        })
        return SearchService.normalize_text(text).translate(translation)

    @classmethod
    def tokenize(cls, text):
        return [
            token
            for token in re.findall(r"[^\W_]+", cls.normalize_text(text), flags=re.UNICODE)
            if len(token) >= 2 and token not in STOPWORDS
        ]

    @staticmethod
    def term_root(term):
        root = term

        for suffix in TURKISH_SUFFIXES:
            if root.endswith(suffix) and len(root) - len(suffix) >= 4:
                root = root[: -len(suffix)]
                break

        return root

    @classmethod
    def term_variants(cls, term):
        root = cls.term_root(term)
        folded_term = cls.fold_turkish(term)
        folded_root = cls.term_root(folded_term)
        variants = {term, root, folded_term, folded_root}

        if root.startswith("çık") or folded_root.startswith("cik"):
            variants = {"tahliye", "çıkarıl", "cikaril", "boşalt", "bosalt"}
        if root.startswith("kirac") or folded_root.startswith("kirac"):
            variants.update({"kiracı", "kiraci", "kirac"})
        elif root.startswith("kira") or folded_root.startswith("kira"):
            variants.update({"kira", "kiracı", "kiraci", "kiralan", "kiraya"})
        if root in {"ev", "konut"} or folded_root in {"ev", "konut"}:
            variants.update({"ev", "konut", "taşınmaz", "tasinmaz", "mecur", "kiralanan"})
        if root.startswith("çıkar") or folded_root.startswith("cikar") or root.startswith("tahliye") or folded_root.startswith("tahliye"):
            variants.update({"tahliye", "çıkar", "cikar", "çıkart", "cikart", "çıkarıl", "cikaril", "boşalt", "bosalt"})
        if root.startswith("atıl") or folded_root.startswith("atil"):
            variants.update({"atıl", "atil", "atılma", "atilma", "tahliye", "çıkarıl", "cikaril", "boşalt", "bosalt"})
        if root == "zorla" or folded_root == "zorla":
            variants.update({"zorla", "haksız", "haksiz", "tahliye"})

        return {
            variant
            for value in variants
            for variant in (value, cls.fold_turkish(value))
            if len(variant) >= 2
        }

    @classmethod
    def lexical_match_stats(cls, query, content, metadata):
        query_terms = cls.tokenize(query)

        if not query_terms:
            return 0, 0, 0.0

        metadata_text = " ".join(str(value or "") for value in metadata.values())
        haystack = cls.normalize_text(f"{content or ''} {metadata_text}")
        haystack_terms = set(cls.tokenize(haystack))
        folded_haystack_terms = {cls.fold_turkish(token) for token in haystack_terms}
        unique_terms = list(dict.fromkeys(query_terms))
        matched = 0

        for term in unique_terms:
            term_matched = False

            for variant in cls.term_variants(term):
                folded_variant = cls.fold_turkish(variant)

                if variant in haystack_terms or folded_variant in folded_haystack_terms:
                    term_matched = True
                    break

                if len(folded_variant) >= 4 and any(token.startswith(folded_variant) for token in folded_haystack_terms):
                    term_matched = True
                    break

            if term_matched:
                matched += 1

        score = matched / max(len(unique_terms), 1)

        return matched, len(unique_terms), min(score, 1.0)

    @classmethod
    def lexical_score(cls, query, content, metadata):
        return cls.lexical_match_stats(query, content, metadata)[2]

    @staticmethod
    def score_to_display(score):
        return max(0.0, min(score, 1.0))

    def score_embedding_payload(self, query_embedding, payload):
        if isinstance(payload, list):
            return self.cosine_similarity(query_embedding, payload), ""

        if not isinstance(payload, dict):
            return 0.0, ""

        document_embedding = payload.get("document") or []
        best_score = self.cosine_similarity(query_embedding, document_embedding)
        best_chunk = ""

        for chunk in payload.get("chunks") or []:
            chunk_embedding = chunk.get("embedding") or []
            chunk_score = self.cosine_similarity(query_embedding, chunk_embedding)

            if chunk_score > best_score:
                best_score = chunk_score
                best_chunk = chunk.get("text") or ""

        return best_score, best_chunk

    @staticmethod
    def make_snippet(content, max_length=280):
        if not content:
            return ""

        content = content.strip()
        if len(content) <= max_length:
            return content

        return content[:max_length].strip() + "..."

    @classmethod
    def query_match_terms(cls, query):
        terms = []

        for term in cls.tokenize(query):
            root = cls.term_root(term)
            folded_root = cls.term_root(cls.fold_turkish(term))

            for variant in cls.term_variants(term):
                folded_variant = cls.fold_turkish(variant)

                if len(folded_variant) < 4:
                    continue

                if (root.startswith("kirac") or folded_root.startswith("kirac")) and folded_variant in {"kira", "kiralan", "kiraya"}:
                    continue

                terms.append(variant)

        return sorted(set(terms), key=len, reverse=True)

    @classmethod
    def make_keyword_snippet(cls, content, query, max_length=280):
        if not content:
            return ""

        terms = cls.query_match_terms(query)

        if not terms:
            return cls.make_snippet(content, max_length)

        compact = re.sub(r"\s+", " ", content).strip()
        folded_compact = cls.fold_turkish(compact)
        indexes = [
            folded_compact.find(cls.fold_turkish(term))
            for term in terms
            if folded_compact.find(cls.fold_turkish(term)) != -1
        ]

        if not indexes:
            return cls.make_snippet(content, max_length)

        center = min(indexes)
        start = max(0, center - max_length // 3)
        end = min(len(compact), start + max_length)
        snippet = compact[start:end].strip()

        if start > 0:
            snippet = "..." + snippet
        if end < len(compact):
            snippet = snippet + "..."

        return snippet

    def search(self, query, top_k=None):
        print(f"Aranan kavram: '{query}'")

        query_terms = self.tokenize(query)
        if not query_terms:
            return []

        query_embedding = self.model.encode(query, normalize_embeddings=True).tolist()

        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute(
                """
                SELECT id, title, content, metadata, embedding
                FROM cases;
                """
            )
            rows = cursor.fetchall()
        finally:
            cursor.close()
            conn.close()

        scored_results = []

        for row in rows:
            metadata = self.normalize_metadata(row[3])
            embedding_payload = self.normalize_embedding(row[4])
            semantic_score, best_chunk = self.score_embedding_payload(query_embedding, embedding_payload)
            matched_terms, total_terms, keyword_score = self.lexical_match_stats(query, row[2], metadata)

            if keyword_score == 0.0 and semantic_score < MIN_SEMANTIC_ONLY_SCORE:
                continue

            coverage = matched_terms / max(total_terms, 1)
            ranking_score = self.score_to_display((semantic_score * 0.45) + (keyword_score * 0.55))

            if total_terms > 1 and coverage < 1.0:
                ranking_score *= coverage

            if total_terms == 1 and matched_terms == 0:
                continue

            if total_terms > 1 and matched_terms == 0 and semantic_score < MIN_SEMANTIC_ONLY_SCORE:
                continue

            if total_terms > 1 and matched_terms == 1 and semantic_score < MIN_PARTIAL_MATCH_SEMANTIC_SCORE:
                continue

            if ranking_score < MIN_RANKING_SCORE:
                continue

            if len(query_terms) == 1 and keyword_score == 1.0 and coverage == 1.0:
                display_score = 1.0
            else:
                display_score = ranking_score

            snippet_source = self.make_keyword_snippet(row[2], query) if keyword_score else ""

            scored_results.append({
                "id": row[0],
                "mahkeme": row[1],
                "metin_ozeti": snippet_source or self.make_snippet(best_chunk or row[2]),
                "metadata": metadata,
                "benzerlik_skoru": round(display_score, 4),
                "ranking_score": round(ranking_score, 4),
                "semantic_score": round(semantic_score, 4),
                "keyword_score": round(keyword_score, 4),
                "matched_terms": matched_terms,
                "total_terms": total_terms,
                "highlight_terms": self.query_match_terms(query),
            })

        scored_results.sort(key=lambda item: item["ranking_score"], reverse=True)

        if top_k is None:
            return scored_results

        return scored_results[:top_k]


if __name__ == "__main__":
    service = SearchService()
    test_query = "ev sahibinin kiracıyı haksız yere evden çıkarması ve sözleşmeyi bozması"
    results = service.search(test_query, top_k=3)

    for i, res in enumerate(results, 1):
        print(f"{i}. Sonuç (Skor: {res['benzerlik_skoru']}) - {res['mahkeme']}")
        print(f"Özet: {res['metin_ozeti']}")
        print("-" * 50)
