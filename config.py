"""
config.py
Central configuration for the AI Obstacle Assistance system.
All secrets/environment-specific values come from .env (never hardcoded).
"""

import os
from dotenv import load_dotenv

load_dotenv()


def _get_bool(name, default=False):
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


def _get_float(name, default):
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _get_int(name, default):
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------------------
# Core mode
# ---------------------------------------------------------------------------
TEST_MODE = _get_bool("TEST_MODE", False)

# ---------------------------------------------------------------------------
# Roboflow
# ---------------------------------------------------------------------------
ROBOFLOW_API_KEY = os.getenv("ROBOFLOW_API_KEY", "")
ROBOFLOW_MODEL_ID = os.getenv("ROBOFLOW_MODEL_ID", "forblind-p23lj/1")
ROBOFLOW_API_URL = os.getenv("ROBOFLOW_API_URL", "https://detect.roboflow.com")

# ---------------------------------------------------------------------------
# ESP32-CAM
# ---------------------------------------------------------------------------
ESP32_STREAM_URL = os.getenv("ESP32_STREAM_URL", "http://192.168.1.100:81/stream")

# ---------------------------------------------------------------------------
# Arduino / Serial
# ---------------------------------------------------------------------------
ARDUINO_PORT = os.getenv("ARDUINO_PORT", "COM3")
ARDUINO_BAUDRATE = _get_int("ARDUINO_BAUDRATE", 9600)
ARDUINO_TIMEOUT = _get_float("ARDUINO_TIMEOUT", 1.0)

# ---------------------------------------------------------------------------
# Detection / inference tuning
# ---------------------------------------------------------------------------
CONFIDENCE_THRESHOLD = _get_float("CONFIDENCE_THRESHOLD", 0.50)
INFERENCE_FPS = _get_float("INFERENCE_FPS", 3.0)          # inference frames per second
FRAME_RESIZE_WIDTH = _get_int("FRAME_RESIZE_WIDTH", 640)  # resize before sending to Roboflow

VALID_CLASSES = ["Chair", "Table", "Person", "Stairs"]

# ---------------------------------------------------------------------------
# Risk / distance zones (centimeters)
# ---------------------------------------------------------------------------
DISTANCE_CRITICAL_MAX = _get_float("DISTANCE_CRITICAL_MAX", 30)
DISTANCE_HIGH_MAX = _get_float("DISTANCE_HIGH_MAX", 60)
DISTANCE_MEDIUM_MAX = _get_float("DISTANCE_MEDIUM_MAX", 100)

# ---------------------------------------------------------------------------
# Voice
# ---------------------------------------------------------------------------
VOICE_COOLDOWN = _get_float("VOICE_COOLDOWN", 3.0)          # seconds
VOICE_DISTANCE_DELTA = _get_float("VOICE_DISTANCE_DELTA", 15)  # cm change that forces a re-announce
VOICE_RATE = _get_int("VOICE_RATE", 165)
VOICE_ENABLED = _get_bool("VOICE_ENABLED", True)

# ---------------------------------------------------------------------------
# Alerts log
# ---------------------------------------------------------------------------
MAX_ALERTS = _get_int("MAX_ALERTS", 50)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOG_DIR = os.getenv("LOG_DIR", "logs")
LOG_FILE = os.path.join(LOG_DIR, "system.log")

# ---------------------------------------------------------------------------
# Flask
# ---------------------------------------------------------------------------
FLASK_HOST = os.getenv("FLASK_HOST", "0.0.0.0")
FLASK_PORT = _get_int("FLASK_PORT", 5000)
FLASK_DEBUG = _get_bool("FLASK_DEBUG", False)
