# Andaaz Se

**Turn a video of your dadi cooking into a recipe a first-timer can actually follow.**

Home cooks don't measure. They say *"thoda sa ghee"*, *"andaaz se namak"*, *"jab tak rang na badal jaye"*,
and the real answer is in what their hands do, not in what they say. Andaaz Se listens to the commentary,
watches the video, and resolves each of those vague moments into something a beginner can reproduce, with
the video frame it based that on. When the video can't answer, it doesn't guess: it writes the exact
question to ask her.

> Built for WeMakeDevs × AWS **Winter Hacks** (December 2026).

## How it works

```
Upload ─► S3 ─► EventBridge ─► Step Functions
                                 ├─ Prepare (Lambda + ffmpeg): audio + a frame every 2 s
                                 ├─ Amazon Transcribe (hi-IN): words with timestamps
                                 ├─ Understand (Bedrock): steps, ingredients, vague cues
                                 ├─ Map: one Strands agent per cue, looking at the video frames
                                 └─ Assemble: recipe + evidence frames ─► S3 / DynamoDB
React app (Amplify) ◄── API Gateway + Lambda
```

## Where AWS fits

| Service | Role |
|---|---|
| Amazon S3 | Uploaded videos, audio, frames, transcripts, recipes |
| Amazon EventBridge | Starts the pipeline when a video lands in S3 |
| AWS Step Functions | Orchestrates the pipeline; resolves cues in parallel (Map state) |
| AWS Lambda | API and every pipeline stage |
| Amazon Transcribe | Hindi speech to text with word timestamps |
| Amazon Bedrock | Amazon Nova 2 Lite reads the transcript and looks at video frames |
| Strands Agents | The cue-resolver agent and its video-watching tools |
| Amazon DynamoDB | Job status and progress |
| API Gateway (HTTP API) | Backend API for the web app |
| AWS Amplify | Hosts the web app |

## Repository layout

```
backend/src/andaaz/   pipeline code (shared by Lambda and the local runner)
backend/tests/        unit tests
infra/                SAM template + Step Functions definition
frontend/             React web app
scripts/run_local.py  run the pipeline on a local video
samples/CREDITS.md    credits for the sample videos (videos themselves are not committed)
```

## Running it

Prerequisites: Python 3.13, Node 20+, Docker, AWS CLI, AWS SAM CLI, Bedrock access to Amazon Nova 2 Lite (`global.amazon.nova-2-lite-v1:0`).

```bash
# deploy the backend
cd infra && sam build && sam deploy

# run the pipeline locally on one video (uses real Transcribe + Bedrock)
python -m venv .venv && .venv/Scripts/pip install -r requirements-dev.txt
.venv/Scripts/python scripts/run_local.py samples/04-short.mp4 --bucket <MediaBucketName>

# web app: local dev (set VITE_API_URL in frontend/.env.local), then publish to Amplify Hosting
cd frontend && npm install && npm run dev
.venv/Scripts/python scripts/deploy_frontend.py

# tests
.venv/Scripts/python -m pytest backend/tests
```
