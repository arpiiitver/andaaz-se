"""Step 1 of understanding: transcript -> steps, ingredients and the vague cues worth resolving."""

from __future__ import annotations

from . import config
from .llm import converse_json
from .transcript import format_segments

CUE_KINDS = ["quantity", "doneness", "heat", "time", "technique", "consistency"]

SCHEMA = {
    "type": "object",
    "required": ["dish_name", "summary", "ingredients", "steps", "cues"],
    "properties": {
        "dish_name": {"type": "string", "description": "English name, e.g. 'Gajar ka Halwa (carrot pudding)'"},
        "dish_name_original": {"type": "string", "description": "Name as the cook says it, in her script"},
        "summary": {"type": "string", "description": "One warm sentence a first-timer would read first"},
        "servings_estimate": {"type": "string"},
        "total_time_estimate": {"type": "string"},
        "ingredients": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["id", "name", "first_mentioned_s"],
                "properties": {
                    "id": {"type": "string", "description": "i1, i2, ..."},
                    "name": {"type": "string", "description": "English name"},
                    "name_original": {"type": "string"},
                    "first_mentioned_s": {"type": "number"},
                    "quantity_said": {"type": "string",
                                      "description": "Exact words she used for the amount, or empty if none"},
                    "quantity_is_clear": {"type": "boolean",
                                          "description": "True only if she gave a usable measure (e.g. '1 kg')"},
                },
            },
        },
        "steps": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["id", "start_s", "end_s", "title", "instruction"],
                "properties": {
                    "id": {"type": "string", "description": "s1, s2, ..."},
                    "start_s": {"type": "number"},
                    "end_s": {"type": "number"},
                    "title": {"type": "string", "description": "2-5 words"},
                    "instruction": {"type": "string",
                                    "description": "Clear English instruction for a first-timer. Keep her tips."},
                    "quote_original": {"type": "string", "description": "Her most telling words for this step"},
                },
            },
        },
        "cues": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["id", "step_id", "t_s", "quote_original", "quote_translation", "kind", "question"],
                "properties": {
                    "id": {"type": "string", "description": "c1, c2, ..."},
                    "step_id": {"type": "string"},
                    "t_s": {"type": "number", "description": "When she says it, in seconds"},
                    "quote_original": {"type": "string", "description": "Her exact words"},
                    "quote_translation": {"type": "string"},
                    "kind": {"type": "string", "enum": CUE_KINDS},
                    "question": {"type": "string",
                                 "description": "What a first-timer must know, e.g. 'How much ghee is thoda sa?'"},
                    "ingredient_id": {"type": "string", "description": "For quantity cues, the ingredient id"},
                    "look_window_s": {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2,
                                      "description": "[start, end] seconds where the video likely shows the answer"},
                },
            },
        },
    },
}

SYSTEM = """You turn a home cook's spoken commentary into a recipe a first-time cook can follow.
The transcript comes from speech recognition on Hindi/Hinglish speech, so expect misheard words; use cooking
context to correct them silently. Times are in [mm:ss-mm:ss].

Your most important job is finding VAGUE CUES: places where an experienced cook relies on feel instead of a
measure, and a beginner would get stuck. Examples: "thoda sa", "andaaz se", "swaad anusaar", "jab tak rang na
badal jaye", "halki aanch", "itna", "aise", "gaadha hone tak", "jab ghee chhodne lage".
Rules:
- A cue must be something the VIDEO could help answer (an amount poured, a colour, a texture, a flame).
- Prefer cues that change the result. Skip trivial ones (e.g. "thoda sa chalao").
- At most {max_cues} cues, most important first.
- look_window_s should cover the moment the action is visible, usually a few seconds before and after she
  speaks; widen it for "until" cues (the end state is shown later).
- Never invent quantities here. Steps should be in cooking order and together cover the whole video."""


def structure_recipe(segments: list[dict], duration_s: float) -> dict:
    user = (f"Video length: {duration_s:.0f} seconds.\n\nTranscript:\n{format_segments(segments)}\n\n"
            "Call save_recipe with the structured recipe.")
    out = converse_json(
        system=SYSTEM.format(max_cues=config.MAX_CUES),
        user=user,
        tool_name="save_recipe",
        tool_description="Save the structured recipe extracted from the transcript.",
        schema=SCHEMA,
        max_tokens=config.STRUCTURE_MAX_TOKENS,
    )
    return _clean(out, duration_s)


def _clean(out: dict, duration_s: float) -> dict:
    clamp = lambda t: max(0.0, min(float(t), duration_s))  # noqa: E731
    step_ids = set()
    for k, s in enumerate(out.get("steps", []), 1):
        s["id"] = s.get("id") or f"s{k}"
        s["start_s"], s["end_s"] = clamp(s["start_s"]), clamp(s["end_s"])
        step_ids.add(s["id"])
    cues = []
    for k, c in enumerate(out.get("cues", [])[: config.MAX_CUES], 1):
        c["id"] = f"c{k}"
        c["t_s"] = clamp(c["t_s"])
        if c.get("kind") not in CUE_KINDS:
            c["kind"] = "technique"
        win = c.get("look_window_s") or [c["t_s"] - 10, c["t_s"] + 15]
        c["look_window_s"] = [clamp(min(win)), clamp(max(win))]
        if c.get("step_id") not in step_ids and out.get("steps"):
            c["step_id"] = min(out["steps"], key=lambda s: abs((s["start_s"] + s["end_s"]) / 2 - c["t_s"]))["id"]
        cues.append(c)
    out["cues"] = cues
    return out
