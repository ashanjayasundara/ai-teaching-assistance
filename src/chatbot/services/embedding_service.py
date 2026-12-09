from chatbot.providers.embedding_factory import create_embeddings


class EmbeddingService:

    def __init__(self):
        self.embeddings = create_embeddings()

    def embed_text(self, text: str) -> list[float]:
        return self.embeddings.embed_query(text)

    def embed_documents(self, documents: list[str]) -> list[list[float]]:
        return self.embeddings.embed_documents(documents)