from abc import ABC, abstractmethod


class LLMProvider(ABC):
    """The interface every LLM provider implements.

    The rest of the project uses only these methods, so it never needs to
    know which company is behind them.
    """

    @abstractmethod
    def generate(self, messages: list[dict[str, str]], temperature: float = 0.3) -> str:
        """Send the conversation to the model and return its reply.

        Args:
            messages: The conversation in order, each with a "role" (system,
                user or assistant) and its "content".
            temperature: How varied the replies are. Lower is more consistent.

        Returns:
            The text of the reply.
        """

    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed texts that will be searched, such as the knowledge files.

        Returns:
            One embedding for each text, in the same order.
        """

    @abstractmethod
    def embed_query(self, text: str) -> list[float]:
        """Embed the user's question to compare it with the documents.

        Returns:
            One embedding, with the same size as the document embeddings.
        """
