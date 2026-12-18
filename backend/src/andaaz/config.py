"""Runtime settings, read from environment variables (set by SAM on Lambda, or by scripts/run_local.py)."""

import os

REGION = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "ap-south-1"
BEDROCK_REGION = os.environ.get("BEDROCK_REGION", REGION)
BEDROCK_MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "global.amazon.nova-2-lite-v1:0")

MEDIA_BUCKET = os.environ.get("MEDIA_BUCKET", "")
JOBS_TABLE = os.environ.get("JOBS_TABLE", "")

# One sampled frame every N seconds; these are also the evidence images shown in the app.
FRAME_INTERVAL_S = float(os.environ.get("FRAME_INTERVAL_S", "1"))
FRAME_WIDTH = int(os.environ.get("FRAME_WIDTH", "640"))

MAX_VIDEO_SECONDS = int(os.environ.get("MAX_VIDEO_SECONDS", "1500"))  # 25 min
MAX_CUES = int(os.environ.get("MAX_CUES", "12"))
MAX_LOOKS_PER_CUE = int(os.environ.get("MAX_LOOKS_PER_CUE", "5"))
# Total images one cue agent may see across all its looks (Nova limits images per conversation).
MAX_IMAGES_PER_CUE = int(os.environ.get("MAX_IMAGES_PER_CUE", "18"))
STRUCTURE_MAX_TOKENS = int(os.environ.get("STRUCTURE_MAX_TOKENS", "10000"))

DEFAULT_LANGUAGE = os.environ.get("DEFAULT_LANGUAGE", "hi-IN")
