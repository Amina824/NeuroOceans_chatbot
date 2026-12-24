from functools import lru_cache

import chromadb

import config
from llm import embed


@lru_cache(maxsize=1)
def get_collection():
    client = chromadb.PersistentClient(path=str(config.DB_DIR))
    return client.get_or_create_collection(
        name=config.COLLECTION,
        metadata={"hnsw:space": "cosine"},
    )


def search(query, top_k=config.TOP_K):
    collection = get_collection()
    total = collection.count()
    if total == 0:
        return []

    result = collection.query(query_embeddings=embed([query]), n_results=min(top_k, total))

    hits = []
    for text, meta, distance in zip(
        result["documents"][0], result["metadatas"][0], result["distances"][0]
    ):
        hits.append(
            {
                "source": meta["source"],
                "page": meta["page"],
                "score": round(1 - distance, 3),
                "text": text,
            }
        )
    return hits


def index_stats():
    data = get_collection().get(include=["metadatas"])
    counts = {}
    for meta in data["metadatas"]:
        counts[meta["source"]] = counts.get(meta["source"], 0) + 1
    return counts
