import { useMemo, useRef, useState } from "react";
import { answerCue } from "../api";
import { clock, isHindi, minutes } from "../format";
import type { Cue, Ingredient, Job, Recipe, Step } from "../types";
import CookMode from "./CookMode";
import CueCard, { Quote } from "./CueCard";

interface Props {
  job: Job;
  recipe: Recipe;
  onChanged?: () => void;
  /** Override saving an answer (the demo page keeps answers locally). */
  answer?: (cueId: string, answer: string) => Promise<void>;
}

export default function RecipeView({ job, recipe, onChanged, answer }: Props) {
  const video = useRef<HTMLVideoElement>(null);
  const [cooking, setCooking] = useState(false);
  const cues = useMemo(() => Object.fromEntries(recipe.cues.map((c) => [c.id, c])), [recipe.cues]);
  const pending = recipe.cues.filter((c) => c.needs_dadi && !c.dadi_answer);

  function seek(t: number) {
    const v = video.current;
    if (!v) return;
    v.currentTime = Math.max(0, t - 1);
    v.play().catch(() => {});
    if (window.innerWidth < 1024) v.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  async function saveAnswer(cueId: string, value: string) {
    if (answer) return answer(cueId, value);
    await answerCue(job.jobId, cueId, value);
    onChanged?.();
  }

  return (
    <div className="mx-auto max-w-7xl px-5 py-8 lg:py-10 grid grid-cols-[minmax(0,1fr)] lg:grid-cols-[minmax(0,0.95fr)_minmax(0,1.25fr)] gap-8 lg:gap-12 items-start">
      <aside className="min-w-0 lg:sticky lg:top-6 space-y-5">
        {job.videoUrl ? (
          <video
            ref={video}
            src={job.videoUrl}
            controls
            playsInline
            preload="metadata"
            poster={recipe.steps.find((s) => s.thumbUrl)?.thumbUrl}
            className="w-full rounded-2xl bg-ink aspect-video shadow-card scroll-mt-4"
          />
        ) : (
          <div className="w-full rounded-2xl bg-ink/90 aspect-video grid place-items-center text-white/60 text-sm">
            Video unavailable
          </div>
        )}
        <AskDadiPanel job={job} recipe={recipe} pending={pending} onSeek={seek} />
      </aside>

      <article className="min-w-0">
        <header>
          <p className="text-sm text-muted">Recipe decoded from a {minutes(recipe.duration)} video</p>
          <h1 className="font-display text-4xl sm:text-5xl font-[650] tracking-tight leading-[1.05] mt-1 text-balance">
            {recipe.dish_name}
          </h1>
          {recipe.dish_name_original && recipe.dish_name_original !== recipe.dish_name && (
            <p className={`mt-1 text-xl text-carrot ${isHindi(recipe.dish_name_original) ? "font-hindi" : ""}`}>
              {recipe.dish_name_original}
            </p>
          )}
          <p className="mt-4 text-lg text-ink/80 text-pretty">{recipe.summary}</p>

          <div className="mt-5 flex flex-wrap items-center gap-2 text-sm">
            <Chip>{recipe.steps.length} steps</Chip>
            {recipe.total_time_estimate && <Chip>{recipe.total_time_estimate}</Chip>}
            {recipe.servings_estimate && <Chip>Serves {recipe.servings_estimate}</Chip>}
            <Chip tone="leaf">{recipe.stats.resolved} andaaz decoded</Chip>
            {pending.length > 0 && <Chip tone="haldi">{pending.length} to ask her</Chip>}
          </div>
          <button
            onClick={() => setCooking(true)}
            className="mt-6 h-12 px-6 rounded-xl bg-carrot text-white font-medium hover:bg-carrot-deep transition-colors"
          >
            Start cooking
          </button>
        </header>

        <Ingredients items={recipe.ingredients} cues={cues} onSeek={seek} />

        <section className="mt-12">
          <h2 className="font-display text-2xl font-[650] mb-5">Method</h2>
          <ol className="space-y-8">
            {recipe.steps.map((s, i) => (
              <StepBlock
                key={s.id}
                step={s}
                index={i}
                cues={s.cue_ids.map((id) => cues[id]).filter(Boolean)}
                onSeek={seek}
                onAnswer={saveAnswer}
              />
            ))}
          </ol>
        </section>
      </article>

      {cooking && <CookMode recipe={recipe} cues={cues} onClose={() => setCooking(false)} />}
    </div>
  );
}

function Chip({ children, tone }: { children: React.ReactNode; tone?: "leaf" | "haldi" }) {
  const cls =
    tone === "leaf"
      ? "bg-leaf-soft text-leaf"
      : tone === "haldi"
        ? "bg-haldi-soft text-haldi"
        : "bg-paper border border-line text-ink/80";
  return <span className={`rounded-full px-3 py-1 ${cls}`}>{children}</span>;
}

function Ingredients({
  items,
  cues,
  onSeek,
}: {
  items: Ingredient[];
  cues: Record<string, Cue>;
  onSeek: (t: number) => void;
}) {
  if (!items.length) return null;
  return (
    <section className="mt-12">
      <h2 className="font-display text-2xl font-[650] mb-4">Ingredients</h2>
      <ul className="rounded-2xl bg-paper border border-line divide-y divide-line">
        {items.map((ing) => {
          const cue = ing.resolved_by_cue ? cues[ing.resolved_by_cue] : undefined;
          const vague = ing.quantity_said && !ing.quantity_is_clear;
          return (
            <li key={ing.id} className="flex items-baseline justify-between gap-4 px-5 py-3">
              <span>
                <span className="font-medium">{ing.name}</span>
                {ing.name_original && ing.name_original.toLowerCase() !== ing.name.toLowerCase() && (
                  <span className={`text-muted ml-2 ${isHindi(ing.name_original) ? "font-hindi" : "text-sm"}`}>
                    {ing.name_original}
                  </span>
                )}
              </span>
              <span className="text-right text-sm">
                {ing.resolved_quantity ? (
                  <button onClick={() => cue && onSeek(cue.t_s)} className="group text-right">
                    {vague && <s className="text-muted mr-2 decoration-carrot/60">{ing.quantity_said}</s>}
                    <span className="font-medium text-carrot-deep group-hover:underline">{ing.resolved_quantity}</span>
                  </button>
                ) : ing.quantity_is_clear ? (
                  <span className="font-medium">{ing.quantity_said}</span>
                ) : ing.quantity_said ? (
                  <span className="text-haldi">{ing.quantity_said} · ask her</span>
                ) : (
                  <span className="text-muted">as needed</span>
                )}
              </span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function StepBlock({
  step,
  index,
  cues,
  onSeek,
  onAnswer,
}: {
  step: Step;
  index: number;
  cues: Cue[];
  onSeek: (t: number) => void;
  onAnswer: (cueId: string, answer: string) => Promise<void>;
}) {
  return (
    <li className="grid grid-cols-[2.25rem_minmax(0,1fr)] gap-x-4">
      <span className="font-display text-2xl font-[650] text-carrot leading-none pt-1">{index + 1}</span>
      <div>
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <h3 className="font-display text-xl font-[650] leading-snug">{step.title}</h3>
            <button
              onClick={() => onSeek(step.start_s)}
              className="text-xs text-muted tabular hover:text-carrot-deep transition-colors"
            >
              ▶ {clock(step.start_s)} – {clock(step.end_s)}
            </button>
          </div>
          {step.thumbUrl && (
            <button onClick={() => onSeek(step.start_s)} className="shrink-0">
              <img
                src={step.thumbUrl}
                alt=""
                className="h-16 w-28 rounded-lg object-cover border border-line"
                loading="lazy"
              />
            </button>
          )}
        </div>
        <p className="mt-2 text-[16px] leading-relaxed text-pretty">{step.instruction}</p>
        {step.quote_original && (
          <p className="mt-2 text-muted text-sm">
            <Quote text={step.quote_original} />
          </p>
        )}
        {cues.length > 0 && (
          <div className="mt-4 space-y-3">
            {cues.map((c) => (
              <CueCard key={c.id} cue={c} onSeek={onSeek} onAnswer={onAnswer} />
            ))}
          </div>
        )}
      </div>
    </li>
  );
}

function AskDadiPanel({
  job,
  recipe,
  pending,
  onSeek,
}: {
  job: Job;
  recipe: Recipe;
  pending: Cue[];
  onSeek: (t: number) => void;
}) {
  if (!pending.length) {
    return recipe.stats.cues > 0 ? (
      <div className="rounded-2xl bg-leaf-soft p-5 text-sm text-leaf">
        Every vague moment in this video is decoded. Nothing left to ask.
      </div>
    ) : null;
  }
  const text =
    `Namaste! I'm learning your ${recipe.dish_name} from the video. A few things I couldn't tell:\n\n` +
    pending.map((c, i) => `${i + 1}. ${c.resolution?.ask_dadi_question || c.question}`).join("\n") +
    `\n\nYou can also answer here: ${window.location.origin}/jobs/${job.jobId}`;

  return (
    <div className="rounded-2xl bg-paper border border-line p-5">
      <h2 className="font-display text-lg font-[650]">Ask her</h2>
      <p className="text-sm text-muted mt-0.5">The camera couldn't settle these. Better to ask than to guess.</p>
      <ul className="mt-3 space-y-2">
        {pending.map((c) => (
          <li key={c.id} className="flex gap-3 text-sm">
            <button onClick={() => onSeek(c.t_s)} className="shrink-0 text-xs tabular text-muted hover:text-carrot-deep pt-0.5">
              {clock(c.t_s)}
            </button>
            <span>{c.resolution?.ask_dadi_question || c.question}</span>
          </li>
        ))}
      </ul>
      <a
        href={`https://wa.me/?text=${encodeURIComponent(text)}`}
        target="_blank"
        rel="noreferrer"
        className="mt-4 inline-flex items-center gap-2 h-10 px-4 rounded-lg bg-leaf text-white text-sm font-medium hover:opacity-90 transition-opacity"
      >
        Send these on WhatsApp
      </a>
    </div>
  );
}
