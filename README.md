# Research-to-Deck Generator

Turn a research topic into a cited, presentation-ready PowerPoint deck — automatically.

Enter a topic, and the app fetches relevant research papers, synthesizes their
key findings using Retrieval-Augmented Generation (RAG), organizes them into
themes, and generates a downloadable `.pptx` with citations traceable back to
the original papers.

## How it works

1. **Fetch** — searches Semantic Scholar for papers relevant to the given topic
2. **Filter** — uses embedding similarity to discard loosely-related or irrelevant results
3. **Embed & Index** — chunks paper abstracts and stores them in a vector database (ChromaDB), isolated per request
4. **Synthesize** — clusters papers into themes and generates cited bullet points per theme using RAG, grounding every claim in retrieved source text
5. **Generate** — builds a styled `.pptx` file with title, agenda, themed slides, and a references page

## Tech Stack

**Backend:** Python, FastAPI, ChromaDB, python-pptx
**Frontend:** React, Tailwind CSS, Vite
**APIs:** Semantic Scholar API (paper search), Google Gemini API (embeddings + text generation)

## Architecture

- **Async job handling** — since generation takes 30-60 seconds, the backend
  uses FastAPI background tasks with a polling-based status endpoint instead
  of a single blocking request
- **Per-job isolated vector storage** — each generation request gets its own
  ChromaDB collection, preventing search results from one topic bleeding into
  another
- **Resilience** — retry logic with exponential backoff handles rate limits
  and transient failures from both external APIs

## Setup

### Prerequisites
- Python 3.10+
- Node.js 18+
- A free [Semantic Scholar API key](https://www.semanticscholar.org/product/api)
- A free [Gemini API key](https://aistudio.google.com/apikey)

### Backend

```bash
cd research-to-deck
python -m venv venv
venv\Scripts\activate        # macOS/Linux: source venv/bin/activate

pip install requests python-dotenv google-genai chromadb fastapi uvicorn python-multipart numpy python-pptx
```

Create a `.env` file in the project root:
```
SEMANTIC_SCHOLAR_API_KEY=your-key-here
GEMINI_API_KEY=your-key-here
```

```bash
cd backend
mkdir outputs
uvicorn main:app --reload
```

Backend runs at `http://127.0.0.1:8000`

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at `http://localhost:5173`

## Usage

1. Open `http://localhost:5173`
2. Enter a research topic (or pick an example)
3. Click Generate — watch live progress as papers are fetched and slides are written
4. Download the finished `.pptx` once ready

## Project Structure