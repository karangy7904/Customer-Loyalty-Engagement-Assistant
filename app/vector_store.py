"""
ChromaDB vector store wrapper using Amazon Bedrock Titan Embeddings V2.
Replaces OpenSearch Serverless — runs fully local, no cloud vector DB needed.
"""
from __future__ import annotations
import json, hashlib
from typing import List
import boto3
import chromadb
from chromadb.utils.embedding_functions import EmbeddingFunction
from app import config


# ── Bedrock embedding function for Chroma ─────────────────────────────────────
class BedrockTitanEmbedding(EmbeddingFunction):
    """Calls Amazon Titan Text Embeddings V2 (1024-dim) via Bedrock Runtime."""

    def __init__(self):
        self._client = boto3.Session(region_name=config.AWS_REGION).client("bedrock-runtime")

    def __call__(self, texts: List[str]) -> List[List[float]]:
        embeddings = []
        for text in texts:
            body = json.dumps({
                "inputText": text[:8000],       # Titan V2 limit
                "dimensions": config.EMBEDDING_DIMENSION,
                "normalize": True,
            })
            resp = self._client.invoke_model(
                modelId=config.EMBED_MODEL,
                body=body,
                contentType="application/json",
                accept="application/json",
            )
            embeddings.append(json.loads(resp["body"].read())["embedding"])
        return embeddings


# ── Singleton client & collection ─────────────────────────────────────────────
_client: chromadb.PersistentClient | None = None
_collection = None
_embed_fn = BedrockTitanEmbedding()


def _get_collection():
    global _client, _collection
    if _collection is None:
        _client = chromadb.PersistentClient(path=config.CHROMA_PERSIST_DIR)
        _collection = _client.get_or_create_collection(
            name=config.CHROMA_COLLECTION,
            embedding_function=_embed_fn,
            metadata={"hnsw:space": "cosine"},
        )
    return _collection


# ── Public helpers ─────────────────────────────────────────────────────────────

def index_chunks(rows: list[dict]) -> None:
    """Upsert a list of {chunk_id, text, metadata} into ChromaDB."""
    col = _get_collection()
    ids = [r["chunk_id"] for r in rows]
    docs = [r["text"] for r in rows]
    metas = []
    for r in rows:
        # Chroma metadata values must be str/int/float/bool
        md = {k: (str(v) if isinstance(v, (list, dict)) else v)
              for k, v in r["metadata"].items()}
        metas.append(md)
    col.upsert(ids=ids, documents=docs, metadatas=metas)


def search(query: str, top_k: int = None, filters: dict = None) -> list[dict]:
    """
    Returns top-k results as [{chunk_id, text, metadata, score}].
    score is cosine distance converted to similarity (1 – distance).
    """
    col = _get_collection()
    k = top_k or config.TOP_K
    where = filters or None
    results = col.query(
        query_texts=[query],
        n_results=min(k, col.count() or 1),
        where=where,
        include=["documents", "metadatas", "distances"],
    )
    out = []
    if not results or not results["documents"] or not results["documents"][0]:
        return out
    for cid, doc, meta, dist in zip(
        results["ids"][0],
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        similarity = round(1.0 - dist, 4)
        if similarity >= config.MIN_SCORE:
            out.append({"chunk_id": cid, "text": doc, "metadata": meta, "score": similarity})
    return out


def delete_collection() -> None:
    """Drop and recreate the collection (for testing)."""
    global _collection
    if _client:
        _client.delete_collection(config.CHROMA_COLLECTION)
        _collection = None
