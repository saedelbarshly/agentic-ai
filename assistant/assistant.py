import sys

from pydantic import ValidationError

from llm.base import LLMProvider
from llm.enums import ProviderEnum
from llm.factory import Factory
from prompt import (
    answer_from_document,
    build_system_message,
    explain,
    summarize,
)

from tool_manager import excute_tool
from tools import find_data_file, read_txt_files


class Assistant:
    """Answers the user through any LLM provider."""

    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    def reply(self, messages: list[dict[str, str]], temperature: float = 0.3) -> str:
        """Send the conversation to the provider and return its reply."""
        return self._provider.generate(messages, temperature)


try:
    provider = Factory().create_llm_provider(ProviderEnum.COHERE)
except ValidationError as error:
    # Show the names only, the full error can print values from .env
    names = ", ".join(str(item["loc"][0]) for item in error.errors())
    sys.exit(f"Missing or invalid settings: {names}. Check assistant/.env")

assistant = Assistant(provider)

print("="*40)
print(" My AI Assistant")
print("="*40)

system_message = build_system_message()

TEMPERATURE = 0.3
WINDOW_SIZE = 5
messages = []


while True:
    
    user_input = input("\nYou: ")
    typed_message = user_input
    is_document_question = False
    
    command, _, filename = user_input.strip().partition(" ")
    filename = filename.strip()
    is_txt_file = filename.lower().endswith(".txt")
    
    # "ask" has a question after the file name: ask onnx.txt What is ONNX?
    ask_filename, _, question = filename.partition(" ")
    
    # Or the file name is anywhere in a normal question
    mentioned_file = find_data_file(user_input)
    
    try:
        match command.lower():
            case "summarize" if is_txt_file:
                user_input = summarize(read_txt_files(filename))
            case "explain" if is_txt_file:
                user_input = explain(read_txt_files(filename))
            case "ask" if ask_filename.lower().endswith(".txt"):
                if not question.strip():
                    raise ValueError("Write your question after the file name, e.g. ask onnx.txt What is ONNX?")
                user_input = answer_from_document(read_txt_files(ask_filename), question)
                is_document_question = True
            case _ if mentioned_file:
                # The model must know this text is the file the question mentions
                content = f"File name: {mentioned_file}\n\n{read_txt_files(mentioned_file)}"
                user_input = answer_from_document(content, user_input)
                is_document_question = True
            case _:
                tool_result = excute_tool(user_prompt=user_input)
                if tool_result:
                    print(f"\nAI: {tool_result}")
                    continue
    except (ValueError, FileNotFoundError) as error:
        print(f"\nAI: {error}")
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
    
    window = [system_message] + messages[-WINDOW_SIZE:]
    ai_reply = assistant.reply(window, TEMPERATURE)
    
    # Keep only the question, so "answer from the document only" ends here
    if is_document_question:
        messages[-1]['content'] = typed_message
    
    messages.append(
        {
            'role':'assistant',
            'content':ai_reply
        }
    )
    print('Assistant: ' + ai_reply)
    
    # print("\n===========Conversion History=============")
    # for message in messages:
    #     print(f"{message['role'].title()} : {message['content']}")

