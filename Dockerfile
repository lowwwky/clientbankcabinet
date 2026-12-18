FROM python:3.13-slim AS base
WORKDIR /app
COPY pyproject.toml poetry.lock ./
RUN pip install --no-cache-dir poetry && poetry config virtualenvs.create false && poetry install --only main --no-root
ENV PYTHONPATH=/app/clientbank
COPY clientbank/core ./clientbank/core
COPY clientbank/utils ./clientbank/utils

FROM base AS migrate
COPY clientbank ./clientbank

FROM base AS service
ARG SERVICE
COPY clientbank/${SERVICE}/ ./clientbank/${SERVICE}/
