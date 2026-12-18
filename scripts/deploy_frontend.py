"""Build the web app and publish it to AWS Amplify Hosting (manual deploy, no Git connection).

    python scripts/deploy_frontend.py

Reads the API URL from the CloudFormation stack, builds frontend/ with it, removes the
local-only demo media from the build, zips it and deploys it to the Amplify app "andaaz-se"
(created on first run). Prints the public URL.
"""

from __future__ import annotations

import argparse
import io
import os
import shutil
import subprocess
import time
import urllib.request
import zipfile
from pathlib import Path

import boto3

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
DIST = FRONTEND / "dist"

# Single-page app: send every path without a file extension to index.html.
SPA_RULE = {
    "source": "</^[^.]+$|\\.(?!(css|gif|ico|jpg|jpeg|js|png|txt|svg|woff|woff2|ttf|map|json|webp|mp4|webmanifest)$)([^.]+$)/>",
    "target": "/index.html",
    "status": "200",
}


def stack_output(cfn, stack: str, key: str) -> str:
    outputs = cfn.describe_stacks(StackName=stack)["Stacks"][0]["Outputs"]
    return next(o["OutputValue"] for o in outputs if o["OutputKey"] == key)


def build(api_url: str) -> None:
    env = {**os.environ, "VITE_API_URL": api_url}
    subprocess.run("npm run build", cwd=FRONTEND, env=env, shell=True, check=True)
    # public/demo holds frames from a sample video we have no rights to publish.
    shutil.rmtree(DIST / "demo", ignore_errors=True)
    leaked = [p for p in DIST.rglob("*") if p.suffix.lower() in {".mp4", ".mov", ".webm", ".mkv"}]
    if leaked:
        raise SystemExit(f"refusing to deploy video files: {leaked}")


def zip_dist() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in DIST.rglob("*"):
            if p.is_file():
                z.write(p, p.relative_to(DIST).as_posix())
    return buf.getvalue()


def ensure_app(amp, name: str, branch: str) -> str:
    app = next((a for a in amp.list_apps(maxResults=100)["apps"] if a["name"] == name), None)
    if app is None:
        app = amp.create_app(name=name, platform="WEB", customRules=[SPA_RULE])["app"]
        print(f"created Amplify app {app['appId']}")
    else:
        amp.update_app(appId=app["appId"], customRules=[SPA_RULE])
    try:
        amp.get_branch(appId=app["appId"], branchName=branch)
    except amp.exceptions.NotFoundException:
        amp.create_branch(appId=app["appId"], branchName=branch, stage="PRODUCTION")
    return app["appId"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stack", default="andaaz-se")
    ap.add_argument("--app", default="andaaz-se")
    ap.add_argument("--branch", default="main")
    ap.add_argument("--region", default="ap-south-1")
    args = ap.parse_args()

    session = boto3.Session(region_name=args.region)
    api_url = stack_output(session.client("cloudformation"), args.stack, "ApiUrl")
    print(f"API: {api_url}")
    build(api_url)
    payload = zip_dist()
    print(f"bundle: {len(payload) / 1024:.0f} KB")

    amp = session.client("amplify")
    app_id = ensure_app(amp, args.app, args.branch)
    dep = amp.create_deployment(appId=app_id, branchName=args.branch)
    req = urllib.request.Request(dep["zipUploadUrl"], data=payload, method="PUT",
                                 headers={"Content-Type": "application/zip"})
    urllib.request.urlopen(req).close()
    amp.start_deployment(appId=app_id, branchName=args.branch, jobId=dep["jobId"])

    while True:
        status = amp.get_job(appId=app_id, branchName=args.branch, jobId=dep["jobId"])["job"]["summary"]["status"]
        if status in {"SUCCEED", "FAILED", "CANCELLED"}:
            break
        time.sleep(3)
    print(f"deployment {status}")
    if status != "SUCCEED":
        raise SystemExit(1)
    print(f"live at https://{args.branch}.{app_id}.amplifyapp.com")


if __name__ == "__main__":
    main()
