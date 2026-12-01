FROM apache/airflow:2.10.4-python3.12

USER root

# Version epinglee de uv pour la reproductibilite
COPY --from=ghcr.io/astral-sh/uv:0.6 /uv /usr/local/bin/uv

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /opt/novashop \
    && chown -R airflow: /opt/novashop

USER airflow
WORKDIR /opt/novashop

# Installation stricte depuis uv.lock dans un venv isole (aucun conflit avec Airflow)
COPY --chown=airflow:airflow pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Expose dbt et les outils du venv sans toucher au shebang d'Airflow
ENV PATH="/opt/novashop/.venv/bin:${PATH}"
