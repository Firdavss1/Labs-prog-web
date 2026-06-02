"""X-Request-ID / traceparent + JSON logging."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)
logger = logging.getLogger("lab10")


def new_request_id() -> str:
    return uuid.uuid4().hex


def new_traceparent() -> str:
    trace_id = uuid.uuid4().hex
    span_id = uuid.uuid4().hex[:16]
    return f"00-{trace_id}-{span_id}-01"


def log_event(service: str, event: str, **fields) -> None:
    record = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "service": service,
        "event": event,
        **fields,
    }
    logger.info(json.dumps(record, ensure_ascii=False))
