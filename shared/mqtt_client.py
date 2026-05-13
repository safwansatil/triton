"""
shared/mqtt_client.py
Reusable MQTT client wrapper for all services.
"""

import paho.mqtt.client as mqtt
import json
import time
import os

class AquaClient:
    """
    One instance per service. Handles MQTT connection, publishing, and subscribing.
    
    Usage:
        client = AquaClient("my-service")
        client.publish("aqua/sensors/depth", {"value": 1.5, "unit": "meters"})
        client.subscribe("aqua/actuators/thrusters", my_callback)
    """
    
    def __init__(self, service_name, broker_address=None):
        self.service_name = service_name
        self.connected = False
        broker = broker_address or os.environ.get("MQTT_BROKER", "localhost")
        
        # Unique client ID prevents conflicts. 
        import uuid
        unique_id = f"{service_name}_{uuid.uuid4().hex[:8]}"
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, 
                                  client_id=unique_id)
        
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        
        print(f"[{self.service_name}] Connecting to broker at {broker}...")
        try:
            self.client.connect_async(broker, 1883, 60)
            self.client.loop_start()
        except Exception as e:
            print(f"[{self.service_name}] Connection failed: {e}")
        
    def _on_connect(self, client, userdata, flags, rc, properties=None):
        if rc == 0:
            self.connected = True
            print(f"[{self.service_name}] Connected to MQTT broker.")
        else:
            print(f"[{self.service_name}] Failed to connect, return code {rc}")

    def _on_disconnect(self, client, userdata, flags, rc, properties=None):
        self.connected = False
        print(f"[{self.service_name}] Disconnected from MQTT broker (code: {rc}).")

    def wait_for_connection(self, timeout=10):
        """Block until connected or timeout reached."""
        start_time = time.time()
        while not self.connected and (time.time() - start_time) < timeout:
            time.sleep(0.1)
        return self.connected
        
    def publish(self, topic, payload: dict):
        """Publish a JSON message to a topic. Timestamp added automatically."""
        if not isinstance(payload, dict):
            payload = {"data": payload}
            
        payload["timestamp"] = time.time()
        payload["source"] = self.service_name
        self.client.publish(topic, json.dumps(payload), qos=1)
        
    def subscribe(self, topic, callback):
        """
        Subscribe to a topic with a callback function.
        Callback signature: callback(client, userdata, msg)
        msg.payload is bytes — use json.loads(msg.payload) to decode.
        """
        self.client.subscribe(topic, qos=1)
        self.client.message_callback_add(topic, callback)
        
    def stop(self):
        """Clean shutdown."""
        self.client.loop_stop()
        self.client.disconnect()