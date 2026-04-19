import { useEffect, useMemo, useState } from "react";

import { createJob, getJob, getJobText } from "./api";

export default function App() {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState("idle");
  const [progress, setProgress] = useState(0);
  const [message, setMessage] = useState("");
  const [jobId, setJobId] = useState("");
  const [text, setText] = useState("");

  const shouldPoll = useMemo(
    () => Boolean(jobId && (status === "queued" || status === "processing")),
    [jobId, status]
  );

  useEffect(() => {
    if (!shouldPoll) {
      return;
    }

    const timer = setInterval(async () => {
      try {
        const data = await getJob(jobId);
        setStatus(data.status);
        setProgress(data.progress ?? 0);
        setMessage(data.message ?? "");

        if (data.status === "done") {
          const textResponse = await getJobText(jobId);
          setText(textResponse.text || "");
          setLoading(false);
          clearInterval(timer);
        }
        if (data.status === "failed") {
          setLoading(false);
          clearInterval(timer);
        }
      } catch (error) {
        setLoading(false);
        setStatus("failed");
        setMessage(error?.response?.data?.detail || "Failed to fetch job status.");
        clearInterval(timer);
      }
    }, 1400);

    return () => clearInterval(timer);
  }, [jobId, shouldPoll]);

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!file || loading) {
      return;
    }

    setLoading(true);
    setStatus("queued");
    setProgress(0);
    setMessage("");
    setText("");

    try {
      const data = await createJob(file, "ben");
      setJobId(data.job_id);
      setStatus(data.status || "queued");
      setMessage("File uploaded. Processing started.");
    } catch (error) {
      setLoading(false);
      setStatus("failed");
      setMessage(error?.response?.data?.detail || "Upload failed.");
    }
  };

  return (
    <main className="page">
      <header className="hero">
        <h1>PDF to Bengali Text</h1>
        <p>Upload PDF, wait, then get extracted text.</p>
      </header>

      <section className="card">
        <form onSubmit={handleSubmit}>
          <label className="label" htmlFor="pdf-file">
            Upload PDF
          </label>
          <input
            id="pdf-file"
            type="file"
            accept="application/pdf"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
          <button disabled={!file || loading} type="submit">
            {loading ? "Processing..." : "Extract Text"}
          </button>
        </form>
      </section>

      <section className="card">
        <h2>Status</h2>
        <p>
          <strong>Status:</strong> {status}
        </p>
        <p>
          <strong>Progress:</strong> {progress}%
        </p>
        <div className="progress-track">
          <div className="progress-fill" style={{ width: `${progress}%` }} />
        </div>
        {message ? <p>{message}</p> : null}
      </section>

      <section className="card">
        <h2>Extracted Text</h2>
        <pre className="result-text">{text || "No output yet."}</pre>
      </section>
    </main>
  );
}
