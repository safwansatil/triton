# Project Aqua: AUV Mission Control & Telemetry Backend

![Python](https://img.shields.io/badge/python-3.9+-blue.svg)
![MQTT](https://img.shields.io/badge/MQTT-paho--mqtt%202.1.0-green.svg)
![License](https://img.shields.io/badge/license-MIT-lightgrey.svg)

Project Aqua is a distributed backend architecture designed for autonomous underwater vehicle (AUV) mission execution and telemetry analysis. It provides a modular framework for simulating submarine physics, executing autonomous mission profiles, and logging high-frequency sensor data.

## 🏗️ Architecture

The system follows a microservices architecture, where individual components communicate asynchronously over an **MQTT message bus**.

```mermaid
graph TD
    subgraph "HAL Layer"
        HS[Hardware Simulator]
    end

    subgraph "Core Backend"
        MC[Mission Controller]
        MV[Mission Validator]
    end

    subgraph "Data Layer"
        DR[Data Recorder]
        DV[Data Viewer]
    end

    Broker((MQTT Broker))

    HS --- Broker
    MC --- Broker
    Broker --> DR
    MC -.-> MV
    DV -.-> DR
```

### Core Components
*   **Hardware Simulator (`hal-layer`)**: Models submarine buoyancy, thruster dynamics, and depth telemetry.
*   **Mission Controller (`core-backend`)**: Parses YAML mission files and executes autonomous control loops.
*   **Mission Validator (`core-backend`)**: Validates mission profiles for safety constraints.
*   **Data Recorder (`data-logger`)**: Logs telemetry to CSV files for post-mission analysis.
*   **Data Viewer (`data-playback`)**: Renders performance graphs from mission logs.

## 📁 Repository Structure
*   `core-backend/` — mission controller, mission validator, and mission YAML files.
*   `data-logger/` — telemetry recorder and log storage.
*   `data-playback/` — log viewer and visualization tools.
*   `hal-layer/` — hardware simulator and sensor emulation.
*   `shared/` — MQTT broker configuration.
*   `docs/` — documentation and tutorials.

---

## 🚀 Getting Started

### 1. Prerequisites
*   **Python 3.9+**
*   **MQTT Broker**: You need an MQTT broker (like [Mosquitto](https://mosquitto.org/)) running on `localhost:1883`.
*   **Docker** and **Docker Compose** installed for containerized deployment.

### 2. Installation
Clone the repository and spin up all services:

```bash
git clone https://github.com/safwansatil/triton.git
cd triton

docker compose up --build
```

Docker Compose will provision:
*   `mqtt-broker`: Eclipse Mosquitto MQTT broker.
*   `data-recorder`: saves telemetry to `./data-logger/logs`.
*   `hardware-simulator`: simulates depth and sensor data.
*   `mission-controller`: runs `core-backend/mission_controller.py` with the default mission file.

### 3. Visualizing Results
Run the playback tool locally after logs are generated:

```bash
python -m venv venv
source venv/bin/activate    # Windows: venv\Scripts\activate
pip install -r requirements.txt
python data-playback/data_viewer.py
```

### 4. Manual Development Run
If you want to run components manually without Docker:

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Then launch each service in separate terminals:

```bash
# Terminal 1
python data-logger/data_recorder.py

# Terminal 2
python hal-layer/hardware_simulator.py

# Terminal 3
python core-backend/mission_controller.py --mission core-backend/missions/dive.yaml
```

> Note: the MQTT broker must be running locally on `localhost:1883` for manual mode.

---

## 📄 Mission Schema
Missions are defined in YAML format. Example:

```yaml
mission:
  name: "demo_dive"
  safety_depth_limit: 5.0
  steps:
    - id: 1
      action: dive
      target_depth: 2.0
      tolerance: 0.1
      timeout_seconds: 30
    - id: 2
      action: hold
      duration_seconds: 10
    - id: 3
      action: surface
```

---

## 🛠️ Tech Stack
*   **Language**: Python 3
*   **Communication**: MQTT (Paho-MQTT v2.1)
*   **Configuration**: YAML (PyYAML)
*   **Visualization**: Matplotlib
*   **Data Storage**: CSV
*   **Orchestration**: Docker & Docker Compose