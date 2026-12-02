from pathlib import Path

import chromadb

CHROMA_PATH = Path("data/chroma")
COLLECTION_NAME = "chowaniak_pages"


def get_collection() -> chromadb.Collection:
    client = chromadb.PersistentClient(path=str(CHROMA_PATH))
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        configuration={"hnsw": {"space": "cosine"}},
    )