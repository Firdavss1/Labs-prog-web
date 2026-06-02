"""
Collector — внешний источник ThingSpeak → Kafka sensor-stream.

python collector.py --source thingspeak --channel 2427201
python collector.py --source synthetic
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.event_bus import produce
from common.tracing_util import log_event, new_request_id

THINGSPEAK_URL = "https://api.thingspeak.com/channels/{channel}/feeds.json?results=1"


def map_thingspeak(channel: str, feed: dict) -> list[dict]:
    events = []
    ts = feed.get("created_at", datetime.now(timezone.utc).isoformat())
    mapping = [
        ("field1", "temperature"),
        ("field2", "humidity"),
        ("field3", "co2"),
        ("field4", "light"),
    ]
    for field, metric in mapping:
        if feed.get(field) not in (None, ""):
            try:
                events.append(
                    {
                        "sensor_id": f"EXT-TS-{channel}-{metric.upper()}",
                        "room_id": f"CAMPUS-EXT-{channel}",
                        "metric": metric,
                        "value": float(feed[field]),
                        "timestamp": ts,
                    }
                )
            except ValueError:
                pass
    return events


def fetch_thingspeak(channel: str) -> list[dict]:
    url = THINGSPEAK_URL.format(channel=channel)
    r = requests.get(url, timeout=10)
    r.raise_for_status()
    feeds = r.json().get("feeds", [])
    if not feeds:
        return []
    return map_thingspeak(channel, feeds[-1])


def synthetic_event(i: int) -> dict:
    return {
        "sensor_id": f"SYN-{i % 5}",
        "room_id": f"room-{100 + (i % 3)}",
        "metric": ["temperature", "co2", "motion"][i % 3],
        "value": [22.0 + i % 10, 800 + i * 50, 1][i % 3],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--source", choices=["thingspeak", "synthetic"], default="synthetic")
    p.add_argument("--channel", default="2427201")
    p.add_argument("--interval", type=int, default=5)
    args = p.parse_args()

    max_events = int(os.environ.get("COLLECTOR_MAX", "12"))
    print(f"Collector source={args.source} interval={args.interval}s max={max_events}")
    count = 0
    while count < max_events:
        rid = new_request_id()
        if args.source == "thingspeak":
            try:
                events = fetch_thingspeak(args.channel)
            except Exception as exc:
                print(f"ThingSpeak error: {exc}")
                events = [synthetic_event(count)]
        else:
            events = [synthetic_event(count)]

        for ev in events:
            produce("sensor-stream", ev, key=ev["room_id"], headers={"X-Request-ID": rid, "source": args.source})
            log_event("collector", "published", request_id=rid, metric=ev["metric"], value=ev["value"])
            count += 1
            print(f"  [{count}] {ev['metric']}={ev['value']}")
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
