import os
import sys

import cohere
from dotenv import load_dotenv
from prompt import (
    ROLES,
    ask_about_document,
    build_system_message,
    explain,
    summarize,
)

from tool_manager import excute_tool
from tools import find_data_file, read_txt_files

# Load the .env next to this file, whatever folder you run it from
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

API_KEY = os.getenv("COHERE_API_KEY")
MODEL = os.getenv("COHERE_MODEL")

if not API_KEY:
    sys.exit("COHERE_API_KEY is missing. Add it to agant/.env")
    

co = cohere.ClientV2(api_key=API_KEY)

def choose_role():
    print("\nChoose a role:")
    for key, role in ROLES.items():
        print(f"{key}. {role['name']}")
        
    while True:
        choice = input("\nYour choice: ").strip()
        if choice in ROLES:
            return choice
        print("Invalid choice, try again.")
        
        
print("="*40)
print(" My AI Assistant")
print("="*40)

choice = choose_role()

system_message  = build_system_message(choice=choice)
print(f"\nYou are talking to: {ROLES[choice]['name']}")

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
                user_input = ask_about_document(read_txt_files(ask_filename), question)
                is_document_question = True
            case _ if mentioned_file:
                # The model must know this text is the file the question mentions
                content = f"File name: {mentioned_file}\n\n{read_txt_files(mentioned_file)}"
                user_input = ask_about_document(content, user_input)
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
    response = co.chat(
        model=MODEL,
        messages=window,
        temperature=ROLES[choice]["temperature"],
    )
    
    ai_reply = response.message.content[0].text
    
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
    
    print("\n===========Conversion History=============")
    for message in messages:
        print(f"{message['role'].title()} : {message['content']}")

