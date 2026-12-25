import sqlite3
import time
import sys
from pathlib import Path
from contextlib import closing

DB = Path(__file__).with_name("noor_city.db")

CHECK_INTERVAL = 10
STALE_THRESHOLD = 90
STARTUP_GRACE = 90
FRESH_THRESHOLD = 30

FAULT_TYPE = "communication_failure"


def get_sensor_ages():
    with closing(sqlite3.connect(str(DB), timeout=10)) as conn:
        conn.execute("PRAGMA busy_timeout = 10000")

        return conn.execute("""
            SELECT
                l.id,
                CAST(
                    strftime('%s','now') -
                    strftime('%s',MAX(s.recorded_at))
                    AS INTEGER
                ) AS age
            FROM lamps l
            LEFT JOIN sensor_readings s
                ON s.lamp_id = l.id
            GROUP BY l.id
            ORDER BY l.id
        """).fetchall()


def update_fault(lamp_id, action):
    with closing(sqlite3.connect(str(DB), timeout=10)) as conn:
        conn.execute("PRAGMA busy_timeout = 10000")

        with conn:
            if action == "open":
                cursor = conn.execute("""
                    INSERT INTO fault_events
                    (
                        lamp_id,
                        fault_type,
                        description,
                        severity,
                        source,
                        status
                    )
                    SELECT
                        ?,
                        ?,
                        'Sensor telemetry missing from SQLite for 90+ seconds',
                        'medium',
                        'monitoring',
                        'open'
                    WHERE NOT EXISTS (
                        SELECT 1
                        FROM fault_events
                        WHERE lamp_id = ?
                          AND fault_type = ?
                          AND source = 'monitoring'
                          AND status = 'open'
                    )
                """, (
                    lamp_id,
                    FAULT_TYPE,
                    lamp_id,
                    FAULT_TYPE
                ))

            else:
                cursor = conn.execute("""
                    UPDATE fault_events
                    SET status = 'resolved',
                        resolved_at = CURRENT_TIMESTAMP
                    WHERE lamp_id = ?
                      AND fault_type = ?
                      AND source = 'monitoring'
                      AND status = 'open'
                """, (lamp_id, FAULT_TYPE))

        if cursor.rowcount > 0:
            print(
                f"AUTO_FAULT_{action.upper()}: "
                f"LAMP {lamp_id}",
                flush=True
            )


def check_only():
    rows = get_sensor_ages()

    print("NOOR CITY - AUTOMATIC MONITOR CHECK")

    for lamp_id, age in rows:
        status = (
            "MISSING"
            if age is None
            else "STALE"
            if age >= STALE_THRESHOLD
            else "FRESH"
            if 0 <= age <= FRESH_THRESHOLD
            else "DELAYED"
        )

        print(
            f"LAMP {lamp_id}: "
            f"{age} seconds | {status}"
        )

    print("NOOR_CITY_FAULT_MONITOR_CHECK_OK")


def monitor():
    stale_counts = {}
    fresh_counts = {}
    started = time.monotonic()

    print("NOOR_CITY_FAULT_MONITOR_STARTED", flush=True)

    while True:
        try:
            for lamp_id, age in get_sensor_ages():

                stale = (
                    age is None
                    or age >= STALE_THRESHOLD
                )

                fresh = (
                    age is not None
                    and 0 <= age <= FRESH_THRESHOLD
                )

                if stale:
                    stale_counts[lamp_id] = (
                        stale_counts.get(lamp_id, 0) + 1
                    )
                    fresh_counts[lamp_id] = 0

                    if (
                        time.monotonic() - started >= STARTUP_GRACE
                        and stale_counts[lamp_id] >= 2
                    ):
                        update_fault(lamp_id, "open")

                elif fresh:
                    fresh_counts[lamp_id] = (
                        fresh_counts.get(lamp_id, 0) + 1
                    )
                    stale_counts[lamp_id] = 0

                    if fresh_counts[lamp_id] >= 2:
                        update_fault(lamp_id, "resolved")

                else:
                    stale_counts[lamp_id] = 0
                    fresh_counts[lamp_id] = 0

        except Exception as error:
            print(
                "FAULT_MONITOR_ERROR:",
                repr(error),
                flush=True
            )

        time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    if "--check" in sys.argv:
        check_only()
    else:
        monitor()
