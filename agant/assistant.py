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

while True:
    
    user_input = input("\nYou: ")
    if user_input.lower() == "q":
        print("\nAI :Goodbye! for now...")
        break
    response = co.chat(
        model=MODEL,
        messages=[{"role": "user", "content": user_input}],
    )

    print(response.message.content[0].text)
