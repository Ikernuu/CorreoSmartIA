"""
Google Calendar service using a Service Account.
Credentials file path is set via GOOGLE_SERVICE_ACCOUNT_FILE in .env
"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from google.oauth2 import service_account
from googleapiclient.discovery import build

from config import GOOGLE_CALENDAR_ID, GOOGLE_SERVICE_ACCOUNT_FILE

SCOPES = ["https://www.googleapis.com/auth/calendar"]
TIMEZONE = "Europe/Madrid"


def _get_service():
    creds = service_account.Credentials.from_service_account_file(
        GOOGLE_SERVICE_ACCOUNT_FILE, scopes=SCOPES
    )
    return build("calendar", "v3", credentials=creds, cache_discovery=False)


def _parse_datetime(fecha: str, hora: str) -> tuple[str, str]:
    """Convierte 'DD/MM/YYYY' + 'HH:MM' a ISO 8601 con timezone."""
    tz = ZoneInfo(TIMEZONE)
    start = datetime.strptime(f"{fecha} {hora}", "%d/%m/%Y %H:%M").replace(tzinfo=tz)
    end = start + timedelta(hours=1)
    return start.isoformat(), end.isoformat()


def book_appointment(nombre: str, telefono: str, fecha: str, hora: str, motivo: str = "") -> dict:
    service = _get_service()
    start_iso, end_iso = _parse_datetime(fecha, hora)

    event = {
        "summary": f"Cita — {nombre}",
        "description": f"Teléfono: {telefono}\nMotivo: {motivo}",
        "start": {"dateTime": start_iso, "timeZone": TIMEZONE},
        "end": {"dateTime": end_iso, "timeZone": TIMEZONE},
    }

    created = service.events().insert(calendarId=GOOGLE_CALENDAR_ID, body=event).execute()
    return {
        "success": True,
        "event_id": created["id"],
        "link": created.get("htmlLink", ""),
    }


def check_appointments(telefono: str) -> list[dict]:
    service = _get_service()
    now = datetime.utcnow().isoformat() + "Z"

    result = service.events().list(
        calendarId=GOOGLE_CALENDAR_ID,
        timeMin=now,
        q=telefono,
        singleEvents=True,
        orderBy="startTime",
        maxResults=5,
    ).execute()

    events = result.get("items", [])
    citas = []
    for e in events:
        start = e["start"].get("dateTime", e["start"].get("date", ""))
        citas.append({
            "event_id": e["id"],
            "summary": e.get("summary", ""),
            "fecha": start[:10],
            "hora": start[11:16] if len(start) > 10 else "",
        })
    return citas


def cancel_appointment(telefono: str, fecha: str = "") -> dict:
    citas = check_appointments(telefono)

    if not citas:
        return {"success": False, "reason": "no_appointments_found"}

    # Si se proporcionó fecha, busca la que coincida
    target = None
    if fecha:
        fecha_iso = datetime.strptime(fecha, "%d/%m/%Y").strftime("%Y-%m-%d")
        target = next((c for c in citas if c["fecha"] == fecha_iso), None)
    else:
        target = citas[0]  # Cancela la próxima

    if not target:
        return {"success": False, "reason": "appointment_not_found_for_date"}

    service = _get_service()
    service.events().delete(calendarId=GOOGLE_CALENDAR_ID, eventId=target["event_id"]).execute()
    return {"success": True, "cancelled": target}


def get_available_slots(fecha: str, duracion_minutos: int = 60) -> list[str]:
    """Devuelve horas disponibles en bloques de `duracion_minutos` entre 09:00 y 18:00."""
    service = _get_service()
    tz = ZoneInfo(TIMEZONE)

    day = datetime.strptime(fecha, "%d/%m/%Y").replace(tzinfo=tz)
    time_min = day.replace(hour=9, minute=0, second=0).isoformat()
    time_max = day.replace(hour=18, minute=0, second=0).isoformat()

    result = service.events().list(
        calendarId=GOOGLE_CALENDAR_ID,
        timeMin=time_min,
        timeMax=time_max,
        singleEvents=True,
        orderBy="startTime",
    ).execute()

    busy_hours = set()
    for e in result.get("items", []):
        start_str = e["start"].get("dateTime", "")
        if start_str:
            busy_hours.add(start_str[11:16])

    slots = []
    current = day.replace(hour=9, minute=0)
    end_of_day = day.replace(hour=18, minute=0)
    while current < end_of_day:
        slot = current.strftime("%H:%M")
        if slot not in busy_hours:
            slots.append(slot)
        current += timedelta(minutes=duracion_minutos)

    return slots
