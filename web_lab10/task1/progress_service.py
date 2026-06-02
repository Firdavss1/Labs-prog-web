"""
Progress Service — gRPC. Порт 50051
python progress_service.py
"""

from __future__ import annotations

import sys
from concurrent import futures
from datetime import date, datetime, timezone
from pathlib import Path

import grpc

ROOT = Path(__file__).resolve().parents[1]
TASK1 = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(TASK1) not in sys.path:
    sys.path.insert(0, str(TASK1))

import progress_pb2
import progress_pb2_grpc
from common.event_bus import produce
from common.tracing_util import log_event

PORT = 50051
LESSONS_TOTAL = {"c1": 5, "c2": 4}

# student -> course -> set of lesson ids
_watched: dict[str, dict[str, set[str]]] = {}
_stats: dict[str, dict] = {}


def _student_stats(student_id: str) -> dict:
    if student_id not in _stats:
        _stats[student_id] = {
            "streak_days": 1,
            "total_watch_seconds": 0,
            "last_activity": datetime.now(timezone.utc).isoformat(),
            "last_date": date.today().isoformat(),
        }
    return _stats[student_id]


class ProgressServicer(progress_pb2_grpc.ProgressServiceServicer):
    def MarkLessonWatched(self, request, context):
        sid = request.student_id
        cid = request.course_id
        lid = request.lesson_id
        _watched.setdefault(sid, {}).setdefault(cid, set()).add(lid)
        st = _student_stats(sid)
        st["total_watch_seconds"] += request.watch_seconds
        today = date.today().isoformat()
        if st.get("last_date") != today:
            st["streak_days"] = st.get("streak_days", 0) + 1
            st["last_date"] = today
        st["last_activity"] = datetime.now(timezone.utc).isoformat()

        produce(
            "learning-events",
            {
                "type": "lesson.watched",
                "student_id": sid,
                "course_id": cid,
                "lesson_id": lid,
                "watch_seconds": request.watch_seconds,
            },
            key=sid,
            headers={"correlation_id": request.trace_id or sid},
        )
        log_event("progress", "lesson_watched", student_id=sid, course_id=cid)

        total = LESSONS_TOTAL.get(cid, 1)
        watched = len(_watched[sid][cid])
        if watched >= total:
            produce(
                "learning-events",
                {"type": "course.completed", "student_id": sid, "course_id": cid},
                key=sid,
            )

        return self.GetCourseProgress(
            progress_pb2.ProgressRequest(student_id=sid, course_id=cid), context
        )

    def GetCourseProgress(self, request, context):
        sid = request.student_id
        cid = request.course_id
        total = LESSONS_TOTAL.get(cid, 1)
        watched = len(_watched.get(sid, {}).get(cid, set()))
        st = _student_stats(sid)
        pct = round(100.0 * watched / total, 1) if total else 0
        return progress_pb2.ProgressResponse(
            student_id=sid,
            course_id=cid,
            lessons_watched=watched,
            lessons_total=total,
            completion_percent=pct,
            streak_days=st["streak_days"],
            last_activity=st["last_activity"],
            total_watch_seconds=st["total_watch_seconds"],
        )

    def GetStudentStats(self, request, context):
        sid = request.student_id
        st = _student_stats(sid)
        courses = len(_watched.get(sid, {}))
        return progress_pb2.StudentStatsResponse(
            student_id=sid,
            streak_days=st["streak_days"],
            total_watch_seconds=st["total_watch_seconds"],
            courses_in_progress=courses,
        )


def serve() -> None:
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=8))
    progress_pb2_grpc.add_ProgressServiceServicer_to_server(ProgressServicer(), server)
    # На Windows [::] часто не работает — только 127.0.0.1
    server.add_insecure_port(f"127.0.0.1:{PORT}")
    server.start()
    print(f"Progress gRPC :{PORT}")
    server.wait_for_termination()


if __name__ == "__main__":
    serve()
