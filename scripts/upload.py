"""Upload a video through the deployed API (same flow as the web app) and follow the job until it finishes.

    python scripts/upload.py samples/01-halwa-a.mp4 --api https://xxxx.execute-api.ap-south-1.amazonaws.com
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import urllib3

http = urllib3.PoolManager()


def call(method: str, url: str, body: dict | None = None) -> dict:
    r = http.request(method, url, body=json.dumps(body) if body else None,
                     headers={"content-type": "application/json"})
    data = json.loads(r.data or b"{}")
    if r.status >= 400:
        raise SystemExit(f"{method} {url} -> {r.status}: {data}")
    return data


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video", type=Path)
    ap.add_argument("--api", required=True)
    ap.add_argument("--title", default="")
    ap.add_argument("--language", default="hi-IN")
    args = ap.parse_args()
    api = args.api.rstrip("/")

    job = call("POST", f"{api}/jobs", {"filename": args.video.name, "title": args.title or args.video.stem,
                                        "language": args.language})
    print("job", job["jobId"])
    up = job["upload"]
    fields = dict(up["fields"])
    fields["file"] = (args.video.name, args.video.read_bytes(), "video/mp4")
    r = http.request("POST", up["url"], fields=fields, timeout=urllib3.Timeout(connect=10, read=600))
    if r.status >= 300:
        raise SystemExit(f"Upload failed {r.status}: {r.data[:300]!r}")
    print("uploaded", f"{args.video.stat().st_size / 1e6:.0f} MB")

    last = None
    while True:
        j = call("GET", f"{api}/jobs/{job['jobId']}")
        line = f"{j['status']}: {j.get('stage', '')}"
        if j.get("cueCount"):
            line += f" ({j.get('resolvedCount', 0)}/{j['cueCount']} cues)"
        if line != last:
            print(time.strftime("%H:%M:%S"), line)
            last = line
        if j["status"] in ("READY", "FAILED"):
            if j["status"] == "FAILED":
                print("error:", j.get("error"))
            else:
                print(json.dumps(j["recipe"]["stats"], indent=1))
            break
        time.sleep(5)


if __name__ == "__main__":
    main()
