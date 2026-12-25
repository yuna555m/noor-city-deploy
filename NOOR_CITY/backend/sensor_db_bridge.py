import json
import math
import sqlite3
from pathlib import Path
from contextlib import closing
from paho.mqtt import client as mqtt

DB = Path(__file__).with_name("noor_city.db")

def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        client.subscribe("noorcity/lamps/+/sensors", qos=1)
        print("SENSOR_DB_BRIDGE_CONNECTED", flush=True)
    else:
        print("MQTT_CONNECTION_FAILED:", reason_code, flush=True)

def on_message(client, userdata, message):
    try:
        lamp_id = int(message.topic.split("/")[2])
        data = json.loads(message.payload.decode("utf-8"))

        lux = data["ambient_lux"]
        motion = data["motion_detected"]

        if not 1 <= lamp_id <= 8:
            return
        if type(data.get("id")) is not int or data["id"] != lamp_id:
            return
        if type(lux) not in (int, float) or not math.isfinite(lux):
            return
        if not 0 <= lux <= 200000:
            return
        if type(motion) is not int or motion not in (0, 1):
            return
        if data.get("simulated") is not True:
            return

        with closing(sqlite3.connect(DB, timeout=10)) as conn, conn:
            conn.execute(
                """
                INSERT INTO sensor_readings
                (lamp_id, ambient_lux, motion_detected)
                VALUES (?, ?, ?)
                """,
                (lamp_id, lux, motion)
            )

        print(
            f"SENSOR_SAVED: Lamp {lamp_id}, Lux {lux}, Motion {motion}",
            flush=True
        )

    except (ValueError, KeyError, IndexError, TypeError,
            json.JSONDecodeError, sqlite3.Error) as error:
        print("SENSOR_ERROR:", error, flush=True)

client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    client_id="noor-city-sensor-db-bridge"
)

client.on_connect = on_connect
client.on_message = on_message

client.connect("127.0.0.1", 1883, 60)
client.loop_forever()
