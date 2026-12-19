"""The pipeline stages, independent of where they run (Lambda + S3, or locally + a folder).

prepare   video -> audio.flac, frames/*.jpg (1 per second), frames.json
transcribe Amazon Transcribe writes transcript_raw.json (Step Functions or scripts/run_local.py),
           or, with TRANSCRIBER=gemini, transcribe_gemini writes transcript.json directly
structure transcript_raw.json or transcript.json -> transcript.json, structure.json
resolve   one cue -> cues/<id>.json (evidence points at frames/*.jpg)
assemble  everything -> recipe.json

Heavy dependencies are imported inside the stage that needs them, so each Lambda only ships what it uses:
ffmpeg for prepare, Strands for resolve.
"""

from __future__ import annotations

import logging
import tempfile
import time
from pathlib import Path

from . import config
from .frames import FrameStore
from .transcript import parse_transcribe
from .workspace import Workspace, get_json, put_json

log = logging.getLogger(__name__)


class VideoTooLong(ValueError):
    pass


def prepare(ws: Workspace, video_src: str) -> dict:
    from . import media

    duration = media.probe_duration(video_src)
    if duration > config.MAX_VIDEO_SECONDS:
        raise VideoTooLong(f"Video is {duration / 60:.0f} min; the limit is {config.MAX_VIDEO_SECONDS / 60:.0f} min")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        media.extract_audio(video_src, tmp / "audio.flac")
        ws.put_bytes("audio.flac", (tmp / "audio.flac").read_bytes(), "audio/flac")
        frames = media.extract_frames(video_src, tmp / "frames", config.FRAME_INTERVAL_S, config.FRAME_WIDTH)
        _upload_many(ws, [(f"frames/{f['file']}", tmp / "frames" / f["file"]) for f in frames])
    manifest = {"duration": round(duration, 2), "interval": config.FRAME_INTERVAL_S, "frames": frames}
    put_json(ws, "frames.json", manifest)
    return {"duration": manifest["duration"], "frame_count": len(frames)}


def _upload_many(ws: Workspace, items: list[tuple[str, Path]]) -> None:
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=16) as pool:
        list(pool.map(lambda kv: ws.put_bytes(kv[0], kv[1].read_bytes(), "image/jpeg"), items))


def transcribe_gemini(ws: Workspace, language: str) -> dict:
    from . import gemini

    parsed = gemini.transcribe(ws.get_bytes("audio.flac"), "audio/flac", language)
    put_json(ws, "transcript.json", parsed)
    return {"segments": len(parsed["segments"])}


def structure(ws: Workspace) -> dict:
    if ws.exists("transcript_raw.json"):
        parsed = parse_transcribe(get_json(ws, "transcript_raw.json"))
        put_json(ws, "transcript.json", parsed)
    else:
        parsed = get_json(ws, "transcript.json")
    if not parsed["segments"]:
        raise ValueError("No speech was recognised in this video")
    from .structurer import structure_recipe

    duration = get_json(ws, "frames.json")["duration"]
    recipe = structure_recipe(parsed["segments"], duration)
    put_json(ws, "structure.json", recipe)
    return recipe


def resolve(ws: Workspace, cue_id: str) -> dict:
    from .resolver import resolve_cue

    recipe = get_json(ws, "structure.json")
    cue = next(c for c in recipe["cues"] if c["id"] == cue_id)
    segments = get_json(ws, "transcript.json")["segments"]
    frames = FrameStore(ws, get_json(ws, "frames.json"))
    started = time.time()
    try:
        res = resolve_cue(cue, recipe, segments, frames)
    except Exception as exc:  # one bad cue must not sink the recipe
        log.exception("Cue %s failed", cue_id)
        res = {"answer": "", "detail": "", "confidence": "low", "evidence_t": [cue["t_s"]],
               "reasoning": f"Could not analyse this moment ({type(exc).__name__}).",
               "ask_dadi_question": cue["question"], "error": str(exc)[:300]}
    res["seconds"] = round(time.time() - started, 1)

    evidence, seen = [], set()
    for t in res.get("evidence_t") or [cue["t_s"]]:
        frame = frames.nearest(t)
        if frame["file"] not in seen:
            seen.add(frame["file"])
            evidence.append({"t": frame["t"], "key": f"frames/{frame['file']}"})
    res["evidence"] = evidence
    res["cue_id"] = cue_id
    put_json(ws, f"cues/{cue_id}.json", res)
    return res


def assemble(ws: Workspace) -> dict:
    recipe = get_json(ws, "structure.json")
    frames = FrameStore(ws, get_json(ws, "frames.json"))
    for cue in recipe["cues"]:
        key = f"cues/{cue['id']}.json"
        cue["resolution"] = get_json(ws, key) if ws.exists(key) else None
        res = cue["resolution"] or {}
        cue["needs_dadi"] = bool(res.get("ask_dadi_question")) or res.get("confidence") == "low" or not res
    for ing in recipe.get("ingredients", []):
        qcue = next((c for c in recipe["cues"] if c.get("ingredient_id") == ing["id"] and c["kind"] == "quantity"
                     and c.get("resolution") and c["resolution"].get("answer")), None)
        ing["resolved_quantity"] = qcue["resolution"]["answer"] if qcue else None
        ing["resolved_by_cue"] = qcue["id"] if qcue else None
    for step in recipe.get("steps", []):
        step["cue_ids"] = [c["id"] for c in recipe["cues"] if c.get("step_id") == step["id"]]
        step["thumb"] = "frames/" + frames.nearest((step["start_s"] + step["end_s"]) / 2)["file"]
    recipe["duration"] = frames.duration
    recipe["stats"] = {
        "steps": len(recipe.get("steps", [])),
        "cues": len(recipe["cues"]),
        "resolved": sum(1 for c in recipe["cues"] if not c["needs_dadi"]),
        "ask_dadi": sum(1 for c in recipe["cues"] if c["needs_dadi"]),
    }
    put_json(ws, "recipe.json", recipe)
    return recipe
