import os
import sys
import time
from dotenv import load_dotenv
from mistralai import Mistral
from qdrant_client.models import PointStruct
from db_manager import DatabaseManager
from ingestor import fetch_repo_content, chunk_content

# Load environment variables
load_dotenv()

class CodeEmbedder:
    def __init__(self):
        self.api_key = os.getenv("MISTRAL_API_KEY")
        if not self.api_key:
            raise ValueError("MISTRAL_API_KEY not found in environment variables.")
        
        self.mistral_client = Mistral(api_key=self.api_key)
        
        self.db_manager = DatabaseManager()
        self.qdrant_client = self.db_manager.get_client()
        self.collection_name = "repo_code"
        
        # Ensure collection exists
        self.db_manager.initialize_collection(self.collection_name)

    def embed_and_store(self, chunks, repo_name):
        if not chunks:
            print("No chunks to process.")
            return

        batch_size = 50
        total_chunks = len(chunks)
        total_batches = (total_chunks + batch_size - 1) // batch_size
        print(f"Embedding {total_chunks} chunks in batches of {batch_size}...")
        
        # DELETE old points for this repo to avoid duplicates/stale code
        try:
            from qdrant_client import models
            self.qdrant_client.delete(
                collection_name=self.collection_name,
                points_selector=models.FilterSelector(
                    filter=models.Filter(
                        must=[
                            models.FieldCondition(
                                key="repo_name",
                                match=models.MatchValue(value=repo_name)
                            )
                        ]
                    )
                )
            )
            print(f"Cleared old data for {repo_name} from Qdrant.")
        except Exception as e:
            print(f"Warning: Could not clear old data (might be first run): {e}")

        start_time = time.time()

        # Prepare batches
        for i in range(0, total_chunks, batch_size):
            current_batch_num = (i // batch_size) + 1
            print(f"Processing batch {current_batch_num} of {total_batches}...")
            
            batch = chunks[i:i + batch_size]
            batch_texts = [chunk.page_content for chunk in batch]
            
            try:
                # Generate embeddings
                embeddings_batch_response = self.mistral_client.embeddings.create(
                    model="mistral-embed",
                    inputs=batch_texts
                )
                
                points = []
                for j, embedding_data in enumerate(embeddings_batch_response.data):
                    # Global index for unique ID
                    idx = i + j
                    vector = embedding_data.embedding
                    
                    # Create payload
                    payload = {
                        "file_path": batch[j].metadata.get("path", "unknown"),
                        "text": batch_texts[j],
                        "repo_name": repo_name
                    }
                    
                    points.append(PointStruct(
                        id=idx,
                        vector=vector,
                        payload=payload
                    ))
                
                # Upsert to Qdrant
                self.qdrant_client.upsert(
                    collection_name=self.collection_name,
                    points=points
                )
                
                print(f"Batch {current_batch_num} saved to Qdrant.")
                
            except Exception as e:
                print(f"Error in batch {current_batch_num}: {e}")
        
        end_time = time.time()
        print(f"Total time: {end_time - start_time:.2f} seconds.")

if __name__ == "__main__":
    # Test block
    if len(sys.argv) > 1:
        repo_name = sys.argv[1]
    else:
        repo_name = input("Enter a GitHub repository to ingest and embed (e.g., 'owner/repo'): ")
    
    if not repo_name:
        print("No repository provided.")
        sys.exit(1)

    # Clean repo_name for metadata usage
    clean_name = repo_name.split('github.com/')[-1].strip().rstrip('/')
    if clean_name.endswith(".git"):
        clean_name = clean_name[:-4]
    
    repo_name = clean_name

    print(f"Fetching and chunking content from: {repo_name}...")
    try:
        repo_files = fetch_repo_content(repo_name)
        if not repo_files:
            print("No files found or error fetching repository.")
            sys.exit(1)
            
        all_chunks = []
        for file_data in repo_files:
            file_chunks = chunk_content(file_data)
            all_chunks.extend(file_chunks)
            
        print(f"Total chunks created: {len(all_chunks)}")
        
        if all_chunks:
            embedder = CodeEmbedder()
            embedder.embed_and_store(all_chunks, repo_name)
            print(f"Successfully vectorized and stored {len(all_chunks)} chunks!")
            
    except Exception as e:
        print(f"An error occurred: {e}")
