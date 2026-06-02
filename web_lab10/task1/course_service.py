"""
Course Service — REST каталог курсов. Порт 8101
python course_service.py
"""

from __future__ import annotations

import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from flask import Flask, jsonify, request

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.tracing_util import log_event, new_request_id

PORT = 8101

COURSES = {
    "c1": {
        "course_id": "c1",
        "title": "Python для начинающих",
        "category": "programming",
        "lessons_count": 5,
        "difficulty": "beginner",
    },
    "c2": {
        "course_id": "c2",
        "title": "Микросервисы",
        "category": "architecture",
        "lessons_count": 4,
        "difficulty": "advanced",
    },
}

LESSONS = {
    "c1": [f"c1-l{i}" for i in range(1, 6)],
    "c2": [f"c2-l{i}" for i in range(1, 5)],
}

ENROLLMENTS: dict[str, set[str]] = {}


def create_app() -> Flask:
    app = Flask(__name__)

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "service": "course"})

    @app.get("/courses")
    def list_courses():
        rid = request.headers.get("X-Request-ID", new_request_id())
        log_event("course", "list_courses", request_id=rid)
        return jsonify([COURSES[c] for c in COURSES])

    @app.get("/courses/<course_id>")
    def get_course(course_id: str):
        course = COURSES.get(course_id)
        if not course:
            return jsonify({"error": "не найдено"}), 404
        return jsonify(course)

    @app.get("/courses/<course_id>/lessons")
    def get_lessons(course_id: str):
        if course_id not in COURSES:
            return jsonify({"error": "не найдено"}), 404
        return jsonify({"course_id": course_id, "lessons": LESSONS.get(course_id, [])})

    @app.post("/courses/<course_id>/enroll")
    def enroll(course_id: str):
        data = request.get_json(silent=True) or {}
        student_id = data.get("student_id")
        if not student_id or course_id not in COURSES:
            return jsonify({"error": "неверный запрос"}), 400
        ENROLLMENTS.setdefault(student_id, set()).add(course_id)
        return jsonify({"ok": True, "student_id": student_id, "course_id": course_id})

    return app


if __name__ == "__main__":
    print(f"Course Service http://127.0.0.1:{PORT}")
    create_app().run(host="127.0.0.1", port=PORT, debug=False)
