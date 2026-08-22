import os
import sys
import pypdf
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from app.db.chroma_db import get_collection

# Manifest of documents to ingest. 
# Explicitly omitting 02 and 04 per requirements.
DOCUMENT_MANIFEST = [
    {
        "filename": "01_Support_Policy_v3_CURRENT.pdf",
        "doc_id": "01_support_policy_v3_current",
        "doc_type": "policy",
        "status": "current",
        "effective_date": "2026-05-01",
        "supersedes": "02_support_policy_v2",
        "account_id": "", # null is stored as empty string
        "source_priority": 2
    },
    {
        "filename": "03_Cancellation_and_Service_Credit_SOP_v4.pdf",
        "doc_id": "03_cancellation_sop_v4",
        "doc_type": "sop",
        "status": "current",
        "effective_date": "2026-06-15",
        "supersedes": "",
        "account_id": "",
        "source_priority": 2
    },
    {
        "filename": "05_Northstar_Logistics_Enterprise_Agreement.pdf",
        "doc_id": "05_northstar_agreement",
        "doc_type": "agreement",
        "status": "active",
        "effective_date": "2026-01-01",
        "expiry_date": "2026-12-31",
        "account_id": "ACCT-001",
        "source_priority": 1
    },
    {
        "filename": "06_LumenWorks_Service_Agreement.pdf",
        "doc_id": "06_lumenworks_agreement",
        "doc_type": "agreement",
        "status": "active",
        "effective_date": "2026-03-01",
        "expiry_date": "2027-02-28",
        "account_id": "ACCT-002",
        "source_priority": 1
    }
]

def extract_text_from_pdf(pdf_path):
    """Extracts text from a PDF file."""
    text = ""
    with open(pdf_path, 'rb') as f:
        reader = pypdf.PdfReader(f)
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n\n"
    return text

def assign_topic_tags(text):
    """Assigns topic tags based on keywords in the text chunk."""
    tags = []
    text_lower = text.lower()
    
    if any(k in text_lower for k in ['p1', 'p2', 'p3', 'response target', 'sla', 'support']):
        tags.append('support_sla')
    if any(k in text_lower for k in ['cancel', 'cancellation', 'booked', 'picked_up']):
        tags.append('cancellation')
    if any(k in text_lower for k in ['fee', 'inr 250', 'inr 300', 'no fee', 'waive']):
        tags.append('cancellation_fee')
    if any(k in text_lower for k in ['service credit', 'credit', 'failed pickup', 'pickup window']):
        tags.append('service_credit')
        
    return ",".join(tags)

def ingest_pdfs():
    """Ingests exactly 4 allowed PDFs into ChromaDB."""
    print("Loading embedding model...")
    embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
    collection = get_collection()
    
    # Text splitter configured to prefer paragraph boundaries
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1500,
        chunk_overlap=200,
        separators=["\n\n", "\n", ". "]
    )
    
    data_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'data')
    
    for idx, doc_meta in enumerate(DOCUMENT_MANIFEST):
        pdf_path = os.path.join(data_dir, doc_meta["filename"])
        print(f"Processing {doc_meta['filename']}...")
        
        if not os.path.exists(pdf_path):
            print(f"Error: {pdf_path} not found!")
            continue
            
        full_text = extract_text_from_pdf(pdf_path)
        chunks = splitter.split_text(full_text)
        
        chunk_texts = []
        chunk_metadatas = []
        chunk_ids = []
        
        for i, chunk in enumerate(chunks):
            chunk_texts.append(chunk)
            
            # Start with document-level metadata
            meta = {k: v for k, v in doc_meta.items() if v}
            if 'account_id' in doc_meta and doc_meta['account_id'] == "":
                meta['account_id'] = "" # Chroma handles empty string correctly, unlike None
                
            # Add chunk-level metadata
            meta['topic_tags'] = assign_topic_tags(chunk)
            # A simple heuristic for section: first line of chunk
            meta['section'] = chunk.split('\n')[0][:50] 
            
            chunk_metadatas.append(meta)
            chunk_ids.append(f"{doc_meta['doc_id']}_chunk_{i:04d}")
            
        # Add to Chroma
        if chunk_texts:
            print(f"Adding {len(chunk_texts)} chunks to Chroma...")
            collection.add(
                documents=chunk_texts,
                embeddings=embeddings.embed_documents(chunk_texts),
                metadatas=chunk_metadatas,
                ids=chunk_ids
            )
            
    print(f"PDF Ingestion complete! Total chunks in DB: {collection.count()}")

if __name__ == '__main__':
    ingest_pdfs()
