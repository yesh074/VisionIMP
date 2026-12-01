"""
risk_engine.py
Pure logic for converting (object, confidence, distance) into a risk level.
No hardware / network dependencies -> easy to unit test.
"""

import config

RISK_SAFE = "SAFE"
RISK_MEDIUM = "MEDIUM"
RISK_HIGH = "HIGH"
RISK_CRITICAL = "CRITICAL"
RISK_UNKNOWN = "UNKNOWN"  # used when distance is unavailable or confidence too low


def is_confident(confidence: float, threshold: float = None) -> bool:
    """Return True if the detection confidence clears the configured threshold."""
    if threshold is None:
        threshold = config.CONFIDENCE_THRESHOLD
    try:
        return float(confidence) >= float(threshold)
    except (TypeError, ValueError):
        return False


def risk_from_distance(distance: float) -> str:
    """Map a raw distance in centimeters to a risk zone, independent of object identity."""
    if distance is None or distance < 0:
        return RISK_UNKNOWN
    if distance <= config.DISTANCE_CRITICAL_MAX:
        return RISK_CRITICAL
    if distance <= config.DISTANCE_HIGH_MAX:
        return RISK_HIGH
    if distance <= config.DISTANCE_MEDIUM_MAX:
        return RISK_MEDIUM
    return RISK_SAFE


def calculate_risk(object_name: str, confidence: float, distance: float,
                    confidence_threshold: float = None) -> dict:
    """
    Combine object detection + distance sensing into a single risk assessment.

    Returns a dict:
        {
            "object": str | None,
            "confidence": float,
            "distance": float | None,
            "risk": "SAFE" | "MEDIUM" | "HIGH" | "CRITICAL" | "UNKNOWN",
            "confirmed": bool   # whether the object detection cleared the threshold
        }

    Distance-based risk zoning is always independent of object identity,
    per the hardware safety requirement: ultrasonic distance does not
    depend on what Roboflow thinks the object is.
    """
    confirmed = is_confident(confidence, confidence_threshold)
    risk = risk_from_distance(distance)

    return {
        "object": object_name if confirmed else None,
        "confidence": round(float(confidence), 4) if confidence is not None else 0.0,
        "distance": round(float(distance), 1) if distance is not None and distance >= 0 else None,
        "risk": risk,
        "confirmed": confirmed,
    }


if __name__ == "__main__":
    # Quick manual sanity checks (matches the examples in the spec).
    tests = [
        ("Person", 0.92, 25, "CRITICAL"),
        ("Person", 0.92, 50, "HIGH"),
        ("Person", 0.92, 80, "MEDIUM"),
        ("Person", 0.92, 150, "SAFE"),
    ]
    for name, conf, dist, expected in tests:
        result = calculate_risk(name, conf, dist)
        status = "OK" if result["risk"] == expected else "FAIL"
        print(f"[{status}] {name} {conf*100:.0f}% {dist}cm -> {result['risk']} (expected {expected})")
