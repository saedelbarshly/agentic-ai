import sys
from typing import Any
from pydantic import ValidationError

from llm.base import LLMError, LLMProvider
from llm.enums import ProviderEnum
from llm.factory import Factory
from prompt import build_system_message
from tools.registry import ToolRegistry
from tools.tool_manager import registry

MAX_TOOL_ROUNDS=5

class Assistant:
    """Answers the user through any LLM provider."""

    def __init__(self, provider: LLMProvider, registry: ToolRegistry) -> None:
        self._provider = provider
        self._registry = registry

    def reply(self, messages: list[dict[str, Any]], temperature: float = 0.3) -> str:
        """Answer the last message, and run the tools the model asks for."""
        conversation = list(messages)
        tools = self._registry.definitions()
        for _ in range(MAX_TOOL_ROUNDS):
            answer = self._provider.generate(messages=conversation, temperature=temperature, tools=tools)
            if not answer.tool_calls:
                return answer.text
            conversation.append(
                {"role": "assistant", "tool_calls": answer.tool_calls}
            )
            for call in answer.tool_calls:
                tool_result = self._registry.run(call.name, call.arguments)
                conversation.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "content": tool_result.content 
                    }
                ) 
        raise LLMError("I could not finish this. Try asking in another way.")


try:
    provider = Factory().create_llm_provider(ProviderEnum.COHERE)
except ValidationError as error:
    # Show the names only, the full error can print values from .env
    names = ", ".join(str(item["loc"][0]) for item in error.errors())
    sys.exit(f"Missing or invalid settings: {names}. Check assistant/.env")

assistant = Assistant(provider=provider, registry=registry)

print("="*40)
print(" My AI Assistant")
print("="*40)

system_message = build_system_message()

TEMPERATURE = 0.3
WINDOW_TURNS = 5
messages = []


while True:
    
    user_input = input("\nYou: ")
    
    # The API rejects an empty message
    if not user_input.strip():
        continue
    
    messages.append(
            {
                'role':'user',
                'content':user_input
            }
        )
    
    
    if user_input.lower() == "q":
        print("\nAI :Goodbye! for now...")
        break
    
    window = [system_message] + messages[-(WINDOW_TURNS * 2 - 1):]
    try:
        ai_reply = assistant.reply(window, TEMPERATURE)
    except LLMError as error:
        messages.pop()
        print(f"\nAI: {error}")
        continue
    
    messages.append(
        {
            'role':'assistant',
            'content':ai_reply
        }
    )
    print('Assistant: ' + ai_reply)

