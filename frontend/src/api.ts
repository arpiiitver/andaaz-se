import type { Cue, Job, Stats } from "./types";

const API = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, "") ?? "";

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${API}${path}`, {
    method,
    headers: body ? { "content-type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data as T;
}

export const listJobs = () => call<{ jobs: Job[] }>("GET", "/jobs").then((r) => r.jobs);
export const getJob = (id: string) => call<Job>("GET", `/jobs/${id}`);
export const answerCue = (jobId: string, cueId: string, answer: string, by?: string) =>
  call<{ cue: Cue; stats: Stats }>("PUT", `/jobs/${jobId}/cues/${cueId}`, { answer, by });

interface CreateJobResponse {
  jobId: string;
  upload: { url: string; fields: Record<string, string> };
}

/** Create a job, then upload the file straight to S3 with a presigned POST. Reports progress 0..1. */
export async function uploadVideo(
  file: File,
  meta: { title: string; cook: string; language: string },
  onProgress: (fraction: number) => void,
): Promise<string> {
  const job = await call<CreateJobResponse>("POST", "/jobs", { filename: file.name, ...meta });
  const form = new FormData();
  Object.entries(job.upload.fields).forEach(([k, v]) => form.append(k, v));
  form.append("file", file);

  await new Promise<void>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", job.upload.url);
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    xhr.onload = () => (xhr.status < 300 ? resolve() : reject(new Error(`Upload failed (${xhr.status})`)));
    xhr.onerror = () => reject(new Error("Upload failed. Check your connection and try again."));
    xhr.send(form);
  });
  return job.jobId;
}
