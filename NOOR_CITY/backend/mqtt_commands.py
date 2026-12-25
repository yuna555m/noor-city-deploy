import json
import os
from paho.mqtt import client as mqtt

MQTT_HOST = os.getenv("NOOR_MQTT_HOST", "127.0.0.1")
MQTT_PORT = int(os.getenv("NOOR_MQTT_PORT", "1883"))


def publish_lamp_command(lamp_id: int, brightness: int):
    if not 1 <= lamp_id <= 8:
        raise ValueError("Invalid lamp ID")

    if not 0 <= brightness <= 100:
        raise ValueError("Invalid brightness")

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2
    )
    client.reconnect_delay_set(min_delay=1, max_delay=5)

    client.connect(MQTT_HOST, MQTT_PORT, keepalive=30)
    client.loop_start()

    try:
        message = json.dumps({"brightness": brightness})
        result = client.publish(
            f"noorcity/lamps/{lamp_id}/set",
            message,
            qos=1,
            retain=False,
        )
        result.wait_for_publish(timeout=5)

        if not result.is_published():
            raise TimeoutError("MQTT publish timeout")
    finally:
        client.disconnect()
        client.loop_stop()
