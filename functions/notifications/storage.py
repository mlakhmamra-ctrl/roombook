"""Azure Storage access (Blob + Table) used by the functions."""

import json
import os

from azure.core.exceptions import ResourceExistsError
from azure.data.tables import TableServiceClient, UpdateMode
from azure.storage.blob import BlobServiceClient, ContentSettings

AUDIT_TABLE = "audit"
CONFIRMATIONS_CONTAINER = "confirmations"
REPORTS_CONTAINER = "reports"


class AzureStorage:
    def __init__(self, connection_string=None):
        connection_string = connection_string or os.environ["STORAGE_CONNECTION"]
        self.blobs = BlobServiceClient.from_connection_string(connection_string)
        self.tables = TableServiceClient.from_connection_string(connection_string)

    def _container(self, name):
        container = self.blobs.get_container_client(name)
        try:
            container.create_container()
        except ResourceExistsError:
            pass
        return container

    def _audit_table(self):
        return self.tables.create_table_if_not_exists(AUDIT_TABLE)

    def save_audit(self, entity):
        self._audit_table().upsert_entity(entity, mode=UpdateMode.REPLACE)

    def save_confirmation(self, name, ics):
        self._container(CONFIRMATIONS_CONTAINER).upload_blob(
            name,
            ics.encode("utf-8"),
            overwrite=True,
            content_settings=ContentSettings(content_type="text/calendar; charset=utf-8"),
        )

    def audit_between(self, start, end):
        return list(
            self._audit_table().query_entities(
                "ProcessedAt ge @start and ProcessedAt lt @end",
                parameters={"start": start, "end": end},
            )
        )

    def save_report(self, name, report):
        self._container(REPORTS_CONTAINER).upload_blob(
            name,
            json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8"),
            overwrite=True,
            content_settings=ContentSettings(content_type="application/json"),
        )
