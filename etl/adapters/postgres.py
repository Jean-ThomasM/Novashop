from datetime import datetime

import pandas as pd
import psycopg


def _to_py_datetime(val: object) -> datetime:
    """Convertit un Timestamp Pandas en datetime natif Python pour psycopg."""
    if hasattr(val, "to_pydatetime"):
        return val.to_pydatetime()
    return val  # type: ignore[return-value]


def upsert_categories(df: pd.DataFrame, dsn: str) -> int:
    """Insere ou met a jour les categories valides dans oltp.categories."""
    if df.empty:
        return 0

    sql = """
        INSERT INTO oltp.categories (
            categorie_id,
            libelle,
            updated_at,
            date_traitement
        )
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (categorie_id) DO UPDATE SET
            libelle = EXCLUDED.libelle,
            updated_at = EXCLUDED.updated_at,
            date_traitement = EXCLUDED.date_traitement
        WHERE EXCLUDED.updated_at >= oltp.categories.updated_at;
    """

    rows = [
        (
            int(row.categorie_id),
            str(row.libelle),
            _to_py_datetime(row.updated_at),
            _to_py_datetime(row.date_traitement),
        )
        for row in df.itertuples(index=False)
    ]

    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.executemany(sql, rows)

    return len(rows)
