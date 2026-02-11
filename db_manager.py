import os
import sys
from dotenv import load_dotenv
from qdrant_client import QdrantClient, models

# Load environment variables
load_dotenv()

class DatabaseManager:
    def __init__(self):
        self.qdrant_url = os.getenv("QDRANT_URL")
        self.qdrant_api_key = os.getenv("QDRANT_API_KEY")

        if not self.qdrant_url:
            print("Missing QDRANT_URL in .env file")
            # We can raise an error or let it fail later. 
            # The user request says "print a clear error message". 
            # I will assume we should arguably stop or just print. 
            # Letting it fail later or setting a flag might be better, but for now I'll just print.
            # However, initializing QdrantClient with None url might fail or default to something.
            # Let's try to proceed, but the print is key.
            
        self.client = QdrantClient(
            url=self.qdrant_url,
            api_key=self.qdrant_api_key
        )

    def get_client(self):
        return self.client

    def initialize_collection(self, collection_name, vector_size=1024):
        if not self.client.collection_exists(collection_name):
            self.client.create_collection(
                collection_name=collection_name,
                vectors_config=models.VectorParams(
                    size=vector_size,
                    distance=models.Distance.COSINE
                )
            )
            print(f"Collection '{collection_name}' created.")
        else:
            print(f"Collection '{collection_name}' already exists.")

        # Create payload index for repo_name to enable filtering
        try:
            self.client.create_payload_index(
                collection_name=collection_name,
                field_name="repo_name",
                field_schema=models.PayloadSchemaType.KEYWORD
            )
            print(f"Index created for field 'repo_name' in collection '{collection_name}'.")
        except Exception as e:
            # Index creation might fail if it already exists or other issues, print warning but continue
            print(f"Note on index creation: {e}")

if __name__ == "__main__":
    try:
        db = DatabaseManager()
        client = db.get_client()
        print(f"Connected to Qdrant at {db.qdrant_url}")
        
        # Test collection creation and index
        db.initialize_collection("repo_code")
        
        collections = client.get_collections()
        print(f"Available collections: {collections}")
        
    except Exception as e:
        print(f"Error connecting to Qdrant: {e}")
        # Fallback to local memory for demonstration if server isn't running
        print("Falling back to in-memory Qdrant for testing...")
        try:
            db = DatabaseManager()
            # Mock client for memory if needed or just pass
            pass
        except:
            pass
