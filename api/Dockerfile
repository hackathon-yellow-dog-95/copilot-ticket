FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN chmod +x entrypoint.sh && useradd --system --no-create-home app
USER app

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health', timeout=2)"

ENTRYPOINT ["./entrypoint.sh"]
# Forwarding headers are only trusted from localhost (uvicorn's default): the app doesn't
# use client IPs or the request scheme. Set FORWARDED_ALLOW_IPS to nginx's address if it must.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
