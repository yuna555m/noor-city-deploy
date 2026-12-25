from io import BytesIO
import os
from pathlib import Path
import sqlite3
from typing import Literal

from car_demo import init_demo, router as vehicle_demo_router
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response as ExcelResponse
from mqtt_commands import publish_lamp_command
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from pydantic import BaseModel, Field

app = FastAPI(title="NOOR CITY API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DEFAULT_DB = Path(__file__).with_name("noor_city.db")
DB = Path(os.getenv("NOOR_DB_PATH", str(DEFAULT_DB)))


def get_db_connection(row_factory: bool = False) -> sqlite3.Connection:
    DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB, timeout=15.0, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=15000;")
    conn.execute("PRAGMA foreign_keys=ON;")
    if row_factory:
        conn.row_factory = sqlite3.Row
    return conn


@app.get("/api/health")
def health():
    try:
        with get_db_connection() as conn:
            conn.execute("SELECT 1").fetchone()
        db_ok = True
    except sqlite3.Error:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "project": "NOOR CITY",
        "db": db_ok,
    }


@app.get("/api/lamps")
def get_lamps():
    with get_db_connection(row_factory=True) as conn:
        lamps = conn.execute(
            "SELECT l.id, l.district, l.is_on, l.brightness, "
            "COALESCE(m.mode, 'manual') AS mode "
            "FROM lamps AS l "
            "LEFT JOIN lamp_control_modes AS m ON m.lamp_id = l.id "
            "ORDER BY l.id"
        ).fetchall()

    return [dict(lamp) for lamp in lamps]


def send_lamp_command(lamp_id: int, brightness: int):
    with get_db_connection() as conn:
        lamp = conn.execute(
            "SELECT id FROM lamps WHERE id=?",
            (lamp_id,),
        ).fetchone()

        if lamp is None:
            raise HTTPException(status_code=404, detail="Lamp not found")

        row = conn.execute(
            "SELECT mode FROM lamp_control_modes WHERE lamp_id = ?",
            (lamp_id,),
        ).fetchone()

    if row is not None and row[0] == "auto":
        raise HTTPException(
            status_code=409,
            detail="Lamp is in AUTO mode; switch to MANUAL first",
        )

    try:
        publish_lamp_command(lamp_id, brightness)
    except Exception as error:
        raise HTTPException(
            status_code=503,
            detail="MQTT command delivery failed",
        ) from error

    return {
        "id": lamp_id,
        "is_on": 1 if brightness > 0 else 0,
        "brightness": brightness,
        "status": "command_sent",
    }


@app.post("/api/lamps/{lamp_id}/{action}", status_code=202)
def control_lamp(lamp_id: int, action: str):
    if action not in ("on", "off"):
        raise HTTPException(status_code=400, detail="Invalid action")

    brightness = 100 if action == "on" else 0
    return send_lamp_command(lamp_id, brightness)


@app.post("/api/lamps/{lamp_id}/brightness/{level}", status_code=202)
def set_brightness(lamp_id: int, level: int):
    if not 0 <= level <= 100:
        raise HTTPException(
            status_code=400, detail="Brightness must be between 0 and 100"
        )

    return send_lamp_command(lamp_id, level)


@app.get("/api/lamps/{lamp_id}/mode")
def get_lamp_mode(lamp_id: int):
    with get_db_connection() as conn:
        lamp = conn.execute(
            "SELECT id FROM lamps WHERE id = ?",
            (lamp_id,),
        ).fetchone()

        if lamp is None:
            raise HTTPException(status_code=404, detail="Lamp not found")

        row = conn.execute(
            "SELECT mode FROM lamp_control_modes WHERE lamp_id = ?",
            (lamp_id,),
        ).fetchone()

    return {
        "id": lamp_id,
        "mode": row[0] if row else "manual",
    }


class LampModeRequest(BaseModel):
    mode: Literal["manual", "auto"]


@app.put("/api/lamps/{lamp_id}/mode")
def update_lamp_mode(lamp_id: int, request: LampModeRequest):
    with get_db_connection() as conn:
        lamp = conn.execute(
            "SELECT id FROM lamps WHERE id = ?",
            (lamp_id,),
        ).fetchone()

        if lamp is None:
            raise HTTPException(status_code=404, detail="Lamp not found")

        conn.execute(
            """
            INSERT INTO lamp_control_modes (lamp_id, mode)
            VALUES (?, ?)
            ON CONFLICT(lamp_id)
            DO UPDATE SET mode = excluded.mode
            """,
            (lamp_id, request.mode),
        )

    return {
        "id": lamp_id,
        "mode": request.mode,
        "status": "mode_updated",
    }


@app.get("/api/sensors/latest")
def get_latest_sensor_readings():
    with get_db_connection(row_factory=True) as conn:
        readings = conn.execute(
            """
            SELECT
                s.lamp_id,
                s.ambient_lux,
                s.motion_detected,
                s.recorded_at
            FROM sensor_readings AS s
            JOIN (
                SELECT lamp_id, MAX(id) AS latest_id
                FROM sensor_readings
                GROUP BY lamp_id
            ) AS latest
            ON s.id = latest.latest_id
            ORDER BY s.lamp_id
            """
        ).fetchall()

    return [dict(row) for row in readings]


@app.get("/api/faults")
def get_faults():
    with get_db_connection(row_factory=True) as conn:
        faults = conn.execute(
            """
            SELECT
                f.id,
                f.lamp_id,
                l.district,
                f.fault_type,
                f.description,
                f.severity,
                f.source,
                f.status,
                f.created_at,
                f.resolved_at
            FROM fault_events AS f
            JOIN lamps AS l ON l.id = f.lamp_id
            ORDER BY f.id DESC
            LIMIT 100
            """
        ).fetchall()

    return [dict(row) for row in faults]


class FaultCreateRequest(BaseModel):
    fault_type: Literal[
        "lamp_failure",
        "sensor_failure",
        "communication_failure",
        "power_failure",
    ] = "lamp_failure"

    severity: Literal["low", "medium", "high"] = "medium"
    description: str | None = Field(default=None, max_length=300)


@app.post("/api/faults/simulate/{lamp_id}", status_code=201)
def create_simulated_fault(lamp_id: int, request: FaultCreateRequest):
    with get_db_connection() as conn:
        lamp = conn.execute(
            "SELECT id FROM lamps WHERE id = ?",
            (lamp_id,),
        ).fetchone()

        if lamp is None:
            raise HTTPException(status_code=404, detail="Lamp not found")

        cursor = conn.execute(
            """
            INSERT INTO fault_events
            (lamp_id, fault_type, description, severity, source, status)
            VALUES (?, ?, ?, ?, 'simulation', 'open')
            """,
            (
                lamp_id,
                request.fault_type,
                request.description,
                request.severity,
            ),
        )

        fault_id = cursor.lastrowid

    return {
        "id": fault_id,
        "lamp_id": lamp_id,
        "fault_type": request.fault_type,
        "severity": request.severity,
        "source": "simulation",
        "status": "open",
    }


@app.post("/api/faults/{fault_id}/resolve")
def resolve_fault(fault_id: int):
    with get_db_connection() as conn:
        fault = conn.execute(
            "SELECT id, lamp_id, status FROM fault_events WHERE id = ?",
            (fault_id,),
        ).fetchone()

        if fault is None:
            raise HTTPException(status_code=404, detail="Fault not found")

        if fault[2] == "resolved":
            raise HTTPException(
                status_code=409, detail="Fault already resolved"
            )

        conn.execute(
            """
            UPDATE fault_events
            SET status = 'resolved',
                resolved_at = CURRENT_TIMESTAMP
            WHERE id = ? AND status = 'open'
            """,
            (fault_id,),
        )

    return {
        "id": fault_id,
        "lamp_id": fault[1],
        "status": "resolved",
        "message": "Fault record closed successfully",
    }


@app.post("/api/faults/simulated/resolve-all")
def resolve_all_simulated_faults():
    with get_db_connection() as conn:
        cursor = conn.execute(
            """
            UPDATE fault_events
            SET status = 'resolved',
                resolved_at = CURRENT_TIMESTAMP
            WHERE status = 'open'
              AND source = 'simulation'
            """
        )

        resolved_count = cursor.rowcount

    return {
        "status": "ok",
        "resolved_count": resolved_count,
        "message": "Open simulated fault records closed",
    }


# NOOR CITY - Native Excel XLSX export
class NoorExcelRow(BaseModel):
    branch: str
    name: str
    total_poles: int
    enabled: bool
    is_lit: bool
    dim_percent: float
    mode: str
    simulation_time: str


class NoorExcelRequest(BaseModel):
    rows: list[NoorExcelRow]


@app.post("/api/reports/simulation.xlsx")
def export_noor_excel(request: NoorExcelRequest):
    expected = set("ABCDEFGH")
    branches = [r.branch for r in request.rows]

    if len(branches) != 8 or set(branches) != expected:
        raise HTTPException(
            status_code=422,
            detail="Exactly eight unique branches A-H are required",
        )

    if len(set(branches)) != 8:
        raise HTTPException(status_code=422, detail="Duplicate branch")

    with get_db_connection() as conn:
        results = conn.execute(
            """
            SELECT lamp_id, COUNT(*)
            FROM fault_events
            WHERE status = 'open'
            GROUP BY lamp_id
            """
        ).fetchall()

    fault_counts = {lamp_id: count for lamp_id, count in results}

    wb = Workbook()
    ws = wb.active
    ws.title = "تقرير الإنارة"
    ws.sheet_view.rightToLeft = True

    ws.merge_cells("A1:I2")
    title = ws["A1"]
    title.value = "NOOR CITY | تقرير محاكاة إنارة الشوارع"
    title.font = Font(name="Arial", size=17, bold=True, color="FFFFFF")
    title.fill = PatternFill("solid", fgColor="10273C")
    title.alignment = Alignment(horizontal="center", vertical="center")

    ws.merge_cells("A3:I3")
    ws["A3"] = "تقرير تجريبي — بيانات القطاعات والمحاكاة وبلاغات SQLite"
    ws["A3"].alignment = Alignment(horizontal="center")
    ws["A3"].font = Font(name="Arial", size=11, color="415A70")

    headers = [
        "رمز الفرع",
        "اسم الفرع",
        "أعمدة المحاكاة",
        "المنطقة مفعلة",
        "حالة الإضاءة",
        "شدة الإضاءة %",
        "وضع التحكم",
        "البلاغات المفتوحة",
        "وقت المحاكاة",
    ]

    for col, name in enumerate(headers, 1):
        cell = ws.cell(row=5, column=col, value=name)
        cell.fill = PatternFill("solid", fgColor="173C59")
        cell.font = Font(name="Arial", bold=True, color="FFFFFF", size=11)
        cell.alignment = Alignment(horizontal="center", vertical="center")

    names = {"auto": "تلقائي", "manual": "يدوي", "eco": "توفير طاقة"}

    report = {r.branch: r for r in request.rows}

    for i, branch in enumerate("ABCDEFGH", start=6):
        r = report[branch]
        lamp_id = ord(branch) - ord("A") + 1

        values = [
            branch,
            r.name,
            r.total_poles,
            "نعم" if r.enabled else "لا",
            "مضيئة" if r.is_lit else "مطفأة",
            r.dim_percent,
            names.get(r.mode, r.mode),
            fault_counts.get(lamp_id, 0),
            r.simulation_time,
        ]

        for col, value in enumerate(values, 1):
            cell = ws.cell(i, col, value)
            cell.font = Font(name="Arial", size=11)
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.fill = PatternFill(
                "solid",
                fgColor="F0F6FA" if i % 2 == 0 else "FFFFFF",
            )

        if values[7] > 0:
            ws.cell(i, 8).font = Font(
                name="Arial", bold=True, color="C62828"
            )

        ws.row_dimensions[i].height = 25

    widths = [15, 22, 23, 20, 20, 20, 20, 23, 20]

    for col, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(col)].width = width

    ws.row_dimensions[1].height = 28
    ws.row_dimensions[2].height = 14
    ws.row_dimensions[3].height = 25
    ws.row_dimensions[5].height = 32

    ws.freeze_panes = "A6"
    ws.auto_filter.ref = "A5:I13"

    ws.merge_cells("A16:I16")
    ws["A16"] = (
        "تنبيه: أعداد الأعمدة وحسابات الإضاءة محاكاة؛ "
        "البلاغات مأخوذة من قاعدة بيانات النظام."
    )
    ws["A16"].font = Font(name="Arial", italic=True, color="8A5B19")
    ws["A16"].alignment = Alignment(horizontal="center")

    output = BytesIO()
    wb.save(output)

    return ExcelResponse(
        content=output.getvalue(),
        media_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        headers={
            "Content-Disposition": 'attachment; filename="NOOR_CITY_Report.xlsx"'
        },
    )


# NOOR_CITY_VEHICLE_DEMO
init_demo()
app.include_router(vehicle_demo_router)
