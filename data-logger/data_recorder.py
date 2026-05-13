"""
data-logger/data_recorder.py
Records all MQTT messages to a CSV file during a mission.
Run this BEFORE starting the mission controller.
"""

import os
import sys
import csv
import time

# Ensure shared package is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from shared.mqtt_client import AquaClient


class DataRecorder:
    def __init__(self):
        self.client = AquaClient("data-recorder")
        self.message_count = 0
        
        # Create output directory and file
        os.makedirs("logs", exist_ok=True)
        timestamp = int(time.time())
        self.output_file = f"logs/mission_{timestamp}.csv"
        
        self.csv_file = open(self.output_file, 'w', newline='')
        self.writer = csv.writer(self.csv_file)
        self.writer.writerow(["timestamp", "topic", "payload"])
        
        print(f"Recording to: {self.output_file}")
    
    def make_callback(self, topic_name):
        """Create a callback that records messages for a specific topic."""
        def callback(client, userdata, msg):
            payload_str = msg.payload.decode('utf-8')
            self.writer.writerow([time.time(), msg.topic, payload_str])
            self.csv_file.flush()
            self.message_count += 1
            print(f"  [{self.message_count}] {msg.topic}: {payload_str[:60]}")
        return callback
    
    def run(self):
        print("[data-recorder] Waiting for connection...")
        if not self.client.wait_for_connection():
            print("  ! ERROR: Could not connect to broker.")
            return

        # Subscribe to everything important
        topics = [
            "aqua/sensors/depth",
            "aqua/sensors/status",
            "aqua/actuators/thrusters",
            "aqua/mission/state",
            "aqua/system/#"
        ]
        
        for topic in topics:
            self.client.subscribe(topic, self.make_callback(topic))
        
        print("Recording started. Press Ctrl+C to stop.\n")
        
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print(f"\n\nRecording stopped.")
            print(f"Total messages recorded: {self.message_count}")
            print(f"Saved to: {self.output_file}")
            self.csv_file.close()
            self.client.stop()


if __name__ == "__main__":
    recorder = DataRecorder()
    recorder.run()  