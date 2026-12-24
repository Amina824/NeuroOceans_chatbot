import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")

DOCS_DIR = BASE_DIR / "docs"
DB_DIR = BASE_DIR / "chroma_db"
COLLECTION = "health_knowledge"

CHUNK_SIZE = 900
CHUNK_OVERLAP = 150
TOP_K = 4

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
MODEL = os.getenv("OPENAI_MODEL", "gpt-6-luna")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
HISTORY_TTL = 60 * 60 * 24 * 7
HISTORY_WINDOW = 12

EMERGENCY_NUMBER = os.getenv("EMERGENCY_NUMBER", "1122")
NCBI_API_KEY = os.getenv("NCBI_API_KEY", "")
MAX_STEPS = 6
