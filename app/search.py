from app.embeddings import embed, query_prompt
from app.vector_store import get_collection


def search(query: str, limit: int = 3) -> list[dict]:
    collection = get_collection()
    query_embedding = embed([query_prompt(query)])[0]

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=limit,
        include=["documents", "metadatas", "distances"],
    )

    return [
        {
            "id": chunk_id,
            "title": metadata["title"],
            "url": metadata["url"],
            "distance": distance,
            "text": document,
        }
        for chunk_id, metadata, distance, document in zip(
            results["ids"][0],
            results["metadatas"][0],
            results["distances"][0],
            results["documents"][0],
        )
    ]