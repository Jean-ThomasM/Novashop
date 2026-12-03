import argparse
import logging
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import pandas as pd

from etl.adapters.etl_logger import journaliser
from etl.adapters.io_files import read_csv_raw, write_rejects
from etl.adapters.postgres import (
    fetch_prix_produits,
    fetch_valid_ids,
    upsert_categories,
    upsert_clients,
    upsert_produits,
    upsert_ventes,
)
from etl.config import settings
from etl.domain.rules import (
    transform_categories,
    transform_clients,
    transform_produits,
    transform_ventes,
)


def _configure_logger(lot: str) -> logging.Logger:
    """Configure un logger ecrit simultanement en console et dans logs/."""
    settings.logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = settings.logs_dir / f"etl_{lot}.log"

    logger = logging.getLogger(f"novashop.etl.{lot}")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)

    logger.addHandler(stream_handler)
    logger.addHandler(file_handler)
    return logger


def run_etl_batch(lot: str = "lot1", now: datetime | None = None) -> dict[str, tuple[int, int]]:
    """Execute le pipeline ETL complet pour un lot donne dans l'ordre des FK."""
    run_ts = now or datetime.now()
    dsn = settings.postgres_dsn
    src_dir: Path = settings.sources_dir / lot
    rej_dir: Path = settings.reject_dir / lot

    logger = _configure_logger(lot)
    logger.info(
        "Demarrage ETL lot=%s | dag_id=%s | task_id=%s",
        lot,
        settings.airflow_ctx_dag_id,
        settings.airflow_ctx_task_id,
    )

    stats: dict[str, tuple[int, int]] = {}

    # Ordre impose par les FK : categories et clients, puis produits, puis ventes.
    etapes: list[tuple[str, Callable[[pd.DataFrame], tuple[pd.DataFrame, pd.DataFrame]], Callable]]
    etapes = [
        ("categories", lambda df: transform_categories(df, run_ts), upsert_categories),
        ("clients", lambda df: transform_clients(df, run_ts), upsert_clients),
        (
            "produits",
            lambda df: transform_produits(
                df, fetch_valid_ids(dsn, "oltp", "categories", "categorie_id"), run_ts
            ),
            upsert_produits,
        ),
        (
            "ventes",
            lambda df: transform_ventes(
                df,
                fetch_valid_ids(dsn, "oltp", "clients", "client_id"),
                fetch_prix_produits(dsn),
                run_ts,
            ),
            upsert_ventes,
        ),
    ]

    for nom, transformer, charger in etapes:
        fichier = src_dir / f"{nom}.csv"
        with journaliser(
            log_path=settings.logs_dir / "etl_log.csv",
            pipeline=settings.airflow_ctx_dag_id,
            etape=settings.airflow_ctx_task_id,
            fichier_entree=f"{settings.sources_dir.name}/{lot}/{nom}.csv",
            cible=f"oltp.{nom}",
            date_traitement=run_ts,
        ) as etape:
            # Seul ventes.csv est facultatif (absent du lot 1).
            if nom == "ventes" and src_dir.is_dir() and not fichier.exists():
                etape.statut = "skip"
                etape.message = f"ventes.csv absent de {lot}"
                stats[nom] = (0, 0)
                logger.info("%-10s : absent de %s (etape ignoree)", nom, lot)
                continue
            valides, rejets = transformer(read_csv_raw(fichier))
            etape.lignes_rejetees = write_rejects(rejets, rej_dir / f"{nom}_rejets.csv")
            etape.lignes_traitees = charger(valides, dsn)
            stats[nom] = (etape.lignes_traitees, etape.lignes_rejetees)
            logger.info("%-10s : %d charges | %d rejetes", nom, *stats[nom])

    logger.info("Fin ETL lot=%s avec succes", lot)
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Pipeline ETL NovaShop OLTP")
    parser.add_argument(
        "--lot",
        default="lot1",
        help="Sous-dossier source a ingerer (ex: lot1, lot2)",
    )
    args = parser.parse_args()
    run_etl_batch(lot=args.lot)


if __name__ == "__main__":
    main()
