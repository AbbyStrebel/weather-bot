# Base image pinned by digest. Dependabot (docker ecosystem) proposes updates.
FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76 AS build
WORKDIR /src
# Hash-pinned dependencies only: pip refuses anything not in requirements.txt with a matching hash.
COPY requirements.txt .
RUN pip install --no-cache-dir --require-hashes --prefix=/install -r requirements.txt

FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app/src
COPY --from=build /install /usr/local
COPY src /app/src
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin bot \
    && mkdir /data && chown bot:bot /data
USER 10001
ENV WEATHER_BOT_DB=/data/prefs.sqlite3
VOLUME /data
CMD ["python", "-m", "weather_bot.bot"]
