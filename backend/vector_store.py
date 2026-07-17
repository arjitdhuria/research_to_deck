"""
Job: store our embedded chunks in a local Chroma vector database, and let
us search it by meaning -- e.g. "find chunks most relevant to safety
concerns" -- instead of exact keyword matching.

This is the actual "Retrieval" step of RAG (Retrieval-Augmented Generation).
"""

import chromadb
from embed import embed_texts

# PersistentClient saves the database to a local folder on disk, so the
# data survives between runs (as opposed to an in-memory-only client,
# which would forget everything each time the script ends).
client = chromadb.PersistentClient(path="chroma_db")

def store_chunks(chunks: list[dict], collection_name: str = "paper_chunks"):
    collection = client.get_or_create_collection(name=collection_name)
    collection.add(
        ids=[str(i) for i in range(len(chunks))],
        embeddings=[c["embedding"] for c in chunks],
        documents=[c["text"] for c in chunks],
        metadatas=[
            {"paper_title": c["paper_title"], "paper_url": c["paper_url"]}
            for c in chunks
        ],
    )


def search(query: str, collection_name: str = "paper_chunks", top_k: int = 5) -> list[dict]:
    collection = client.get_collection(name=collection_name)
    query_embedding = embed_texts([query])[0]
    results = collection.query(query_embeddings=[query_embedding], n_results=top_k)

    matches = []
    for text, metadata in zip(results["documents"][0], results["metadatas"][0]):
        matches.append({
            "text": text,
            "paper_title": metadata["paper_title"],
            "paper_url": metadata["paper_url"],
        })
    return matches


if __name__ == "__main__":
    from fetch_papers import fetch_papers
    from embed import build_chunk_index

    # Build and store the index (only needs to happen once per topic in
    # a real app -- here we just do it every run for testing)
    papers = fetch_papers("battery storage efficiency", limit=5)
    chunks = build_chunk_index(papers)
    store_chunks(chunks)
    print(f"Stored {len(chunks)} chunks in Chroma.\n")

    # Now test retrieval with a specific sub-topic query
    query = "safety risks and fire hazards"
    results = search(query, top_k=3)

    print(f"Top matches for: '{query}'\n")
    for r in results:
        print(f"From: {r['paper_title']}")
        print(f"Text: {r['text'][:150]}...")
        print()