import cohere

from core.config import Settings
from llm.base import LLMProvider

# The most texts Cohere accepts in one embed request
MAX_TEXTS_PER_REQUEST = 96


class CohereProvider(LLMProvider):
    """Uses Cohere for both the replies and the embeddings."""

    def __init__(self, settings: Settings) -> None:
        self._client = cohere.ClientV2(
            api_key=settings.COHERE_API_KEY.get_secret_value()
        )
        self._generate_model = settings.COHERE_GENERATE_MODEL
        self._embedding_model = settings.COHERE_EMBEDDING_MODEL
        self._embedding_size = settings.COHERE_EMBEDDING_MODEL_SIZE

    def generate(self, messages: list[dict[str, str]], temperature: float = 0.3) -> str:
        response = self._client.chat(
            model=self._generate_model,
            messages=messages,
            temperature=temperature,
        )
        return response.message.content[0].text

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        embeddings = []
        for start in range(0, len(texts), MAX_TEXTS_PER_REQUEST):
            batch = texts[start : start + MAX_TEXTS_PER_REQUEST]
            embeddings.extend(self._embed(batch, "search_document"))
        return embeddings

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "search_query")[0]

    def _embed(self, texts: list[str], input_type: str) -> list[list[float]]:
        response = self._client.embed(
            model=self._embedding_model,
            texts=texts,
            input_type=input_type,
            output_dimension=self._embedding_size,
            embedding_types=["float"],
        )
        return response.embeddings.float_
