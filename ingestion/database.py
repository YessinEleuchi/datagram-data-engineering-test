from __future__ import annotations

import os
from contextlib import contextmanager

import psycopg
from psycopg import Connection


def get_connection_string() -> str:
    host = os.getenv(
        "DATABASE_HOST",
        "postgres",
    )

    port = os.getenv(
        "DATABASE_PORT",
        "5432",
    )

    database = os.getenv(
        "DATABASE_NAME",
        "datagram",
    )

    user = os.getenv(
        "DATABASE_USER",
        "datagram",
    )

    password = os.getenv(
        "DATABASE_PASSWORD",
        "datagram_password",
    )

    return (
        f"host={host} "
        f"port={port} "
        f"dbname={database} "
        f"user={user} "
        f"password={password}"
    )


@contextmanager
def get_connection():
    connection: Connection = psycopg.connect(
        get_connection_string()
    )

    try:
        yield connection

    finally:
        connection.close()