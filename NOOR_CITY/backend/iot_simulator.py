import json
from paho.mqtt import client as mqtt

BROKER = "127.0.0.1"
LAMP_COUNT = 8

def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        client.subscribe("noorcity/lamps/+/set", qos=1)
        print("NOOR_CITY_IOT_CONNECTED", flush=True)
    else:
        print("MQTT_CONNECTION_FAILED:", reason_code, flush=True)

def on_message(client, userdata, message):
    try:
        lamp_id = int(message.topic.split("/")[2])
        data = json.loads(message.payload.decode("utf-8"))
        brightness = data["brightness"]

        if not 1 <= lamp_id <= LAMP_COUNT:
            return

        if type(brightness) is not int or not 0 <= brightness <= 100:
            return

        state = {
            "id": lamp_id,
            "is_on": 1 if brightness > 0 else 0,
            "brightness": brightness
        }

        topic = f"noorcity/lamps/{lamp_id}/state"
        client.publish(topic, json.dumps(state), qos=1, retain=True)

        print("LAMP_STATE:", json.dumps(state), flush=True)

    except (ValueError, KeyError, IndexError, TypeError, json.JSONDecodeError) as error:
        print("INVALID_COMMAND:", error, flush=True)

client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    client_id="noor-city-iot-simulator"
)

client.on_connect = on_connect
client.on_message = on_message

client.connect(BROKER, 1883, 60)
client.loop_forever()
