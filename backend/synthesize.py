"""
synthesize.py

Job: figure out what themes exist across the fetched papers, then for
each theme, retrieve the most relevant chunks and generate slide-ready
bullet points with citations.
"""

import os
import json
import time
from dotenv import load_dotenv
from google import genai
from vector_store import search

load_dotenv()

client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
TEXT_MODEL = "gemini-flash-lite-latest"


def call_gemini(prompt: str, max_retries: int = 5, wait_seconds: int = 10):
    """
    Call Gemini's text generation, retrying with backoff on 503
    (server overloaded) or 429 (rate limited) errors.
    """
    current_wait = wait_seconds
    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model=TEXT_MODEL,
                contents=prompt,
            )
            return response
        except Exception as e:
            if "503" in str(e) or "429" in str(e):
                print(f"Model busy (attempt {attempt + 1}/{max_retries}). "
                      f"Waiting {current_wait}s...")
                time.sleep(current_wait)
                current_wait *= 2
                continue
            raise  # any other error, fail immediately, don't retry blindly

    raise RuntimeError("Gemini kept failing after multiple retries. Try again later.")


def propose_themes(papers: list[dict], num_themes: int = 5) -> list[str]:
    """
    Ask the LLM to look at all paper titles/abstracts and propose a set
    of themes that could organize them into slides.
    """
    summaries = "\n".join(
        f"- {p['title']}: {p['abstract'][:200]}" for p in papers
    )

    prompt = f"""Here are {len(papers)} research paper titles and abstract excerpts:

{summaries}

Propose exactly {num_themes} distinct themes that could organize these papers
into presentation slides. Respond ONLY with a JSON array of theme strings,
nothing else. Example format: ["Theme One", "Theme Two"]"""

    response = call_gemini(prompt)
    text = response.text.strip().replace("```json", "").replace("```", "").strip()
    return json.loads(text)


def generate_slide_content(theme: str, collection_name: str, top_k: int = 4) -> dict:
    """
    For a given theme, retrieve the most relevant chunks and ask the LLM
    to write 3-4 cited bullet points based ONLY on those chunks.
    """
    chunks = search(theme, collection_name=collection_name, top_k=top_k)

    context = "\n\n".join(
        f"[Source: {c['paper_title']}]\n{c['text']}" for c in chunks
    )

    prompt = f"""Based ONLY on the following excerpts, write 3-4 concise bullet
points summarizing key findings about "{theme}". Each bullet must be
grounded in the excerpts below -- do not add outside knowledge.

Excerpts:
{context}

Respond ONLY with a JSON array like:
[{{"text": "bullet point text", "source": "paper title it came from"}}]"""

    response = call_gemini(prompt)
    raw_text = response.text

    if not raw_text or not raw_text.strip():
        print(f"WARNING: empty response for theme '{theme}', skipping this slide.")
        return {"theme": theme, "bullets": []}

    text = raw_text.strip().replace("```json", "").replace("```", "").strip()

    try:
        bullets = json.loads(text)
    except json.JSONDecodeError:
        print(f"WARNING: could not parse JSON for theme '{theme}'. Raw response was:")
        print(raw_text)
        return {"theme": theme, "bullets": []}

    return {"theme": theme, "bullets": bullets}


if __name__ == "__main__":
    from fetch_papers import fetch_papers
    from embed import build_chunk_index
    from vector_store import store_chunks

    papers = fetch_papers("battery storage efficiency", limit=8)
    chunks = build_chunk_index(papers)
    store_chunks(chunks)

    themes = propose_themes(papers, num_themes=3)
    print(f"Proposed themes: {themes}\n")

    for theme in themes:
        slide = generate_slide_content(theme)
        print(f"=== {slide['theme']} ===")
        for b in slide["bullets"]:
            print(f"  - {b['text']} (Source: {b['source']})")
        print()