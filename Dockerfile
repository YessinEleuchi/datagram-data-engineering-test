FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        git \
        cron \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --upgrade pip \
    && pip install -r requirements.txt \
    && pip install \
        dbt-core==1.12.8 \
        dbt-postgres==1.11.0

COPY . .

RUN chmod +x /app/orchestration/entrypoint.sh

CMD ["/app/orchestration/entrypoint.sh"]