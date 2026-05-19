# Project Aqua — Comprehensive Technical Documentation

> A distributed backend system for Autonomous Underwater Vehicle (AUV) mission execution, real-time telemetry, and post-mission analysis.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [System Architecture](#2-system-architecture)
3. [The Communication Backbone — MQTT](#3-the-communication-backbone--mqtt)
4. [Component Deep-Dives](#4-component-deep-dives)
   - 4.1 [Shared MQTT Client (`shared/mqtt_client.py`)](#41-shared-mqtt-client-sharedmqtt_clientpy)
   - 4.2 [Hardware Simulator (`hal-layer/hardware_simulator.py`)](#42-hardware-simulator-hal-layerhardware_simulatorpy)
   - 4.3 [Mission Validator (`core-backend/mission_validator.py`)](#43-mission-validator-core-backendmission_validatorpy)
   - 4.4 [Mission Controller (`core-backend/mission_controller.py`)](#44-mission-controller-core-backendmission_controllerpy)
   - 4.5 [Data Recorder (`data-logger/data_recorder.py`)](#45-data-recorder-data-loggerdata_recorderpy)
   - 4.6 [Data Viewer (`data-playback/data_viewer.py`)](#46-data-viewer-data-playbackdata_viewerpy)
5. [MQTT Topic Map](#5-mqtt-topic-map)
6. [Data Flow — End to End](#6-data-flow--end-to-end)
7. [How the Physics Work](#7-how-the-physics-work)
8. [Validation Rules — Complete Reference](#8-validation-rules--complete-reference)
9. [Running the System](#9-running-the-system)
10. [Output Files and Logs](#10-output-files-and-logs)
11. [Dependencies](#11-dependencies)

---

## 1. Project Overview

Project Aqua is a **simulated AUV (Autonomous Underwater Vehicle) mission control system**. Think of it as mission control software for a miniature submarine: you write a mission plan in a YAML file describing what you want the submarine to do (dive to 2 metres, hold there for 5 seconds, then surface), and the system executes it autonomously, recording everything along the way.

The project is not connected to physical hardware — it includes a **physics simulator** that realistically models how a submarine would behave underwater (buoyancy, thruster power, inertia). This makes it a complete, self-contained testbed for AUV control logic.

**What it can do:**
- Parse and validate mission profiles written in YAML
- Simulate submarine depth physics in real time
- Execute multi-step autonomous missions (dive, hold at depth, surface)
- Record all telemetry data to CSV files during a mission
- Generate professional depth and thruster plots from any recorded mission

**What it is not:**
- A GUI application — it is entirely backend/terminal-based
- Connected to real underwater hardware (though the MQTT interface is designed to be replaced by a real HAL)

---

## 2. System Architecture

The system is split into five independent services, each running in its own process (terminal window). They communicate exclusively through an **MQTT message broker** — none of them import or call each other's code directly (except the Mission Controller which calls the Mission Validator locally before connecting to MQTT).

```mermaid
graph TD
    subgraph Local_System [Local System Environment]
        Broker((MQTT Broker))

        subgraph Real_Time [Real-Time Control Loop]
            Simulator[Hardware Simulator]
            Controller[Mission Controller]
        end

        subgraph Storage [Logging and Storage]
            Recorder[Data Recorder]
            Database[(CSV Logs)]
        end
    end

    subgraph Analytics [Post-Process Analytics]
        Viewer[Data Viewer]
    end

    %% Connections
    Simulator <--> Broker
    Controller <--> Broker
    Broker -.-> Recorder
    Recorder --> Database
    Database -.-> Viewer
```

### Directory Structure

```
backend_intro/
├── docker-compose.yml              ← Orchestrates all services as containers
├── shared/
│   └── mqtt_client.py          ← Reusable MQTT wrapper (used by all services)
├── hal-layer/
│   ├── hardware_simulator.py   ← Physics simulator (the "fake submarine")
│   └── config.yaml             ← Physics constants (max depth, speed, buoyancy)
├── core-backend/
│   ├── mission_controller.py   ← Autonomous mission execution engine
│   ├── mission_validator.py    ← Safety and schema checks before execution
│   └── missions/
│       ├── dive.yaml           ← Example: full precision dive mission
│       └── quick_test.yaml     ← Example: fast surface-level test
├── data-logger/
│   └── data_recorder.py        ← Black box — records all MQTT messages to CSV
└── data-playback/
    └── data_viewer.py          ← Reads CSV, generates depth + thruster plots
```

---

## 3. The Communication Backbone — MQTT

### What is MQTT?

MQTT (Message Queuing Telemetry Transport) is a lightweight publish/subscribe messaging protocol. Instead of services calling each other directly, every service connects to a central **broker** (a message router). Services either:

- **Publish** a message to a named channel called a **topic** (e.g., `"aqua/sensors/depth"`)
- **Subscribe** to a topic and receive a callback every time anyone publishes to it

This design means the hardware simulator doesn't need to know that the mission controller exists — it just publishes depth readings. The mission controller subscribes and reacts. This is called **loose coupling**, and it is why you can add a new service (like the Data Recorder) without modifying any existing code.

### Why MQTT for an AUV?

AUVs often communicate over unreliable, low-bandwidth channels (acoustic modems underwater). MQTT was designed for exactly this: it supports QoS (Quality of Service) levels, handles disconnections gracefully, and has a tiny protocol overhead. Using MQTT from the start means this backend could, in theory, be wired to a real AUV with minimal changes — only the HAL layer (Hardware Simulator) would need to be replaced with actual sensor drivers.

### The Broker

The MQTT broker is **Eclipse Mosquitto**, and it is included in the project's Docker Compose setup — no separate installation is required when running via Docker. When running services manually, you will need Mosquitto (or any MQTT-compatible broker) running on `localhost:1883`. The broker address can be overridden with the `MQTT_BROKER` environment variable.

---

## 4. Component Deep-Dives

### 4.1 Shared MQTT Client (`shared/mqtt_client.py`)

**What it does:** This is the foundational building block shared by all four active services (Simulator, Controller, Recorder, and Viewer — though Viewer does not use MQTT). It wraps the `paho-mqtt` library into a cleaner, project-specific interface called `AquaClient`.

**Why it exists:** Without this shared wrapper, every service would need to repeat the same boilerplate: setting up the `paho` client, handling connection callbacks, serialising messages to JSON, adding metadata. By centralising this in one class, all services speak the same language and any bugs in MQTT handling only need to be fixed once.

**Key design decisions:**

**Unique Client IDs:** Every time an `AquaClient` is created, it appends a random 8-character hex string to the service name (e.g., `mission-controller_a3f7c902`). This prevents "client ID conflict" errors if you accidentally start two instances of the same service — MQTT brokers disconnect existing clients when a new one registers with the same ID.

**Automatic JSON serialisation:** The `publish()` method always expects a Python dictionary. It automatically serialises it to a JSON string before sending. It also automatically injects two extra fields into every single message:
- `"timestamp"`: The Unix timestamp at the moment of publishing (float, seconds since epoch)
- `"source"`: The name of the service that sent this message (e.g., `"HardwareSimulator"`)

This means every message recorded in the CSV log is automatically timestamped and attributed, without the individual services needing to think about it.

**Asynchronous connection:** The client uses `connect_async()` with `loop_start()`, which means the connection handshake happens in a background thread. The `wait_for_connection(timeout=10)` method blocks the main thread until the connection is confirmed or gives up after 10 seconds. This prevents services from trying to publish before they are actually connected.

**Class summary:**

| Method | Purpose |
|--------|---------|
| `__init__(service_name)` | Creates and connects the MQTT client asynchronously |
| `wait_for_connection(timeout)` | Blocks until connected or times out; returns True/False |
| `publish(topic, payload_dict)` | Serialises dict to JSON, adds timestamp + source, publishes |
| `subscribe(topic, callback)` | Subscribes and registers a per-topic callback function |
| `stop()` | Gracefully disconnects and stops the background network loop |

---

### 4.2 Hardware Simulator (`hal-layer/hardware_simulator.py`)

**What it does:** This is the "fake submarine." It simulates the physics of an underwater vehicle — specifically how depth changes over time in response to thruster commands. It reads `config.yaml` for its physical constants, connects to MQTT, listens for thruster commands, and continuously publishes depth sensor readings.

**Why it exists:** Real AUV development requires hardware that is expensive, dangerous to test, and unavailable most of the time. A physics simulator lets you develop and test the mission controller, data recorder, and everything else without any hardware at all. Because it communicates over MQTT identically to how a real HAL (Hardware Abstraction Layer) would, the rest of the system cannot tell the difference.

**Physics model explained:**

The simulator runs at a configurable update rate (default: 10 Hz — ten times per second). Every cycle, it calculates how much the depth changes using this formula:

```
depth_change_rate = (thruster_power × max_speed) - buoyancy_offset
new_depth = current_depth + (depth_change_rate × time_delta)
```

Breaking this down:

- **`thruster_power`**: A normalised value between -1.0 (full reverse, i.e., surface) and +1.0 (full forward, i.e., dive). 0.0 means thrusters are off.
- **`max_speed`**: The maximum speed the submarine can travel vertically (0.5 m/s by default). Multiplied by thruster power, this gives the actual velocity component from the thrusters.
- **`buoyancy_offset`**: The submarine has positive buoyancy — it naturally wants to float up. Even with thrusters off, this constant (0.02 m/s by default) slowly reduces depth. This is physically realistic.
- **`time_delta`**: The actual elapsed time since the last physics tick, in seconds. Using real elapsed time instead of a fixed value makes the simulation frame-rate independent and more accurate.

**Depth is clamped** between 0.0 m (the surface) and `max_depth` (10.0 m by default). The submarine cannot fly above the surface or sink below the configured bottom.

**What it publishes:**
- `aqua/sensors/depth` — at every physics tick (10 Hz): `{"value": 1.234, "unit": "meters"}`
- `aqua/sensors/status` — once per second: `{"state": "operational", "errors": []}`
- `aqua/system/heartbeat` — once per second: `{"service": "hal-layer"}`

**What it subscribes to:**
- `aqua/actuators/thrusters` — listens for thruster commands from the Mission Controller. When received, extracts the `"vertical"` field and updates `thruster_power` immediately.

**Separation of concerns:** The simulator does not know anything about missions or control logic. It only knows physics: given a thruster command, what depth results? This clean separation means you could swap it with a real sensor driver and the rest of the system would not change at all.

---

### 4.3 Mission Validator (`core-backend/mission_validator.py`)

**What it does:** Before a mission is ever executed, the Mission Validator reads the YAML file and checks every field against a comprehensive set of safety and schema rules. It returns either `(True, "Valid! Mission is completely safe to run.")` or `(False, "descriptive error message")`.

**Why it exists:** An invalid mission file could cause the submarine to dive deeper than physically safe, get stuck in an infinite loop waiting for an impossible depth, or execute steps in a nonsensical order. The validator acts as a **pre-flight safety check** — catching human errors before they become runtime disasters.

**Validation sequence (in order):**

**Stage 1 — File and top-level structure:**
- The file must exist and be valid YAML
- It must have a top-level `mission` key
- The mission must have a `name` and a `version`
- The mission must have a `steps` list

**Stage 2 — Per-step checks (iterated in order):**

For every step, the validator checks:

- The step must have an `id` and an `action` field
- The `action` must be one of: `"dive"`, `"hold"`, or `"surface"`
- Step IDs must be sequential integers starting at 1 — gaps or duplicates are rejected
- **Dive and Surface steps** must have:
  - A `tolerance` field (a number between 0.01 and 1.0 m, exclusive/inclusive). A tolerance of 0 would mean "reach exactly this depth" which is physically impossible. A tolerance above 1.0 is too imprecise to be safe.
  - A `timeout_seconds` field (max 120 s). Without a timeout, a step that fails to reach its target would block forever.
- **Hold steps** must have a `duration_seconds` field that is greater than 0
- **Depth checks**: Any step specifying a depth must use a numeric value (not a string), must not be negative (submarines cannot fly), and must not exceed the `safety_depth_limit`
- **Hold depth consistency**: A `hold` step's depth must match the target depth of the preceding `dive` step. You cannot hold at 3 m if you only dived to 2 m.
- Time is accumulated: `timeout_seconds` and `duration_seconds` from all steps are summed as an estimate of mission duration

**Stage 3 — Final overall checks:**
- Total estimated time must not exceed `max_duration_seconds`
- The last step in the mission **must** be `surface`. A mission that does not end with surfacing would leave the AUV underwater indefinitely.

**Coupling with Mission Controller:** The validator is called directly by the Mission Controller at startup (before any MQTT connection is made). If validation fails, the controller prints the error and exits immediately. This is the only place where two components share a direct function call rather than MQTT messaging — it is intentional, since validation is a synchronous prerequisite, not an ongoing communication need.

---

### 4.4 Mission Controller (`core-backend/mission_controller.py`)

**What it does:** This is the "brain" of the system. It loads a mission YAML file, validates it, connects to MQTT, subscribes to depth readings, and then executes each step of the mission sequentially — publishing thruster commands to move the submarine and waiting for completion conditions before advancing to the next step.

**Why it is designed this way:** The mission controller uses a **step-by-step sequential execution model** rather than a concurrent or event-driven one. Each step runs to completion (or timeout) before the next begins. This makes the control flow easy to reason about and debug, which is critical for safety-critical autonomous systems.

**Startup sequence:**
1. Validate the mission file — exit if invalid
2. Load the YAML into memory
3. Create an `AquaClient` and wait for MQTT connection
4. Subscribe to `aqua/sensors/depth` — the `on_depth_update` callback continuously updates `self.current_depth` in the background
5. Publish `{"state": "EXECUTING"}` to `aqua/mission/state`
6. Iterate through each step, calling `execute_step()`

**Step execution (`execute_step`):**

Every step goes through the same wrapper:
- Record the start time (`step_start_time`)
- Enter a polling loop that runs every 100 ms
- On each tick, check if the step's timeout has been exceeded — if so, log an error and break
- Call the appropriate step handler (`step_dive`, `step_hold`, or `step_surface`) — these return `True` when the step is complete
- If complete, log success and move to the next step

**Dive step (`step_dive`):**

The dive control loop is a simple **bang-bang controller** (also called on/off control):
- If current depth is more than `tolerance` below the target → fire thrusters at +0.3 (dive)
- If current depth is more than `tolerance` above the target (overshot) → fire thrusters at -0.1 (slow ascent)
- If within tolerance band → stop thrusters and return `True` (step complete)

The asymmetry (0.3 down vs -0.1 up) accounts for the fact that buoyancy is already helping the sub rise. A strong negative thruster command would fight against buoyancy excessively.

**Hold step (`step_hold`):**

The hold logic is simply: stop the thrusters and wait. The buoyancy effect will slowly push the sub toward the surface during a hold, but over the short durations used (5–10 s), this drift is minimal and within acceptable tolerance for most missions. The step completes when `elapsed >= duration_seconds`.

**Surface step (`step_surface`):**

Mirrors the dive step but in reverse:
- If current depth is more than `tolerance` above 0.0 m → fire thrusters at -0.3 (ascend)
- Once within `tolerance` of 0.0 m → stop thrusters and return `True`

**Thruster deduplication:** The `publish_thruster()` method checks `self.last_vertical_thruster` before publishing. If the command has not changed since last time, it skips publishing. This reduces unnecessary MQTT traffic during steady states (e.g., while holding or during a long dive run where the same command is repeated hundreds of times).

**Completion:** After all steps finish, the controller publishes `{"state": "COMPLETE"}` to `aqua/mission/state`, then calls `client.stop()` to disconnect cleanly.

---

### 4.5 Data Recorder (`data-logger/data_recorder.py`)

**What it does:** The Data Recorder is a passive "black box" — it subscribes to every important MQTT topic and writes every message it receives to a CSV log file. It is entirely read-only; it never publishes anything or influences the mission in any way.

**Why it must start first:** The recorder must be started before the mission controller and simulator. Once MQTT messages start flowing, any that arrive before the recorder subscribes are simply lost — MQTT is not a persistent queue by default. Starting the recorder first ensures the full mission log is captured from the very first message.

**Output file naming:** Each recording session creates a new file named `logs/mission_<unix_timestamp>.csv`. The Unix timestamp ensures filenames are unique and chronologically sortable.

**CSV format:**

```
timestamp,topic,payload
1715000000.123,aqua/sensors/depth,{"value": 1.234, "unit": "meters", "timestamp": ..., "source": "HardwareSimulator"}
1715000001.456,aqua/mission/state,{"state": "EXECUTING", "timestamp": ..., "source": "mission-controller"}
```

Every row captures three things: when the message arrived (recorder's local clock), which topic it was on, and the full JSON payload as a string.

**Topics subscribed:**

| Topic | What it contains |
|-------|-----------------|
| `aqua/sensors/depth` | Depth readings at 10 Hz from the simulator |
| `aqua/sensors/status` | Operational status from the simulator at 1 Hz |
| `aqua/actuators/thrusters` | Thruster commands from the mission controller |
| `aqua/mission/state` | Mission state changes (EXECUTING, COMPLETE) |
| `aqua/system/#` | All system-level messages (heartbeats, etc.) |

The `#` wildcard in `aqua/system/#` means "subscribe to everything under this prefix" — a single subscription captures heartbeats from any service.

**Callback factory pattern:** The `make_callback(topic_name)` method returns a new callback function for each topic. This is a Python closure — each returned function closes over `topic_name`, allowing a single generalised logging function to be specialised for each topic without duplicating code.

---

### 4.6 Data Viewer (`data-playback/data_viewer.py`)

**What it does:** After a mission, the Data Viewer reads a recorded CSV log file and generates a two-panel plot showing depth over time and thruster commands over time. It operates entirely offline — it does not use MQTT at all.

**Plot layout:**

The output is a PNG image with two vertically stacked panels sharing the same time axis:

- **Top panel (Depth):** A line plot of actual depth (in metres) vs time (in seconds from mission start). The Y-axis is **inverted** — greater depth values appear lower on the chart, matching the physical intuition that diving means going down. The line is drawn in blue.
- **Bottom panel (Thruster command):** A step plot (where the line holds its value until the next command, rather than interpolating) of the vertical thruster normalised power (-1.0 to +1.0) vs time. The step-plot style correctly represents that thruster commands are discrete events, not continuous changes. The line is drawn in red.

**How it parses the CSV:**

It reads every row, skipping those that are not valid JSON. For each valid row:
- If the topic is `aqua/sensors/depth`, it extracts the `"value"` field and timestamps it
- If the topic is `aqua/actuators/thrusters`, it extracts the `"vertical"` field and timestamps it

Time is normalised to start from zero (by subtracting the first depth reading's timestamp from all timestamps), so the horizontal axis always shows "seconds into mission" rather than absolute Unix time.

**Automatic log discovery:** If called with no arguments, the script searches for the most recently modified `mission_*.csv` file in the `data-logger/logs/` directory and plots that automatically. A specific file can be passed as a command-line argument.

**Output:** A PNG file is saved alongside the CSV with the same name (e.g., `mission_1715000000.png`) and then displayed interactively using Matplotlib's GUI.

---


## 5. MQTT Topic Map

| Topic | Publisher | Subscribers | Rate | Payload fields |
|-------|-----------|-------------|------|----------------|
| `aqua/sensors/depth` | Hardware Simulator | Mission Controller, Data Recorder | 10 Hz | `value` (float, metres), `unit` ("meters") |
| `aqua/sensors/status` | Hardware Simulator | Data Recorder | 1 Hz | `state` ("operational"), `errors` (list) |
| `aqua/actuators/thrusters` | Mission Controller | Hardware Simulator, Data Recorder | On change | `vertical` (float, -1.0 to 1.0), `horizontal` (0.0), `lateral` (0.0) |
| `aqua/mission/state` | Mission Controller | Data Recorder | On change | `state` ("EXECUTING" or "COMPLETE") |
| `aqua/system/heartbeat` | Hardware Simulator | Data Recorder | 1 Hz | `service` ("hal-layer") |

All payloads also contain the auto-injected fields: `timestamp` (float, Unix epoch) and `source` (string, service name).

---

## 6. Data Flow — End to End

This section walks through exactly what happens, message by message, during a `precision_dive` mission.

**T=0s — System startup (assumed all services running):**
- Data Recorder: connected, subscribed to all topics, writing CSV
- Hardware Simulator: connected, physics loop running, publishing depth = 0.0 m at 10 Hz
- Mission Controller: validates `dive.yaml` → passes, connects to MQTT, subscribes to `aqua/sensors/depth`

**T≈0s — Mission begins:**
- Controller publishes `aqua/mission/state: {"state": "EXECUTING"}`
- Recorder writes this to CSV

**Step 1 — Dive to 2.0 m:**
- Controller's `step_dive()` sees `current_depth` (0.0) < `target` (2.0) − `tolerance` (0.1) = 1.9
- Controller publishes `aqua/actuators/thrusters: {"vertical": 0.3, "horizontal": 0.0, "lateral": 0.0}`
- Simulator receives thruster command → sets `thruster_power = 0.3`
- Each 100 ms physics tick: `depth_change_rate = (0.3 × 0.5) - 0.02 = 0.13 m/s`
- Depth increases by ~0.013 m per tick
- At ~T=15s: `current_depth` reaches 1.9 m (within 0.1 m of target)
- Controller stops thrusters (publishes `vertical: 0.0`) and marks Step 1 complete

**Step 2 — Hold at 2.0 m for 5 seconds:**
- Controller publishes `vertical: 0.0` (deduplication: skipped if already 0.0)
- Buoyancy slowly pulls depth from ~2.0 m back toward surface at 0.02 m/s
- After 5 seconds, depth is approximately 1.9 m — still within tolerance
- Step 2 marked complete

**Step 3 — Surface:**
- Controller's `step_surface()` sees depth (~1.9 m) > tolerance (0.1 m)
- Publishes `vertical: -0.3`
- `depth_change_rate = (-0.3 × 0.5) - 0.02 = -0.17 m/s` (strongly ascending; buoyancy helps)
- Depth decreases rapidly — approximately 11 seconds to reach 0.0 m
- Once depth ≤ 0.1 m, controller stops thrusters, marks Step 3 complete

**T≈31s — Mission complete:**
- Controller publishes `aqua/mission/state: {"state": "COMPLETE"}`
- Controller disconnects and exits
- Data Recorder continues recording until Ctrl+C

**Post-mission — Visualisation:**
- User runs `data_viewer.py`
- It finds the latest CSV, parses all `aqua/sensors/depth` and `aqua/actuators/thrusters` messages
- Generates a PNG showing the smooth dive curve down to 2 m, the flat hold, and the rapid ascent

```mermaid
sequenceDiagram
    Simulator->>Broker: "aqua/sensors/depth: {value: 0.0}"
    Broker->>Controller: Forward depth message
    Broker->>Recorder: Forward depth message (logs it)
    
    Controller->>Broker: "aqua/actuators/thrusters: {vertical: 0.3}"
    Broker->>Simulator: Forward thruster command
    Broker->>Recorder: Forward thruster command (logs it)
    
    Simulator->>Broker: "aqua/sensors/depth: {value: 0.15}" (updated!)
    Broker->>Controller: Forward new depth
    Broker->>Recorder: Forward new depth (logs it)

```
---

## 7. How the Physics Work

The physics model is a simplified first-order system. Here is a concrete worked example using the default config values:

**Scenario: Diving from surface to 2.0 m**

Thruster power = 0.3, max_speed = 0.5 m/s, buoyancy = 0.02 m/s, update_rate = 10 Hz (dt = 0.1 s)

```
Tick 1:  depth_rate = (0.3 × 0.5) - 0.02 = 0.13 m/s
         depth = 0.0 + (0.13 × 0.1) = 0.013 m

Tick 2:  depth_rate = 0.13 m/s (constant while thruster unchanged)
         depth = 0.013 + 0.013 = 0.026 m

... (continues linearly) ...

Tick 150: depth ≈ 1.95 m (after 15 seconds)

Tick 153: depth ≈ 1.99 m → within 0.1 m of target 2.0 m → step complete
```

**Scenario: Holding with thrusters off**

Thruster power = 0.0, buoyancy = 0.02 m/s

```
depth_rate = (0.0 × 0.5) - 0.02 = -0.02 m/s  (ascending)
Over 5 seconds: drift = 0.02 × 5 = 0.1 m
Depth goes from 2.0 m → 1.9 m over the 5-second hold
```

**Scenario: Surfacing from 2.0 m**

Thruster power = -0.3, buoyancy = 0.02 m/s

```
depth_rate = (-0.3 × 0.5) - 0.02 = -0.17 m/s  (ascending, buoyancy adds to thruster)
Time to surface: 1.9 m ÷ 0.17 m/s ≈ 11.2 seconds
```

These numbers confirm that the 20-second timeouts in `dive.yaml` are comfortably sufficient for the physics constants in `config.yaml`.

---

## 8. Validation Rules — Complete Reference

The following table lists every check performed by `mission_validator.py`:

| Rule | Error message pattern | Reason |
|------|----------------------|--------|
| File exists | `"File not found: ..."` | Cannot validate what does not exist |
| Top-level `mission` key | `"Missing 'mission' key"` | Schema requirement |
| `name` and `version` present | `"Mission is missing 'name' or 'version'"` | Identification and versioning |
| `steps` list present | `"No steps defined"` | A mission with no steps is meaningless |
| Each step has `id` and `action` | `"Step missing id or action"` | Minimum viable step definition |
| Action is valid | `"has invalid action: '...'"` | Prevents typos from causing unexpected behaviour |
| Step IDs are sequential | `"Step IDs are out of order"` | Ensures deterministic execution order |
| Dive/Surface has `tolerance` | `"is missing 'tolerance'"` | Without tolerance, completion is undefined |
| Tolerance is 0.01–1.0 | `"tolerance (...m) is unsafe"` | 0 = impossible; >1.0 = dangerously imprecise |
| Tolerance is a number | `"tolerance must be a number"` | Type safety |
| Dive/Surface has `timeout_seconds` | `"is missing 'timeout_seconds'"` | Without timeout, a failed step blocks forever |
| Timeout ≤ 120 s | `"timeout (...s) is too long"` | Prevents missions from getting permanently stuck |
| Hold has `duration_seconds` | `"is missing 'duration_seconds'"` | Defines when hold step ends |
| Duration > 0 | `"duration must be greater than 0"` | Zero-length hold is nonsensical |
| Depth is a number | `"depth must be a valid number, not text"` | Type safety |
| Depth ≥ 0 | `"has a negative depth"` | AUVs cannot go above the surface |
| Depth ≤ safety_depth_limit | `"exceeds safety depth of ...m"` | Physical hardware protection |
| Hold depth matches dive target | `"hold depth (...m) doesn't match previous dive depth"` | Consistency; the sub is where it dived to |
| Total time ≤ max_duration | `"Total mission time (...s) exceeds max duration"` | Battery life / operational window |
| Last step is `surface` | `"Last step must be 'surface'"` | Safety: the AUV must always return to the surface |

---

## 9. Running the System

There are two ways to run the system: via **Docker Compose** (recommended) or **manually** in separate terminals.

### Option A — Docker Compose (Recommended)

Docker Compose provisions and starts all services automatically, including the MQTT broker. This is the fastest way to get the full system running.

**Prerequisites:** Docker and Docker Compose must be installed.

```bash
git clone https://github.com/safwansatil/triton.git
cd triton

docker compose up --build
```

Docker Compose will start four containers:

| Container | What it runs |
|-----------|-------------|
| `mqtt-broker` | Eclipse Mosquitto MQTT broker on port 1883 |
| `data-recorder` | `data-logger/data_recorder.py` — saves telemetry to `./data-logger/logs` |
| `hardware-simulator` | `hal-layer/hardware_simulator.py` — simulates depth and sensor data |
| `mission-controller` | `core-backend/mission_controller.py` with the default mission file |

To stop all services:

```bash
docker compose down
```

**Visualising results after a Docker run:**

The Data Viewer is not included in Docker Compose because it requires a graphical display. Run it locally after logs are generated:

```bash
python -m venv venv
source venv/bin/activate    # Windows: venv\Scripts\activate
pip install -r requirements.txt
python data-playback/data_viewer.py
```

---

### Option B — Manual Development Run

Running services manually is useful when developing or debugging individual components. Each service runs in its own terminal.

**Prerequisites:**
- Python 3.9+
- An MQTT broker running on `localhost:1883` (e.g., [Mosquitto](https://mosquitto.org/))

```bash
python -m venv venv
source venv/bin/activate    # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Then launch each service in a separate terminal **in this order** (the Data Recorder must start first — see Section 4.5):

```bash
# Terminal 1 — start first
python data-logger/data_recorder.py

# Terminal 2
python hal-layer/hardware_simulator.py

# Terminal 3
python core-backend/mission_controller.py --mission core-backend/missions/dive.yaml
```

After the mission completes, run the viewer in a fourth terminal:

```bash
# Terminal 4
python data-playback/data_viewer.py
```

---

## 10. Output Files and Logs

All telemetry is written to `data-logger/logs/` as CSV files. Each session produces a uniquely named file:

```
data-logger/logs/mission_1715000000.csv
```

The Unix timestamp in the filename ensures files are unique and sort chronologically. After the Data Viewer runs, a matching PNG plot is saved alongside the CSV:

```
data-logger/logs/mission_1715000000.png
```

See Section 4.5 for the CSV format and Section 4.6 for details on the generated plots.

---

## 11. Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| `paho-mqtt` | 2.1.0 | MQTT client library |
| `PyYAML` | — | Parsing mission YAML files |
| `matplotlib` | — | Generating depth and thruster plots |

All dependencies are listed in `requirements.txt` and installed via `pip install -r requirements.txt`.