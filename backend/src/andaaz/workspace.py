"""Where a job's working files live: an S3 prefix on Lambda, or a local folder during development.

Keys are relative, e.g. "frames.json", "frames/f_00001.jpg", "cues/c1.json".
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Protocol

import boto3
from botocore.config import Config

from . import config


class Workspace(Protocol):
    def get_bytes(self, key: str) -> bytes: ...
    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None: ...
    def exists(self, key: str) -> bool: ...


def get_json(ws: Workspace, key: str) -> Any:
    return json.loads(ws.get_bytes(key).decode("utf-8"))


def put_json(ws: Workspace, key: str, obj: Any) -> None:
    ws.put_bytes(key, json.dumps(obj, ensure_ascii=False, indent=1).encode("utf-8"), "application/json")


class LocalWorkspace:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def path(self, key: str) -> Path:
        return self.root / key

    def get_bytes(self, key: str) -> bytes:
        return self.path(key).read_bytes()

    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        p = self.path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    def exists(self, key: str) -> bool:
        return self.path(key).exists()


_s3 = None


def s3():
    global _s3
    if _s3 is None:
        # Regional endpoint + SigV4, so presigned URLs point at the bucket's own region. The global endpoint
        # redirects new buckets, which breaks browser uploads.
        _s3 = boto3.client(
            "s3",
            region_name=config.REGION,
            endpoint_url=f"https://s3.{config.REGION}.amazonaws.com",
            config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
        )
    return _s3


class S3Workspace:
    def __init__(self, bucket: str, prefix: str):
        self.bucket = bucket
        self.prefix = prefix.rstrip("/") + "/"

    def key(self, key: str) -> str:
        return self.prefix + key

    def get_bytes(self, key: str) -> bytes:
        return s3().get_object(Bucket=self.bucket, Key=self.key(key))["Body"].read()

    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        s3().put_object(Bucket=self.bucket, Key=self.key(key), Body=data, ContentType=content_type)

    def exists(self, key: str) -> bool:
        try:
            s3().head_object(Bucket=self.bucket, Key=self.key(key))
            return True
        except s3().exceptions.ClientError:
            return False


def job_workspace(job_id: str) -> S3Workspace:
    return S3Workspace(config.MEDIA_BUCKET, f"work/{job_id}")
