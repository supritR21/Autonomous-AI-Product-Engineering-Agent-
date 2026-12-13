"""Structured OpenAI calls shared by workflow stages, with bounded cost and logging."""
import json
import logging
import os

from openai import OpenAI
from pydantic import BaseModel, ValidationError

from .observability import record_model_call, started


DEFAULT_OPENAI_MODEL = "gpt-6-luna"
logger = logging.getLogger(__name__)


def recover_single_json(error: ValidationError, response_model: type[BaseModel]) -> BaseModel | None:
    """Accept one schema-valid object if a model appended a short stray token."""
    details = error.errors()
    if not details or details[0].get("type") != "json_invalid":
        return None
    raw = details[0].get("input")
    if not isinstance(raw, str) or not raw.lstrip().startswith("{"):
        return None
    try:
        value, end = json.JSONDecoder().raw_decode(raw.lstrip())
        suffix = raw.lstrip()[end:].strip()
        if not suffix or len(suffix) > 32 or any(char in suffix for char in "{}[]"):
            return None
        return response_model.model_validate(value)
    except (ValueError, ValidationError):
        return None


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
    except ValidationError as exc:
        recovered = recover_single_json(exc, response_model)
        if recovered is not None:
            logger.warning("model_structured_response_recovered phase=%s model=%s", phase, model)
            record_model_call(metadata or {}, phase, "openai", model, began)
            return recovered
        record_model_call(metadata or {}, phase, "openai", model, began, error=exc)
        raise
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
