"""Pure processing of reservation events: no Azure SDK here, so it is unit-tested."""

import json
from collections import defaultdict
from datetime import datetime

CREATED = "reservation.created"
CANCELLED = "reservation.cancelled"
KNOWN_TYPES = {CREATED, CANCELLED}
REQUIRED_FIELDS = ("type", "reservation_id", "organization_id", "room_name", "username", "start", "end")


class InvalidEvent(ValueError):
    pass


def parse_event(body):
    try:
        event = json.loads(body)
    except json.JSONDecodeError as exc:
        raise InvalidEvent(f"not JSON: {exc}") from exc
    missing = [field for field in REQUIRED_FIELDS if field not in event]
    if missing:
        raise InvalidEvent(f"missing fields: {', '.join(missing)}")
    if event["type"] not in KNOWN_TYPES:
        raise InvalidEvent(f"unknown type: {event['type']}")
    return event


def _ics_time(value):
    return datetime.fromisoformat(value).strftime("%Y%m%dT%H%M%SZ")


def _ics_text(value):
    return str(value).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def build_ics(event, now):
    """iCalendar (RFC 5545) confirmation that the user can add to their calendar."""
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//RoomBook//Notifications//FR",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:reservation-{event['reservation_id']}@roombook",
        f"DTSTAMP:{now.strftime('%Y%m%dT%H%M%SZ')}",
        f"DTSTART:{_ics_time(event['start'])}",
        f"DTEND:{_ics_time(event['end'])}",
        f"SUMMARY:{_ics_text('Réservation : ' + event['room_name'])}",
        f"LOCATION:{_ics_text(event['room_name'])}",
        f"DESCRIPTION:{_ics_text('Réservée par ' + event['username'])}",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(lines) + "\r\n"


def confirmation_blob_name(event):
    return f"{event['organization_id']}/{event['reservation_id']}.ics"


def audit_entity(event, now):
    """Table Storage row. RowKey is stable so a retried message overwrites itself."""
    return {
        "PartitionKey": str(event["organization_id"]),
        "RowKey": f"{event['reservation_id']}-{event['type']}",
        "EventType": event["type"],
        "ReservationId": int(event["reservation_id"]),
        "RoomName": event["room_name"],
        "Username": event["username"],
        "Start": event["start"],
        "End": event["end"],
        "ProcessedAt": now,
    }


def daily_report(entities, day):
    """Per-organization totals from the audit rows of one day."""
    per_org = defaultdict(lambda: {"created": 0, "cancelled": 0, "booked_hours": 0.0})
    for entity in entities:
        stats = per_org[str(entity["PartitionKey"])]
        if entity["EventType"] == CREATED:
            stats["created"] += 1
            duration = datetime.fromisoformat(entity["End"]) - datetime.fromisoformat(entity["Start"])
            stats["booked_hours"] += duration.total_seconds() / 3600
        elif entity["EventType"] == CANCELLED:
            stats["cancelled"] += 1
    return {
        "day": day.isoformat(),
        "organizations": {
            org: {**stats, "booked_hours": round(stats["booked_hours"], 1)}
            for org, stats in sorted(per_org.items())
        },
    }


def handle_event(body, storage, now):
    """Queue-trigger work: audit every event, store a calendar file for new bookings."""
    event = parse_event(body)
    storage.save_audit(audit_entity(event, now))
    if event["type"] == CREATED:
        storage.save_confirmation(confirmation_blob_name(event), build_ics(event, now))
    return event
