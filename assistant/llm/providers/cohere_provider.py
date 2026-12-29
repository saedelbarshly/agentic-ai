from collections.abc import Callable
from typing import Any

import cohere
from cohere.core.api_error import ApiError

import httpx
from core.config import Settings
from llm.base import LLMError, LLMProvider, LLMReply, ToolCall, ToolDefinition

# The most texts Cohere accepts in one embed request
MAX_TEXTS_PER_REQUEST = 96
TIMEOUT_SECONDS = 20
MAX_ATTEMPTS = 3

class CohereProvider(LLMProvider):
    """Uses Cohere for both the replies and the embeddings."""

    def __init__(self, settings: Settings) -> None:
        self._client = cohere.ClientV2(
            api_key=settings.COHERE_API_KEY.get_secret_value(),
            timeout=TIMEOUT_SECONDS
        )
        self._generate_model = settings.COHERE_GENERATE_MODEL
        self._embedding_model = settings.COHERE_EMBEDDING_MODEL
        self._embedding_size = settings.COHERE_EMBEDDING_MODEL_SIZE

    def generate(
        self,
        messages: list[dict[str, Any]],
        temperature: float = 0.3,
        tools: list[ToolDefinition] | None = None,
    ) -> LLMReply:
        response = self._send(
            self._client.chat,
            model=self._generate_model,
            messages=[_to_cohere_message(message) for message in messages],
            temperature=temperature,
            tools=[_to_cohere_tool(tool) for tool in tools or []],
        )
        message = response.message
        # The content is empty when the model only asks for tools
        return LLMReply(
            text="".join(
                item.text for item in message.content or [] if item.type == "text"
            ),
            tool_calls=[
                ToolCall(call.id, call.function.name, call.function.arguments or "{}")
                for call in message.tool_calls or []
            ],
        )

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        embeddings = []
        for start in range(0, len(texts), MAX_TEXTS_PER_REQUEST):
            batch = texts[start : start + MAX_TEXTS_PER_REQUEST]
            embeddings.extend(self._embed(batch, "search_document"))
        return embeddings

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "search_query")[0]

    def _embed(self, texts: list[str], input_type: str) -> list[list[float]]:
        response = self._send(
            self._client.embed,
            model=self._embedding_model,
            texts=texts,
            input_type=input_type,
            output_dimension=self._embedding_size,
            embedding_types=["float"],
        )
        return response.embeddings.float_
    
    def _send(self, request: Callable[..., Any], **arguments: Any) -> Any:
        """Send a request, and try again if it hangs or the connection drops."""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                return request(**arguments)
            except httpx.TransportError as error:
                if attempt == MAX_ATTEMPTS:
                    raise LLMError("Cohere did not answer. Try again.") from error
            except ApiError as error:
                raise LLMError(
                    f"Cohere rejected the request (status {error.status_code})."
                ) from error


def _to_cohere_tool(tool: ToolDefinition) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.parameters,
        },
    }


def _to_cohere_message(message: dict[str, Any]) -> dict[str, Any]:
    if not message.get("tool_calls"):
        return message

    return {
        **message,
        "tool_calls": [
            {
                "id": call.id,
                "type": "function",
                "function": {"name": call.name, "arguments": call.arguments},
            }
            for call in message["tool_calls"]
        ],
    }
    
