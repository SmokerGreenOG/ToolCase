FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1

WORKDIR /opt/toolcase

COPY . .
RUN python -m pip install --no-cache-dir . \
    && useradd --create-home --uid 10001 toolcase

USER toolcase
WORKDIR /workspace

ENTRYPOINT ["toolcase"]
CMD ["--help"]
