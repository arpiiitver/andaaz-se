"""Fallback provider: Google Gemini for the transcript and the model calls, used only when
config.LLM_PROVIDER / config.TRANSCRIBER say "gemini" (e.g. while Bedrock or Transcribe are not yet
activated on the AWS account)."""

from __future__ import annotations

import io
import json
import logging
import os
import time

from . import config

log = logging.getLogger(__name__)
_key: str | None = None
_client = None

LANGUAGE_NAMES = {"hi-IN": "Hindi (often mixed with English words, i.e. Hinglish)", "en-IN": "Indian English"}


def api_key() -> str:
    global _key
    if _key is None:
        _key = os.environ.get("GEMINI_API_KEY")
        if not _key:
            import boto3

            ssm = boto3.client("ssm", region_name=config.REGION)
            _key = ssm.get_parameter(Name=config.GEMINI_KEY_PARAM, WithDecryption=True)["Parameter"]["Value"]
    return _key


def client():
    global _client
    if _client is None:
        from google import genai

        _client = genai.Client(api_key=api_key())
    return _client


_exhausted: set[str] = set()


def is_quota_error(exc: BaseException) -> bool:
    msg = str(exc)
    return "RESOURCE_EXHAUSTED" in msg or "exceeded your current quota" in msg or "429" in msg


def is_daily_quota(exc: BaseException) -> bool:
    msg = str(exc)
    return "PerDay" in msg or "per day" in msg


def models() -> list[str]:
    """Models to try, in order, skipping any whose daily quota ran out in this process."""
    left = [m for m in config.GEMINI_MODELS if m not in _exhausted]
    if not left:
        raise RuntimeError("Every Gemini model has used up its free daily quota; try again tomorrow")
    return left


def mark_exhausted(model: str) -> None:
    log.warning("Gemini model %s has used up its daily quota; moving to the next model", model)
    _exhausted.add(model)


def _generate(contents, *, system: str, schema: dict, max_tokens: int) -> dict:
    while True:
        model = models()[0]
        try:
            return _generate_with(model, contents, system=system, schema=schema, max_tokens=max_tokens)
        except Exception as exc:
            if is_quota_error(exc) and is_daily_quota(exc):
                mark_exhausted(model)
                continue
            raise


def _generate_with(model: str, contents, *, system: str, schema: dict, max_tokens: int) -> dict:
    from google.genai import types

    cfg = types.GenerateContentConfig(
        system_instruction=system,
        temperature=0,
        max_output_tokens=max_tokens,
        response_mime_type="application/json",
        response_json_schema=schema,
    )
    for attempt in range(5):
        try:
            resp = client().models.generate_content(model=model, contents=contents, config=cfg)
            return json.loads(resp.text)
        except Exception as exc:  # per-minute rate limits / transient 5xx on the free tier
            msg = str(exc)
            if is_daily_quota(exc):
                raise
            if attempt < 4 and any(s in msg for s in ("429", "500", "503", "UNAVAILABLE", "RESOURCE_EXHAUSTED")):
                wait = 10 * (attempt + 1)
                log.warning("Gemini busy (%s); retrying in %ss", msg[:120], wait)
                time.sleep(wait)
                continue
            raise
    raise RuntimeError("unreachable")


def generate_json(*, system: str, user: str, schema: dict, max_tokens: int = 8000) -> dict:
    return _generate(user, system=system, schema=schema, max_tokens=max(max_tokens, 16000))


TRANSCRIBE_SCHEMA = {
    "type": "object",
    "properties": {
        "segments": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "start": {"type": "number", "description": "Start time in seconds from the beginning"},
                    "end": {"type": "number", "description": "End time in seconds"},
                    "text": {"type": "string"},
                },
                "required": ["start", "end", "text"],
            },
        }
    },
    "required": ["segments"],
}

TRANSCRIBE_SYSTEM = """You transcribe cooking videos word for word. Write exactly what is said, in the script
the speaker would use: Hindi in Devanagari, English words in Latin script. Do not translate, summarise or fix
grammar; keep vague phrases like "thoda sa" or "jab tak rang na badle" exactly. Split into short segments of one
sentence or at most about 12 seconds, with accurate start and end times in seconds. Skip music and silence."""


def transcribe(audio: bytes, mime_type: str, language: str) -> dict:
    """Returns {"text", "segments": [{"start", "end", "text"}]}, the same shape as transcript.parse_transcribe."""
    uploaded = client().files.upload(file=io.BytesIO(audio), config={"mime_type": mime_type})
    try:
        while getattr(uploaded.state, "name", str(uploaded.state)) == "PROCESSING":
            time.sleep(2)
            uploaded = client().files.get(name=uploaded.name)
        lang = LANGUAGE_NAMES.get(language, language)
        out = _generate([uploaded, f"Transcribe this audio. The speaker talks in {lang}."],
                        system=TRANSCRIBE_SYSTEM, schema=TRANSCRIBE_SCHEMA, max_tokens=60000)
    finally:
        try:
            client().files.delete(name=uploaded.name)
        except Exception:
            log.warning("could not delete uploaded audio %s", uploaded.name)
    segments = []
    for s in out.get("segments", []):
        text = (s.get("text") or "").strip()
        if not text:
            continue
        start = max(0.0, float(s["start"]))
        segments.append({"start": round(start, 2), "end": round(max(start, float(s["end"])), 2), "text": text})
    segments.sort(key=lambda s: s["start"])
    return {"text": " ".join(s["text"] for s in segments), "segments": segments}
