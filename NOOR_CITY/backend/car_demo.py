"""Server-owned timed vehicle experiment, sharing the existing SQLite database."""
import sqlite3
import time
from pathlib import Path
from contextlib import closing
from fastapi import APIRouter, HTTPException
from smart_rules import calculate_brightness

DB = Path(__file__).with_name('noor_city.db')
DURATION = 28.0
LUX = 15.0
router = APIRouter(prefix='/api/vehicle-demo', tags=['Vehicle simulation'])


def connect():
    conn = sqlite3.connect(DB, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_demo():
    with closing(connect()) as conn, conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS vehicle_demo_runs (
            lamp_id INTEGER PRIMARY KEY REFERENCES lamps(id),
            started_at REAL NOT NULL
        )''')


def phase(started, now):
    elapsed = max(0.0, now - started)
    if elapsed < 6:
        name, motion, begin = 'approach', 0, 0
    elif elapsed < 18:
        name, motion, begin = 'passing', 1, 6
    elif elapsed < DURATION:
        name, motion, begin = 'departed', 0, 18
    else:
        name, motion, begin = 'finished', None, DURATION
    return dict(phase=name, motion=motion, elapsed=elapsed, phase_started_at=started + begin,
                active=elapsed < DURATION, progress=min(1, elapsed / DURATION))


def active_overrides(now=None):
    now = time.time() if now is None else now
    with closing(connect()) as conn:
        rows = conn.execute('SELECT lamp_id, started_at FROM vehicle_demo_runs WHERE started_at > ?',
                            (now - DURATION,)).fetchall()
    return {r['lamp_id']: phase(r['started_at'], now) for r in rows}


def snapshot(conn, lamp_id):
    lamp = conn.execute('''SELECT l.id, l.district, l.is_on, l.brightness,
        COALESCE(m.mode,'manual') AS mode FROM lamps l LEFT JOIN lamp_control_modes m
        ON m.lamp_id=l.id WHERE l.id=?''', (lamp_id,)).fetchone()
    if not lamp:
        raise HTTPException(404, 'Lamp not found')
    reading = conn.execute('''SELECT ambient_lux, motion_detected, recorded_at,
        CAST(strftime('%s', recorded_at) AS INTEGER) AS epoch FROM sensor_readings
        WHERE lamp_id=? ORDER BY id DESC LIMIT 1''', (lamp_id,)).fetchone()
    run = conn.execute('SELECT started_at FROM vehicle_demo_runs WHERE lamp_id=?', (lamp_id,)).fetchone()
    now = time.time()
    p = phase(run['started_at'], now) if run else dict(phase='idle',motion=None,elapsed=0,active=False,progress=0,phase_started_at=None)
    target = calculate_brightness(LUX, p['motion']) if p['active'] else None
    # Allow SQLite's second-resolution timestamp only from this phase onward.
    fresh = bool(reading and reading['epoch'] is not None and 0 <= now-reading['epoch'] < 5)
    matched = bool(p['active'] and fresh and reading['epoch'] >= int(p['phase_started_at']) and
                   reading['motion_detected']==p['motion'] and reading['ambient_lux']==LUX and
                   lamp['mode']=='auto' and lamp['brightness']==target and lamp['is_on']==int(target>0))
    return dict(lamp=dict(lamp), sensor=dict(reading) if reading else None, run_started_at=run['started_at'] if run else None,
                server_time=now, duration=DURATION, expected_brightness=target, matched=matched,
                sensor_fresh=fresh, **p)


@router.get('/{lamp_id}')
def get_demo(lamp_id: int):
    with closing(connect()) as conn:
        return snapshot(conn, lamp_id)


@router.post('/{lamp_id}/start', status_code=201)
def start_demo(lamp_id: int):
    with closing(connect()) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        data = snapshot(conn, lamp_id)
        if data['lamp']['mode'] != 'auto':
            raise HTTPException(409, 'Switch to AUTO mode first')
        if data['active']:
            raise HTTPException(409, 'Vehicle test already running')
        conn.execute('''INSERT INTO vehicle_demo_runs(lamp_id,started_at) VALUES (?,?)
            ON CONFLICT(lamp_id) DO UPDATE SET started_at=excluded.started_at''', (lamp_id, time.time()))
        return snapshot(conn, lamp_id)
