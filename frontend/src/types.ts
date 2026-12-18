export type JobStatus =
  | "UPLOADING"
  | "PREPARING"
  | "TRANSCRIBING"
  | "UNDERSTANDING"
  | "RESOLVING"
  | "READY"
  | "FAILED";

export type Confidence = "high" | "medium" | "low";
export type CueKind = "quantity" | "doneness" | "heat" | "time" | "technique" | "consistency";

export interface Evidence {
  t: number;
  key: string;
  url?: string;
}

export interface Resolution {
  answer: string;
  detail: string;
  confidence: Confidence;
  evidence_t: number[];
  reasoning: string;
  ask_dadi_question: string;
  evidence: Evidence[];
  looks_used?: number;
  seconds?: number;
  error?: string;
}

export interface Cue {
  id: string;
  step_id: string;
  t_s: number;
  quote_original: string;
  quote_translation: string;
  kind: CueKind;
  question: string;
  ingredient_id?: string;
  look_window_s: [number, number];
  resolution: Resolution | null;
  needs_dadi: boolean;
  dadi_answer?: { answer: string; by?: string; at: number };
}

export interface Ingredient {
  id: string;
  name: string;
  name_original?: string;
  first_mentioned_s: number;
  quantity_said?: string;
  quantity_is_clear?: boolean;
  resolved_quantity?: string | null;
  resolved_by_cue?: string | null;
}

export interface Step {
  id: string;
  start_s: number;
  end_s: number;
  title: string;
  instruction: string;
  quote_original?: string;
  cue_ids: string[];
  thumb?: string;
  thumbUrl?: string;
}

export interface Stats {
  steps: number;
  cues: number;
  resolved: number;
  ask_dadi: number;
}

export interface Recipe {
  dish_name: string;
  dish_name_original?: string;
  summary: string;
  servings_estimate?: string;
  total_time_estimate?: string;
  duration: number;
  ingredients: Ingredient[];
  steps: Step[];
  cues: Cue[];
  stats: Stats;
}

export interface Job {
  jobId: string;
  status: JobStatus;
  stage?: string;
  title?: string;
  createdAt: number;
  updatedAt?: number;
  duration?: number;
  cueCount?: number;
  resolvedCount?: number;
  stats?: Stats;
  error?: string;
  language?: string;
  videoUrl?: string;
  recipe?: Recipe;
}
