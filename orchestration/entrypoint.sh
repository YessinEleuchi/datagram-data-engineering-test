#!/bin/sh

set -eu

# =========================
# Crawler defaults
# =========================

CRAWLER_CONCURRENCY=${CRAWLER_CONCURRENCY:-5}

REQUESTS_PER_SECOND=${REQUESTS_PER_SECOND:-2}

REQUEST_TIMEOUT_SECONDS=${REQUEST_TIMEOUT_SECONDS:-20}

MAX_RETRIES=${MAX_RETRIES:-4}

MAX_REJECTION_RATE=${MAX_REJECTION_RATE:-0.10}


# =========================
# PostgreSQL initialization
# =========================

python - <<'PY'
import os
import sys
import time

from pathlib import Path

import psycopg


MAX_ATTEMPTS = 10
RETRY_DELAY = 2


required = (
    "DATABASE_HOST",
    "DATABASE_PORT",
    "DATABASE_NAME",
    "DATABASE_USER",
    "DATABASE_PASSWORD",
)

missing = [
    name
    for name in required
    if not os.environ.get(name)
]

if missing:
    sys.exit(
        "Database bootstrap failed: missing "
        + ", ".join(missing)
    )


try:
    schema = Path(
        "/app/ingestion/schema.sql"
    ).read_text(encoding="utf-8")

except OSError as exc:
    sys.exit(
        "Database bootstrap failed: "
        f"cannot read schema.sql ({type(exc).__name__})"
    )


for attempt in range(1, MAX_ATTEMPTS + 1):

    try:
        connection = psycopg.connect(
            host=os.environ["DATABASE_HOST"],
            port=os.environ["DATABASE_PORT"],
            dbname=os.environ["DATABASE_NAME"],
            user=os.environ["DATABASE_USER"],
            password=os.environ["DATABASE_PASSWORD"],
            connect_timeout=3,
        )

    except psycopg.OperationalError:

        print(
            f"Waiting for PostgreSQL "
            f"({attempt}/{MAX_ATTEMPTS})...",
            flush=True,
        )

        if attempt == MAX_ATTEMPTS:
            sys.exit(
                "Database bootstrap failed: "
                "PostgreSQL unavailable; "
                "check host and credentials."
            )

        time.sleep(RETRY_DELAY)

    except (psycopg.Error, ValueError) as exc:
        sys.exit(
            "Database bootstrap failed: "
            "invalid connection configuration "
            f"({type(exc).__name__})"
        )

    else:
        break


try:
    with connection:

        connection.execute(
            "SET LOCAL lock_timeout = '10s'"
        )

        connection.execute(
            "SET LOCAL statement_timeout = '60s'"
        )

        connection.execute(
            "SELECT pg_advisory_xact_lock(%s)",
            (684721093625402,),
        )

        connection.execute(
            schema,
            prepare=False,
        )

except psycopg.Error as exc:
    sys.exit(
        "Database bootstrap failed: "
        "schema initialization error "
        f"({type(exc).__name__}); "
        "check SQL and permissions."
    )


print(
    "PostgreSQL schema ready.",
    flush=True,
)

PY


# =========================
# Cron configuration
# =========================

cat > /etc/cron.d/datagram-cron <<EOF
SHELL=/bin/sh
PATH=/usr/local/bin:/usr/bin:/bin

CATEGORY_URL=${CATEGORY_URL}
CRAWLER_CONCURRENCY=${CRAWLER_CONCURRENCY}
REQUESTS_PER_SECOND=${REQUESTS_PER_SECOND}
REQUEST_TIMEOUT_SECONDS=${REQUEST_TIMEOUT_SECONDS}
MAX_RETRIES=${MAX_RETRIES}
MAX_REJECTION_RATE=${MAX_REJECTION_RATE}

DATABASE_HOST=${DATABASE_HOST}
DATABASE_PORT=${DATABASE_PORT}
DATABASE_NAME=${DATABASE_NAME}
DATABASE_USER=${DATABASE_USER}
DATABASE_PASSWORD=${DATABASE_PASSWORD}

DBT_SCHEMA=${DBT_SCHEMA}

${CRON_SCHEDULE} root cd /app && python -m orchestration.run_pipeline >> /app/logs/cron.log 2>&1
EOF


# Protect the file containing database credentials.

chmod 0600 /etc/cron.d/datagram-cron

mkdir -p /app/logs

echo "Pipeline scheduled: ${CRON_SCHEDULE}"

exec cron -f
