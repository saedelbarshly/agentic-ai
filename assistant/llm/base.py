from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ToolDefinition:
    """What the model knows about a tool.

    Attributes:
        name: The name the model uses to call it.
        description: What it does and when to use it.
        parameters: Its arguments, as a JSON Schema.
    """

    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True)
class ToolCall:
    """A tool the model wants to run.

    Attributes:
        id: Links the result to this call when it is sent back.
        name: The tool name.
        arguments: The arguments as JSON, e.g. '{"length": 16}'.
    """

    id: str
    name: str
    arguments: str


@dataclass(frozen=True)
class LLMReply:
    """What the model answered: text, tools it wants to run, or both."""

    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)

class LLMError(Exception):
    """The provider could not answer. The message is safe to show the user."""

class LLMProvider(ABC):
    """The interface every LLM provider implements.

    The rest of the project uses only these methods, so it never needs to
    know which company is behind them.
    """

    @abstractmethod
    def generate(
        self,
        messages: list[dict[str, Any]],
        temperature: float = 0.3,
        tools: list[ToolDefinition] | None = None,
    ) -> LLMReply:
        """Send the conversation to the model and return its reply.

        Args:
            messages: The conversation in order, each with a "role" (system,
                user, assistant or tool) and its "content". To send a tool
                result back, add the assistant message with its "tool_calls"
                (the list from LLMReply), then one tool message for each call
                with its "tool_call_id".
            temperature: How varied the replies are. Lower is more consistent.
            tools: The tools the model can ask for. It never runs them itself.

        Returns:
            The text of the reply and the tools the model wants to run.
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
