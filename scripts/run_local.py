"""Run the whole pipeline on one local video, for fast prompt iteration without deploying.

Uses real Amazon Transcribe (needs an S3 bucket for the audio) and real Bedrock. Set LLM_PROVIDER=gemini and
TRANSCRIBER=gemini to use the Gemini fallback instead (key from GEMINI_API_KEY or SSM). Every stage is cached in
out/<name>/, so re-running only redoes what you ask for.

    python scripts/run_local.py samples/04-short.mp4 --bucket <MediaBucketName>
    python scripts/run_local.py samples/04-short.mp4 --bucket <...> --redo structure   # redo structure + cues
    python scripts/run_local.py samples/04-short.mp4 --bucket <...> --redo cues --only c3
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "src"))

import boto3  # noqa: E402

from andaaz import config, pipeline  # noqa: E402
from andaaz.workspace import LocalWorkspace, get_json  # noqa: E402

STAGES = ["prepare", "transcribe", "structure", "cues", "assemble"]


def transcribe(ws: LocalWorkspace, bucket: str, name: str, language: str) -> None:
    s3 = boto3.client("s3", region_name=config.REGION)
    tr = boto3.client("transcribe", region_name=config.REGION)
    run = f"local-{name}-{uuid.uuid4().hex[:6]}"
    audio_key, out_key = f"work/{run}/audio.flac", f"work/{run}/transcript_raw.json"
    print(f"  uploading audio to s3://{bucket}/{audio_key}")
    s3.upload_file(str(ws.path("audio.flac")), bucket, audio_key)
    tr.start_transcription_job(
        TranscriptionJobName=f"andaaz-{run}", LanguageCode=language, MediaFormat="flac",
        Media={"MediaFileUri": f"s3://{bucket}/{audio_key}"}, OutputBucketName=bucket, OutputKey=out_key,
    )
    while True:
        status = tr.get_transcription_job(TranscriptionJobName=f"andaaz-{run}")["TranscriptionJob"]
        state = status["TranscriptionJobStatus"]
        print(f"  transcribe: {state}")
        if state == "COMPLETED":
            break
        if state == "FAILED":
            raise SystemExit(f"Transcribe failed: {status.get('FailureReason')}")
        time.sleep(10)
    ws.put_bytes("transcript_raw.json", s3.get_object(Bucket=bucket, Key=out_key)["Body"].read())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video", type=Path)
    ap.add_argument("--bucket", help="S3 bucket for Transcribe input/output (the stack's MediaBucketName)")
    ap.add_argument("--language", default=config.DEFAULT_LANGUAGE)
    ap.add_argument("--redo", choices=STAGES, help="Redo this stage and everything after it")
    ap.add_argument("--only", nargs="*", help="With --redo cues: only these cue ids")
    args = ap.parse_args()

    video = args.video.resolve()
    name = video.stem
    ws = LocalWorkspace(ROOT / "out" / name)
    redo_from = STAGES.index(args.redo) if args.redo else len(STAGES)
    need = lambda stage, key: STAGES.index(stage) >= redo_from or not ws.exists(key)  # noqa: E731
    model = config.GEMINI_MODEL_ID if config.LLM_PROVIDER == "gemini" else f"{config.BEDROCK_MODEL_ID} ({config.BEDROCK_REGION})"
    print(f"Model: {model}, transcriber: {config.TRANSCRIBER}  ->  out/{name}/")

    if need("prepare", "frames.json"):
        t = time.time()
        print("[prepare] audio + frames ...")
        meta = pipeline.prepare(ws, str(video))
        print(f"  {meta['duration']:.0f}s video, {meta['frame_count']} frames ({time.time() - t:.0f}s)")

    if config.TRANSCRIBER == "gemini":
        if need("transcribe", "transcript.json"):
            t = time.time()
            print("[transcribe] Gemini ...")
            if ws.exists("transcript_raw.json"):
                ws.path("transcript_raw.json").unlink()
            meta = pipeline.transcribe_gemini(ws, args.language)
            print(f"  {meta['segments']} segments ({time.time() - t:.0f}s)")
    elif need("transcribe", "transcript_raw.json"):
        if not args.bucket:
            raise SystemExit("--bucket is required to run Amazon Transcribe")
        print("[transcribe] ...")
        transcribe(ws, args.bucket, name, args.language)

    if need("structure", "structure.json"):
        t = time.time()
        print("[structure] asking the model for steps and cues ...")
        recipe = pipeline.structure(ws)
        print(f"  {recipe.get('dish_name')}: {len(recipe['steps'])} steps, {len(recipe['cues'])} cues "
              f"({time.time() - t:.0f}s)")

    recipe = get_json(ws, "structure.json")
    for cue in recipe["cues"]:
        if args.only and cue["id"] not in args.only:
            continue
        if need("cues", f"cues/{cue['id']}.json"):
            print(f"[cue {cue['id']}] {cue['quote_original']!r} - {cue['question']}")
            res = pipeline.resolve(ws, cue["id"])
            print(f"  -> {res.get('answer')!r} [{res.get('confidence')}] "
                  f"looks={res.get('looks_used')} {res['seconds']}s")
            if res.get("ask_dadi_question"):
                print(f"  ask dadi: {res['ask_dadi_question']}")

    print("[assemble]")
    final = pipeline.assemble(ws)
    print(json.dumps(final["stats"], indent=1))
    print(f"Recipe: {ws.path('recipe.json')}")


if __name__ == "__main__":
    main()
