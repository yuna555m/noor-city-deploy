import json
import random
import time
from datetime import datetime
from zoneinfo import ZoneInfo
from paho.mqtt import client as mqtt
from car_demo import init_demo, active_overrides, LUX

client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                     client_id='noor-city-sensors')


def publish_reading(lamp_id, lux, motion):
    reading = {'id': lamp_id, 'ambient_lux': lux, 'motion_detected': motion, 'simulated': True}
    result = client.publish(f'noorcity/lamps/{lamp_id}/sensors', json.dumps(reading), qos=1, retain=True)
    result.wait_for_publish(timeout=5)
    if not result.is_published():
        raise TimeoutError('Sensor MQTT publish timeout')
    print('SENSOR:', json.dumps(reading), flush=True)



def run():
    init_demo()
    client.connect('127.0.0.1', 1883, 60)
    client.loop_start()
    try:
        normal_due = 0.0
        previous_active = set()
        while True:
            now = time.time()
            overrides = active_overrides(now)
            active = set(overrides)
            normal = time.monotonic() >= normal_due
            daytime = 6 <= datetime.now(ZoneInfo('Asia/Aden')).hour < 18
            for lamp_id in range(1, 9):
                if lamp_id in active:
                    # Same existing MQTT sensor topic; the existing controller computes brightness.
                    publish_reading(lamp_id, LUX, overrides[lamp_id]['motion'])
                elif normal or lamp_id in previous_active:
                    lux = round(random.uniform(300, 800) if daytime else random.uniform(2, 25), 1)
                    publish_reading(lamp_id, lux, random.choice([0, 0, 1]))
            if normal:
                normal_due = time.monotonic() + 10
            previous_active = active
            time.sleep(1)
    except KeyboardInterrupt:
        print('SENSOR_SIMULATOR_STOPPED')
    finally:
        client.disconnect()
        client.loop_stop()


if __name__ == "__main__":
    run()
