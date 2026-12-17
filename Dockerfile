FROM python:3.13-slim
WORKDIR /app
COPY pyproject.toml poetry.lock README.md ./
RUN pip install --no-cache-dir poetry && poetry config virtualenvs.create false && poetry install --only main --no-root
COPY clientbank ./clientbank
ENV PYTHONPATH=/app/clientbank
