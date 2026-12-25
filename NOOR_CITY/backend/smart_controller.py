import json
import math
import os
import sqlite3
from pathlib import Path

from paho.mqtt import client as mqtt
from smart_rules import calculate_brightness

DEFAULT_DB = Path(__file__).with_name("noor_city.db")
DB = Path(os.getenv("NOOR_DB_PATH", str(DEFAULT_DB)))
MQTT_HOST = os.getenv("NOOR_MQTT_HOST", "127.0.0.1")
MQTT_PORT = int(os.getenv("NOOR_MQTT_PORT", "1883"))


def get_db_connection() -> sqlite3.Connection:
    DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB, timeout=15.0)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=15000;")
    return conn


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        client.subscribe("noorcity/lamps/+/sensors", qos=1)
        print("SMART_CONTROLLER_CONNECTED", flush=True)
    else:
        print("SMART_CONNECTION_ERROR:", reason_code, flush=True)


def on_message(client, userdata, message):
    try:
        parts = message.topic.split("/")
        if len(parts) < 4:
            return

        lamp_id = int(parts[2])
        data = json.loads(message.payload.decode("utf-8"))

        if not 1 <= lamp_id <= 8:
            return

        if type(data.get("id")) is not int or data["id"] != lamp_id:
            return

        if data.get("simulated") is not True:
            return

        lux = data["ambient_lux"]
        motion = data["motion_detected"]

        if type(lux) not in (int, float):
            return

        if not math.isfinite(lux) or lux < 0:
            return

        if type(motion) is not int or motion not in (0, 1):
            return

        with get_db_connection() as db:
            row = db.execute("""
                SELECT m.mode, l.brightness
                FROM lamp_control_modes m
                JOIN lamps l ON l.id = m.lamp_id
                WHERE m.lamp_id = ?
            """, (lamp_id,)).fetchone()

        if row is None:
            return

        mode, current_brightness = row

        if mode != "auto":
            return

        target = calculate_brightness(lux, motion)

        if current_brightness == target:
            return

        topic = f"noorcity/lamps/{lamp_id}/set"

        result = client.publish(
            topic,
            json.dumps({"brightness": target}),
            qos=1,
            retain=False
        )

        if result.rc == mqtt.MQTT_ERR_SUCCESS:
            print(
                f"AUTO_COMMAND_SENT: Lamp {lamp_id}, "
                f"Lux {lux}, Motion {motion}, "
                f"Brightness {target}%",
                flush=True
            )

    except (ValueError, TypeError, KeyError, IndexError,
            json.JSONDecodeError, sqlite3.Error) as error:
        print("SMART_CONTROLLER_ERROR:", error, flush=True)


client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    client_id="noor-city-smart-controller"
)
client.reconnect_delay_set(min_delay=1, max_delay=15)

client.on_connect = on_connect
client.on_message = on_message

client.connect(MQTT_HOST, MQTT_PORT, 60)
client.loop_forever()
