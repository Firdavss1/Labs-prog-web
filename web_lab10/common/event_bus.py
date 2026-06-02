"""
Шина событий между микросервисами.

  EVENT_BUS=file    — локальная очередь SQLite (для run.py, несколько процессов) — по умолчанию
  EVENT_BUS=redis   — общая очередь через Redis
  EVENT_BUS=memory  — только внутри одного процесса
  EVENT_BUS=kafka   — настоящий Kafka
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
import uuid
from collections import defaultdict
from typing import Any, Callable

import redis

_memory_topics: dict[str, list[dict]] = defaultdict(list)
_memory_lock = __import__("threading").Lock()
_memory_groups: dict[str, dict[str, int]] = defaultdict(dict)

_redis_client: redis.Redis | None = None


def bus_mode() -> str:
    return os.environ.get("EVENT_BUS", "file").lower()


def use_kafka() -> bool:
    return bus_mode() == "kafka"


def use_redis_bus() -> bool:
    return bus_mode() == "redis"


def use_file_bus() -> bool:
    return bus_mode() == "file"


def _sqlite_path() -> str:
    return os.environ.get("EVENT_BUS_FILE", ".lab10_event_bus.sqlite3")


def _sqlite() -> sqlite3.Connection:
    conn = sqlite3.connect(_sqlite_path(), timeout=10)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS event_queue (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL,
            key TEXT,
            value TEXT NOT NULL,
            headers TEXT NOT NULL,
            created_at REAL NOT NULL
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_event_queue_topic_id ON event_queue(topic, id)")
    return conn


def _redis() -> redis.Redis:
    global _redis_client
    if _redis_client is None:
        url = os.environ.get("REDIS_URL", "redis://localhost:6379/2")
        _redis_client = redis.from_url(url, decode_responses=True)
        _redis_client.ping()
    return _redis_client


def _queue_key(topic: str) -> str:
    return f"lab10:bus:{topic}"


def clear_bus() -> None:
    """Очистить очереди перед полным запуском run.py."""
    if use_file_bus():
        with _sqlite() as conn:
            conn.execute("DELETE FROM event_queue")
        return
    if not use_redis_bus():
        return
    try:
        r = _redis()
        for key in r.scan_iter(match="lab10:bus:*", count=100):
            r.delete(key)
    except redis.RedisError:
        pass


def _headers_dict(headers: list[tuple[str, bytes]] | None) -> dict[str, str]:
    if not headers:
        return {}
    return {k: v.decode() if isinstance(v, bytes) else str(v) for k, v in headers}


def produce(
    topic: str,
    value: dict[str, Any],
    key: str | None = None,
    headers: dict[str, str] | None = None,
) -> None:
    hdrs = dict(headers or {})
    hdrs.setdefault("correlation_id", str(uuid.uuid4()))

    if use_kafka():
        from kafka import KafkaProducer

        payload = json.dumps(value, ensure_ascii=False).encode("utf-8")
        producer = KafkaProducer(
            bootstrap_servers=os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092"),
            acks="all",
            retries=3,
            key_serializer=lambda k: k.encode() if k else None,
            value_serializer=lambda v: v,
        )
        producer.send(
            topic,
            value=payload,
            key=key,
            headers=[(k, v.encode()) for k, v in hdrs.items()],
        )
        producer.flush()
        producer.close()
        return

    if use_redis_bus():
        msg = json.dumps({"value": value, "headers": hdrs, "key": key}, ensure_ascii=False)
        _redis().lpush(_queue_key(topic), msg)
        return

    if use_file_bus():
        with _sqlite() as conn:
            conn.execute(
                "INSERT INTO event_queue(topic, key, value, headers, created_at) VALUES (?, ?, ?, ?, ?)",
                (
                    topic,
                    key,
                    json.dumps(value, ensure_ascii=False),
                    json.dumps(hdrs, ensure_ascii=False),
                    time.time(),
                ),
            )
        return

    with _memory_lock:
        _memory_topics[topic].append(
            {
                "key": key,
                "value": value,
                "headers": hdrs,
                "offset": len(_memory_topics[topic]),
                "timestamp": time.time(),
            }
        )


def consume_loop(
    topic: str,
    group_id: str,
    handler: Callable[[dict[str, Any], dict[str, str]], None],
    poll_interval: float = 0.5,
) -> None:
    if use_kafka():
        from kafka import KafkaConsumer

        consumer = KafkaConsumer(
            topic,
            bootstrap_servers=os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092"),
            group_id=group_id,
            auto_offset_reset="earliest",
            enable_auto_commit=True,
            value_deserializer=lambda v: json.loads(v.decode()),
        )
        for msg in consumer:
            handler(msg.value, _headers_dict(msg.headers))
        return

    if use_redis_bus():
        r = _redis()
        q = _queue_key(topic)
        while True:
            item = r.brpop(q, timeout=2)
            if not item:
                continue
            _, raw = item
            m = json.loads(raw)
            try:
                handler(m["value"], m["headers"])
            except Exception as exc:
                print(f"[DLQ] {topic} error: {exc}")
        return

    if use_file_bus():
        conn = _sqlite()
        while True:
            row = None
            try:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute(
                    "SELECT id, value, headers FROM event_queue WHERE topic = ? ORDER BY id LIMIT 1",
                    (topic,),
                ).fetchone()
                if row:
                    conn.execute("DELETE FROM event_queue WHERE id = ?", (row[0],))
                conn.commit()
            except sqlite3.Error:
                conn.rollback()
                time.sleep(poll_interval)
                continue

            if not row:
                time.sleep(poll_interval)
                continue

            try:
                handler(json.loads(row[1]), json.loads(row[2]))
            except Exception as exc:
                print(f"[DLQ] {topic} error: {exc}")
        return

    while True:
        with _memory_lock:
            start = _memory_groups[group_id].get(topic, 0)
            messages = _memory_topics[topic][start:]
            _memory_groups[group_id][topic] = start + len(messages)
        for m in messages:
            try:
                handler(m["value"], m["headers"])
            except Exception as exc:
                print(f"[DLQ] {topic} error: {exc}")
        time.sleep(poll_interval)


def send_to_dlq(topic: str, original: dict, error: str) -> None:
    produce(f"{topic}-dlq", {"error": error, "original": original})
