from contextlib import contextmanager
from typing import Generator

from databricks import sql
from databricks.sql.client import Connection

from app.config import get_settings


class DatabricksClient:
    """Client for connecting to Databricks SQL warehouse."""

    def __init__(self):
        self.settings = get_settings().databricks

    @contextmanager
    def get_connection(self) -> Generator[Connection, None, None]:
        """Get a Databricks SQL connection using context manager."""
        connection = sql.connect(
            server_hostname=self.settings.host,
            http_path=self.settings.http_path,
            access_token=self.settings.token,
        )
        try:
            yield connection
        finally:
            connection.close()

    def execute_query(self, query: str, params: dict | None = None) -> list[dict]:
        """Execute a query and return results as list of dictionaries."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute(query, params)
                columns = [desc[0] for desc in cursor.description]
                rows = cursor.fetchall()
                return [dict(zip(columns, row)) for row in rows]
            finally:
                cursor.close()

    @property
    def full_table_name(self) -> str:
        """Get fully qualified table name: catalog.schema.table"""
        return f"{self.settings.catalog}.{self.settings.schema_name}.{self.settings.table}"


_databricks_client: DatabricksClient | None = None


def get_databricks_client() -> DatabricksClient:
    """Get singleton Databricks client instance."""
    global _databricks_client
    if _databricks_client is None:
        _databricks_client = DatabricksClient()
    return _databricks_client
