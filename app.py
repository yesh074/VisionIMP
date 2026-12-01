"""
app.py
Flask application entry point.

Wires together:
    CameraStream        (ESP32-CAM MJPEG stream)
    RoboflowDetector     (object detection, controlled inference rate)
    DistanceSensor       (Arduino UNO + HC-SR04, over serial)
    risk_engine           (combines object + confidence + distance -> risk)
    VoiceAnnouncer        (pyttsx3, with cooldown)
    AlertLog              (recent alerts for the dashboard)

Run with:
    py app.py
"""

import logging
import os
import time
from threading import Thread, Lock

import cv2
from flask import Flask, Response, jsonify, render_template

import config
import risk_engine
from alerts import alert_log
from camera import CameraStream
from distance_sensor import DistanceSensor
from roboflow_detector import RoboflowDetector
from voice import VoiceAnnouncer

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------
os.makedirs(config.LOG_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(config.LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("obstacle_assistance.app")

# ---------------------------------------------------------------------------
# Flask app + hardware/service singletons
# ---------------------------------------------------------------------------
app = Flask(__name__)

camera_stream = CameraStream()
distance_sensor = DistanceSensor()
detector = RoboflowDetector(camera_stream)
voice = VoiceAnnouncer()

_state_lock = Lock()
_latest_state = {
    "object": None,
    "confidence": 0.0,
    "distance": None,
    "risk": "UNKNOWN",
}


def fusion_loop():
    """
    Background loop: combine the latest Roboflow detection with the latest
    ultrasonic distance reading, compute risk, log it, and trigger voice
    warnings. Runs independently of the HTTP request cycle.
    """
    logger.info("Fusion loop started")
    last_logged_risk = None
    while True:
        try:
            detection = detector.get_latest_detection()
            distance = distance_sensor.get_distance()

            if detection is not None:
                result = risk_engine.calculate_risk(
                    detection["class"], detection["confidence"], distance
                )
            else:
                result = risk_engine.calculate_risk(None, 0.0, distance)

            with _state_lock:
                _latest_state.update(result)

            if result["confirmed"] and result["object"]:
                if result["risk"] != last_logged_risk:
                    logger.info(
                        "[DETECTION] %s %.0f%% | [DISTANCE] %s cm | [RISK] %s",
                        result["object"],
                        result["confidence"] * 100,
                        result["distance"] if result["distance"] is not None else "N/A",
                        result["risk"],
                    )
                    last_logged_risk = result["risk"]

                alert_log.add(result["object"], result["distance"], result["risk"])
                voice.announce(result["object"], result["distance"], result["risk"])

        except Exception as exc:
            logger.exception("Fusion loop error: %s", exc)

        time.sleep(0.2)


Thread(target=fusion_loop, daemon=True).start()


def generate_video_frames():
    """MJPEG generator for /video_feed. Streams the latest annotated frame."""
    while True:
        frame = detector.get_annotated_frame()
        if frame is None:
            time.sleep(0.1)
            continue
        ok, buffer = cv2.imencode(".jpg", frame)
        if not ok:
            continue
        frame_bytes = buffer.tobytes()
        yield (b"--frame\r\n"
               b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n")
        time.sleep(1 / 20.0)  # cap the browser-facing stream at ~20fps


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("dashboard.html")


@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")


@app.route("/video_feed")
def video_feed():
    return Response(generate_video_frames(),
                     mimetype="multipart/x-mixed-replace; boundary=frame")


@app.route("/api/status")
def api_status():
    return jsonify({
        "camera": camera_stream.connected,
        "arduino": distance_sensor.connected,
        "roboflow": detector.connected,
        "test_mode": config.TEST_MODE,
    })


@app.route("/api/detection")
def api_detection():
    with _state_lock:
        state = dict(_latest_state)
    return jsonify({
        "object": state["object"],
        "confidence": state["confidence"],
        "distance": state["distance"],
        "risk": state["risk"],
    })


@app.route("/api/distance")
def api_distance():
    return jsonify({"distance": distance_sensor.get_distance()})


@app.route("/api/alerts")
def api_alerts():
    return jsonify({"alerts": alert_log.recent()})


if __name__ == "__main__":
    logger.info("Starting AI Obstacle Assistance server (TEST_MODE=%s)", config.TEST_MODE)
    app.run(host=config.FLASK_HOST, port=config.FLASK_PORT, debug=config.FLASK_DEBUG, threaded=True)
