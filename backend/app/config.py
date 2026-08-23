import os
from datetime import datetime
from zoneinfo import ZoneInfo

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
HF_TOKEN = os.getenv("HF_TOKEN")
JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret")
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./.chromadb")
SQLITE_DB_PATH = os.getenv("SQLITE_DB_PATH", "./data/parcelpilot.db")
SNAPSHOT_TIME = datetime(2026, 8, 16, 11, 0, 0)
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
GEMINI_MODEL = "gemini-3.6-flash"
CHROMA_TOP_K = 8

MOCK_ACCOUNTS = {
    "ACCT-001": {"name": "Northstar Logistics", "plan": "Enterprise"},
    "ACCT-002": {"name": "LumenWorks", "plan": "Growth"}
}
