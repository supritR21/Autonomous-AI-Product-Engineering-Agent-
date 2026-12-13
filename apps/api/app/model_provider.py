"""Structured OpenAI calls shared by workflow stages, with bounded cost and logging."""
import json
import logging
import os
from time import sleep

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI
from pydantic import BaseModel, ValidationError

from .observability import record_model_call, started


DEFAULT_OPENAI_MODEL = "gpt-6-luna"
logger = logging.getLogger(__name__)


class StructuredOutputFailure(RuntimeError):
    def __init__(self, category: str, phase: str | None = None):
        self.category = category
        self.phase = phase
        stage = f"The {phase} model response" if phase else "The model response"
        super().__init__(f"{stage} could not be used ({category}). Retry the workflow.")


def _refused(response: object) -> bool:
    for item in getattr(response, "output", []) or []:
        for content in getattr(item, "content", []) or []:
            if getattr(content, "type", None) == "refusal":
                return True
    return False


def _transient(exc: Exception) -> bool:
    if isinstance(exc, (APIConnectionError, APITimeoutError)):
        return True
    return isinstance(exc, APIStatusError) and (exc.status_code == 429 or exc.status_code >= 500) \
        and getattr(exc, "code", None) not in {"insufficient_quota", "billing_hard_limit_reached"}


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
        if not suffix or len(suffix) > 500 or any(char in suffix for char in "{}[]"):
            return None
        return response_model.model_validate(value)
    except (ValueError, ValidationError):
        return None


def invalid_json_shape(error: ValidationError) -> dict[str, object]:
    details = error.errors()
    raw = details[0].get("input") if details and details[0].get("type") == "json_invalid" else None
    if not isinstance(raw, str):
        return {"input_type": type(raw).__name__}
    stripped = raw.lstrip()
    shape: dict[str, object] = {"characters": len(raw), "starts_object": stripped.startswith("{")}
    if stripped.startswith("{"):
        try:
            _, end = json.JSONDecoder().raw_decode(stripped)
            suffix = stripped[end:].strip()
            shape.update({"leading_object": True, "suffix_characters": len(suffix),
                          "suffix_structural": any(char in suffix for char in "{}[]")})
        except ValueError:
            shape["leading_object"] = False
    return shape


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
    client = OpenAI(timeout=90, max_retries=0)
    state = metadata or {}
    for attempt in range(2):
        began = started()
        try:
            response = client.responses.parse(
                model=model, instructions=prompt if attempt == 0 else
                    prompt + "\nReturn exactly one response matching the supplied schema, without trailing text.",
                input=[{"role": "user", "content": json.dumps(context, default=str)}],
                text_format=response_model, max_output_tokens=max_tokens, store=False,
                **({"reasoning": {"effort": "none"}} if model == "gpt-6-luna" else {}))
            usage = getattr(response, "usage", None)
            actual_model = getattr(response, "model", None) or model
            usage_record = {"usage": {"inputTokens": getattr(usage, "input_tokens", None),
                                      "outputTokens": getattr(usage, "output_tokens", None)}}
            if _refused(response):
                failure = StructuredOutputFailure("refusal", phase)
                record_model_call(state, phase, "openai", actual_model, began, response=usage_record, error=failure)
                raise failure
            if getattr(response, "status", "completed") == "incomplete":
                failure = StructuredOutputFailure("incomplete", phase)
                record_model_call(state, phase, "openai", actual_model, began, response=usage_record, error=failure)
                raise failure
            if response.output_parsed is None:
                failure = StructuredOutputFailure("missing_output", phase)
                record_model_call(state, phase, "openai", actual_model, began, response=usage_record, error=failure)
                raise failure
            if not isinstance(response.output_parsed, response_model):
                failure = StructuredOutputFailure("schema_mismatch", phase)
                record_model_call(state, phase, "openai", actual_model, began, response=usage_record, error=failure)
                raise failure
            record_model_call(state, phase, "openai", actual_model, began, response=usage_record)
            return response.output_parsed
        except ValidationError as exc:
            recovered = recover_single_json(exc, response_model)
            if recovered is not None:
                logger.warning("model_json_suffix_recovered phase=%s model=%s run_id=%s attempt=%s",
                               phase, model, state.get("run_id"), attempt + 1)
                record_model_call(state, phase, "openai", model, began)
                return recovered
            categories = sorted({str(item.get("type")) for item in exc.errors()})
            logger.warning("model_validation_failed phase=%s model=%s run_id=%s attempt=%s errors=%s",
                           phase, model, state.get("run_id"), attempt + 1, categories)
            if "json_invalid" in categories:
                logger.warning("model_json_shape phase=%s model=%s run_id=%s shape=%s",
                               phase, model, state.get("run_id"), invalid_json_shape(exc))
            record_model_call(state, phase, "openai", model, began, error=exc)
            if attempt == 1:
                raise StructuredOutputFailure("validation", phase) from None
        except StructuredOutputFailure as exc:
            logger.warning("model_response_failed phase=%s model=%s run_id=%s attempt=%s category=%s",
                           phase, model, state.get("run_id"), attempt + 1, exc.category)
            if exc.category == "refusal" or attempt == 1:
                raise
        except Exception as exc:
            logger.warning("model_provider_failed phase=%s model=%s run_id=%s attempt=%s error_type=%s",
                           phase, model, state.get("run_id"), attempt + 1, type(exc).__name__)
            record_model_call(state, phase, "openai", model, began, error=exc)
            if attempt == 1 or not _transient(exc):
                raise
            sleep(0.5 * (2 ** attempt))
    raise StructuredOutputFailure("validation", phase)
