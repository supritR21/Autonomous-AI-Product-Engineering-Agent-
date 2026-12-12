"""Model usage records without prompts, responses or credentials."""
import logging
import os
from datetime import datetime, timezone
from time import monotonic
from uuid import uuid4

from .database import SessionLocal
from .models import ModelCall

logger = logging.getLogger(__name__)


def started() -> float:
    return monotonic()


def record_model_call(state: dict, phase: str, provider: str, model_id: str,
                      began: float, response: dict | None = None, error: Exception | None = None):
    if not state.get("organisation_id") or not state.get("issue_id"):
        return
    usage = (response or {}).get("usage", {})
    input_tokens = usage.get("inputTokens")
    output_tokens = usage.get("outputTokens")
    cost = None
    try:
        input_rate = os.getenv("MODEL_INPUT_USD_PER_MILLION")
        output_rate = os.getenv("MODEL_OUTPUT_USD_PER_MILLION")
        if input_rate and output_rate and input_tokens is not None and output_tokens is not None:
            cost = (input_tokens * float(input_rate) + output_tokens * float(output_rate)) / 1_000_000
    except ValueError:
        logger.warning("model_pricing_config_invalid phase=%s", phase)
    try:
        with SessionLocal.begin() as db:
            db.add(ModelCall(id=str(uuid4()), organisation_id=state["organisation_id"],
                issue_id=state["issue_id"], run_id=state.get("run_id"), phase=phase,
                provider=provider, model_id=model_id, status="failed" if error else "success",
                input_tokens=input_tokens, output_tokens=output_tokens, estimated_cost_usd=cost,
                duration_ms=round((monotonic() - began) * 1000),
                error_type=type(error).__name__ if error else None,
                created_at=datetime.now(timezone.utc)))
    except Exception as exc:
        logger.warning("model_usage_record_failed phase=%s error_type=%s", phase, type(exc).__name__)
