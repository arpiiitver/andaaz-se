"""Single-shot Bedrock calls that must return JSON matching a schema (forced tool use)."""

from __future__ import annotations

import logging

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from . import config

log = logging.getLogger(__name__)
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
    if config.LLM_PROVIDER == "gemini":
        from . import gemini

        return gemini.generate_json(system=system, user=user, schema=schema, max_tokens=max_tokens)
    tool_spec = {"toolSpec": {"name": tool_name, "description": tool_description, "inputSchema": {"json": schema}}}
    # Forcing this specific tool is ideal; some models only accept "any", which is equivalent with one tool.
    for choice in ({"tool": {"name": tool_name}}, {"any": {}}):
        try:
            resp = bedrock().converse(
                modelId=config.BEDROCK_MODEL_ID,
                system=[{"text": system}],
                messages=[{"role": "user", "content": [{"text": user}]}],
                inferenceConfig={"maxTokens": max_tokens, "temperature": 0},
                toolConfig={"tools": [tool_spec], "toolChoice": choice},
            )
            break
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ValidationException" and "tool" in str(exc).lower() \
                    and "tool" in choice:
                log.warning("toolChoice=tool rejected, retrying with any: %s", exc)
                continue
            raise
    for block in resp["output"]["message"]["content"]:
        if "toolUse" in block:
            return block["toolUse"]["input"]
    raise RuntimeError(f"Model did not return {tool_name}; stopReason={resp.get('stopReason')}")
