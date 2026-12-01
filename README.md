# AI-Based Real-Time Obstacle Detection and Spatial Awareness Assistance for Visually Impaired People

> **⚠️ PROTOTYPE DISCLAIMER**
> This is a hardware + software **prototype**, not a certified medical or
> safety device. It does **not** guarantee collision prevention or reliable
> navigation for a visually impaired person. The Roboflow model only
> recognizes four object classes (**Chair, Table, Person, Stairs**) —
> any other obstacle will not be identified by name, though the ultrasonic
> sensor will still report raw distance regardless of what the object is.
> Always use this system under supervision and alongside proven mobility
> aids (cane, guide dog, trained orientation & mobility techniques).

---

## 1. Project Overview

This system combines:
- A **ESP32-CAM** streaming live video over Wi-Fi
- A **Roboflow** object-detection model (`forblind-p23lj/1`) that recognizes
  Chair, Table, Person, and Stairs
- An **Arduino UNO + HC-SR04** ultrasonic sensor measuring real-time distance
- A **Python/Flask** backend that fuses object detection + distance into a
  risk level, speaks warnings aloud, and serves a live web dashboard

Pipeline:

```
ESP32-CAM --Wi-Fi MJPEG--> Flask (OpenCV) --> Roboflow inference
                                            \
Arduino UNO --Serial(9600)--> distance ------+--> risk_engine --> voice.py (speaks)
                                            \                 \--> alerts.py (log)
                                             --> annotated video --> browser dashboard
```

---

## 2. Hardware Components

| Component | Purpose |
|---|---|
| ESP32-CAM (AI Thinker) | Live video stream over Wi-Fi |
| Arduino UNO | Reads ultrasonic sensor, drives local buzzer |
| HC-SR04 ultrasonic sensor | Distance measurement |
| Mini Mylar magnetic speaker/buzzer | Local audible alert (on Arduino) |
| Computer speakers | Spoken voice warnings (from Python/pyttsx3) |
| USB cables / FTDI programmer | Flashing ESP32-CAM and UNO |

---

## 3. Wiring

### HC-SR04 → Arduino UNO
| HC-SR04 pin | Arduino pin |
|---|---|
| VCC | 5V |
| GND | GND |
| TRIG | D10 |
| ECHO | D9 |

### Speaker/Buzzer → Arduino UNO
| Speaker pin | Arduino pin |
|---|---|
| + | D3 |
| − | GND |

### ESP32-CAM
Standard AI Thinker ESP32-CAM module. Flashing requires a USB-to-serial
(FTDI) adapter wired to GPIO0/GND during upload (see step 9).

---

## 4. Software Requirements

- **Python 3.10+** (Windows)
- **Arduino IDE** (2.x recommended) with:
  - "ESP32 by Espressif Systems" board package installed (Boards Manager)
  - AI Thinker ESP32-CAM board selected
- A **Roboflow account** and API key
- Git (optional, for cloning)

---

## 5. Python Installation (Windows)

Open **PowerShell** or **Command Prompt** in the project folder.

```powershell
py --version
```

If Python is not recognized, install it from python.org and re-open the terminal.

---

## 6. Virtual Environment Creation

```powershell
py -m venv venv
venv\Scripts\activate
```

You should see `(venv)` appear in your prompt.

---

## 7. Package Installation

Because `pip` alone can be unreliable on some Windows setups, always use:

```powershell
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
```

---

## 8. Roboflow API Key Setup

1. Copy the example environment file:
   ```powershell
   copy .env.example .env
   ```
2. Log into [Roboflow](https://roboflow.com), open your account/workspace
   settings, and copy your **Private API Key**.
3. Open `.env` in a text editor and set:
   ```
   ROBOFLOW_API_KEY=your_real_key_here
   ROBOFLOW_MODEL_ID=forblind-p23lj/1
   ```
4. **Never** commit `.env` to version control — it's already in `.gitignore`.

---

## 9. ESP32-CAM Setup

1. Open `hardware/esp32_cam/esp32_cam.ino` in the Arduino IDE (the
   `app_httpd.cpp` file in the same folder will be compiled automatically).
2. Edit the Wi-Fi credentials near the top:
   ```cpp
   const char* ssid = "YOUR_WIFI_NAME";
   const char* password = "YOUR_WIFI_PASSWORD";
   ```
3. In **Tools**, select:
   - Board: **AI Thinker ESP32-CAM**
   - Partition Scheme: **Huge APP (3MB No OTA/1MB SPIFFS)**
4. Wire GPIO0 to GND to put the board in flashing mode, connect the FTDI
   adapter, and click **Upload**.
5. After upload, disconnect GPIO0 from GND and reset the board.
6. Open the **Serial Monitor** at **115200 baud**. After Wi-Fi connects you
   will see:
   ```
   Camera stream ready at: http://192.168.x.x:81/stream
   ```
7. Copy that IP address into your `.env` file:
   ```
   ESP32_STREAM_URL=http://192.168.x.x:81/stream
   ```

---

## 10. Arduino UNO Setup

1. Open `hardware/arduino_ultrasonic/arduino_ultrasonic.ino` in the Arduino IDE.
2. Select **Board: Arduino UNO** and the correct **Port**.
3. Click **Upload**.
4. Open the Serial Monitor at **9600 baud** to confirm you see lines like:
   ```
   DISTANCE:75.4
   ```

---

## 11. COM Port Configuration

1. Open **Device Manager → Ports (COM & LPT)** on Windows to find which
   COM port the Arduino UNO is on (e.g. `COM3`).
2. Set it in `.env`:
   ```
   ARDUINO_PORT=COM3
   ```

---

## 12. Running the Application

With the virtual environment active and `.env` filled in:

```powershell
py app.py
```

Then open a browser to:

```
http://localhost:5000/dashboard
```

You should see the live video feed, system status indicators, current
detection, and recent alerts.

### Running without any hardware (TEST_MODE)

To try the dashboard and pipeline without an ESP32-CAM, Arduino, or
Roboflow key connected, set in `.env`:

```
TEST_MODE=true
```

This simulates a camera feed, distance readings, and rotating detections
(Chair/Table/Person/Stairs) so you can verify the full software stack
end-to-end. Set it back to `false` for real hardware.

---

## 13. Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| Dashboard shows "Camera: Offline" | Check ESP32_STREAM_URL, confirm ESP32-CAM is powered and on the same Wi-Fi network, visit the stream URL directly in a browser |
| Dashboard shows "Arduino: Offline" | Check ARDUINO_PORT matches Device Manager, close any other program (Serial Monitor) that has the port open |
| Dashboard shows "Roboflow: Offline" | Check ROBOFLOW_API_KEY is correct and you have internet access; check `logs/system.log` for the exact error |
| No spoken voice output | Confirm `pyttsx3` installed correctly; on some systems a working SAPI5 (Windows) voice is required — this is built into Windows by default |
| Video feed is choppy | Lower `INFERENCE_FPS` in `.env`, or reduce ESP32-CAM resolution in `esp32_cam.ino` |
| `py` not recognized | Reinstall Python from python.org and check "Add python.exe to PATH" during setup |
| Serial port access denied | Make sure the Arduino Serial Monitor / other apps aren't also holding the COM port open |

---

## 14. Project Architecture

```
ai-obstacle-assistance/
│
├── app.py                    # Flask entry point, fuses detection+distance, serves dashboard/API
├── config.py                 # Loads all settings from .env
├── camera.py                 # Reads ESP32-CAM MJPEG stream (threaded)
├── roboflow_detector.py      # Runs Roboflow inference at a controlled FPS (threaded)
├── distance_sensor.py        # Reads Arduino serial distance data (threaded)
├── risk_engine.py            # Pure risk-calculation logic (unit-testable)
├── voice.py                  # pyttsx3 TTS with cooldown (threaded)
├── alerts.py                 # Rolling recent-alerts log
├── requirements.txt
├── .env.example
├── README.md
│
├── hardware/
│   ├── arduino_ultrasonic/arduino_ultrasonic.ino
│   └── esp32_cam/
│       ├── esp32_cam.ino
│       └── app_httpd.cpp     # MJPEG /stream server for the ESP32-CAM
│
├── templates/dashboard.html
├── static/css/style.css
├── static/js/dashboard.js
└── logs/                     # system.log written here at runtime
```

### API Endpoints

| Endpoint | Description |
|---|---|
| `GET /` , `GET /dashboard` | Web dashboard |
| `GET /video_feed` | Processed MJPEG stream with bounding boxes |
| `GET /api/status` | `{camera, arduino, roboflow, test_mode}` |
| `GET /api/detection` | `{object, confidence, distance, risk}` |
| `GET /api/distance` | `{distance}` |
| `GET /api/alerts` | `{alerts: [...]}` |

---

## 15. Testing Each Part

**Object detection:** with real hardware connected, hold a chair, table, or
stand in front of the camera; watch `/api/detection` update and boxes
appear on `/video_feed`. In `TEST_MODE`, detections rotate automatically
every few seconds.

**Voice:** speak-aloud warnings play through your computer's speakers when
a confirmed detection's risk changes or cooldown expires; check
`logs/system.log` for `[VOICE]` entries if you're unsure it fired.

**Ultrasonic distance:** open the Arduino Serial Monitor at 9600 baud and
wave your hand in front of the HC-SR04 — you should see `DISTANCE:` values
change; the same values should appear at `/api/distance`.

---

## 16. Limitations

- Recognizes only **Chair, Table, Person, Stairs** — any other object is
  not identified by class, even though distance is still reported.
- Ultrasonic distance is a single straight-line reading and is **independent
  of what Roboflow thinks the object is** — it does not confirm object identity.
- Requires stable Wi-Fi between the ESP32-CAM and the computer running Flask.
- Voice output requires a working local TTS voice engine.
- This is a **prototype** and must not be relied upon as a sole means of
  navigation or collision avoidance.
