from sentence_transformers import SentenceTransformer
from config import Config


class NLPService:
    def __init__(self):
        self.model = SentenceTransformer(Config.MODEL_NAME)

    def embed_text(self, text: str) -> list[float]:
        embedding = self.model.encode(text)
        return embedding.tolist()

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        embeddings = self.model.encode(texts)
        return [embedding.tolist() for embedding in embeddings]