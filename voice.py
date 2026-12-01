"""
voice.py
Text-to-speech announcements with cooldown so the same warning isn't
repeated every frame. Runs speech on a background thread so it never
blocks the video pipeline.
"""

import logging
import queue
import threading
import time

import config

logger = logging.getLogger("obstacle_assistance.voice")


class VoiceAnnouncer:
    def __init__(self, cooldown=None, distance_delta=None, rate=None, enabled=None):
        self.cooldown = config.VOICE_COOLDOWN if cooldown is None else cooldown
        self.distance_delta = config.VOICE_DISTANCE_DELTA if distance_delta is None else distance_delta
        self.rate = config.VOICE_RATE if rate is None else rate
        self.enabled = config.VOICE_ENABLED if enabled is None else enabled

        self._last_object = None
        self._last_distance = None
        self._last_spoken_at = 0.0
        self._lock = threading.Lock()

        self._queue = queue.Queue(maxsize=10)
        self._engine = None
        self._engine_ok = False
        self._stop_event = threading.Event()

        if self.enabled:
            self._init_engine()

        self._worker = threading.Thread(target=self._run, daemon=True)
        self._worker.start()

    def _init_engine(self):
        try:
            import pyttsx3
            self._engine = pyttsx3.init()
            self._engine.setProperty("rate", self.rate)
            self._engine_ok = True
            logger.info("TTS engine initialized (pyttsx3)")
        except Exception as exc:  # pragma: no cover - environment dependent
            self._engine_ok = False
            logger.warning("TTS engine unavailable, voice output disabled: %s", exc)

    def _run(self):
        while not self._stop_event.is_set():
            try:
                text = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue
            self._speak_now(text)

    def _speak_now(self, text):
        if not self._engine_ok or self._engine is None:
            logger.info("[VOICE-DISABLED] %s", text)
            return
        try:
            self._engine.say(text)
            self._engine.runAndWait()
            logger.info("[VOICE] %s", text)
        except Exception as exc:  # pragma: no cover
            logger.warning("TTS failed, disabling voice for this session: %s", exc)
            self._engine_ok = False

    @staticmethod
    def build_message(object_name, distance, risk):
        distance_text = f"{distance:.0f} centimeters" if distance is not None else "unknown distance"
        message = f"{object_name} detected at {distance_text}."
        if risk == "CRITICAL":
            message += " Critical obstacle."
        return message

    def announce(self, object_name, distance, risk):
        """
        Queue a spoken warning if it passes the cooldown / delta-change rules.
        Safe to call from the detection thread on every processed frame.
        """
        if not object_name:
            return False

        now = time.time()
        with self._lock:
            same_object = object_name == self._last_object
            distance_changed = (
                self._last_distance is None
                or distance is None
                or abs((distance or 0) - (self._last_distance or 0)) >= self.distance_delta
            )
            cooled_down = (now - self._last_spoken_at) >= self.cooldown

            if same_object and not distance_changed and not cooled_down:
                return False  # suppressed: same object, roughly same distance, still cooling down

            self._last_object = object_name
            self._last_distance = distance
            self._last_spoken_at = now

        message = self.build_message(object_name, distance, risk)
        try:
            self._queue.put_nowait(message)
        except queue.Full:
            logger.debug("Voice queue full, dropping message: %s", message)
        return True

    def shutdown(self):
        self._stop_event.set()
