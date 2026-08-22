import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from app.db.sqlite_db import get_connection
from app.db.chroma_db import get_collection
from langchain_community.embeddings import HuggingFaceEmbeddings

def run_validations():
    print("--- Running SQLite Validation ---")
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM orders WHERE order_id='ORD-1001'")
    order = cursor.fetchone()
    if order:
        print(f"Found ORD-1001: account_id={order[1]}, status={order[3]}")
    else:
        print("ORD-1001 not found!")
    conn.close()
    
    print("\n--- Running ChromaDB Validation ---")
    collection = get_collection()
    embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
    
    query = "cancellation fee northstar"
    query_emb = embeddings.embed_query(query)
    
    results = collection.query(query_embeddings=[query_emb], n_results=3)
    print(f"Query: '{query}'")
    for i, meta in enumerate(results['metadatas'][0]):
        print(f" Result {i+1}: doc_id={meta.get('doc_id')}, account_id={meta.get('account_id')}")
        
    print("\n--- Checking for deprecated documents ---")
    all_docs = collection.get(include=['metadatas'])
    deprecated_found = False
    for meta in all_docs['metadatas']:
        if '02_support_policy_v2' in str(meta.get('doc_id')).lower() or '04_product' in str(meta.get('doc_id')).lower():
            deprecated_found = True
            break
            
    if deprecated_found:
        print("FAILED: Deprecated document found in ChromaDB!")
    else:
        print("PASSED: No deprecated documents found in ChromaDB.")
        
if __name__ == '__main__':
    run_validations()
