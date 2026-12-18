import { useEffect, useState } from "react";
import { clock } from "../format";
import type { Cue, Recipe } from "../types";
import { KIND_LABEL, Quote } from "./CueCard";

interface Props {
  recipe: Recipe;
  cues: Record<string, Cue>;
  onClose: () => void;
}

export default function CookMode({ recipe, cues, onClose }: Props) {
  const [i, setI] = useState(0);
  const step = recipe.steps[i];
  const last = recipe.steps.length - 1;
  const stepCues = step.cue_ids.map((id) => cues[id]).filter(Boolean);
  const photo = stepCues.flatMap((c) => c.resolution?.evidence ?? []).find((e) => e.url)?.url ?? step.thumbUrl;

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "ArrowRight") setI((n) => Math.min(n + 1, last));
      if (e.key === "ArrowLeft") setI((n) => Math.max(n - 1, 0));
    };
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [last, onClose]);

  return (
    <div className="fixed inset-0 z-50 bg-cream flex flex-col" role="dialog" aria-modal="true" aria-label="Cook mode">
      <div className="h-1 bg-line">
        <div className="h-full bg-carrot transition-[width] duration-300" style={{ width: `${((i + 1) / (last + 1)) * 100}%` }} />
      </div>
      <div className="flex items-center justify-between px-5 sm:px-8 h-16">
        <span className="text-sm text-muted tabular">
          Step {i + 1} of {last + 1} · {recipe.dish_name}
        </span>
        <div className="flex items-center gap-3">
          <Timer key={i} />
          <button onClick={onClose} className="h-9 px-3 rounded-lg border border-line text-sm hover:bg-paper">
            Exit
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-5xl px-5 sm:px-8 py-6 grid lg:grid-cols-[1.3fr_1fr] gap-8 lg:gap-12 items-start">
          <div>
            <h2 className="font-display text-4xl sm:text-5xl font-[650] tracking-tight leading-[1.05]">{step.title}</h2>
            <p className="mt-5 text-2xl leading-relaxed text-pretty">{step.instruction}</p>
            {stepCues.length > 0 && (
              <ul className="mt-8 space-y-4">
                {stepCues.map((c) => (
                  <li key={c.id} className="rounded-xl bg-paper border border-line p-4">
                    <p className="text-xs uppercase tracking-wider text-muted font-medium">{KIND_LABEL[c.kind]}</p>
                    <p className="mt-1 text-muted">
                      <Quote text={c.quote_original} />
                    </p>
                    <p className="font-display text-2xl font-[650] mt-1">
                      {c.dadi_answer?.answer ||
                        (c.needs_dadi ? (
                          <span className="text-haldi">Ask her: {c.resolution?.ask_dadi_question || c.question}</span>
                        ) : (
                          c.resolution?.answer
                        ))}
                    </p>
                    {!c.dadi_answer && !c.needs_dadi && c.resolution?.detail && (
                      <p className="mt-1 text-lg text-ink/80">{c.resolution.detail}</p>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>
          {photo && (
            <figure>
              <img src={photo} alt="What it should look like" className="w-full rounded-2xl border border-line shadow-card" />
              <figcaption className="text-sm text-muted mt-2">What it looked like in her video</figcaption>
            </figure>
          )}
        </div>
      </div>

      <div className="border-t border-line px-5 sm:px-8 py-4 flex justify-between gap-4">
        <button
          onClick={() => setI((n) => Math.max(n - 1, 0))}
          disabled={i === 0}
          className="h-14 px-6 rounded-xl border border-line text-lg disabled:opacity-30"
        >
          ← Back
        </button>
        {i < last ? (
          <button
            onClick={() => setI((n) => n + 1)}
            className="h-14 px-8 rounded-xl bg-carrot text-white text-lg font-medium hover:bg-carrot-deep transition-colors"
          >
            Next step →
          </button>
        ) : (
          <button onClick={onClose} className="h-14 px-8 rounded-xl bg-leaf text-white text-lg font-medium">
            Done. Enjoy!
          </button>
        )}
      </div>
    </div>
  );
}

function Timer() {
  const [left, setLeft] = useState(0);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    if (!running) return;
    const id = setInterval(() => {
      setLeft((s) => {
        if (s <= 1) {
          setRunning(false);
          navigator.vibrate?.([300, 150, 300]);
          return 0;
        }
        return s - 1;
      });
    }, 1000);
    return () => clearInterval(id);
  }, [running]);

  return (
    <div className="flex items-center gap-1 text-sm">
      <span className={`tabular w-14 text-right font-medium ${running ? "text-carrot-deep" : left ? "" : "text-muted"}`}>
        {clock(left)}
      </span>
      <button onClick={() => setLeft((s) => s + 60)} className="h-9 px-2 rounded-lg border border-line hover:bg-paper">
        +1m
      </button>
      <button onClick={() => setLeft((s) => s + 300)} className="h-9 px-2 rounded-lg border border-line hover:bg-paper">
        +5m
      </button>
      <button
        onClick={() => setRunning((r) => !r)}
        disabled={!left}
        className="h-9 px-3 rounded-lg bg-ink text-white disabled:opacity-30"
      >
        {running ? "Pause" : "Start"}
      </button>
    </div>
  );
}
