import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { listJobs, uploadVideo } from "../api";
import { ago, minutes } from "../format";
import type { Job } from "../types";

const MAX_BYTES = 1024 * 1024 * 1024;

export default function Home() {
  return (
    <div className="mx-auto max-w-6xl px-5">
      <section className="grid grid-cols-[minmax(0,1fr)] lg:grid-cols-[1.1fr_1fr] gap-10 lg:gap-16 items-center py-12 lg:py-20">
        <div>
          <p className="font-hindi text-carrot text-xl mb-3">"बस थोड़ा सा डाल दो…"</p>
          <h1 className="font-display text-4xl sm:text-5xl lg:text-[3.4rem] leading-[1.05] tracking-tight font-[650] text-balance">
            Dadi doesn't measure. Now you don't have to guess.
          </h1>
          <p className="mt-5 text-lg text-muted max-w-xl text-pretty">
            Upload a video of someone cooking and talking. Andaaz Se turns every <em>"thoda sa"</em> and{" "}
            <em>"jab tak rang na badle"</em> into steps a first-timer can follow, and shows you the exact frame each
            answer comes from.
          </p>
          <ul className="mt-8 grid sm:grid-cols-3 gap-4 text-sm">
            <Point n="1" title="Listens">
              Hindi commentary, transcribed with timestamps.
            </Point>
            <Point n="2" title="Watches">
              An agent looks at the video for each vague moment.
            </Point>
            <Point n="3" title="Asks when unsure">
              No guessing: unclear bits become questions for her.
            </Point>
          </ul>
        </div>
        <UploadCard />
      </section>
      <RecentRecipes />
    </div>
  );
}

function Point({ n, title, children }: { n: string; title: string; children: React.ReactNode }) {
  return (
    <li className="flex gap-3">
      <span className="shrink-0 size-7 rounded-full bg-carrot-soft text-carrot-deep grid place-items-center font-display font-[650] text-sm">
        {n}
      </span>
      <span>
        <span className="block font-medium">{title}</span>
        <span className="text-muted">{children}</span>
      </span>
    </li>
  );
}

function UploadCard() {
  const navigate = useNavigate();
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [cook, setCook] = useState("");
  const [language, setLanguage] = useState("hi-IN");
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [dragging, setDragging] = useState(false);

  function pick(f: File | undefined) {
    setError("");
    if (!f) return;
    if (!f.type.startsWith("video/")) return setError("That doesn't look like a video file.");
    if (f.size > MAX_BYTES) return setError("Please use a video under 1 GB.");
    setFile(f);
    if (!title) setTitle(f.name.replace(/\.[^.]+$/, "").replace(/[-_]+/g, " ").slice(0, 80));
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    setError("");
    setProgress(0);
    try {
      const jobId = await uploadVideo(file, { title, cook, language }, setProgress);
      navigate(`/jobs/${jobId}`);
    } catch (err) {
      setError((err as Error).message);
      setProgress(null);
    }
  }

  const uploading = progress !== null;

  return (
    <form onSubmit={submit} className="rounded-2xl bg-paper border border-line shadow-card p-6 sm:p-7">
      <h2 className="font-display text-xl font-[650]">Decode a cooking video</h2>
      <p className="text-sm text-muted mt-1">Hindi or English commentary, up to 25 minutes.</p>

      <button
        type="button"
        onClick={() => input.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          pick(e.dataTransfer.files[0]);
        }}
        disabled={uploading}
        className={`mt-5 w-full rounded-xl border-2 border-dashed px-4 py-8 text-center transition-colors ${
          dragging ? "border-carrot bg-carrot-soft" : "border-line hover:border-carrot/60 hover:bg-cream"
        }`}
      >
        {file ? (
          <>
            <span className="block font-medium truncate">{file.name}</span>
            <span className="text-sm text-muted">{(file.size / 1e6).toFixed(0)} MB · click to change</span>
          </>
        ) : (
          <>
            <span className="block font-medium">Drop a video here, or click to choose</span>
            <span className="text-sm text-muted">MP4, MOV, MKV or WebM</span>
          </>
        )}
      </button>
      <input ref={input} type="file" accept="video/*" className="hidden" onChange={(e) => pick(e.target.files?.[0])} />

      <div className="mt-5 grid gap-4">
        <Field label="What's cooking?">
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Gajar ka halwa"
            maxLength={120}
            className={inputCls}
          />
        </Field>
        <div className="grid grid-cols-2 gap-4">
          <Field label="Who's cooking?">
            <input
              value={cook}
              onChange={(e) => setCook(e.target.value)}
              placeholder="Dadi"
              maxLength={60}
              className={inputCls}
            />
          </Field>
          <Field label="She speaks">
            <select value={language} onChange={(e) => setLanguage(e.target.value)} className={inputCls}>
              <option value="hi-IN">Hindi / Hinglish</option>
              <option value="en-IN">English (India)</option>
            </select>
          </Field>
        </div>
      </div>

      {error && <p className="mt-4 text-sm text-red-700">{error}</p>}

      <button
        type="submit"
        disabled={!file || uploading}
        className="mt-6 w-full h-12 rounded-xl bg-carrot text-white font-medium hover:bg-carrot-deep disabled:opacity-40 disabled:cursor-not-allowed transition-colors relative overflow-hidden"
      >
        {uploading && (
          <span
            className="absolute inset-y-0 left-0 bg-carrot-deep transition-[width] duration-200"
            style={{ width: `${(progress ?? 0) * 100}%` }}
          />
        )}
        <span className="relative tabular">
          {uploading ? `Uploading… ${Math.round((progress ?? 0) * 100)}%` : "Decode the andaaz"}
        </span>
      </button>
    </form>
  );
}

const inputCls =
  "w-full h-11 rounded-lg border border-line bg-white px-3 text-[15px] placeholder:text-muted/60 focus:border-carrot focus:outline-none";

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="block text-sm font-medium mb-1.5">{label}</span>
      {children}
    </label>
  );
}

function RecentRecipes() {
  const [jobs, setJobs] = useState<Job[] | null>(null);
  useEffect(() => {
    listJobs()
      .then(setJobs)
      .catch(() => setJobs([]));
  }, []);
  const shown = (jobs ?? []).filter((j) => j.status !== "UPLOADING").slice(0, 9);
  if (!shown.length) return null;
  return (
    <section className="pb-20">
      <h2 className="font-display text-2xl font-[650] mb-5">Recent recipes</h2>
      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {shown.map((j) => (
          <Link
            key={j.jobId}
            to={`/jobs/${j.jobId}`}
            className="rounded-xl bg-paper border border-line p-5 hover:border-carrot/50 hover:shadow-card transition"
          >
            <div className="flex items-center justify-between gap-3">
              <span className="font-medium truncate">{j.title || "Untitled"}</span>
              <StatusPill status={j.status} />
            </div>
            <p className="text-sm text-muted mt-2">
              {[minutes(j.duration) && `${minutes(j.duration)} video`, ago(j.createdAt)].filter(Boolean).join(" · ")}
            </p>
            {j.stats && (
              <p className="text-sm mt-3">
                <span className="text-leaf font-medium">{j.stats.resolved} decoded</span>
                {j.stats.ask_dadi > 0 && <span className="text-haldi"> · {j.stats.ask_dadi} to ask</span>}
              </p>
            )}
          </Link>
        ))}
      </div>
    </section>
  );
}

function StatusPill({ status }: { status: Job["status"] }) {
  if (status === "READY") return <span className="text-xs rounded-full bg-leaf-soft text-leaf px-2 py-0.5">Ready</span>;
  if (status === "FAILED") return <span className="text-xs rounded-full bg-red-50 text-red-700 px-2 py-0.5">Failed</span>;
  return <span className="text-xs rounded-full bg-carrot-soft text-carrot-deep px-2 py-0.5">Working…</span>;
}
