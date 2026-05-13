import json
import time
import yaml
import os
import sys

# Ensure shared package is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from shared.mqtt_client import AquaClient

# --- 1. LOAD THE SETTINGS ---
print("[SIMULATOR] Loading physics settings...")
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.yaml")
with open(CONFIG_PATH, "r") as file:
    config = yaml.safe_load(file)["simulator"]

MAX_DEPTH = config["max_depth"]
MAX_SPEED = config["max_speed"]
BUOYANCY = config["buoyancy_offset"]
UPDATE_RATE = config["update_rate_hz"]
SLEEP_TIME = 1.0 / UPDATE_RATE

# --- 2. GLOBAL STATE ---
current_depth = 0.0
thruster_power = 0.0
last_time = time.time()
last_1hz_time = time.time()

# --- 3. THE EARS ---
def on_message(client, userdata, msg):
    global thruster_power
    payload = json.loads(msg.payload.decode())
    if "vertical" in payload:
        thruster_power = payload["vertical"]
        print(f"[ENGINE] Thruster power set to: {thruster_power}")

# --- 4. CONNECT ---
aqua_client = AquaClient("HardwareSimulator")
if not aqua_client.wait_for_connection():
    print("[SIMULATOR] ! ERROR: Could not connect to broker.")
    sys.exit(1)

aqua_client.subscribe("aqua/actuators/thrusters", on_message)

print(f"[SIMULATOR] Online. Simulating at {UPDATE_RATE} updates per second.")

# --- 5. PHYSICS LOOP ---
try:
    while True:
        current_time = time.time()
        time_delta = current_time - last_time
        last_time = current_time

        depth_change_rate = (thruster_power * MAX_SPEED) - BUOYANCY
        current_depth = current_depth + (depth_change_rate * time_delta)

        if current_depth < 0.0:
            current_depth = 0.0
        elif current_depth > MAX_DEPTH:
            current_depth = MAX_DEPTH

        depth_msg = {
            "value": round(current_depth, 3),
            "unit": "meters"
        }
        aqua_client.publish("aqua/sensors/depth", depth_msg)

        if current_time - last_1hz_time >= 1.0:
            last_1hz_time = current_time
            aqua_client.publish("aqua/system/heartbeat", {"service": "hal-layer"})
            status_msg = {"state": "operational", "errors": []}
            aqua_client.publish("aqua/sensors/status", status_msg)
            print(f"[SENSOR] Depth: {round(current_depth, 2)}m | Thruster: {thruster_power}")

        time.sleep(SLEEP_TIME)

except KeyboardInterrupt:
    print("\n[SIMULATOR] Powering down...")
    aqua_client.stop()