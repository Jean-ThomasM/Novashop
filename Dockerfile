FROM apache/airflow:2.10.4-python3.12

USER root

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/novashop

COPY pyproject.toml ./
RUN uv pip install --system --no-cache -r pyproject.toml

USER airflow
