# Base image pinned by digest. Dependabot (docker ecosystem) proposes updates.
FROM python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a AS build
WORKDIR /src
# Hash-pinned dependencies only: pip refuses anything not in requirements.txt with a matching hash.
COPY requirements.txt .
RUN pip install --no-cache-dir --require-hashes --prefix=/install -r requirements.txt

FROM python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app/src
COPY --from=build /install /usr/local
COPY src /app/src
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin bot \
    && mkdir /data && chown bot:bot /data
USER 10001
ENV WEATHER_BOT_DB=/data/prefs.sqlite3
VOLUME /data
CMD ["python", "-m", "weather_bot.bot"]
