"""Lambda entry points: the HTTP API, and one handler per Step Functions stage."""

from __future__ import annotations

import json
import logging
import re
import tempfile
import uuid
from pathlib import Path

from . import config, jobs, pipeline
from .workspace import get_json, job_workspace, put_json, s3

logging.getLogger().setLevel(logging.INFO)
log = logging.getLogger(__name__)

VIDEO_EXTS = {"mp4", "mov", "m4v", "mkv", "webm", "avi"}
MAX_UPLOAD_BYTES = 1024 * 1024 * 1024  # 1 GB
UPLOAD_KEY = re.compile(r"^uploads/(?P<job>[a-f0-9]{12})/video\.(?P<ext>\w+)$")


def presign_get(key: str, expires: int = 3600) -> str:
    return s3().generate_presigned_url("get_object", Params={"Bucket": config.MEDIA_BUCKET, "Key": key},
                                       ExpiresIn=expires)


# ---------------------------------------------------------------- Step Functions stages

def start_handler(event, _ctx):
    """Input: the EventBridge "Object Created" event for uploads/<jobId>/video.<ext>."""
    key = event["detail"]["object"]["key"]
    m = UPLOAD_KEY.match(key)
    if not m:
        raise ValueError(f"Unexpected upload key {key}")
    job_id = m["job"]
    job = jobs.get(job_id) or jobs.create(job_id, title="Untitled video")
    jobs.update(job_id, status="PREPARING", stage="Getting the video ready")
    return {
        "jobId": job_id,
        "videoKey": key,
        "bucket": config.MEDIA_BUCKET,
        "language": job.get("language") or config.DEFAULT_LANGUAGE,
    }


def prepare_handler(event, _ctx):
    job_id = event["jobId"]
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / Path(event["videoKey"]).name
        s3().download_file(config.MEDIA_BUCKET, event["videoKey"], str(local))
        meta = pipeline.prepare(job_workspace(job_id), str(local))
    jobs.update(job_id, status="TRANSCRIBING", stage="Listening to what she says", duration=meta["duration"])
    return {
        **event,
        "duration": meta["duration"],
        "transcribeJobName": f"andaaz-{job_id}",
        "audioUri": f"s3://{config.MEDIA_BUCKET}/work/{job_id}/audio.flac",
        "transcriptKey": f"work/{job_id}/transcript_raw.json",
        "transcriber": config.TRANSCRIBER,
    }


def transcribe_handler(event, _ctx):
    """Fallback transcription with Gemini (TRANSCRIBER=gemini); Amazon Transcribe runs from the state machine."""
    pipeline.transcribe_gemini(job_workspace(event["jobId"]), event["language"])
    return event


def structure_handler(event, _ctx):
    job_id = event["jobId"]
    jobs.update(job_id, status="UNDERSTANDING", stage="Writing the steps and spotting the 'andaaz' moments")
    recipe = pipeline.structure(job_workspace(job_id))
    cue_ids = [c["id"] for c in recipe["cues"]]
    jobs.update(job_id, status="RESOLVING", stage="Watching the video to decode each 'thoda sa'",
                title=recipe.get("dish_name") or "Untitled recipe", cueCount=len(cue_ids), resolvedCount=0)
    return {"jobId": event["jobId"], "videoKey": event["videoKey"],
            "cues": [{"jobId": job_id, "videoKey": event["videoKey"], "cueId": c} for c in cue_ids]}


def resolve_handler(event, _ctx):
    job_id, cue_id = event["jobId"], event["cueId"]
    res = pipeline.resolve(job_workspace(job_id), cue_id)
    jobs.increment(job_id, "resolvedCount")
    return {"cueId": cue_id, "confidence": res.get("confidence")}


def assemble_handler(event, _ctx):
    job_id = event["jobId"]
    recipe = pipeline.assemble(job_workspace(job_id))
    jobs.update(job_id, status="READY", stage="Recipe ready", title=recipe.get("dish_name") or "Recipe",
                stats=recipe["stats"])
    return {"jobId": job_id, "status": "READY"}


def failed_handler(event, _ctx):
    job_id = event.get("jobId")
    err = event.get("error") or {}
    cause = err.get("Cause") or ""
    try:
        cause = json.loads(cause).get("errorMessage", cause)
    except (ValueError, AttributeError):
        pass
    log.error("Job %s failed: %s %s", job_id, err.get("Error"), cause)
    if job_id:
        jobs.update(job_id, status="FAILED", stage="Something went wrong",
                    error=(str(cause) or str(err.get("Error")) or "Unknown error")[:500])
    return {"jobId": job_id, "status": "FAILED"}


# ---------------------------------------------------------------- HTTP API

def _resp(status: int, body) -> dict:
    return {"statusCode": status, "headers": {"content-type": "application/json"},
            "body": json.dumps(body, ensure_ascii=False, default=str)}


def _body(event) -> dict:
    raw = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        import base64
        raw = base64.b64decode(raw).decode("utf-8")
    try:
        return json.loads(raw)
    except ValueError:
        return {}


def api_handler(event, _ctx):
    route = event.get("routeKey", "")
    params = event.get("pathParameters") or {}
    try:
        if route == "POST /jobs":
            return _create_job(_body(event))
        if route == "GET /jobs":
            return _resp(200, {"jobs": [_job_summary(j) for j in jobs.recent()]})
        if route == "GET /jobs/{jobId}":
            return _get_job(params["jobId"])
        if route == "PUT /jobs/{jobId}/cues/{cueId}":
            return _answer_cue(params["jobId"], params["cueId"], _body(event))
        return _resp(404, {"error": "Not found"})
    except Exception:
        log.exception("API error on %s", route)
        return _resp(500, {"error": "Internal error"})


def _job_summary(job: dict) -> dict:
    keys = ["jobId", "status", "stage", "title", "createdAt", "updatedAt", "duration", "cueCount",
            "resolvedCount", "stats", "error", "language"]
    return {k: job[k] for k in keys if k in job}


def _create_job(body: dict):
    filename = str(body.get("filename") or "video.mp4")
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "mp4"
    if ext not in VIDEO_EXTS:
        return _resp(400, {"error": f"Unsupported file type .{ext}. Use one of: {', '.join(sorted(VIDEO_EXTS))}"})
    language = body.get("language") or config.DEFAULT_LANGUAGE
    if language not in {"hi-IN", "en-IN"}:
        return _resp(400, {"error": "language must be hi-IN or en-IN"})
    job_id = uuid.uuid4().hex[:12]
    key = f"uploads/{job_id}/video.{ext}"
    title = (str(body.get("title") or "").strip() or filename.rsplit(".", 1)[0])[:120]
    jobs.create(job_id, title=title, language=language, cook=str(body.get("cook") or "")[:60],
                videoKey=key, stage="Waiting for upload")
    upload = s3().generate_presigned_post(
        config.MEDIA_BUCKET, key,
        Conditions=[["content-length-range", 1, MAX_UPLOAD_BYTES]],
        ExpiresIn=3600,
    )
    return _resp(201, {"jobId": job_id, "upload": upload})


def _get_job(job_id: str):
    job = jobs.get(job_id)
    if not job:
        return _resp(404, {"error": "No such job"})
    out = _job_summary(job)
    if job.get("videoKey"):
        out["videoUrl"] = presign_get(job["videoKey"])
    if job.get("status") == "READY":
        out["recipe"] = _with_urls(job_id, get_json(job_workspace(job_id), "recipe.json"))
    return _resp(200, out)


def _with_urls(job_id: str, recipe: dict) -> dict:
    prefix = f"work/{job_id}/"
    for step in recipe.get("steps", []):
        if step.get("thumb"):
            step["thumbUrl"] = presign_get(prefix + step["thumb"])
    for cue in recipe.get("cues", []):
        for ev in (cue.get("resolution") or {}).get("evidence", []):
            ev["url"] = presign_get(prefix + ev["key"])
    return recipe


def _answer_cue(job_id: str, cue_id: str, body: dict):
    answer = str(body.get("answer") or "").strip()[:300]
    if not answer:
        return _resp(400, {"error": "answer is required"})
    ws = job_workspace(job_id)
    recipe = get_json(ws, "recipe.json")
    cue = next((c for c in recipe["cues"] if c["id"] == cue_id), None)
    if not cue:
        return _resp(404, {"error": "No such cue"})
    cue["dadi_answer"] = {"answer": answer, "by": str(body.get("by") or "")[:60], "at": jobs.now()}
    cue["needs_dadi"] = False
    for ing in recipe.get("ingredients", []):
        if cue.get("ingredient_id") == ing["id"] and cue["kind"] == "quantity":
            ing["resolved_quantity"], ing["resolved_by_cue"] = answer, cue_id
    recipe["stats"]["ask_dadi"] = sum(1 for c in recipe["cues"] if c["needs_dadi"])
    recipe["stats"]["resolved"] = len(recipe["cues"]) - recipe["stats"]["ask_dadi"]
    put_json(ws, "recipe.json", recipe)
    jobs.update(job_id, stats=recipe["stats"])
    return _resp(200, {"cue": cue, "stats": recipe["stats"]})
