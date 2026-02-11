import os
import sys
from dotenv import load_dotenv
from mistralai import Mistral
from db_manager import DatabaseManager

from qdrant_client import models

# Load environment variables
load_dotenv()

def get_answer(question, repo_name, chat_history=None):
    api_key = os.getenv("MISTRAL_API_KEY")
    if not api_key:
        print("Error: MISTRAL_API_KEY not found in environment variables.")
        return "Critical Error: API Key missing."

    client = Mistral(api_key=api_key)
    
    # Initialize DB connection
    try:
        db_manager = DatabaseManager()
        qdrant_client = db_manager.get_client()
    except Exception as e:
        print(f"Error connecting to database: {e}")
        return "Error connecting to database."

    # Clean repo_name to match ingestion logic
    clean_repo_name = repo_name.split('github.com/')[-1].strip().rstrip('/')
    if clean_repo_name.endswith(".git"):
        clean_repo_name = clean_repo_name[:-4]

    # 1. Vectorize the question
    try:
        embeddings_response = client.embeddings.create(
            model="mistral-embed",
            inputs=[question]
        )
        query_vector = embeddings_response.data[0].embedding
    except Exception as e:
        print(f"Error generating embedding for question: {e}")
        return "Error generating question embedding."

    # 2. Search Qdrant with Filter
    try:
        search_result = qdrant_client.query_points(
            collection_name="repo_code",
            query=query_vector,
            query_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="repo_name",
                        match=models.MatchValue(value=clean_repo_name)
                    )
                ]
            ),
            limit=5
        ).points
    except Exception as e:
        print(f"Error searching database: {e}")
        return "Error searching database."

    # 3. Build Context
    context_chunks = []
    for hit in search_result:
        content = hit.payload.get("text", "")
        path = hit.payload.get("file_path", "unknown")
        context_chunks.append(f"--- File: {path} ---\n{content}\n")
    
    context = "\n".join(context_chunks)

    # 4. Format History
    history_text = ""
    if chat_history:
        # Take last 5 interactions to keep context concise
        recent_history = chat_history[-5:]
        for msg in recent_history:
            role = "User" if msg["role"] == "user" else "Assistant"
            history_text += f"{role}: {msg['content']}\n"

    # 5. Ask Mistral
    system_prompt = f"""You are an expert developer assistant for the repository {clean_repo_name}. 
Use the following code context and chat history to answer the question. 
If the answer isn't in the context, be honest and say so.

Context:
{context}

Chat History:
{history_text}

Question: 
{question}
"""

    try:
        chat_response = client.chat.complete(
            model="mistral-large-latest",
            messages=[
                {
                    "role": "user",
                    "content": system_prompt
                }
            ]
        )
        return chat_response.choices[0].message.content
    except Exception as e:
        print(f"Error getting answer from Mistral: {e}")
        return "Error getting answer from Mistral."

if __name__ == "__main__":
    repo = "MalikAwais09/FYP-II"
    question = "How does the face detection logic work?"
    print(f"Repo: {repo}")
    print(f"Question: {question}")
    print("Thinking...")
    answer = get_answer(question, repo)
    print("\nAnswer:")
    print(answer)
