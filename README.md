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
*   **Hardware Simulator (`hal-layer`)**: A physics-based simulator that models submarine buoyancy, thruster dynamics, and depth telemetry.
*   **Mission Controller (`core-backend`)**: The "brain" of the system. It parses YAML mission files and executes autonomous control loops (Dive, Hold, Surface).
*   **Mission Validator**: Ensures mission profiles are safe and follow physical constraints (depth limits, timeouts).
*   **Data Recorder (`data-logger`)**: A "Black Box" service that logs all system telemetry to CSV files for post-mission analysis.
*   **Data Viewer (`data-playback`)**: Generates professional performance plots from mission logs using Matplotlib.

---

## 🚀 Getting Started

### 1. Prerequisites
*   **Python 3.9+**
*   **MQTT Broker**: You need an MQTT broker (like [Mosquitto](https://mosquitto.org/)) running on `localhost:1883`.

### 2. Installation
```bash
# Clone the repository
git clone https://github.com/safwansatil/triton.git
cd backend_intro

# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Running a Mission
To run a full autonomous mission, you need to start the services in the following order (using separate terminals):

1.  **Start the Recorder**:
    ```bash
    python data-logger/data_recorder.py
    ```
2.  **Start the Simulator**:
    ```bash
    python hal-layer/hardware_simulator.py
    ```
3.  **Run the Mission Controller**:
    ```bash
    python core-backend/mission_controller.py --mission missions/dive.yaml
    ```

### 4. Visualizing Results
After the mission completes, generate a telemetry plot:
```bash
python data-playback/data_viewer.py
```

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