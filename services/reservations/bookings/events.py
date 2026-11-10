"""Reservation events sent to the Azure Storage queue read by the Azure Function."""

import json
import logging

from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)

RESERVATION_CREATED = "reservation.created"
RESERVATION_CANCELLED = "reservation.cancelled"


def build_event(event_type, reservation):
    return {
        "type": event_type,
        "reservation_id": reservation.pk,
        "organization_id": reservation.organization_id,
        "room_id": reservation.room_id,
        "room_name": reservation.room_name,
        "user_id": reservation.user_id,
        "username": reservation.username,
        "start": reservation.start.isoformat(),
        "end": reservation.end.isoformat(),
        "occurred_at": timezone.now().isoformat(),
    }


def publish(event_type, reservation):
    """Send the event; never fail the HTTP request because of the queue."""
    message = json.dumps(build_event(event_type, reservation))
    if not settings.EVENTS_CONNECTION_STRING:
        logger.info("Event not sent (no queue configured): %s", message)
        return False

    from azure.storage.queue import QueueClient

    try:
        queue = QueueClient.from_connection_string(
            settings.EVENTS_CONNECTION_STRING, settings.EVENTS_QUEUE_NAME
        )
        queue.send_message(message)
    except Exception:
        logger.exception("Could not publish %s for reservation %s", event_type, reservation.pk)
        return False
    logger.info("Published %s for reservation %s", event_type, reservation.pk)
    return True
