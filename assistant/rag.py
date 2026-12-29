from llm.enums import ProviderEnum
from llm.factory import Factory
from prompt import answer_from_document, build_system_message
from retrieval import load_documents
from similarity import get_most_similar

provider = Factory().create_llm_provider(ProviderEnum.COHERE)

documents = load_documents()

# All the files go in one request, and the embeddings come back in the same order
embeddings = provider.embed_documents(list(documents.values()))
document_embeddings = dict(zip(documents, embeddings))

user_input = input("\nHow can I help you? ")

question_embedding = provider.embed_query(user_input)
best_document = get_most_similar(question_embedding, document_embeddings)
context = documents[best_document]

answer = provider.generate(
    [
        build_system_message(),
        {"role": "user", "content": answer_from_document(context, user_input)},
    ]
)
print(f"\nAI: {answer.text}")
