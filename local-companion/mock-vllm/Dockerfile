FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MOCK_VLLM_HOST=0.0.0.0 \
    MOCK_VLLM_PORT=8000

WORKDIR /app

COPY server.py ./

RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin vllmuser \
    && chown -R 10001:10001 /app

USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD ["python3", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]

CMD ["python3", "-B", "-X", "utf8", "server.py"]
