"""
roboflow_detector.py
Wraps the Roboflow Inference SDK to run object detection on frames from
the ESP32-CAM, at a controlled inference rate (not every frame), on a
background thread so the live video stream stays smooth.
"""

import logging
import threading
import time

import cv2

import config

logger = logging.getLogger("obstacle_assistance.roboflow")


class RoboflowDetector:
    """
    Consumes frames from a CameraStream, runs Roboflow inference at
    config.INFERENCE_FPS, and exposes the latest detections + an
    annotated frame for the web dashboard.
    """

    def __init__(self, camera_stream, api_key=None, model_id=None,
                 inference_fps=None, test_mode=None):
        self.camera_stream = camera_stream
        self.api_key = config.ROBOFLOW_API_KEY if api_key is None else api_key
        self.model_id = config.ROBOFLOW_MODEL_ID if model_id is None else model_id
        self.inference_fps = config.INFERENCE_FPS if inference_fps is None else inference_fps
        self.test_mode = config.TEST_MODE if test_mode is None else test_mode

        self._client = None
        self._connected = False
        self._last_error = None

        self._latest_detections = []          # list of dicts from Roboflow
        self._latest_annotated_frame = None    # BGR frame with boxes drawn
        self._lock = threading.Lock()
        self._stop_event = threading.Event()

        if not self.test_mode:
            self._init_client()

        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    # -- public API -----------------------------------------------------
    @property
    def connected(self):
        with self._lock:
            return self._connected

    @property
    def last_error(self):
        with self._lock:
            return self._last_error

    def get_latest_detection(self):
        """Return the single highest-confidence current detection, or None."""
        with self._lock:
            detections = list(self._latest_detections)
        if not detections:
            return None
        return max(detections, key=lambda d: d.get("confidence", 0))

    def get_annotated_frame(self):
        with self._lock:
            if self._latest_annotated_frame is not None:
                return self._latest_annotated_frame.copy()
        return self.camera_stream.get_frame()

    def shutdown(self):
        self._stop_event.set()

    # -- internal ---------------------------------------------------------
    def _init_client(self):
        if not self.api_key:
            logger.warning("ROBOFLOW_API_KEY not set; Roboflow detection disabled.")
            return
        try:
            from inference_sdk import InferenceHTTPClient
            self._client = InferenceHTTPClient(
                api_url=config.ROBOFLOW_API_URL,
                api_key=self.api_key,
            )
            with self._lock:
                self._connected = True
            logger.info("Roboflow client initialized for model %s", self.model_id)
        except Exception as exc:
            with self._lock:
                self._connected = False
                self._last_error = str(exc)
            logger.error("Failed to initialize Roboflow client: %s", exc)

    def _run(self):
        interval = 1.0 / max(self.inference_fps, 0.1)
        while not self._stop_event.is_set():
            start = time.time()
            frame = self.camera_stream.get_frame()

            if frame is None:
                time.sleep(interval)
                continue

            if self.test_mode:
                self._simulate_inference(frame)
            else:
                self._run_inference(frame)

            elapsed = time.time() - start
            time.sleep(max(0.0, interval - elapsed))

    def _resize_for_inference(self, frame):
        h, w = frame.shape[:2]
        target_w = config.FRAME_RESIZE_WIDTH
        if w <= target_w:
            return frame, 1.0
        scale = target_w / float(w)
        resized = cv2.resize(frame, (target_w, int(h * scale)))
        return resized, scale

    def _run_inference(self, frame):
        if self._client is None:
            # Roboflow not configured/available; still show the raw frame.
            with self._lock:
                self._latest_annotated_frame = frame
                self._latest_detections = []
            return

        try:
            resized, scale = self._resize_for_inference(frame)
            result = self._client.infer(resized, model_id=self.model_id)
            predictions = result.get("predictions", []) if isinstance(result, dict) else []

            detections = []
            for pred in predictions:
                class_name = pred.get("class", "Unknown")
                confidence = float(pred.get("confidence", 0))
                # Roboflow returns center x/y + width/height in the resized frame's space
                cx, cy = pred.get("x", 0), pred.get("y", 0)
                bw, bh = pred.get("width", 0), pred.get("height", 0)

                # scale boxes back to original frame size
                inv = 1.0 / scale if scale else 1.0
                x1 = int((cx - bw / 2) * inv)
                y1 = int((cy - bh / 2) * inv)
                x2 = int((cx + bw / 2) * inv)
                y2 = int((cy + bh / 2) * inv)

                detections.append({
                    "class": class_name,
                    "confidence": confidence,
                    "box": (x1, y1, x2, y2),
                })

            annotated = self._draw_boxes(frame.copy(), detections)

            with self._lock:
                self._connected = True
                self._last_error = None
                self._latest_detections = detections
                self._latest_annotated_frame = annotated

        except Exception as exc:
            with self._lock:
                self._connected = False
                self._last_error = str(exc)
                self._latest_annotated_frame = frame
                self._latest_detections = []
            logger.warning("Roboflow inference failed: %s", exc)

    def _simulate_inference(self, frame):
        """TEST_MODE: fabricate a plausible detection so the full pipeline
        (risk engine, voice, dashboard) can be exercised without an API key."""
        import math
        t = time.time()
        classes = config.VALID_CLASSES
        idx = int(t / 6) % len(classes)
        class_name = classes[idx]
        confidence = 0.75 + 0.2 * abs(math.sin(t))
        h, w = frame.shape[:2]
        box = (int(w * 0.35), int(h * 0.3), int(w * 0.65), int(h * 0.75))
        detections = [{"class": class_name, "confidence": confidence, "box": box}]
        annotated = self._draw_boxes(frame.copy(), detections)
        with self._lock:
            self._connected = True
            self._latest_detections = detections
            self._latest_annotated_frame = annotated

    @staticmethod
    def _draw_boxes(frame, detections):
        for det in detections:
            x1, y1, x2, y2 = det["box"]
            label = f'{det["class"]} {det["confidence"]*100:.0f}%'
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 200, 255), 2)
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
            cv2.rectangle(frame, (x1, max(0, y1 - th - 10)), (x1 + tw + 6, y1), (0, 200, 255), -1)
            cv2.putText(frame, label, (x1 + 3, max(15, y1 - 5)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
        return frame
