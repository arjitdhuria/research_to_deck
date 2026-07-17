"""
fetch_papers.py

Job: talk to the Semantic Scholar API and return a clean list of papers
for a given topic. This is the very first step of the pipeline -- before
we can do any RAG or slide generation, we need real data to work with.
"""

import json
import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()  # reads the .env file and loads its variables into os.environ

SEARCH_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
CACHE_DIR = "cache"

# If you have a free Semantic Scholar API key, set it as an environment
# variable called SEMANTIC_SCHOLAR_API_KEY. If it's not set, the code
# still works -- it just falls back to the shared, more rate-limited pool.
API_KEY = os.environ.get("SEMANTIC_SCHOLAR_API_KEY")

# These are the specific fields we ask Semantic Scholar to return.
# The API returns way more than this by default, so we explicitly
# request only what we need -- keeps the response small and predictable.
FIELDS = "title,abstract,authors,year,citationCount,url,tldr"


def fetch_papers(topic: str, limit: int = 20) -> list[dict]:
    """
    Search Semantic Scholar for papers about `topic`.

    Returns a list of dicts like:
    {
        "title": "...",
        "abstract": "...",
        "authors": ["Name1", "Name2"],
        "year": 2023,
        "citationCount": 145,
        "url": "https://...",
        "tldr": "..."  # a short AI-generated summary, if available
    }
    """
    # Check the cache first -- if we already fetched this exact topic
    # before, reuse it instead of burning API requests re-fetching it.
    os.makedirs(CACHE_DIR, exist_ok=True)
    cache_file = os.path.join(CACHE_DIR, f"{topic.replace(' ', '_')}_{limit}.json")

    if os.path.exists(cache_file):
        print(f"Loading cached results for '{topic}' (delete {cache_file} to force a fresh fetch)")
        with open(cache_file, "r", encoding="utf-8") as f:
            return json.load(f)

    params = {
        "query": topic,
        "limit": limit,
        "fields": FIELDS,
    }

    # Retry logic: the free Semantic Scholar API rate-limits aggressively.
    # If we get a 429 (Too Many Requests), wait a bit and try again,
    # backing off longer each time, instead of crashing immediately.
    max_retries = 5
    wait_seconds = 5

    # If we have an API key, send it as a header -- this moves us from the
    # shared public rate-limit pool to our own dedicated, higher limit.
    headers = {"x-api-key": API_KEY} if API_KEY else {}

    for attempt in range(max_retries):
        response = requests.get(SEARCH_URL, params=params, headers=headers, timeout=30)

        if response.status_code == 429:
            print(f"Rate limited (attempt {attempt + 1}/{max_retries}). "
                  f"Waiting {wait_seconds}s before retrying...")
            time.sleep(wait_seconds)
            wait_seconds *= 2  # back off: 5s, 10s, 20s, 40s, 80s
            continue

        response.raise_for_status()  # crashes loudly for any other error (403, 500, etc.)
        data = response.json()
        break
    else:
        # This runs only if we exhausted all retries without success
        raise RuntimeError(
            "Semantic Scholar API kept rate-limiting us after "
            f"{max_retries} attempts. Try again in a minute or two."
        )

    papers = []
    for item in data.get("data", []):
        # Skip papers with no abstract -- we can't do RAG on empty text
        if not item.get("abstract"):
            continue

        papers.append({
            "title": item.get("title"),
            "abstract": item.get("abstract"),
            "authors": [a.get("name") for a in item.get("authors", [])],
            "year": item.get("year"),
            "citationCount": item.get("citationCount"),
            "url": item.get("url"),
            "tldr": (item.get("tldr") or {}).get("text"),
        })

    # Save to cache so next time we run this exact topic, we don't
    # need to call the API again at all.
    with open(cache_file, "w", encoding="utf-8") as f:
        json.dump(papers, f, indent=2)

    return papers


if __name__ == "__main__":
    # Quick manual test: run this file directly to see it work
    results = fetch_papers("battery storage efficiency", limit=5)
    for i, paper in enumerate(results, 1):
        print(f"{i}. {paper['title']} ({paper['year']}) - {paper['citationCount']} citations")
        print(f"   {paper['abstract'][:150]}...")
        print()