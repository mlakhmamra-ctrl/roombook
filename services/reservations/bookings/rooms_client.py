"""REST client for the rooms service, with retries on network errors and 5xx."""

import logging
import time

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class RoomNotFound(Exception):
    pass


class RoomsServiceUnavailable(Exception):
    pass


def fetch_room(room_id, authorization):
    """Return the room as seen by the caller, forwarding the caller's JWT.

    The rooms service filters by organization, so a room of another
    organization comes back as 404 just like a missing one.
    """
    url = f"{settings.ROOMS_SERVICE_URL}/api/rooms/{int(room_id)}/"
    attempts = max(1, settings.ROOMS_SERVICE_RETRIES)

    for attempt in range(1, attempts + 1):
        try:
            response = requests.get(
                url,
                headers={"Authorization": authorization, "Accept": "application/json"},
                timeout=settings.ROOMS_SERVICE_TIMEOUT,
            )
        except requests.RequestException as exc:
            logger.warning("Rooms service call failed (attempt %s/%s): %s", attempt, attempts, exc)
        else:
            if response.status_code == 200:
                return response.json()
            if response.status_code == 404:
                raise RoomNotFound(room_id)
            if response.status_code < 500:
                logger.error("Rooms service refused the call: HTTP %s", response.status_code)
                raise RoomsServiceUnavailable(f"HTTP {response.status_code}")
            logger.warning(
                "Rooms service error HTTP %s (attempt %s/%s)", response.status_code, attempt, attempts
            )

        if attempt < attempts:
            time.sleep(0.5 * 2 ** (attempt - 1))

    raise RoomsServiceUnavailable(f"no answer after {attempts} attempts")
