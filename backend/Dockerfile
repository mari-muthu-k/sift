FROM python:3.13-slim AS builder

WORKDIR /build
RUN python -m venv /venv
ENV PATH="/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt


FROM python:3.13-slim

COPY --from=builder /venv /venv
ENV PATH="/venv/bin:$PATH"

WORKDIR /workspace
COPY ./app /workspace/app

# Cloud Run sets $PORT; default to 8000 for local use
ENV PORT=8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
