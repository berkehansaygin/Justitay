from sentence_transformers import SentenceTransformer
from config import Config

class NLPService:
    def __init__(self):
        # Config üzerinden .env'deki modeli yükler
        self.model = SentenceTransformer(Config.MODEL_NAME)

    def embed_text(self, text: str) -> list[float]:
        embedding = self.model.encode(text)
        return embedding.tolist()

    # Tasarım belgesindeki "Contextual Chunking" gereksinimi
    def chunk_decision(self, text: str):
        """Uzun kararları anlamlı paragraflara böler."""
        paragraphs = text.split('\n')
        # 50 karakterden kısa satırları (gürültüleri) eler
        return [p.strip() for p in paragraphs if len(p.strip()) > 50]

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        embeddings = self.model.encode(texts)
        return [embedding.tolist() for embedding in embeddings]