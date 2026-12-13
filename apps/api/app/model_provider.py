"""Structured OpenAI calls shared by workflow stages, with bounded cost and logging."""
import json
import os

from openai import OpenAI
from pydantic import BaseModel

from .observability import record_model_call, started


DEFAULT_OPENAI_MODEL = "gpt-6-luna"


def provider() -> str:
    selected = os.getenv("MODEL_PROVIDER", "openai").lower()
    if selected not in {"openai", "bedrock"}:
        raise RuntimeError(f"Unsupported MODEL_PROVIDER: {selected}")
    return selected


def openai_structured(prompt: str, context: object, response_model: type[BaseModel],
                      phase: str, metadata: dict | None = None, max_tokens: int = 1200) -> BaseModel:
    model = os.getenv("OPENAI_FAST_MODEL") or DEFAULT_OPENAI_MODEL
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is required for agent execution")
    began = started()
    try:
        response = OpenAI(timeout=90, max_retries=0).responses.parse(
            model=model, instructions=prompt,
            input=[{"role": "user", "content": json.dumps(context, default=str)}],
            text_format=response_model, max_output_tokens=max_tokens, store=False,
            **({"reasoning": {"effort": "none"}} if model == "gpt-6-luna" else {}))
    except Exception as exc:
        record_model_call(metadata or {}, phase, "openai", model, began, error=exc)
        raise
    usage = response.usage
    record_model_call(metadata or {}, phase, "openai", model, began,
        response={"usage": {"inputTokens": getattr(usage, "input_tokens", None),
                            "outputTokens": getattr(usage, "output_tokens", None)}})
    if response.output_parsed is None:
        raise RuntimeError("Model returned no structured decision")
    return response.output_parsed
