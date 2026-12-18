import { useState } from "react";
import { clock, isHindi } from "../format";
import type { Confidence, Cue, CueKind } from "../types";

export const KIND_LABEL: Record<CueKind, string> = {
  quantity: "How much",
  doneness: "When is it ready",
  heat: "How hot",
  time: "How long",
  technique: "How to do it",
  consistency: "How thick",
};

export function Quote({ text, className = "" }: { text: string; className?: string }) {
  return (
    <span className={`${isHindi(text) ? "font-hindi text-[1.05em]" : "italic"} ${className}`}>"{text}"</span>
  );
}

export function ConfidenceMeter({ level }: { level: Confidence }) {
  const n = level === "high" ? 3 : level === "medium" ? 2 : 1;
  const color = level === "high" ? "bg-leaf" : level === "medium" ? "bg-carrot" : "bg-haldi";
  return (
    <span className="inline-flex items-center gap-1.5 text-xs text-muted" title={`${level} confidence`}>
      <span className="flex gap-0.5">
        {[0, 1, 2].map((i) => (
          <span key={i} className={`size-1.5 rounded-full ${i < n ? color : "bg-line"}`} />
        ))}
      </span>
      {level}
    </span>
  );
}

interface Props {
  cue: Cue;
  onSeek: (t: number) => void;
  onAnswer: (cueId: string, answer: string) => Promise<void>;
}

export default function CueCard({ cue, onSeek, onAnswer }: Props) {
  const r = cue.resolution;
  const state = cue.dadi_answer ? "dadi" : cue.needs_dadi ? "ask" : "decoded";
  const accent = { decoded: "border-l-carrot", ask: "border-l-haldi", dadi: "border-l-leaf" }[state];

  return (
    <div className={`rounded-xl bg-white border border-line border-l-4 ${accent} p-4`}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] uppercase tracking-wider text-muted font-medium">{KIND_LABEL[cue.kind]}</p>
          <p className="mt-1 leading-snug">
            <Quote text={cue.quote_original} className="text-ink" />
            {cue.quote_translation && !sameText(cue.quote_original, cue.quote_translation) && (
              <span className="text-muted text-sm"> · {cue.quote_translation}</span>
            )}
          </p>
        </div>
        <button
          onClick={() => onSeek(cue.t_s)}
          className="shrink-0 text-xs tabular rounded-full border border-line px-2 py-1 hover:border-carrot hover:text-carrot-deep transition-colors"
          title="Play this moment"
        >
          ▶ {clock(cue.t_s)}
        </button>
      </div>

      {state === "decoded" && r && (
        <>
          <div className="mt-3 flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <span className="text-carrot text-lg leading-none">→</span>
            <span className="font-display text-xl font-[650] leading-tight">{r.answer}</span>
            <ConfidenceMeter level={r.confidence} />
          </div>
          {r.detail && <p className="mt-2 text-[15px] text-ink/85 text-pretty">{r.detail}</p>}
          <Evidence cue={cue} onSeek={onSeek} />
        </>
      )}

      {state === "dadi" && (
        <div className="mt-3">
          <p className="text-sm text-leaf font-medium">{cue.dadi_answer!.by || "She"} says</p>
          <p className="font-display text-xl font-[650] leading-tight mt-0.5">{cue.dadi_answer!.answer}</p>
          {r?.answer && <p className="text-sm text-muted mt-1">The video suggested: {r.answer}</p>}
        </div>
      )}

      {state === "ask" && <AskForm cue={cue} onAnswer={onAnswer} onSeek={onSeek} />}
    </div>
  );
}

function sameText(a: string, b: string) {
  return a.trim().toLowerCase() === b.trim().toLowerCase();
}

function Evidence({ cue, onSeek }: { cue: Cue; onSeek: (t: number) => void }) {
  const [open, setOpen] = useState(false);
  const r = cue.resolution!;
  const shots = r.evidence.filter((e) => e.url);
  return (
    <div className="mt-3">
      {shots.length > 0 && (
        <div className="flex gap-2 overflow-x-auto pb-1">
          {shots.map((e) => (
            <button
              key={e.key}
              onClick={() => onSeek(e.t)}
              className="relative shrink-0 rounded-lg overflow-hidden border border-line hover:border-carrot transition-colors"
              title={`See this at ${clock(e.t)}`}
            >
              <img src={e.url} alt={`Frame at ${clock(e.t)}`} className="h-24 w-auto object-cover" loading="lazy" />
              <span className="absolute bottom-1 left-1 rounded bg-ink/75 text-white text-[10px] px-1.5 py-0.5 tabular">
                {clock(e.t)}
              </span>
            </button>
          ))}
        </div>
      )}
      {r.reasoning && (
        <button
          onClick={() => setOpen((o) => !o)}
          className="mt-2 text-xs text-muted hover:text-ink transition-colors"
          aria-expanded={open}
        >
          {open ? "▾" : "▸"} How we know
        </button>
      )}
      {open && <p className="mt-1 text-sm text-muted text-pretty">{r.reasoning}</p>}
    </div>
  );
}

function AskForm({ cue, onAnswer, onSeek }: Props) {
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const r = cue.resolution;
  const question = r?.ask_dadi_question || cue.question;

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!value.trim()) return;
    setBusy(true);
    setError("");
    try {
      await onAnswer(cue.id, value.trim());
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-3 rounded-lg bg-haldi-soft p-3">
      <p className="text-sm font-medium text-haldi">The video doesn't show this clearly. Ask her:</p>
      <p className="mt-1 font-medium">{question}</p>
      {r?.answer && <p className="text-sm text-muted mt-1">Best guess from the video: {r.answer}</p>}
      {r?.evidence?.[0]?.url && (
        <button onClick={() => onSeek(r.evidence[0].t)} className="mt-1 text-xs text-muted underline">
          see what the camera caught
        </button>
      )}
      <form onSubmit={save} className="mt-3 flex gap-2">
        <input
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder="Her answer, e.g. 2 big spoons"
          maxLength={300}
          className="flex-1 min-w-0 h-10 rounded-lg border border-line bg-white px-3 text-sm focus:border-haldi focus:outline-none"
        />
        <button
          disabled={busy || !value.trim()}
          className="h-10 px-4 rounded-lg bg-ink text-white text-sm font-medium disabled:opacity-40 transition-opacity"
        >
          {busy ? "Saving…" : "Save"}
        </button>
      </form>
      {error && <p className="text-sm text-red-700 mt-2">{error}</p>}
    </div>
  );
}
