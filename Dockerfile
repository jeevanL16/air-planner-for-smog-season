FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

RUN useradd --create-home --uid 1000 --shell /usr/sbin/nologin saans

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY prompts/ ./prompts/
COPY src/ ./src/

RUN chown -R saans:saans /app
USER 1000

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:7860/healthz', timeout=3)" || exit 1

CMD ["uvicorn", "saans.main:app", "--host", "0.0.0.0", "--port", "7860"]
