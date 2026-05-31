FROM python:3.13-slim AS builder

WORKDIR /build
RUN python -m venv /venv
ENV PATH="/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM python:3.13-slim

COPY --from=builder /venv /venv
ENV PATH="/venv/bin:$PATH"

WORKDIR /app
COPY . .

ENV PORT=8080
ENV PYTHONPATH="/app/agent"
# adk api_server discovers agent/ (root_agent) from WORKDIR /app.
# Instrumentation is initialized inside agent/agent.py at import time.
CMD ["sh", "-c", "adk api_server --host 0.0.0.0 --port ${PORT}"]
