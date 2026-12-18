import { useState } from "react";
import RecipeView from "../components/RecipeView";
import type { Cue, Job, Recipe } from "../types";

/**
 * Hand-written sample data for building the UI without the backend.
 * Not model output: the real app always shows what the pipeline produced.
 */
const img = (t: number) => `/demo/t${t}.jpg`;

function cue(c: Omit<Cue, "needs_dadi" | "look_window_s">): Cue {
  const r = c.resolution;
  return {
    ...c,
    look_window_s: [c.t_s - 10, c.t_s + 15],
    needs_dadi: !r || r.confidence === "low" || !!r.ask_dadi_question,
  };
}

const SAMPLE: Recipe = {
  dish_name: "Gajar ka Halwa",
  dish_name_original: "गाजर का हलवा",
  summary: "Slow-cooked grated carrots in milk and ghee, sweetened and finished with nuts. Patience is the main ingredient.",
  servings_estimate: "4–5",
  total_time_estimate: "about 1 hour",
  duration: 380,
  stats: { steps: 5, cues: 4, resolved: 3, ask_dadi: 1 },
  ingredients: [
    { id: "i1", name: "Red carrots", name_original: "गाजर", first_mentioned_s: 8, quantity_said: "1 kilo", quantity_is_clear: true },
    { id: "i2", name: "Full-cream milk", name_original: "दूध", first_mentioned_s: 180, quantity_said: "1 litre", quantity_is_clear: true },
    { id: "i3", name: "Ghee", name_original: "घी", first_mentioned_s: 95, quantity_said: "थोड़ा सा", quantity_is_clear: false, resolved_quantity: "About 2 tbsp", resolved_by_cue: "c1" },
    { id: "i4", name: "Sugar", name_original: "चीनी", first_mentioned_s: 250, quantity_said: "अंदाज़ से", quantity_is_clear: false },
    { id: "i5", name: "Khoya", name_original: "मावा", first_mentioned_s: 285, quantity_said: "200 gram", quantity_is_clear: true },
    { id: "i6", name: "Almonds & cashews", name_original: "मेवे", first_mentioned_s: 145 },
  ],
  steps: [
    { id: "s1", start_s: 0, end_s: 60, title: "Peel and grate", instruction: "Wash, peel and grate the carrots finely. Red winter carrots give the best colour.", quote_original: "लाल वाली गाजर लेना, रंग अच्छा आता है", cue_ids: [], thumbUrl: img(50) },
    { id: "s2", start_s: 90, end_s: 175, title: "Sauté in ghee", instruction: "Heat ghee in a heavy kadhai, add the carrots and stir on medium heat until they soften.", quote_original: "थोड़ा सा घी डाल दो", cue_ids: ["c1", "c2"], thumbUrl: img(100) },
    { id: "s3", start_s: 175, end_s: 245, title: "Cook in milk", instruction: "Pour in the milk and keep cooking, stirring often, until almost all the milk is absorbed.", quote_original: "जब तक दूध सूख न जाए", cue_ids: ["c3"], thumbUrl: img(235) },
    { id: "s4", start_s: 245, end_s: 300, title: "Sweeten and add khoya", instruction: "Add sugar, then the crumbled khoya. Keep stirring as the sugar melts and the halwa thickens again.", cue_ids: ["c4"], thumbUrl: img(290) },
    { id: "s5", start_s: 300, end_s: 380, title: "Finish with nuts", instruction: "Stir in the crushed nuts and cook until the ghee starts to separate at the edges.", quote_original: "जब घी छोड़ने लगे", cue_ids: [], thumbUrl: img(340) },
  ],
  cues: [
    cue({
      id: "c1", step_id: "s2", t_s: 96, kind: "quantity", ingredient_id: "i3",
      quote_original: "थोड़ा सा घी डाल दो", quote_translation: "add a little ghee",
      question: "How much ghee is 'thoda sa'?",
      resolution: {
        answer: "About 2 tbsp ghee", confidence: "medium", evidence_t: [100],
        detail: "Enough to coat the bottom of the kadhai with a thin shiny layer before the carrots go in.",
        reasoning: "The pour lasts about two seconds from a small steel katori; the ghee covers roughly the base of a 24 cm kadhai.",
        ask_dadi_question: "", evidence: [{ t: 100, key: "", url: img(100) }],
      },
    }),
    cue({
      id: "c2", step_id: "s2", t_s: 150, kind: "doneness",
      quote_original: "जब तक रंग न बदल जाए", quote_translation: "until the colour changes",
      question: "What colour should the carrots turn?",
      resolution: {
        answer: "Deeper red-orange and glossy, about 8–10 min", confidence: "high", evidence_t: [100, 190],
        detail: "Raw carrots look bright and dry. Stop when they look darker, wet with ghee, and have shrunk a little.",
        reasoning: "Compared the carrots at 1:40 (bright orange, fluffy) with 3:10 (darker, glossy, reduced volume).",
        ask_dadi_question: "", evidence: [{ t: 100, key: "", url: img(100) }, { t: 190, key: "", url: img(190) }],
      },
    }),
    cue({
      id: "c3", step_id: "s3", t_s: 230, kind: "consistency",
      quote_original: "जब तक दूध सूख न जाए", quote_translation: "until the milk dries up",
      question: "How dry is 'dried up'?",
      resolution: {
        answer: "No liquid pooling when you drag the spoon", confidence: "medium", evidence_t: [235],
        detail: "Pull the spatula through the middle: the path should stay open and no milk should flow back in.",
        reasoning: "At 3:55 the mixture is creamy but the spatula trail holds; there is no visible liquid around the edges.",
        ask_dadi_question: "", evidence: [{ t: 235, key: "", url: img(235) }],
      },
    }),
    cue({
      id: "c4", step_id: "s4", t_s: 252, kind: "quantity", ingredient_id: "i4",
      quote_original: "चीनी अंदाज़ से डालो", quote_translation: "add sugar by feel",
      question: "How much sugar for 1 kg carrots?",
      resolution: {
        answer: "", confidence: "low", evidence_t: [250],
        detail: "", reasoning: "The sugar is poured from a container that stays out of frame, so the amount cannot be seen.",
        ask_dadi_question: "How much sugar do you add for 1 kg of carrots, in katoris or cups?",
        evidence: [{ t: 250, key: "", url: img(235) }],
      },
    }),
  ],
};

export default function DemoPage() {
  const [recipe, setRecipe] = useState(SAMPLE);
  const job: Job = { jobId: "demo", status: "READY", createdAt: 0, videoUrl: "/demo/video.mp4", recipe };

  async function answer(cueId: string, value: string) {
    setRecipe((r) => {
      const cues = r.cues.map((c) =>
        c.id === cueId ? { ...c, needs_dadi: false, dadi_answer: { answer: value, by: "Dadi", at: Date.now() / 1000 } } : c,
      );
      const ask = cues.filter((c) => c.needs_dadi).length;
      return { ...r, cues, stats: { ...r.stats, ask_dadi: ask, resolved: cues.length - ask } };
    });
  }

  return (
    <>
      <div className="bg-haldi-soft text-haldi text-sm text-center py-2 px-4">
        Sample data for building the interface. Upload a video on the home page for a real result.
      </div>
      <RecipeView job={job} recipe={recipe} answer={answer} />
    </>
  );
}
