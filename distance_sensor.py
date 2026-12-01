"""
distance_sensor.py
Reads ultrasonic distance data from the Arduino UNO over serial.

Expected line format from the Arduino sketch (hardware/arduino_ultrasonic):
    DISTANCE:75.4
    DISTANCE:-1        (no valid reading)

Runs in a background thread so serial I/O never blocks the Flask app or
the video pipeline. Reconnects automatically if the Arduino is unplugged.
"""

import logging
import re
import threading
import time

import config

logger = logging.getLogger("obstacle_assistance.distance")

_LINE_RE = re.compile(r"DISTANCE:(-?\d+(?:\.\d+)?)")


class DistanceSensor:
    def __init__(self, port=None, baudrate=None, timeout=None, test_mode=None):
        self.port = config.ARDUINO_PORT if port is None else port
        self.baudrate = config.ARDUINO_BAUDRATE if baudrate is None else baudrate
        self.timeout = config.ARDUINO_TIMEOUT if timeout is None else timeout
        self.test_mode = config.TEST_MODE if test_mode is None else test_mode

        self._serial = None
        self._connected = False
        self._latest_distance = -1.0
        self._lock = threading.Lock()
        self._stop_event = threading.Event()

        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    # -- public API ---------------------------------------------------
    @property
    def connected(self):
        with self._lock:
            return self._connected

    def get_distance(self):
        """Latest distance in cm, or -1.0 if unavailable."""
        with self._lock:
            return self._latest_distance

    def shutdown(self):
        self._stop_event.set()
        if self._serial is not None:
            try:
                self._serial.close()
            except Exception:
                pass

    # -- internal -------------------------------------------------------
    def _run(self):
        if self.test_mode:
            self._run_test_mode()
            return
        self._run_hardware_mode()

    def _run_test_mode(self):
        """Simulate a slowly oscillating distance so the dashboard is testable
        without any hardware attached."""
        import math
        logger.info("DistanceSensor running in TEST_MODE (simulated data)")
        with self._lock:
            self._connected = True
        t0 = time.time()
        while not self._stop_event.is_set():
            elapsed = time.time() - t0
            simulated = 80 + 60 * math.sin(elapsed / 3.0)  # oscillates ~20-140cm
            with self._lock:
                self._latest_distance = max(2.0, simulated)
            time.sleep(0.2)

    def _run_hardware_mode(self):
        try:
            import serial
        except ImportError:
            logger.error("pyserial not installed; cannot read Arduino. pip install pyserial")
            with self._lock:
                self._connected = False
            return

        while not self._stop_event.is_set():
            try:
                self._serial = serial.Serial(self.port, self.baudrate, timeout=self.timeout)
                time.sleep(2)  # allow Arduino auto-reset to settle
                with self._lock:
                    self._connected = True
                logger.info("Arduino connected on %s", self.port)
                self._read_loop()
            except Exception as exc:
                with self._lock:
                    self._connected = False
                    self._latest_distance = -1.0
                logger.warning("Arduino unavailable on %s (%s). Retrying in 3s...", self.port, exc)
                time.sleep(3)

    def _read_loop(self):
        import serial  # noqa: F401  (already confirmed importable above)
        while not self._stop_event.is_set():
            try:
                raw = self._serial.readline().decode("utf-8", errors="ignore").strip()
            except Exception as exc:
                logger.warning("Serial read error: %s", exc)
                with self._lock:
                    self._connected = False
                return  # break out to outer reconnect loop

            if not raw:
                continue

            match = _LINE_RE.search(raw)
            if not match:
                continue  # ignore any unexpected/debug lines

            try:
                value = float(match.group(1))
            except ValueError:
                continue

            with self._lock:
                self._latest_distance = value
