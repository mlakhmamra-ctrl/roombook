import os


def setup():
    """Send requests, outgoing calls and logs to Application Insights when configured."""
    if not os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING"):
        return
    # Shown as the role name in the Application Insights application map.
    os.environ.setdefault("OTEL_SERVICE_NAME", "roombook-reservations")

    from azure.monitor.opentelemetry import configure_azure_monitor

    configure_azure_monitor()
