"""Step 2 of understanding: a Strands agent that watches the video to resolve ONE vague cue.

The agent gets tools to look at sampled frames, grab an exact frame, and read the transcript around any
moment. It must finish by calling submit_answer. If the video cannot answer the question it must say so and
raise an "Ask Dadi" question instead of guessing.
"""

from __future__ import annotations

from strands import Agent, tool

from . import config
from .frames import FrameStore
from .transcript import fmt_time, format_segments

SYSTEM = """You are helping a first-time cook follow a home cook's video recipe. You are given ONE vague
instruction she said (for example "thoda sa ghee" or "jab tak rang na badal jaye") and tools to watch the video.

Your job: work out what she actually means, using what the VIDEO shows, and explain it so a beginner can
reproduce it.

How to work:
1. Look at the frames around the moment she speaks. For "until" cues, also look later, where the end state
   is visible, and compare before vs after.
2. For amounts, estimate against things of known size in the frame: a tablespoon/katori/ladle, her hand, the
   kadhai, the packet. Say what you compared against.
3. For doneness/colour/texture, describe what to look for in plain words (colour, gloss, bubbles, how it
   moves, oil separating) and roughly how long it took in her video.
4. Use get_exact_frame to look closely at a key moment, and read_transcript if you need more context.
5. Be honest. If the camera does not show it (off-frame, blocked, too dark, too fast), give your best
   cautious hint, set confidence to "low", and write an ask_dadi_question: the precise question someone
   should ask her.

Rules: never invent precision the evidence does not support ("about 2 tbsp" not "27 ml"). Use at most {looks}
looking actions, then call submit_answer exactly once."""


def _retry_strategy():
    """Default Strands retries, except a used-up daily quota fails fast so we can move to the next model."""
    from strands import ModelRetryStrategy

    from . import gemini

    class SkipDailyQuota(ModelRetryStrategy):
        def is_retryable(self, exception: Exception) -> bool:
            chain = [exception, exception.__cause__, exception.__context__]
            if any(e is not None and gemini.is_daily_quota(e) for e in chain):
                return False
            return super().is_retryable(exception)

    return SkipDailyQuota(max_attempts=5, initial_delay=10, max_delay=60)


def _model(gemini_model: str | None = None):
    if config.LLM_PROVIDER == "gemini":
        from strands.models.gemini import GeminiModel

        from .gemini import api_key

        return GeminiModel(client_args={"api_key": api_key()}, model_id=gemini_model or config.GEMINI_MODEL_ID,
                           params={"temperature": 0, "max_output_tokens": 8000})
    from strands.models import BedrockModel

    return BedrockModel(model_id=config.BEDROCK_MODEL_ID, region_name=config.BEDROCK_REGION,
                        temperature=0, max_tokens=4000)


def resolve_cue(cue: dict, recipe: dict, segments: list[dict], frames: FrameStore) -> dict:
    if config.LLM_PROVIDER != "gemini":
        return _resolve_once(cue, recipe, segments, frames, None)
    from . import gemini

    while True:
        model = gemini.models()[0]
        try:
            return _resolve_once(cue, recipe, segments, frames, model)
        except Exception as exc:
            if gemini.is_quota_error(exc) and gemini.is_daily_quota(exc):
                gemini.mark_exhausted(model)
                continue
            raise


def _resolve_once(
    cue: dict,
    recipe: dict,
    segments: list[dict],
    frames: FrameStore,
    gemini_model: str | None,
) -> dict:
    """Returns {"answer", "detail", "confidence", "evidence_t", "reasoning", "ask_dadi_question"}."""
    looks = {"n": 0, "images": 0}
    result: dict = {}

    def budget_ok() -> str | None:
        looks["n"] += 1
        if looks["n"] > config.MAX_LOOKS_PER_CUE or looks["images"] >= config.MAX_IMAGES_PER_CUE:
            return "Looking budget used up. Call submit_answer now with what you have."
        return None

    def images_left() -> int:
        return config.MAX_IMAGES_PER_CUE - looks["images"]

    def images_result(items: list[tuple[float, bytes]], note: str = "") -> dict:
        content: list[dict] = []
        looks["images"] += len(items)
        if note:
            content.append({"text": note})
        if images_left() <= 0:
            content.append({"text": "That was your last look. Call submit_answer next."})
        for t, data in items:
            content.append({"text": f"Frame at {fmt_time(t)} ({t:.0f}s):"})
            content.append({"image": {"format": "jpeg", "source": {"bytes": data}}})
        return {"status": "success", "content": content}

    @tool
    def look_at_video(start_s: float, end_s: float, count: int = 6) -> dict:
        """See frames sampled evenly from a stretch of the video.

        Args:
            start_s: Start of the stretch, in seconds.
            end_s: End of the stretch, in seconds.
            count: How many frames to see (1-8).
        """
        if msg := budget_ok():
            return {"status": "error", "content": [{"text": msg}]}
        picked = frames.between(start_s, end_s, max(1, min(int(count), 8, images_left())))
        return images_result([(f["t"], frames.image_bytes(f)) for f in picked])

    @tool
    def get_exact_frame(t_s: float) -> dict:
        """See the single frame at one exact moment (to the second), to examine an amount, colour or texture.

        Args:
            t_s: The moment, in seconds.
        """
        if msg := budget_ok():
            return {"status": "error", "content": [{"text": msg}]}
        f = frames.nearest(float(t_s))
        return images_result([(f["t"], frames.image_bytes(f))])

    @tool
    def read_transcript(start_s: float, end_s: float) -> str:
        """Read what she says between two moments (speech recognition, may contain errors).

        Args:
            start_s: Start, in seconds.
            end_s: End, in seconds.
        """
        return format_segments(segments, start_s, end_s) or "(no speech in this stretch)"

    @tool
    def submit_answer(answer: str, detail: str, confidence: str, evidence_t: list[float], reasoning: str,
                      ask_dadi_question: str = "") -> str:
        """Submit the final resolution of the cue. Call exactly once.

        Args:
            answer: Short beginner-friendly resolution, e.g. "About 2 tbsp ghee" or "Deep orange-red and glossy, ~12 min".
            detail: One or two sentences on how to judge it yourself, in plain words.
            confidence: "high", "medium" or "low".
            evidence_t: 1-3 moments (seconds) whose frames best show the evidence.
            reasoning: Briefly, what you saw and compared against.
            ask_dadi_question: If confidence is low, the exact question to ask her; otherwise empty.
        """
        conf = confidence.lower().strip()
        result.update({
            "answer": answer.strip(),
            "detail": detail.strip(),
            "confidence": conf if conf in {"high", "medium", "low"} else "low",
            "evidence_t": [max(0.0, min(float(t), frames.duration)) for t in (evidence_t or [])][:3],
            "reasoning": reasoning.strip(),
            "ask_dadi_question": ask_dadi_question.strip(),
        })
        return "Saved. You are done."

    step = next((s for s in recipe.get("steps", []) if s["id"] == cue.get("step_id")), None)
    ingredient = next((i for i in recipe.get("ingredients", []) if i["id"] == cue.get("ingredient_id")), None)
    w0, w1 = cue["look_window_s"]
    prompt = "\n".join(filter(None, [
        f"Dish: {recipe.get('dish_name', 'unknown')}. Video length {frames.duration:.0f}s.",
        f"Step: {step['title']} ({fmt_time(step['start_s'])}-{fmt_time(step['end_s'])}): {step['instruction']}"
        if step else "",
        f"Ingredient: {ingredient['name']}" if ingredient else "",
        f"At {fmt_time(cue['t_s'])} ({cue['t_s']:.0f}s) she says: \"{cue['quote_original']}\" "
        f"(\"{cue['quote_translation']}\").",
        f"Cue type: {cue['kind']}. The beginner's question: {cue['question']}",
        f"The answer is probably visible around {w0:.0f}s-{w1:.0f}s.",
        "",
        "What she says near that moment:",
        format_segments(segments, cue["t_s"] - 20, cue["t_s"] + 20),
    ]))

    agent = Agent(
        model=_model(gemini_model),
        **({"retry_strategy": _retry_strategy()} if gemini_model else {}),
        system_prompt=SYSTEM.format(looks=config.MAX_LOOKS_PER_CUE),
        tools=[look_at_video, get_exact_frame, read_transcript, submit_answer],
        callback_handler=None,
    )
    agent(prompt)
    if not result:
        agent("You have not called submit_answer yet. Call it now.")
    if not result:
        raise RuntimeError("Agent finished without submitting an answer")
    result["looks_used"] = min(looks["n"], config.MAX_LOOKS_PER_CUE)
    return result
