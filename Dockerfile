FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    NOOR_DB_PATH=/app/NOOR_CITY/backend/noor_city.db \
    NOOR_MQTT_HOST=127.0.0.1 \
    NOOR_MQTT_PORT=1883

RUN apt-get update && apt-get install -y --no-install-recommends \
    mosquitto \
    mosquitto-clients \
    nginx \
    supervisor \
    gettext-base \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY NOOR_CITY /app/NOOR_CITY
COPY supervisord.conf /app/supervisord.conf
COPY nginx.conf /etc/nginx/conf.d/default.conf.template

RUN rm -f /etc/nginx/sites-enabled/default /etc/nginx/conf.d/default.conf && \
    mkdir -p /var/log/supervisor /run/mosquitto /var/log/mosquitto /var/lib/mosquitto && \
    chown -R mosquitto:mosquitto /run/mosquitto /var/log/mosquitto /var/lib/mosquitto

EXPOSE 7860 10000

CMD ["sh", "-c", "export PORT=${PORT:-7860} && envsubst '${PORT}' < /etc/nginx/conf.d/default.conf.template > /etc/nginx/conf.d/default.conf && exec /usr/bin/supervisord -c /app/supervisord.conf"]
