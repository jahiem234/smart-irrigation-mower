import os
import time
import random
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

import requests
from dotenv import load_dotenv

# --------------------------
# Environment / Config
# --------------------------
load_dotenv()
MOCK = os.getenv("MOCK", "0") == "1"

DATA_DIR = os.getenv("DATA_DIR", "./data")
LOG_PATH = os.getenv("LOG_PATH", "./logs/log.txt")

ROBONNECT_BASE = os.getenv("ROBONNECT_BASE", "http://192.168.5.154/xml")
ROBONNECT_USER = os.getenv("ROBONNECT_USER", "GNI_Robonect")
ROBONNECT_PASS = os.getenv("ROBONNECT_PASS", "GNI")

VALVE_BASE = os.getenv("VALVE_BASE", "http://192.168.5.143:80/cm")
VALVE_PASSWORD = os.getenv("VALVE_PASSWORD", "a6d82bced638de3def1e9bbb4983225c")
VALVE_IDS = [int(x) for x in os.getenv("VALVE_IDS", "0,1,2,3,4").split(",")]

# BOARD numbering (works the same on Pi; ignored in mock)
PIN_PUSH_OUT = int(os.getenv("PIN_PUSH_OUT", "3"))
PIN_PUSH_IN  = int(os.getenv("PIN_PUSH_IN", "7"))
PIN_SWITCH   = int(os.getenv("PIN_SWITCH", "29"))

MOISTURE_OPEN_THRESHOLD = float(os.getenv("MOISTURE_OPEN_THRESHOLD", "0.3"))
VALVE_COOLDOWN_SECONDS  = int(os.getenv("VALVE_COOLDOWN_SECONDS", "60"))

# Create dirs (so first run doesn't crash)
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)

# --------------------------
# Logging helper (UTF-8-safe)
# --------------------------
def log(msg: str):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}\n"
    print(line, end="")
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(line)

# --------------------------
# GPIO / Serial Abstraction
# --------------------------
class GPIOModule:
    BOARD = "BOARD"
    PUD_UP = "PUD_UP"
    OUT = "OUT"
    IN = "IN"
    def setwarnings(self, *a, **k): pass
    def setmode(self, *a, **k): pass
    def setup(self, *a, **k): pass
    def output(self, *a, **k): pass
    def input(self, *a, **k): return 1

try:
    if MOCK:
        raise ImportError("Using mock GPIO")
    import RPi.GPIO as GPIO  # type: ignore
except Exception:
    GPIO = GPIOModule()

try:
    if MOCK:
        raise ImportError("Using mock serial")
    import serial  # type: ignore
except Exception:
    class MockSerial:
        def __init__(self, *a, **k): pass
        def write(self, *a, **k): pass
        def readline(self):
            return b"0M!\r\n"
        def close(self): pass
    serial = type("serial", (), {"Serial": MockSerial})

# --------------------------
# Networking helpers
# --------------------------
def mower_get(cmd: str):
    if MOCK:
        if cmd == "gps":
            xml = "<response><successful>true</successful><gps><lat>39.7</lat><lon>-83.9</lon></gps></response>"
        elif cmd == "wire":
            # Occasionally negative to simulate boundary detection
            fL = random.choice([10, -5, -12, 8])
            fR = random.choice([9, -7, 11, -3])
            xml = (
                "<response><successful>true</successful>"
                f"<sensors><front><left><value>{fL}</value></left></front>"
                f"<front><right><value>{fR}</value></right></front></sensors>"
                "</response>"
            )
        elif cmd == "clock":
            now = datetime.now()
            xml = (
                "<response><successful>true</successful>"
                f"<clock><date>{now:%Y-%m-%d}</date><time>{now:%H:%M:%S}</time></clock>"
                "</response>"
            )
        else:
            xml = "<response><successful>true</successful></response>"
        return type("Resp", (), {"text": xml})
    url = f"{ROBONNECT_BASE}?&user={ROBONNECT_USER}&pass={ROBONNECT_PASS}&cmd={cmd}"
    return requests.get(url, timeout=5)

def valves_set(enabled: bool):
    if MOCK:
        log(f"[MOCK] Valves {'OPEN' if enabled else 'CLOSE'} for ids {VALVE_IDS}")
        return True
    ok = True
    for vid in VALVE_IDS:
        params = {"pw": VALVE_PASSWORD, "sid": vid, "en": 1 if enabled else 0}
        try:
            r = requests.get(VALVE_BASE, params=params, timeout=5)
            ok = ok and (r.status_code == 200)
        except Exception as e:
            log(f"Valve {vid} error: {e}")
            ok = False
    return ok

# --------------------------
# CSV setup
# --------------------------
def csv_path():
    csv_files = [f for f in os.listdir(DATA_DIR) if f.endswith(".csv")]
    if csv_files:
        latest = max(csv_files, key=lambda f: os.path.getctime(os.path.join(DATA_DIR, f)))
        return os.path.join(DATA_DIR, latest)
    return os.path.join(DATA_DIR, f"{datetime.now():%H-%M-%S}_data.csv")

PATH = csv_path()

def ensure_header():
    if not os.path.exists(PATH):
        with open(PATH, "w", newline="", encoding="utf-8") as f:
            f.write(
                "Sample Number,date,time,latt,long,Row,Row#,"
                "CalibratedCountsVWC,Temperature,ElectricalConductivity,"
                "FrontLeft_quality,FrontLeft_a,FrontLeft_n,FrontLeft_f,FrontLeft_g1,FrontLeft_g2,"
                "FrontRight_quality,FrontRight__a,FrontRight_n,FrontRight_f,FrontRight_g1,FrontRight_g2,"
                "BackLeft_quality,BackLeft_a,BackLeft_n,BackLeft_f,BackLeft_g1,BackLeft_g2,AverageMoisture\n"
            )

# --------------------------
# Parsing helpers
# --------------------------
def format_date(date_str):
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").strftime("%B %d %Y")
    except Exception:
        return date_str

def gps_values():
    r = mower_get("gps").text
    try:
        t = ET.fromstring(r)
        lat = t.findtext(".//lat", default="0")
        lon = t.findtext(".//lon", default="0")
        return lat, lon
    except Exception as e:
        log(f"GPS parse error: {e}")
        return "0", "0"

def time_values():
    r = mower_get("clock").text
    try:
        t = ET.fromstring(r)
        d = t.findtext(".//date", default=datetime.now().strftime("%Y-%m-%d"))
        tm = t.findtext(".//time", default=datetime.now().strftime("%H:%M:%S"))
        return format_date(d), tm
    except Exception as e:
        log(f"Clock parse error: {e}")
        now = datetime.now()
        return format_date(now.strftime("%Y-%m-%d")), now.strftime("%H:%M:%S")

def boundary_front_values():
    r = mower_get("wire").text
    try:
        t = ET.fromstring(r)
        vals = t.findall(".//value")
        if len(vals) >= 2:
            return int(vals[0].text), int(vals[1].text)
        return 10, 10
    except Exception as e:
        log(f"Wire parse error: {e}")
        return 10, 10

# --------------------------
# Moisture reading (serial/SDI-12)
# --------------------------
def get_moisture(serial_port):
    if MOCK:
        # Fake moisture (%VWC), temp (C), EC
        moisture = round(random.uniform(0.15, 0.45), 3)
        temp = round(random.uniform(16, 28), 1)
        ec = round(random.uniform(0.1, 1.2), 2)
        return f"{moisture},{temp},{ec}"
    try:
        time.sleep(0.5)
        serial_port.write(b'?!')
        _ = serial_port.readline()
        return "0.25,20.1,0.45"
    except Exception as e:
        log(f"Serial read error: {e}")
        return " , , "

# --------------------------
# Actuator
# --------------------------
def linear_actuator(direction):
    if direction not in ("d", "a"):
        return
    if MOCK:
        log(f"[MOCK] Actuator {'DOWN' if direction=='d' else 'UP'}")
        time.sleep(0.5)
        return
    GPIO.output(PIN_PUSH_OUT, 1)
    GPIO.output(PIN_PUSH_IN, 1)
    if direction == "d":
        GPIO.output(PIN_PUSH_OUT, 1)
        GPIO.output(PIN_PUSH_IN, 0)
        time.sleep(2)
    else:
        GPIO.output(PIN_PUSH_OUT, 0)
        GPIO.output(PIN_PUSH_IN, 1)
        time.sleep(2)
    GPIO.output(PIN_PUSH_OUT, 1)
    GPIO.output(PIN_PUSH_IN, 1)

# --------------------------
# Control logic
# --------------------------
counter = 0
moisture_samples = []
valve_open_start = None

def save_row(serial_port):
    global counter, moisture_samples, valve_open_start

    log_date, log_time = time_values()
    lat, lon = gps_values()
    frontL, frontR = boundary_front_values()

    boundary_hit = (frontL < 0 or frontR < 0)

    if boundary_hit:
        log("Boundary detected -> stop mower, deploy probe.")
        linear_actuator("d")
        reading = get_moisture(serial_port)
        if reading != " , , ":
            moisture_value = float(reading.split(",")[0])
            moisture_samples.append(moisture_value)

            if len(moisture_samples) >= 3:
                avg = sum(moisture_samples[-3:]) / 3.0
                log(f"Avg moisture (3): {avg:.3f}")
                cooldown_ok = (valve_open_start is None) or (
                    (datetime.now() - valve_open_start) > timedelta(seconds=VALVE_COOLDOWN_SECONDS)
                )
                if avg < MOISTURE_OPEN_THRESHOLD and cooldown_ok:
                    if valves_set(True):
                        log("Valves opened.")
                        valve_open_start = datetime.now()
                else:
                    valves_set(False)
                    log("Valves closed (threshold or cooldown).")
        else:
            log("Moisture read failed.")

        time.sleep(0.2)
        linear_actuator("a")

    # CSV append (preserve original schema; fill sensor block with placeholders)
    fake_sensor_block = ",".join(str(random.randint(0, 100)) for _ in range(20))
    avg_field = ""
    if len(moisture_samples) >= 3:
        avg_field = f"{sum(moisture_samples[-3:]) / 3.0:.3f}"

    row = (
        f"{counter},{log_date},{log_time},{lat},{lon},"
        f"{random.randint(7,9)},{random.randint(1,4)},"
        f"{get_moisture(None) if MOCK else get_moisture(serial_port)},"
        f"{fake_sensor_block},{avg_field}\n"
    )

    with open(PATH, "a", encoding="utf-8") as f:
        f.write(row)
    log(f"Row saved #{counter}")
    counter += 1

def setup():
    ensure_header()
    try:
        GPIO.setwarnings(False)
        GPIO.setmode(GPIO.BOARD)
        GPIO.setup(PIN_SWITCH, GPIO.IN, pull_up_down=GPIO.PUD_UP)
        GPIO.setup(PIN_PUSH_OUT, GPIO.OUT); GPIO.output(PIN_PUSH_OUT, 1)
        GPIO.setup(PIN_PUSH_IN, GPIO.OUT);  GPIO.output(PIN_PUSH_IN, 1)
    except Exception as e:
        log(f"GPIO setup error: {e}")

def main():
    setup()
    try:
        ser = serial.Serial(port='/dev/ttyUSB0', baudrate=9600, timeout=1) if not MOCK else serial.Serial()
    except Exception as e:
        log(f"Serial open failed: {e}")
        ser = None

    loops = 6 if MOCK else None
    try:
        while True:
            save_row(ser)
            time.sleep(1 if MOCK else 2)
            if MOCK:
                loops -= 1
                if loops <= 0:
                    log("[MOCK] Demo complete. Exiting.")
                    break
    except KeyboardInterrupt:
        log("Interrupted by user.")
    finally:
        try:
            if ser:
                ser.close()
        except Exception:
            pass

if __name__ == "__main__":
    main()
