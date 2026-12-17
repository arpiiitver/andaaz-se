"""Runtime settings, read from environment variables (set by SAM on Lambda, or by scripts/run_local.py)."""

import os

REGION = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "ap-south-1"
BEDROCK_REGION = os.environ.get("BEDROCK_REGION", REGION)
BEDROCK_MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "global.anthropic.claude-sonnet-4-5-20250929-v1:0")

MEDIA_BUCKET = os.environ.get("MEDIA_BUCKET", "")
JOBS_TABLE = os.environ.get("JOBS_TABLE", "")

# One sampled frame every N seconds. The cue agent can still grab exact frames on demand.
FRAME_INTERVAL_S = float(os.environ.get("FRAME_INTERVAL_S", "2"))
FRAME_WIDTH = int(os.environ.get("FRAME_WIDTH", "512"))
EVIDENCE_WIDTH = int(os.environ.get("EVIDENCE_WIDTH", "768"))

MAX_VIDEO_SECONDS = int(os.environ.get("MAX_VIDEO_SECONDS", "1500"))  # 25 min
MAX_CUES = int(os.environ.get("MAX_CUES", "12"))
MAX_LOOKS_PER_CUE = int(os.environ.get("MAX_LOOKS_PER_CUE", "5"))

DEFAULT_LANGUAGE = os.environ.get("DEFAULT_LANGUAGE", "hi-IN")
