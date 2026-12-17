"""Job records in DynamoDB. One item per uploaded video, keyed by jobId."""

from __future__ import annotations

import time
from decimal import Decimal
from typing import Any

import boto3
from boto3.dynamodb.conditions import Attr

from . import config

_table = None

STATUSES = ["UPLOADING", "PREPARING", "TRANSCRIBING", "UNDERSTANDING", "RESOLVING", "READY", "FAILED"]


def table():
    global _table
    if _table is None:
        _table = boto3.resource("dynamodb", region_name=config.REGION).Table(config.JOBS_TABLE)
    return _table


def now() -> int:
    return int(time.time())


def create(job_id: str, **attrs: Any) -> dict:
    item = {"jobId": job_id, "status": "UPLOADING", "createdAt": now(), "updatedAt": now(), **attrs}
    table().put_item(Item=_to_ddb(item))
    return item


def get(job_id: str) -> dict | None:
    item = table().get_item(Key={"jobId": job_id}).get("Item")
    return _from_ddb(item) if item else None


def update(job_id: str, **attrs: Any) -> None:
    attrs["updatedAt"] = now()
    names = {f"#{k}": k for k in attrs}
    values = {f":{k}": v for k, v in _to_ddb(attrs).items()}
    table().update_item(
        Key={"jobId": job_id},
        UpdateExpression="SET " + ", ".join(f"#{k} = :{k}" for k in attrs),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=values,
        ConditionExpression=Attr("jobId").exists(),
    )


def increment(job_id: str, field: str, by: int = 1) -> None:
    table().update_item(
        Key={"jobId": job_id},
        UpdateExpression="ADD #f :n SET updatedAt = :t",
        ExpressionAttributeNames={"#f": field},
        ExpressionAttributeValues={":n": by, ":t": now()},
    )


def recent(limit: int = 50) -> list[dict]:
    items = table().scan(Limit=500).get("Items", [])
    items = [_from_ddb(i) for i in items]
    return sorted(items, key=lambda i: i.get("createdAt", 0), reverse=True)[:limit]


def _to_ddb(obj: Any) -> Any:
    if isinstance(obj, float):
        return Decimal(str(obj))
    if isinstance(obj, dict):
        return {k: _to_ddb(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_to_ddb(v) for v in obj]
    return obj


def _from_ddb(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return int(obj) if obj == obj.to_integral_value() else float(obj)
    if isinstance(obj, dict):
        return {k: _from_ddb(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_from_ddb(v) for v in obj]
    return obj
