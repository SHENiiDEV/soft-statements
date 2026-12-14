FROM python:3.13-slim-bookworm
ARG TARGETARCH
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 APP_ENV=production \
    STATEMENTS_DB=/data/statements.sqlite3 PRIVATE_SAMPLES_DIR=/private-samples QT_QPA_PLATFORM=offscreen
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl nodejs npm fontconfig fonts-dejavu-core fonts-liberation \
    && arch="${TARGETARCH:-$(dpkg --print-architecture)}" \
    && curl --fail --location --retry 3 "https://github.com/wkhtmltopdf/packaging/releases/download/0.12.6.1-3/wkhtmltox_0.12.6.1-3.bookworm_${arch}.deb" -o /tmp/wkhtmltox.deb \
    && apt-get install -y --no-install-recommends /tmp/wkhtmltox.deb \
    && wkhtmltopdf --version | grep 'patched qt' \
    && rm -rf /var/lib/apt/lists/* /tmp/wkhtmltox.deb
COPY demo-bank/requirements.txt /tmp/requirements.txt
RUN pip install -r /tmp/requirements.txt
COPY swedbank-statement/package*.json /app/swedbank-statement/
RUN cd /app/swedbank-statement && npm ci --omit=dev --ignore-scripts
COPY . /app
RUN useradd --uid 10001 --create-home appuser && mkdir -p /data /private-samples \
    && chown -R appuser:appuser /data /private-samples
USER appuser
EXPOSE 5050
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5050/healthz',timeout=4)"
CMD ["gunicorn","--chdir","/app/demo-bank","--config","/app/demo-bank/gunicorn.conf.py","app:app"]
