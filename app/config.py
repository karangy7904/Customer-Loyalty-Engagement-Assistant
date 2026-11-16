"""Central configuration loaded from .env"""
import os
from dotenv import load_dotenv

load_dotenv()

AWS_REGION = os.getenv("AWS_REGION", "ap-southeast-2")

# Best Bedrock LLM + embedding models
CHAT_MODEL = os.getenv("BEDROCK_CHAT_MODEL_ID", "amazon.nova-pro-v1:0")
EMBED_MODEL = os.getenv("BEDROCK_EMBED_MODEL_ID", "amazon.titan-embed-text-v2:0")
EMBEDDING_DIMENSION = int(os.getenv("EMBEDDING_DIMENSION", "1024"))

# ChromaDB (local, no cloud needed)
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION", "cea_campaigns")

# RAG / retrieval
TOP_K = int(os.getenv("TOP_K", "5"))
MIN_SCORE = float(os.getenv("MIN_RELEVANCE_SCORE", "0.25"))
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "800"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "100"))

# API server port
API_PORT = int(os.getenv("API_PORT", "8000"))
ROOT_PATH = os.getenv("ROOT_PATH", "")

# Email delivery — always mock for prototype
MOCK_EMAIL = os.getenv("MOCK_EMAIL", "true").lower() == "true"
