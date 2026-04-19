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
  const [copyMessage, setCopyMessage] = useState("");

  const statusLabel = useMemo(() => {
    if (status === "queued") {
      return "Queued";
    }
    if (status === "processing") {
      return "Processing";
    }
    if (status === "done") {
      return "Completed";
    }
    if (status === "failed") {
      return "Failed";
    }
    return "Idle";
  }, [status]);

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
          setMessage("Extraction completed.");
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
    setCopyMessage("");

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

  const handleCopyText = async () => {
    if (!text) {
      return;
    }

    try {
      await navigator.clipboard.writeText(text);
      setCopyMessage("Copied full text.");
    } catch {
      const temp = document.createElement("textarea");
      temp.value = text;
      document.body.appendChild(temp);
      temp.select();
      document.execCommand("copy");
      document.body.removeChild(temp);
      setCopyMessage("Copied full text.");
    }

    setTimeout(() => setCopyMessage(""), 1600);
  };

  const handleDownloadText = () => {
    if (!text) {
      return;
    }
    const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `extracted-text-${Date.now()}.txt`;
    document.body.appendChild(anchor);
    anchor.click();
    document.body.removeChild(anchor);
    URL.revokeObjectURL(url);
  };

  const handleClear = () => {
    setText("");
    setCopyMessage("");
    setMessage("");
    setProgress(0);
    setStatus("idle");
  };

  return (
    <main className="page">
      <header className="hero">
        <h1>PDF to Bengali Text</h1>
        <p>Upload PDF, wait, then get extracted text.</p>
      </header>

      <section className="card">
        <form onSubmit={handleSubmit}>
          <label className="label" htmlFor="pdf-file">Upload PDF</label>
          <input
            id="pdf-file"
            type="file"
            accept="application/pdf"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
          <p className="file-note">{file ? `Selected: ${file.name}` : "No file selected"}</p>
          <button disabled={!file || loading} type="submit">
            {loading ? "Processing..." : "Extract Text"}
          </button>
        </form>
      </section>

      <section className="card">
        <div className="row-header">
          <h2>Status</h2>
          <span className={`status-chip status-${status}`}>{statusLabel}</span>
        </div>
        <p>
          <strong>Job ID:</strong> {jobId || "-"}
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
        <div className="row-header">
          <h2>Extracted Text</h2>
          <div className="inline-actions">
            <button type="button" onClick={handleCopyText} disabled={!text}>Copy All Text</button>
            <button type="button" onClick={handleDownloadText} disabled={!text}>Download TXT</button>
            <button type="button" onClick={handleClear}>Clear</button>
          </div>
        </div>
        {copyMessage ? <p className="success-note">{copyMessage}</p> : null}
        <pre className="result-text">{text || "No output yet."}</pre>
      </section>
    </main>
  );
}
