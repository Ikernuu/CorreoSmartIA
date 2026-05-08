import json
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config import settings

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/calendar"]

# Duración por defecto de cada visita (en minutos)
DEFAULT_DURATION_MINUTES = 60

# Horario laboral
BUSINESS_HOURS_START = 9   # 9:00
BUSINESS_HOURS_END = 18    # 18:00
BUSINESS_DAYS = [0, 1, 2, 3, 4]  # Lunes a Viernes


def _build_service():
    creds_dict = settings.get_google_credentials_dict()
    credentials = service_account.Credentials.from_service_account_info(
        creds_dict, scopes=SCOPES
    )
    return build("calendar", "v3", credentials=credentials, cache_discovery=False)


def check_availability(date_str: str) -> dict:
    """
    Comprueba slots libres para una fecha dada.
    date_str: 'YYYY-MM-DD'
    Devuelve lista de horarios disponibles o error.
    """
    try:
        tz = ZoneInfo(settings.business_timezone)
        date = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=tz)

        if date.weekday() not in BUSINESS_DAYS:
            return {"available": False, "reason": "El negocio no trabaja ese día"}

        day_start = date.replace(hour=BUSINESS_HOURS_START, minute=0, second=0, microsecond=0)
        day_end = date.replace(hour=BUSINESS_HOURS_END, minute=0, second=0, microsecond=0)

        service = _build_service()
        events_result = service.events().list(
            calendarId=settings.google_calendar_id,
            timeMin=day_start.isoformat(),
            timeMax=day_end.isoformat(),
            singleEvents=True,
            orderBy="startTime",
        ).execute()

        busy_slots = []
        for event in events_result.get("items", []):
            start = event["start"].get("dateTime")
            end = event["end"].get("dateTime")
            if start and end:
                busy_slots.append({
                    "start": datetime.fromisoformat(start),
                    "end": datetime.fromisoformat(end),
                })

        available_slots = []
        current = day_start
        while current + timedelta(minutes=DEFAULT_DURATION_MINUTES) <= day_end:
            slot_end = current + timedelta(minutes=DEFAULT_DURATION_MINUTES)
            is_busy = any(
                b["start"] < slot_end and b["end"] > current
                for b in busy_slots
            )
            if not is_busy:
                available_slots.append(current.strftime("%H:%M"))
            current += timedelta(minutes=30)

        if not available_slots:
            return {"available": False, "reason": "No hay horarios libres ese día"}

        return {"available": True, "slots": available_slots, "date": date_str}

    except ValueError:
        return {"error": "Formato de fecha incorrecto, usa YYYY-MM-DD"}
    except HttpError as e:
        logger.error("Google Calendar API error en check_availability: %s", e)
        return {"error": "No se pudo consultar el calendario, intenta de nuevo"}


def create_appointment(
    date_str: str,
    time_str: str,
    client_name: str,
    client_phone: str,
    service_description: str,
) -> dict:
    """
    Crea una cita en Google Calendar.
    date_str: 'YYYY-MM-DD'
    time_str: 'HH:MM'
    Devuelve el ID del evento creado o error.
    """
    try:
        tz = ZoneInfo(settings.business_timezone)
        start_dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M").replace(tzinfo=tz)
        end_dt = start_dt + timedelta(minutes=DEFAULT_DURATION_MINUTES)

        event = {
            "summary": f"Visita: {client_name}",
            "description": (
                f"Cliente: {client_name}\n"
                f"Teléfono: {client_phone}\n"
                f"Servicio: {service_description}\n"
                f"Cita agendada por agente de voz IA"
            ),
            "start": {"dateTime": start_dt.isoformat(), "timeZone": settings.business_timezone},
            "end": {"dateTime": end_dt.isoformat(), "timeZone": settings.business_timezone},
            "reminders": {
                "useDefault": False,
                "overrides": [
                    {"method": "email", "minutes": 24 * 60},
                    {"method": "popup", "minutes": 60},
                ],
            },
        }

        service = _build_service()
        created = service.events().insert(
            calendarId=settings.google_calendar_id, body=event
        ).execute()

        return {
            "success": True,
            "event_id": created["id"],
            "date": date_str,
            "time": time_str,
            "client": client_name,
        }

    except ValueError:
        return {"error": "Fecha u hora con formato incorrecto"}
    except HttpError as e:
        logger.error("Google Calendar API error en create_appointment: %s", e)
        return {"error": "No se pudo crear la cita, intenta de nuevo"}


def cancel_appointment(event_id: str) -> dict:
    """Cancela una cita por su ID de evento."""
    try:
        service = _build_service()
        service.events().delete(
            calendarId=settings.google_calendar_id, eventId=event_id
        ).execute()
        return {"success": True, "event_id": event_id}
    except HttpError as e:
        if e.resp.status == 404:
            return {"error": "No se encontró la cita"}
        logger.error("Google Calendar API error en cancel_appointment: %s", e)
        return {"error": "No se pudo cancelar la cita"}


def modify_appointment(
    event_id: str,
    new_date_str: str,
    new_time_str: str,
) -> dict:
    """Cambia la fecha/hora de una cita existente."""
    try:
        tz = ZoneInfo(settings.business_timezone)
        new_start = datetime.strptime(
            f"{new_date_str} {new_time_str}", "%Y-%m-%d %H:%M"
        ).replace(tzinfo=tz)
        new_end = new_start + timedelta(minutes=DEFAULT_DURATION_MINUTES)

        service = _build_service()
        event = service.events().get(
            calendarId=settings.google_calendar_id, eventId=event_id
        ).execute()

        event["start"] = {"dateTime": new_start.isoformat(), "timeZone": settings.business_timezone}
        event["end"] = {"dateTime": new_end.isoformat(), "timeZone": settings.business_timezone}

        updated = service.events().update(
            calendarId=settings.google_calendar_id, eventId=event_id, body=event
        ).execute()

        return {
            "success": True,
            "event_id": updated["id"],
            "new_date": new_date_str,
            "new_time": new_time_str,
        }

    except ValueError:
        return {"error": "Fecha u hora con formato incorrecto"}
    except HttpError as e:
        if e.resp.status == 404:
            return {"error": "No se encontró la cita a modificar"}
        logger.error("Google Calendar API error en modify_appointment: %s", e)
        return {"error": "No se pudo modificar la cita"}


def get_upcoming_appointments(days_ahead: int = 7) -> dict:
    """Devuelve las próximas citas (usado internamente para contexto)."""
    try:
        tz = ZoneInfo(settings.business_timezone)
        now = datetime.now(tz)
        end = now + timedelta(days=days_ahead)

        service = _build_service()
        events_result = service.events().list(
            calendarId=settings.google_calendar_id,
            timeMin=now.isoformat(),
            timeMax=end.isoformat(),
            singleEvents=True,
            orderBy="startTime",
            maxResults=20,
        ).execute()

        appointments = []
        for event in events_result.get("items", []):
            start = event["start"].get("dateTime", event["start"].get("date"))
            appointments.append({
                "event_id": event["id"],
                "summary": event.get("summary", "Sin título"),
                "start": start,
                "description": event.get("description", ""),
            })

        return {"success": True, "appointments": appointments}

    except HttpError as e:
        logger.error("Google Calendar API error en get_upcoming_appointments: %s", e)
        return {"error": "No se pudieron obtener las citas"}
