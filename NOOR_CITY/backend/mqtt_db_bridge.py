import json
import os
import sqlite3
from pathlib import Path
from paho.mqtt import client as mqtt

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
        client.subscribe("noorcity/lamps/+/state", qos=1)
        print("MQTT_DB_BRIDGE_CONNECTED", flush=True)
    else:
        print("CONNECTION_FAILED:", reason_code, flush=True)


def on_message(client, userdata, message):
    try:
        parts = message.topic.split("/")
        if len(parts) < 4:
            return
        lamp_id = int(parts[2])
        data = json.loads(message.payload.decode("utf-8"))
        brightness = data["brightness"]

        if type(brightness) is not int:
            return
        if not 1 <= lamp_id <= 8:
            return
        if not 0 <= brightness <= 100:
            return
        if type(data.get("id")) is not int or data["id"] != lamp_id:
            return

        is_on = 1 if brightness > 0 else 0

        with get_db_connection() as conn:
            result = conn.execute(
                "UPDATE lamps SET is_on=?, brightness=? WHERE id=?",
                (is_on, brightness, lamp_id),
            )
            conn.commit()

        if result.rowcount:
            print(
                f"DATABASE_UPDATED: Lamp {lamp_id}, Brightness {brightness}%",
                flush=True,
            )

    except (
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        json.JSONDecodeError,
        sqlite3.Error,
    ) as error:
        print("ERROR:", error, flush=True)


client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    client_id="noor-city-db-bridge",
)
client.reconnect_delay_set(min_delay=1, max_delay=15)

client.on_connect = on_connect
client.on_message = on_message
client.connect(MQTT_HOST, MQTT_PORT, 60)
client.loop_forever()
