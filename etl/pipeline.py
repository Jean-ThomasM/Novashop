import argparse
import logging
from datetime import datetime
from pathlib import Path

from etl.adapters.io_files import read_csv_raw, write_rejects
from etl.adapters.postgres import (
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

    # 1. Categories (aucune FK)
    df_cat = read_csv_raw(src_dir / "categories.csv")
    cat_valid, cat_rej = transform_categories(df_cat, run_ts)
    n_cat_ok = upsert_categories(cat_valid, dsn)
    n_cat_ko = write_rejects(cat_rej, rej_dir / "categories_rejets.csv")
    stats["categories"] = (n_cat_ok, n_cat_ko)
    logger.info("categories : %d charges | %d rejetes", n_cat_ok, n_cat_ko)

    # 2. Clients (aucune FK)
    df_cli = read_csv_raw(src_dir / "clients.csv")
    cli_valid, cli_rej = transform_clients(df_cli, run_ts)
    n_cli_ok = upsert_clients(cli_valid, dsn)
    n_cli_ko = write_rejects(cli_rej, rej_dir / "clients_rejets.csv")
    stats["clients"] = (n_cli_ok, n_cli_ko)
    logger.info("clients    : %d charges | %d rejetes", n_cli_ok, n_cli_ko)

    # 3. Produits (FK -> oltp.categories)
    valid_cat_ids = fetch_valid_ids(dsn, "oltp", "categories", "categorie_id")
    df_prd = read_csv_raw(src_dir / "produits.csv")
    prd_valid, prd_rej = transform_produits(df_prd, valid_cat_ids, run_ts)
    n_prd_ok = upsert_produits(prd_valid, dsn)
    n_prd_ko = write_rejects(prd_rej, rej_dir / "produits_rejets.csv")
    stats["produits"] = (n_prd_ok, n_prd_ko)
    logger.info("produits   : %d charges | %d rejetes", n_prd_ok, n_prd_ko)

    # 4. Ventes (absent de lot1, present a partir de lot2)
    ventes_file = src_dir / "ventes.csv"
    if ventes_file.exists():
        valid_cli_ids = fetch_valid_ids(dsn, "oltp", "clients", "client_id")
        valid_prd_ids = fetch_valid_ids(dsn, "oltp", "produits", "produit_id")
        df_vnt = read_csv_raw(ventes_file)
        vnt_valid, vnt_rej = transform_ventes(df_vnt, valid_cli_ids, valid_prd_ids, run_ts)
        n_vnt_ok = upsert_ventes(vnt_valid, dsn)
        n_vnt_ko = write_rejects(vnt_rej, rej_dir / "ventes_rejets.csv")
        stats["ventes"] = (n_vnt_ok, n_vnt_ko)
        logger.info("ventes     : %d charges | %d rejetes", n_vnt_ok, n_vnt_ko)
    else:
        stats["ventes"] = (0, 0)
        logger.info("ventes     : absent de %s (etape ignoree)", lot)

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
