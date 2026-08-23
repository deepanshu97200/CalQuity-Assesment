from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.db.sqlite_db import init_db
from app.db.chroma_db import get_collection
from app.api import auth, chat, actions

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize SQLite tables
    print("Initializing SQLite database...")
    init_db()
    
    # Warm up ChromaDB connection
    print("Warming up ChromaDB connection...")
    collection = get_collection()
    chunk_count = collection.count()
    if chunk_count == 0:
        print("WARNING: ChromaDB is empty. Please run ingest_pdfs.py")
    else:
        print(f"ChromaDB ready with {chunk_count} chunks.")
        
    yield
    print("Shutting down...")

app = FastAPI(lifespan=lifespan, title="ParcelPilot Chat API")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "https://*.vercel.app"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health_check():
    return {"status": "ok"}

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(chat.router, prefix="/api", tags=["chat"])
app.include_router(actions.router, prefix="/api/actions", tags=["actions"])
