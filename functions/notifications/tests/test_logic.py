import json
import unittest
from datetime import date, datetime, timezone

from logic import (
    CANCELLED,
    CREATED,
    InvalidEvent,
    audit_entity,
    build_ics,
    daily_report,
    handle_event,
    parse_event,
)

NOW = datetime(2026, 11, 20, 8, 30, tzinfo=timezone.utc)
EVENT = {
    "type": CREATED,
    "reservation_id": 12,
    "organization_id": 3,
    "room_id": 5,
    "room_name": "Salle A, 2e étage",
    "user_id": 7,
    "username": "alice",
    "start": "2026-11-20T09:00:00+00:00",
    "end": "2026-11-20T10:30:00+00:00",
    "occurred_at": "2026-11-20T08:29:59+00:00",
}


class FakeStorage:
    def __init__(self):
        self.audit = []
        self.confirmations = {}

    def save_audit(self, entity):
        self.audit.append(entity)

    def save_confirmation(self, name, ics):
        self.confirmations[name] = ics


class ParseEventTests(unittest.TestCase):
    def test_valid_event(self):
        self.assertEqual(parse_event(json.dumps(EVENT))["reservation_id"], 12)

    def test_rejects_non_json(self):
        with self.assertRaises(InvalidEvent):
            parse_event("not json")

    def test_rejects_missing_fields(self):
        incomplete = {key: value for key, value in EVENT.items() if key != "room_name"}

        with self.assertRaisesRegex(InvalidEvent, "room_name"):
            parse_event(json.dumps(incomplete))

    def test_rejects_unknown_type(self):
        with self.assertRaises(InvalidEvent):
            parse_event(json.dumps({**EVENT, "type": "reservation.moved"}))


class IcsTests(unittest.TestCase):
    def test_ics_content(self):
        ics = build_ics(EVENT, NOW)

        self.assertTrue(ics.startswith("BEGIN:VCALENDAR\r\n"))
        self.assertIn("UID:reservation-12@roombook\r\n", ics)
        self.assertIn("DTSTART:20261120T090000Z\r\n", ics)
        self.assertIn("DTEND:20261120T103000Z\r\n", ics)
        self.assertIn("LOCATION:Salle A\\, 2e étage\r\n", ics)


class HandleEventTests(unittest.TestCase):
    def test_created_event_is_audited_and_gets_confirmation(self):
        storage = FakeStorage()

        handle_event(json.dumps(EVENT), storage, NOW)

        self.assertEqual(storage.audit[0]["RowKey"], "12-reservation.created")
        self.assertEqual(storage.audit[0]["PartitionKey"], "3")
        self.assertIn("3/12.ics", storage.confirmations)

    def test_cancelled_event_is_audited_only(self):
        storage = FakeStorage()

        handle_event(json.dumps({**EVENT, "type": CANCELLED}), storage, NOW)

        self.assertEqual(storage.audit[0]["EventType"], CANCELLED)
        self.assertEqual(storage.confirmations, {})

    def test_retried_message_keeps_same_row_key(self):
        self.assertEqual(audit_entity(EVENT, NOW)["RowKey"], audit_entity(EVENT, NOW.replace(hour=9))["RowKey"])


class DailyReportTests(unittest.TestCase):
    def test_totals_per_organization(self):
        rows = [
            audit_entity(EVENT, NOW),
            audit_entity({**EVENT, "reservation_id": 13}, NOW),
            audit_entity({**EVENT, "type": CANCELLED}, NOW),
            audit_entity({**EVENT, "organization_id": 4, "reservation_id": 20}, NOW),
        ]

        report = daily_report(rows, date(2026, 11, 20))

        self.assertEqual(report["day"], "2026-11-20")
        self.assertEqual(report["organizations"]["3"], {"created": 2, "cancelled": 1, "booked_hours": 3.0})
        self.assertEqual(report["organizations"]["4"]["created"], 1)


if __name__ == "__main__":
    unittest.main()
