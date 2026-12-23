#!/bin/sh
set -eu

# cron starts its jobs with an empty environment, so the
# configuration of the container is written in the crontab.
cat > /etc/cron.d/datagram-cron <<EOF
SHELL=/bin/sh
PATH=/usr/local/bin:/usr/bin:/bin

CATEGORY_URL=${CATEGORY_URL}
CRAWLER_CONCURRENCY=${CRAWLER_CONCURRENCY}
REQUESTS_PER_SECOND=${REQUESTS_PER_SECOND}
REQUEST_TIMEOUT_SECONDS=${REQUEST_TIMEOUT_SECONDS}
MAX_RETRIES=${MAX_RETRIES}
MAX_REJECTION_RATE=${MAX_REJECTION_RATE:-0.10}

DATABASE_HOST=${DATABASE_HOST}
DATABASE_PORT=${DATABASE_PORT}
DATABASE_NAME=${DATABASE_NAME}
DATABASE_USER=${DATABASE_USER}
DATABASE_PASSWORD=${DATABASE_PASSWORD}

DBT_SCHEMA=${DBT_SCHEMA}

${CRON_SCHEDULE} root cd /app && python -m orchestration.run_pipeline >> /app/logs/cron.log 2>&1
EOF

# The file contains the database password.
chmod 0600 /etc/cron.d/datagram-cron

mkdir -p /app/logs

echo "Pipeline scheduled: ${CRON_SCHEDULE}"

exec cron -f
