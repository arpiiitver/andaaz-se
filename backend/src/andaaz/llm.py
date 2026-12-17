"""Single-shot Bedrock calls that must return JSON matching a schema (forced tool use)."""

from __future__ import annotations

import boto3
from botocore.config import Config

from . import config

_client = None


def bedrock():
    global _client
    if _client is None:
        _client = boto3.client(
            "bedrock-runtime",
            region_name=config.BEDROCK_REGION,
            config=Config(read_timeout=300, retries={"max_attempts": 8, "mode": "adaptive"}),
        )
    return _client


def converse_json(*, system: str, user: str, tool_name: str, tool_description: str, schema: dict,
                  max_tokens: int = 8000) -> dict:
    resp = bedrock().converse(
        modelId=config.BEDROCK_MODEL_ID,
        system=[{"text": system}],
        messages=[{"role": "user", "content": [{"text": user}]}],
        inferenceConfig={"maxTokens": max_tokens, "temperature": 0.2},
        toolConfig={
            "tools": [{"toolSpec": {"name": tool_name, "description": tool_description,
                                    "inputSchema": {"json": schema}}}],
            "toolChoice": {"tool": {"name": tool_name}},
        },
    )
    for block in resp["output"]["message"]["content"]:
        if "toolUse" in block:
            return block["toolUse"]["input"]
    raise RuntimeError(f"Model did not return {tool_name}; stopReason={resp.get('stopReason')}")
