import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getJob } from "../api";
import RecipeView from "../components/RecipeView";
import type { Job, JobStatus } from "../types";

const POLL_MS = 4000;

export default function JobPage() {
  const { jobId = "" } = useParams();
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(() => getJob(jobId).then(setJob), [jobId]);

  useEffect(() => {
    let alive = true;
    let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      try {
        const j = await getJob(jobId);
        if (!alive) return;
        setJob(j);
        setError("");
        if (j.status !== "READY" && j.status !== "FAILED") timer = setTimeout(tick, POLL_MS);
      } catch (e) {
        if (!alive) return;
        setError((e as Error).message);
        timer = setTimeout(tick, POLL_MS * 2);
      }
    };
    tick();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [jobId]);

  if (!job) {
    return (
      <div className="mx-auto max-w-3xl px-5 py-24 text-center text-muted">{error || "Loading…"}</div>
    );
  }
  if (job.status === "READY" && job.recipe) {
    return <RecipeView job={job} recipe={job.recipe} onChanged={load} />;
  }
  return <Progress job={job} />;
}

const STAGES: { status: JobStatus; title: string; detail: string }[] = [
  { status: "UPLOADING", title: "Uploaded", detail: "Your video is safely in Amazon S3." },
  { status: "PREPARING", title: "Getting the video ready", detail: "Pulling out the audio and a frame every second." },
  { status: "TRANSCRIBING", title: "Listening", detail: "Amazon Transcribe writes down what she says, word by word." },
  {
    status: "UNDERSTANDING",
    title: "Understanding the recipe",
    detail: "Finding the steps, and every 'thoda sa' a beginner would get stuck on.",
  },
  { status: "RESOLVING", title: "Watching for the answers", detail: "One agent per vague moment, looking at the video." },
  { status: "READY", title: "Recipe ready", detail: "" },
];

function Progress({ job }: { job: Job }) {
  const failed = job.status === "FAILED";
  const current = STAGES.findIndex((s) => s.status === job.status);

  return (
    <div className="mx-auto max-w-5xl px-5 py-12 grid lg:grid-cols-[1fr_1.1fr] gap-10 items-start">
      <div>
        <p className="text-sm text-muted">{failed ? "Something went wrong" : "Working on it, usually 2 to 4 minutes"}</p>
        <h1 className="font-display text-3xl sm:text-4xl font-[650] tracking-tight mt-1">{job.title || "Your recipe"}</h1>

        {failed ? (
          <div className="mt-8 rounded-xl border border-red-200 bg-red-50 p-5">
            <p className="font-medium text-red-800">We couldn't finish this one.</p>
            <p className="text-sm text-red-800/80 mt-1 break-words">{job.error || "Unknown error."}</p>
            <Link to="/" className="inline-block mt-4 text-sm font-medium text-carrot-deep hover:underline">
              Try another video
            </Link>
          </div>
        ) : (
          <ol className="mt-8 space-y-1">
            {STAGES.slice(0, -1).map((s, i) => {
              const state = i < current ? "done" : i === current ? "active" : "todo";
              return (
                <li key={s.status} className="flex gap-4">
                  <div className="flex flex-col items-center">
                    <span
                      className={`mt-1 size-5 rounded-full grid place-items-center text-[11px] ${
                        state === "done"
                          ? "bg-leaf text-white"
                          : state === "active"
                            ? "bg-carrot pulse-dot"
                            : "border-2 border-line"
                      }`}
                    >
                      {state === "done" && "✓"}
                    </span>
                    {i < STAGES.length - 2 && <span className="w-px flex-1 bg-line my-1 min-h-6" />}
                  </div>
                  <div className="pb-5">
                    <p className={`font-medium ${state === "todo" ? "text-muted" : ""}`}>{s.title}</p>
                    {state === "active" && (
                      <p className="text-sm text-muted mt-0.5">
                        {s.status === "RESOLVING" && job.cueCount
                          ? `${job.resolvedCount ?? 0} of ${job.cueCount} moments decoded. ${s.detail}`
                          : s.detail}
                      </p>
                    )}
                    {s.status === "RESOLVING" && state === "active" && job.cueCount ? (
                      <div className="mt-2 h-1.5 w-56 rounded-full bg-line overflow-hidden">
                        <div
                          className="h-full bg-carrot transition-[width] duration-500"
                          style={{ width: `${((job.resolvedCount ?? 0) / job.cueCount) * 100}%` }}
                        />
                      </div>
                    ) : null}
                  </div>
                </li>
              );
            })}
          </ol>
        )}
      </div>
      {job.videoUrl && (
        <video
          src={job.videoUrl}
          controls
          playsInline
          className="w-full rounded-2xl bg-ink/90 aspect-video shadow-card"
        />
      )}
    </div>
  );
}
