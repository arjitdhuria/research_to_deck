import { useState, useEffect } from 'react'

const EXAMPLE_TOPICS = [
  "Battery Storage Efficiency",
  "CRISPR Gene Editing",
  "Transformer Model Efficiency",
  "Quantum Error Correction",
]

const API_BASE = "http://127.0.0.1:8000"

function App() {
  // Initialize state FROM localStorage if a job was in progress before refresh
  const [topic, setTopic] = useState(() => localStorage.getItem("rtd_topic") || "")
  const [jobId, setJobId] = useState(() => localStorage.getItem("rtd_jobId") || null)
  const [status, setStatus] = useState(() => localStorage.getItem("rtd_status") || null)
  const [progress, setProgress] = useState("")
  const [connectionError, setConnectionError] = useState(false)

  const handleGenerate = async () => {
    try {
      const response = await fetch(
        `${API_BASE}/generate?topic=${encodeURIComponent(topic)}`,
        { method: "POST" }
      )
      const data = await response.json()
      setJobId(data.job_id)
      setStatus("pending")
      // Save immediately so a refresh right after clicking Generate still resumes
      localStorage.setItem("rtd_jobId", data.job_id)
      localStorage.setItem("rtd_topic", topic)
      localStorage.setItem("rtd_status", "pending")
    } catch (err) {
      setConnectionError(true)
    }
  }

  useEffect(() => {
    if (!jobId || status === "done" || status === "failed") return

    const interval = setInterval(async () => {
      try {
        const response = await fetch(`${API_BASE}/status/${jobId}`)
        const data = await response.json()
        setProgress(data.progress)
        setStatus(data.status)
        setConnectionError(false)
        localStorage.setItem("rtd_status", data.status)
      } catch (err) {
        // Network failed -- don't wipe existing state, just flag it visually
        setConnectionError(true)
      }
    }, 2000)

    return () => clearInterval(interval)
  }, [jobId, status])

  // Once a job reaches a final state, clear the "resume on refresh" data --
  // no need to keep resuming a job that's already finished or failed.
  useEffect(() => {
    if (status === "done" || status === "failed") {
      localStorage.removeItem("rtd_jobId")
      localStorage.removeItem("rtd_status")
    }
  }, [status])

  const handleStartOver = () => {
    localStorage.removeItem("rtd_jobId")
    localStorage.removeItem("rtd_topic")
    localStorage.removeItem("rtd_status")
    setJobId(null)
    setStatus(null)
    setTopic("")
  }

  // we'll add the connectionError banner and Start Over button next

  return (
    <div className="min-h-screen bg-paper text-ink font-body flex flex-col items-center justify-center px-6">
      {connectionError && (
        <div className="fixed top-4 left-1/2 -translate-x-1/2 bg-brick text-paper px-4 py-2 rounded-lg font-mono text-sm">
          Connection lost — retrying...
        </div>
      )}
      {!jobId && (
        <>
          <p className="font-mono text-sm text-brass tracking-widest uppercase mb-4">
            Research → Deck
          </p>

          <h1 className="font-display text-5xl md:text-6xl text-center font-semibold max-w-2xl leading-tight">
            Turn research papers into presentations
          </h1>

          <p className="font-body text-ink/70 text-lg mt-4 max-w-xl text-center">
            Enter a topic. We'll find the papers, synthesize the findings, and
            build you a cited slide deck.
          </p>

          <div className="mt-10 w-full max-w-xl">
            <div className="flex gap-2">
              <input
                type="text"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                placeholder="e.g. battery storage efficiency"
                className="flex-1 px-5 py-4 rounded-lg border border-ink/20 bg-white
                           font-body text-ink placeholder:text-ink/40
                           focus:outline-none focus:ring-2 focus:ring-brass"
              />
              <button
                onClick={handleGenerate}
                disabled={!topic.trim()}
                className="px-6 py-4 rounded-lg bg-ink text-paper font-body font-medium
                           hover:bg-ink/90 transition-colors
                           disabled:opacity-40 disabled:cursor-not-allowed"
              >
                Generate
              </button>
            </div>

            <div className="flex flex-wrap gap-2 mt-4 justify-center">
              {EXAMPLE_TOPICS.map((example) => (
                <button
                  key={example}
                  onClick={() => setTopic(example)}
                  className="px-3 py-1.5 rounded-full border border-ink/15
                             font-mono text-xs text-ink/60
                             hover:border-brass hover:text-brass transition-colors"
                >
                  {example}
                </button>
              ))}
            </div>
          </div>
        </>
      )}

      {jobId && status !== "done" && status !== "failed" && (
        <div className="w-full max-w-xl text-center">
          <p className="font-mono text-sm text-brass tracking-widest uppercase mb-6">
            Generating
          </p>
          <p className="font-display text-2xl mb-2">{topic}</p>
          <p className="font-body text-ink/60 mt-6 animate-pulse">{progress}</p>
        </div>
      )}

      {status === "failed" && (
        <div className="w-full max-w-xl text-center">
          <p className="font-mono text-sm text-brick tracking-widest uppercase mb-4">
            Something went wrong
          </p>
          <p className="font-body text-ink/70">{progress}</p>
        </div>
      )}

      {status === "done" && (
        <div className="w-full max-w-xl text-center">
          <p className="font-mono text-sm text-forest tracking-widest uppercase mb-4">
            Ready
          </p>
          <p className="font-display text-2xl mb-6">{topic}</p>
          <a
            href={`${API_BASE}/download/${jobId}`}
            className="inline-block px-6 py-4 rounded-lg bg-ink text-paper font-body font-medium hover:bg-ink/90 transition-colors"
          >
            Download Presentation
          </a>
          <button
            onClick={handleStartOver}
            className="block mx-auto mt-4 text-sm text-ink/50 hover:text-ink underline"
          >
            Start a new deck
          </button>
        </div>
      )}

    </div>
  )
}

export default App