import logging
from datetime import datetime, timedelta, timezone

import azure.functions as func

from logic import daily_report, handle_event
from storage import AzureStorage

app = func.FunctionApp()


@app.queue_trigger(arg_name="msg", queue_name="%EVENTS_QUEUE_NAME%", connection="STORAGE_CONNECTION")
def on_reservation_event(msg: func.QueueMessage) -> None:
    """Triggered by each message the reservations service puts on the queue.

    An exception makes the Functions host retry the message (maxDequeueCount in
    host.json), then move it to the "<queue>-poison" queue.
    """
    event = handle_event(msg.get_body().decode("utf-8"), AzureStorage(), datetime.now(timezone.utc))
    logging.info(
        "Processed %s for reservation %s (organization %s), message %s, dequeue count %s",
        event["type"],
        event["reservation_id"],
        event["organization_id"],
        msg.id,
        msg.dequeue_count,
    )


@app.timer_trigger(arg_name="timer", schedule="0 0 6 * * *", run_on_startup=False)
def daily_occupancy_report(timer: func.TimerRequest) -> None:
    """Every day at 06:00 UTC: totals of the previous day, saved as JSON in Blob Storage."""
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    yesterday = today - timedelta(days=1)
    storage = AzureStorage()
    report = daily_report(storage.audit_between(yesterday, today), yesterday.date())
    storage.save_report(f"{yesterday.date().isoformat()}.json", report)
    logging.info("Daily report for %s: %s organizations", report["day"], len(report["organizations"]))
