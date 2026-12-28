import cohere
from core.config import get_settings

settings = get_settings()

co = cohere.ClientV2(api_key=settings.COHERE_API_KEY.get_secret_value())

def embed_texts(texts: list[str], input_type: str):
    response = co.embed(
        model=settings.COHERE_EMBEDDING_MODEL,
        texts=texts,
        input_type=input_type,
        output_dimension=settings.COHERE_EMBEDDING_MODEL_SIZE,
        embedding_types=["float"],
    )
    
    return response.embeddings.float_

