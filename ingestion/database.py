from __future__ import annotations

import os

import psycopg


def get_connection() -> psycopg.Connection:
    """
    Used as a context manager: commits on success, rolls back
    on error and always closes the connection.
    """
    return psycopg.connect(
        host=os.environ["DATABASE_HOST"],
        port=os.environ["DATABASE_PORT"],
        dbname=os.environ["DATABASE_NAME"],
        user=os.environ["DATABASE_USER"],
        password=os.environ["DATABASE_PASSWORD"],
    )
