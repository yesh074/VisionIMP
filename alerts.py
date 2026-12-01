"""
alerts.py
Rolling, thread-safe alert history shown on the dashboard ("RECENT ALERTS").
"""

import threading
import time
from collections import deque

import config


class AlertLog:
    def __init__(self, max_alerts=None):
        self.max_alerts = config.MAX_ALERTS if max_alerts is None else max_alerts
        self._alerts = deque(maxlen=self.max_alerts)
        self._lock = threading.Lock()

    def add(self, object_name, distance, risk):
        if not object_name:
            return
        entry = {
            "time": time.strftime("%H:%M:%S"),
            "timestamp": time.time(),
            "object": object_name,
            "distance": distance,
            "risk": risk,
            "message": f"{object_name} detected at {distance:.0f} cm" if distance is not None
            else f"{object_name} detected",
        }
        with self._lock:
            self._alerts.appendleft(entry)

    def recent(self, limit=20):
        with self._lock:
            return list(self._alerts)[:limit]


alert_log = AlertLog()
