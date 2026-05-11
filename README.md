# Project Aqua submarine mission control, data log and visualization backend

## What This Does

Four services communicating over MQTT:
- **Hardware Simulator** — Fakes submarine sensors and physics
- **Mission Controller** — Executes autonomous dive missions
- **Data Recorder** — Black box recording of all system messages
- **Data Viewer** — Generates depth-over-time plots from recordings

## Quick Start

### Prerequisites
- Python 3.9+
- Mosquitto MQTT broker


# Virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install
pip install -r requirements.txt