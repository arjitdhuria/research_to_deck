"""
embed.py

Job: take paper abstracts, split them into chunks, and convert each chunk
into a vector (a list of numbers representing its meaning) using Gemini's
embedding model. These vectors are what let us later search "by meaning"
instead of by exact keyword.
"""

import os
from dotenv import load_dotenv
from google import genai
import numpy as np

load_dotenv()

client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

# Gemini's embedding model. It turns text into a vector of 768 numbers.
EMBEDDING_MODEL = "gemini-embedding-001"


def chunk_text(text: str, max_words: int = 120) -> list[str]:
    """
    Split a block of text into smaller chunks of roughly `max_words` words.
    """
    words = text.split()
    chunks = []
    for i in range(0, len(words), max_words):
        chunk = " ".join(words[i:i + max_words])
        chunks.append(chunk)
    return chunks


def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Convert a list of text strings into a list of embedding vectors.
    """
    result = client.models.embed_content(
        model=EMBEDDING_MODEL,
        contents=texts,
    )
    return [e.values for e in result.embeddings]


def build_chunk_index(papers: list[dict]) -> list[dict]:
    """
    Take the raw papers (from fetch_papers) and turn them into a flat list
    of chunks, each tagged with which paper it came from and its embedding.
    """
    all_chunks = []
    chunk_texts = []

    for paper in papers:
        chunks = chunk_text(paper["abstract"])
        for chunk in chunks:
            all_chunks.append({
                "text": chunk,
                "paper_title": paper["title"],
                "paper_url": paper["url"],
            })
            chunk_texts.append(chunk)

    embeddings = embed_texts(chunk_texts)

    for chunk, embedding in zip(all_chunks, embeddings):
        chunk["embedding"] = embedding

    return all_chunks

def filter_relevant_papers(papers: list[dict], topic: str, min_similarity: float = 0.3) -> list[dict]:
    """
    Keep only papers whose abstract is genuinely similar in meaning to the
    topic, using cosine similarity between embeddings. Filters out papers
    that only loosely share keywords but aren't actually about the topic.
    """
    topic_embedding = embed_texts([topic])[0]
    abstract_embeddings = embed_texts([p["abstract"] for p in papers])

    def cosine_similarity(a, b):
        a, b = np.array(a), np.array(b)
        return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))

    relevant_papers = []
    for paper, abstract_emb in zip(papers, abstract_embeddings):
        score = cosine_similarity(topic_embedding, abstract_emb)
        if score >= min_similarity:
            relevant_papers.append(paper)

    return relevant_papers


if __name__ == "__main__":
    from fetch_papers import fetch_papers

    papers = fetch_papers("battery storage efficiency", limit=5)
    index = build_chunk_index(papers)
    print(f"Built {len(index)} chunks from {len(papers)} papers.\n")

    for chunk in index[:2]:
        print(f"From: {chunk['paper_title']}")
        print(f"Text: {chunk['text'][:100]}...")
        print(f"Embedding (first 5 numbers of {len(chunk['embedding'])}): {chunk['embedding'][:5]}")
        print()