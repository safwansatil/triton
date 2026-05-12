import paho.mqtt.client as mqtt
import json
import time
import yaml

# --- 1. LOAD THE SETTINGS ---
print("[SIMULATOR] Loading physics settings...")
with open("config.yaml", "r") as file:
    config = yaml.safe_load(file)["simulator"]

MAX_DEPTH = config["max_depth"]
MAX_SPEED = config["max_speed"]
BUOYANCY = config["buoyancy_offset"]
UPDATE_RATE = config["update_rate_hz"]
SLEEP_TIME = 1.0 / UPDATE_RATE  # If 10Hz, sleep for 0.1 seconds

# --- 2. GLOBAL STATE (The Submarine's Body) ---
current_depth = 0.0
thruster_power = 0.0  # Vertical thruster (-1.0 to 1.0)
last_time = time.time()
last_1hz_time = time.time()

# --- 3. THE EARS (Listening to the Brain) ---
def on_message(client, userdata, msg):
    global thruster_power
    if msg.topic == "aqua/actuators/thrusters":
        payload = json.loads(msg.payload.decode())
        # The Brain sends a command, we update our thruster power
        if "vertical" in payload:
            thruster_power = payload["vertical"]
            print(f"[ENGINE] Thruster power set to: {thruster_power}")

# --- 4. CONNECT TO THE POST OFFICE ---
client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1, "HardwareSimulator")
client.on_message = on_message
client.connect("localhost", 1883, 60)
client.subscribe("aqua/actuators/thrusters")
client.loop_start()

print(f"[SIMULATOR] Online. Simulating at {UPDATE_RATE} updates per second.")

# --- 5. THE PHYSICS LOOP (The Heartbeat of the Game) ---
try:
    while True:
        current_time = time.time()
        time_delta = current_time - last_time
        last_time = current_time

        # --- PHYSICS MATH ---
        # 1. Calculate how fast we are moving
        # (Thruster pushing down/up) - (Water pushing up)
        depth_change_rate = (thruster_power * MAX_SPEED) - BUOYANCY
        
        # 2. Update current depth based on how much time just passed
        current_depth = current_depth + (depth_change_rate * time_delta)

        # 3. Stop the sub from flying into the sky or drilling into the earth
        if current_depth < 0.0:
            current_depth = 0.0  # Hit the surface
        elif current_depth > MAX_DEPTH:
            current_depth = MAX_DEPTH  # Hit the pool floor

        # --- PUBLISH DEPTH (10 Times a Second) ---
        depth_msg = {
            "value": round(current_depth, 3), # Round to 3 decimal places
            "unit": "meters",
            "timestamp": time.time()
        }
        client.publish("aqua/sensors/depth", json.dumps(depth_msg))

        # --- PUBLISH HEARTBEAT & STATUS (1 Time a Second) ---
        if current_time - last_1hz_time >= 1.0:
            last_1hz_time = current_time
            
            # Heartbeat lets the system know we haven't crashed
            heartbeat_msg = {"service": "hal-layer", "timestamp": time.time()}
            client.publish("aqua/system/heartbeat", json.dumps(heartbeat_msg))
            
            # Status lets the system know sensors are fine
            status_msg = {"state": "operational", "errors": []}
            client.publish("aqua/sensors/status", json.dumps(status_msg))
            
            # Print to terminal so you can watch it live
            print(f"[SENSOR] Depth: {round(current_depth, 2)}m | Thruster: {thruster_power}")

        # Pause slightly so we don't melt the computer's CPU
        time.sleep(SLEEP_TIME)

except KeyboardInterrupt:
    print("\n[SIMULATOR] Powering down...")
    client.loop_stop()
    client.disconnect()