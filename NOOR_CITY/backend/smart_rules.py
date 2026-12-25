import math

def calculate_brightness(ambient_lux, motion_detected):
    lux = float(ambient_lux)

    if not math.isfinite(lux) or lux < 0:
        raise ValueError("Invalid light reading")

    if type(motion_detected) is not int or motion_detected not in (0, 1):
        raise ValueError("Invalid motion reading")

    if lux >= 150:
        return 0

    if lux >= 50:
        return 65 if motion_detected == 1 else 25

    return 90 if motion_detected == 1 else 40
