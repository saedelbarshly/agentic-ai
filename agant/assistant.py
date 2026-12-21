import os
import sys

import cohere
from dotenv import load_dotenv

# Load the .env next to this file, whatever folder you run it from
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

API_KEY = os.getenv("COHERE_API_KEY")
MODEL = os.getenv("COHERE_MODEL")

if not API_KEY:
    sys.exit("COHERE_API_KEY is missing. Add it to agant/.env")
    

co = cohere.ClientV2(api_key=API_KEY)


print("="*40)
print(" My AI Assistant")
print("="*40)

WINDOW_SIZE = 5
messages = []
while True:
    
    user_input = input("\nYou: ")
    
    messages.append(
            {
                'role':'user',
                'content':user_input
            }
        )
    
    if user_input.lower() == "q":
        print("\nAI :Goodbye! for now...")
        break
    
    window = messages[-WINDOW_SIZE:]
    response = co.chat(
        model=MODEL,
        messages=messages,
    )
    
    ai_reply = response.message.content[0].text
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

