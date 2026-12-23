#!/bin/sh
set -eu

cat > /etc/cron.d/datagram-cron <<EOF
SHELL=/bin/sh
PATH=/usr/local/bin:/usr/bin:/bin

CATEGORY_URL=${CATEGORY_URL}
CRAWLER_CONCURRENCY=${CRAWLER_CONCURRENCY}
REQUESTS_PER_SECOND=${REQUESTS_PER_SECOND}
REQUEST_TIMEOUT_SECONDS=${REQUEST_TIMEOUT_SECONDS}
MAX_RETRIES=${MAX_RETRIES}

DATABASE_HOST=${DATABASE_HOST}
DATABASE_PORT=${DATABASE_PORT}
DATABASE_NAME=${DATABASE_NAME}
DATABASE_USER=${DATABASE_USER}
DATABASE_PASSWORD=${DATABASE_PASSWORD}

DBT_HOST=${DBT_HOST}
DBT_PORT=${DBT_PORT}
DBT_DATABASE=${DBT_DATABASE}
DBT_USER=${DBT_USER}
DBT_PASSWORD=${DBT_PASSWORD}
DBT_SCHEMA=${DBT_SCHEMA}

0 */2 * * * root cd /app && /usr/local/bin/python -m orchestration.run_pipeline >> /app/logs/cron.log 2>&1
EOF

chmod 0644 /etc/cron.d/datagram-cron

mkdir -p /app/logs

echo "Cron configuration installed:"
cat /etc/cron.d/datagram-cron

exec cron -f