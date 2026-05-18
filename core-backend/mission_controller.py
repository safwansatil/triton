"""
Loads a mission file, executes steps, monitors depth.
flow: 
Load mission → Validate → Step 1: DIVE → wait for depth=2.0
                                     → Step 2: HOLD → wait 5 seconds
                                     → Step 3: SURFACE → wait for depth≈0
                                     → Mission Complete
"""

import sys
import time
import json
import yaml
import os

# Ensure shared package is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from shared.mqtt_client import AquaClient
from mission_validator import validate_mission


class MissionController:
    def __init__(self, mission_file):
        self.client = AquaClient("mission-controller")
        self.current_depth = 0.0
        self.state = "IDLE"
        self.steps = []
        self.current_step_index = 0
        self.step_start_time = 0
        self.last_vertical_thruster = None
        
        # Validate and load mission
        valid, msg = validate_mission(mission_file)
        if not valid:
            print(f"ERROR: {msg}")
            sys.exit(1)
        
        with open(mission_file, 'r') as f:
            self.mission = yaml.safe_load(f)['mission']
        
        self.steps = self.mission['steps']
        print(f"[{self.mission['name']}] Mission loaded with {len(self.steps)} steps.")
    
    def on_depth_update(self, client, userdata, msg):
        """Called every time depth data arrives from the simulator."""
        data = json.loads(msg.payload.decode())
        self.current_depth = data.get("value", 0.0)
    
    def publish_thruster(self, vertical_power):
        """Send thruster command to simulator continuously (10Hz heartbeat)."""
        self.client.publish("aqua/actuators/thrusters", {
            "vertical": vertical_power,
            "horizontal": 0.0,
            "lateral": 0.0
        })
        
        # Only print to the terminal when the target value actually changes
        if vertical_power != self.last_vertical_thruster:
            print(f"  > Actuator State Changed: {vertical_power}")
            self.last_vertical_thruster = vertical_power
    
    def step_dive(self, step):
        """Execute a dive step. Returns True when target depth reached."""
        target = step["target_depth"]
        tolerance = step.get("tolerance", 0.1)
        
        # To DIVE (go deeper), we need positive thruster power
        if self.current_depth < target - tolerance:
            self.publish_thruster(0.3)
        # If we overshot, use negative power to go UP
        elif self.current_depth > target + tolerance:
            self.publish_thruster(-0.1)
        else:
            self.publish_thruster(0.0)
            return True
        return False
    
    def step_hold(self, step):
        """Execute a hold step. Returns True when duration has passed."""
        duration = step["duration_seconds"]
        elapsed = time.time() - self.step_start_time
        
        self.publish_thruster(0.0)
        return elapsed >= duration
    
    def step_surface(self, step):
        """Execute a surface step. Returns True when at surface."""
        tolerance = step.get("tolerance", 0.1)
        
        # To SURFACE (go up), we need negative thruster power
        if self.current_depth > tolerance:
            self.publish_thruster(-0.3)
        else:
            self.publish_thruster(0.0)
            return True
        return False
    
    def execute_step(self, step):
        """Run one step until it completes."""
        action = step["action"]
        self.step_start_time = time.time()
        timeout = step.get("timeout_seconds", 30)
        
        print(f"\n[STEP {step['id']}] Action: {action.upper()}")
        
        while True:
            elapsed = time.time() - self.step_start_time
            if elapsed > timeout:
                print(f"  ! ERROR: Step {step['id']} timed out after {timeout}s")
                break

            if action == "dive":
                done = self.step_dive(step)
            elif action == "hold":
                done = self.step_hold(step)
            elif action == "surface":
                done = self.step_surface(step)
            else:
                done = True
            
            if done:
                print(f"  [OK] Step {step['id']} complete.")
                break
            
            time.sleep(0.1)
    
    def run(self):
        """Main mission loop."""
        print(f"[{self.mission['name']}] Waiting for MQTT connection...")
        if not self.client.wait_for_connection():
            print("  ! ERROR: Could not connect to MQTT broker. Is it running?")
            return

        self.client.subscribe("aqua/sensors/depth", self.on_depth_update)
        
        self.state = "EXECUTING"
        self.client.publish("aqua/mission/state", {"state": self.state})
        
        print("\n--- MISSION STARTING ---")
        
        for i, step in enumerate(self.steps):
            self.current_step_index = i
            self.execute_step(step)
        
        self.state = "COMPLETE"
        self.client.publish("aqua/mission/state", {"state": self.state})
        print("\n--- MISSION COMPLETE ---")
        self.client.stop()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Project Aqua Mission Controller")
    parser.add_argument("--mission", default="missions/simple_dive.yaml",
                        help="Path to mission YAML file")
    args = parser.parse_args()
    
    controller = MissionController(args.mission)
    controller.run()