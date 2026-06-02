"""
API Gateway — JWT, routing, rate limit. Порт 8100
python gateway.py
"""

from __future__ import annotations

import sys
import time
from collections import defaultdict
from pathlib import Path

import grpc
import requests
from flask import Flask, g, jsonify, request

ROOT = Path(__file__).resolve().parents[1]
TASK1 = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(TASK1) not in sys.path:
    sys.path.insert(0, str(TASK1))

import progress_pb2
import progress_pb2_grpc
from common.auth_util import create_token, decode_token
from common.tracing_util import log_event, new_request_id, new_traceparent

PORT = 8100
COURSE_URL = "http://127.0.0.1:8101"
REC_URLS = [
    "http://127.0.0.1:8103",
    "http://127.0.0.1:8104",
]
PROGRESS_ADDR = "localhost:50051"

_rate: dict[str, list[float]] = defaultdict(list)
_rec_rr = 0


def require_jwt():
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None
    return decode_token(auth[7:])


def check_rate_limit(student_id: str, limit: int = 50, window: int = 60) -> bool:
    now = time.time()
    key = student_id
    _rate[key] = [t for t in _rate[key] if now - t < window]
    if len(_rate[key]) >= limit:
        return False
    _rate[key].append(now)
    return True


def pick_recommendation_url() -> str:
    global _rec_rr
    url = REC_URLS[_rec_rr % len(REC_URLS)]
    _rec_rr += 1
    return url


def create_app() -> Flask:
    app = Flask(__name__)

    @app.before_request
    def trace():
        g.request_id = request.headers.get("X-Request-ID") or new_request_id()
        g.traceparent = request.headers.get("traceparent") or new_traceparent()

    @app.post("/api/auth/token")
    def token():
        data = request.get_json(silent=True) or {}
        sid = data.get("student_id", "student1")
        return jsonify({"token": create_token(sid), "student_id": sid})

    @app.get("/api/courses")
    @app.get("/api/courses/<path:subpath>")
    def proxy_courses(subpath: str = ""):
        payload = require_jwt()
        if not payload:
            return jsonify({"error": "неавторизовано"}), 401
        if not check_rate_limit(payload["sub"]):
            return jsonify({"error": "превышен лимит запросов"}), 429
        path = "/courses" + (f"/{subpath}" if subpath else "")
        r = requests.get(
            f"{COURSE_URL}{path}",
            params=request.args,
            headers={"X-Request-ID": g.request_id},
            timeout=5,
        )
        try:
            return jsonify(r.json()), r.status_code
        except Exception:
            return r.text, r.status_code

    @app.post("/api/courses/<path:subpath>")
    def proxy_courses_post(subpath: str):
        payload = require_jwt()
        if not payload:
            return jsonify({"error": "неавторизовано"}), 401
        r = requests.post(
            f"{COURSE_URL}/courses/{subpath}",
            json=request.get_json(),
            headers={"X-Request-ID": g.request_id},
            timeout=5,
        )
        try:
            return jsonify(r.json()), r.status_code
        except Exception:
            return r.text, r.status_code

    @app.post("/api/progress/watch")
    def progress_watch():
        payload = require_jwt()
        if not payload:
            return jsonify({"error": "неавторизовано"}), 401
        data = request.get_json(silent=True) or {}
        channel = grpc.insecure_channel(PROGRESS_ADDR)
        stub = progress_pb2_grpc.ProgressServiceStub(channel)
        resp = stub.MarkLessonWatched(
            progress_pb2.WatchRequest(
                student_id=payload["sub"],
                course_id=data.get("course_id", "c1"),
                lesson_id=data.get("lesson_id", "c1-l1"),
                watch_seconds=int(data.get("watch_seconds", 60)),
                trace_id=g.request_id,
            )
        )
        log_event("gateway", "grpc_progress", request_id=g.request_id, traceparent=g.traceparent)
        channel.close()
        return jsonify(
            {
                "lessons_watched": resp.lessons_watched,
                "completion_percent": resp.completion_percent,
                "streak_days": resp.streak_days,
            }
        )

    @app.get("/api/progress/<course_id>")
    def progress_get(course_id: str):
        payload = require_jwt()
        if not payload:
            return jsonify({"error": "неавторизовано"}), 401
        channel = grpc.insecure_channel(PROGRESS_ADDR)
        stub = progress_pb2_grpc.ProgressServiceStub(channel)
        resp = stub.GetCourseProgress(
            progress_pb2.ProgressRequest(
                student_id=payload["sub"], course_id=course_id
            )
        )
        channel.close()
        return jsonify(
            {
                "completion_percent": resp.completion_percent,
                "lessons_watched": resp.lessons_watched,
                "lessons_total": resp.lessons_total,
            }
        )

    @app.get("/api/recommendations")
    def recommendations():
        payload = require_jwt()
        if not payload:
            return jsonify({"error": "неавторизовано"}), 401
        url = pick_recommendation_url()
        r = requests.get(
            f"{url}/recommendations/{payload['sub']}",
            headers={"X-Request-ID": g.request_id},
            timeout=5,
        )
        return jsonify(r.json()), r.status_code

    @app.get("/dashboard/student/<student_id>")
    def dashboard(student_id: str):
        token = require_jwt()
        if not token or token["sub"] != student_id:
            return jsonify({"error": "неавторизовано"}), 401
        courses = requests.get(f"{COURSE_URL}/courses", timeout=3).json()
        current = courses[0] if courses else {}
        channel = grpc.insecure_channel(PROGRESS_ADDR)
        stub = progress_pb2_grpc.ProgressServiceStub(channel)
        prog = stub.GetCourseProgress(
            progress_pb2.ProgressRequest(student_id=student_id, course_id=current.get("course_id", "c1"))
        )
        channel.close()
        rec_url = pick_recommendation_url()
        recs = requests.get(f"{rec_url}/recommendations/{student_id}", timeout=3).json()
        return jsonify(
            {
                "student_id": student_id,
                "current_course": current,
                "completion_percent": prog.completion_percent,
                "lessons_watched": prog.lessons_watched,
                "recommendations": recs.get("items", []),
                "dropout_risk": recs.get("dropout_risk", 0),
                "request_id": g.request_id,
            }
        )

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "service": "gateway"})

    return app


if __name__ == "__main__":
    print(f"API Gateway http://127.0.0.1:{PORT}")
    print("POST /api/auth/token  body: {student_id: student1}")
    print("Header: Authorization: Bearer <token>")
    create_app().run(host="127.0.0.1", port=PORT, debug=False)
