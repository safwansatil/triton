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
        broker = broker_address or os.environ.get("MQTT_BROKER", "localhost")
        
        # Unique client ID prevents conflicts
        self.client = mqtt.Client(client_id=f"{service_name}_{time.time_ns()}")
        self.client.connect_async(broker, 1883, 60)
        self.client.loop_start()
        
    def publish(self, topic, payload: dict):
        """Publish a JSON message to a topic. Timestamp added automatically."""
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