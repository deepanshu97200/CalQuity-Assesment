import os
import chromadb
from app.config import CHROMA_PERSIST_DIR

_client = None
_collection = None

def get_chroma_client():
    """Returns a singleton ChromaDB client."""
    global _client
    if _client is None:
        os.makedirs(os.path.dirname(CHROMA_PERSIST_DIR), exist_ok=True)
        _client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
    return _client

def get_collection():
    """Returns the singleton parcelpilot_docs collection."""
    global _collection
    if _collection is None:
        client = get_chroma_client()
        _collection = client.get_or_create_collection("parcelpilot_docs")
    return _collection
