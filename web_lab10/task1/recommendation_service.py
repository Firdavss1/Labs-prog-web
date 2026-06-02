"""
Recommendation Service — Kafka consumer. Порт 8103 (health HTTP)
python recommendation_service.py
"""

from __future__ import annotations

import sys
import threading
from collections import Counter, defaultdict
from pathlib import Path

from flask import Flask, jsonify

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.event_bus import consume_loop
from common.tracing_util import log_event

import os

PORT = int(os.environ.get("PORT", "8103"))
INSTANCE_ID = os.environ.get("INSTANCE_ID", "rec-1")

_recommendations: dict[str, list[dict]] = defaultdict(list)
_popular = Counter()
_dropout_risk: dict[str, float] = {}


def handle_event(event: dict, headers: dict) -> None:
    etype = event.get("type")
    sid = event.get("student_id", "")
    cid = event.get("course_id", "")
    log_event(
        "recommendation",
        "event_received",
        instance=INSTANCE_ID,
        type=etype,
        correlation_id=headers.get("correlation_id"),
    )

    if etype == "lesson.watched":
        _popular[cid] += 1
        _recommendations[sid].append(
            {
                "type": "next_lesson",
                "message": f"Продолжите курс {cid}",
                "course_id": cid,
            }
        )
    elif etype == "course.completed":
        _recommendations[sid].append(
            {
                "type": "next_course",
                "message": "Рекомендуем курс c2: Микросервисы",
                "course_id": "c2",
            }
        )
    elif etype == "student.inactive":
        _dropout_risk[sid] = 0.85
        _recommendations[sid].append(
            {"type": "repeat_topic", "message": "Повторите пройденные уроки"}
        )


def start_consumer() -> None:
    consume_loop("learning-events", f"recommendation-{INSTANCE_ID}", handle_event)


def create_app() -> Flask:
    app = Flask(__name__)

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "service": "recommendation", "instance": INSTANCE_ID})

    @app.get("/recommendations/<student_id>")
    def get_recs(student_id: str):
        return jsonify(
            {
                "student_id": student_id,
                "items": _recommendations.get(student_id, [])[-10:],
                "dropout_risk": _dropout_risk.get(student_id, 0.1),
                "popular_courses": _popular.most_common(5),
                "instance": INSTANCE_ID,
            }
        )

    return app


if __name__ == "__main__":
    threading.Thread(target=start_consumer, daemon=True).start()
    print(f"Recommendation Service http://127.0.0.1:{PORT} ({INSTANCE_ID})")
    create_app().run(host="127.0.0.1", port=PORT, debug=False, use_reloader=False)
