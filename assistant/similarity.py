import numpy as np

def cosine_similarity(vector1: list[float], vector2: list[float]) -> float:
    """Measure how close two embeddings are in meaning.

    Args:
        vector1: The first embedding.
        vector2: The second embedding, with the same size as the first.

    Returns:
        A score from -1 to 1. The closer to 1, the more similar they are.

    Raises:
        ValueError: If the two embeddings have different sizes.
    """
    v1 = np.array(vector1)
    v2 = np.array(vector2)
    return float(np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2)))


def get_most_similar(
    query_embedding: list[float],
    document_embeddings: dict[str, list[float]],
) -> str:
    """Find the document that is closest in meaning to the query.

    Args:
        query_embedding: The embedding of the user's question.
        document_embeddings: Each file name mapped to its embedding.

    Returns:
        The file name of the best document, e.g. "policy.txt".

    Raises:
        ValueError: If there are no documents to compare.
    """
    if not document_embeddings:
        raise ValueError("There are no documents to compare")

    return max(
        document_embeddings,
        key=lambda name: cosine_similarity(query_embedding, document_embeddings[name]),
    )
