"""
The FastAPI backend. Wraps our full pipeline (fetch -> embed -> synthesize
-> build deck) behind an API, using background tasks so the frontend gets
an instant response and can poll for progress instead of hanging.
"""

import uuid
from fastapi import FastAPI, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from fetch_papers import fetch_papers
from embed import build_chunk_index, filter_relevant_papers
from vector_store import store_chunks
from synthesize import propose_themes, generate_slide_content
from deck_builder import build_deck

app = FastAPI()

# CORS: by default, browsers block a webpage on one domain (like your
# React app on localhost:3000) from calling an API on a different domain
# (this backend on localhost:8000). This middleware explicitly allows it.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # for development only -- allows any frontend to call this
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory job tracker: job_id -> {status, progress, file_path}
jobs = {}


def run_pipeline(job_id: str, topic: str):
    """
    The actual slow work, run in the background. Updates the shared
    `jobs` dict as it progresses so /status can report live updates.

    Each job gets its own isolated Chroma collection (named after job_id)
    so different topics never mix search results with each other.
    """
    try:
        jobs[job_id]["progress"] = "Fetching papers..."
        papers = fetch_papers(topic, limit=15)
        
        jobs[job_id]["progress"] = "Filtering for relevance..."
        papers = filter_relevant_papers(papers, topic)

        if not papers:
            jobs[job_id]["status"] = "failed"
            jobs[job_id]["progress"] = "No sufficiently relevant papers found for this topic. Try rephrasing."
            return

        jobs[job_id]["progress"] = "Embedding and indexing papers..."
        chunks = build_chunk_index(papers)
        store_chunks(chunks, collection_name=job_id)

        jobs[job_id]["progress"] = "Identifying themes..."
        themes = propose_themes(papers, num_themes=4)

        slides_data = []
        for i, theme in enumerate(themes, 1):
            jobs[job_id]["progress"] = f"Writing slide {i}/{len(themes)}: {theme}"
            slide = generate_slide_content(theme, collection_name=job_id)
            slides_data.append(slide)

        jobs[job_id]["progress"] = "Building presentation..."
        output_path = f"outputs/{job_id}.pptx"
        build_deck(topic, slides_data, output_path=output_path)

        jobs[job_id]["status"] = "done"
        jobs[job_id]["progress"] = "Complete!"
        jobs[job_id]["file_path"] = output_path

    except Exception as e:
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["progress"] = f"Error: {str(e)}"


@app.post("/generate")
def start_generation(topic: str, background_tasks: BackgroundTasks):
    """
    Kick off deck generation for a topic. Returns immediately with a job_id;
    the real work happens in the background via run_pipeline().
    """
    job_id = str(uuid.uuid4())
    jobs[job_id] = {"status": "pending", "progress": "Starting...", "file_path": None}

    background_tasks.add_task(run_pipeline, job_id, topic)

    return {"job_id": job_id}


@app.get("/status/{job_id}")
def check_status(job_id: str):
    """
    Frontend polls this repeatedly to see current progress.
    """
    if job_id not in jobs:
        return {"error": "Job not found"}
    return jobs[job_id]


@app.get("/download/{job_id}")
def download_deck(job_id: str):
    """
    Once status is "done", frontend calls this to get the actual file.
    """
    job = jobs.get(job_id)
    if not job or job["status"] != "done":
        return {"error": "File not ready yet"}
    return FileResponse(
        job["file_path"],
        filename=f"research_deck_{job_id}.pptx",
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
    )