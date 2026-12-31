FROM python:3.12-slim AS build
WORKDIR /src
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir --prefix=/install .

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY --from=build /install /usr/local
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin bot \
    && mkdir /data && chown bot:bot /data
USER 10001
ENV WEATHER_BOT_DB=/data/prefs.sqlite3
VOLUME /data
CMD ["weather-bot"]
