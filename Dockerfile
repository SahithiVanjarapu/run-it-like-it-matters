# Small, pinned, non-root. Standard library only, so there's no pip install step.
ARG PYTHON_IMAGE=python:3.13-slim
FROM ${PYTHON_IMAGE}

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app
COPY app/ /app/

RUN useradd --system --uid 10001 --no-create-home app
USER 10001

EXPOSE 8080

# Docker marks the container unhealthy after 3 failed probes.
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
  CMD ["python", "/app/healthcheck.py"]

# Exec form, so Python is PID 1 and receives SIGTERM directly (graceful drain).
CMD ["python", "/app/server.py"]
