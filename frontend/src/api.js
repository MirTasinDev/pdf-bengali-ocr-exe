import axios from "axios";

function resolveApiBase() {
  const explicit = import.meta.env.VITE_API_BASE;
  if (explicit) {
    return explicit;
  }
  if (typeof window !== "undefined" && window.location.port === "5173") {
    return "http://127.0.0.1:8000";
  }
  return "";
}

export const api = axios.create({
  baseURL: resolveApiBase(),
  timeout: 120000,
});

export async function uploadAndProcess(file, ocrLang = "ben") {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("ocr_lang", ocrLang);

  const { data } = await api.post("/process", formData, {
    headers: {
      "Content-Type": "multipart/form-data",
    },
  });
  return data;
}

export async function createJob(file, ocrLang = "ben") {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("ocr_lang", ocrLang);

  const { data } = await api.post("/jobs/process", formData, {
    headers: {
      "Content-Type": "multipart/form-data",
    },
  });
  return data;
}

export async function getJob(jobId) {
  const { data } = await api.get(`/jobs/${jobId}`);
  return data;
}

export async function getJobPages(jobId) {
  const { data } = await api.get(`/jobs/${jobId}/pages`);
  return data;
}

export async function getJobText(jobId) {
  const { data } = await api.get(`/jobs/${jobId}/text`);
  return data;
}
