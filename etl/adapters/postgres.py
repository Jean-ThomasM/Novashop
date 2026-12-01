from datetime import date, datetime
from decimal import Decimal

import pandas as pd
import psycopg
from psycopg import sql


def _to_py_datetime(val: object) -> datetime:
    """Convertit un Timestamp Pandas en datetime natif Python pour psycopg."""
    if hasattr(val, "to_pydatetime"):
        return val.to_pydatetime()
    return val  # type: ignore[return-value]


def _to_py_date(val: object) -> date:
    """Convertit une valeur date/Timestamp en date natif Python pour psycopg."""
    if hasattr(val, "date") and callable(val.date):
        return val.date()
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


def upsert_clients(df: pd.DataFrame, dsn: str) -> int:
    """Insere ou met a jour les clients valides dans oltp.clients."""
    if df.empty:
        return 0

    sql = """
        INSERT INTO oltp.clients (
            client_id,
            nom,
            prenom,
            email,
            telephone,
            adresse,
            ville,
            code_postal,
            date_naissance,
            updated_at,
            date_traitement
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (client_id) DO UPDATE SET
            nom = EXCLUDED.nom,
            prenom = EXCLUDED.prenom,
            email = EXCLUDED.email,
            telephone = EXCLUDED.telephone,
            adresse = EXCLUDED.adresse,
            ville = EXCLUDED.ville,
            code_postal = EXCLUDED.code_postal,
            date_naissance = EXCLUDED.date_naissance,
            updated_at = EXCLUDED.updated_at,
            date_traitement = EXCLUDED.date_traitement
        WHERE EXCLUDED.updated_at >= oltp.clients.updated_at;
    """

    rows = [
        (
            int(row.client_id),
            str(row.nom),
            str(row.prenom),
            str(row.email),
            None if pd.isna(row.telephone) or row.telephone == "" else str(row.telephone),
            str(row.adresse),
            str(row.ville),
            str(row.code_postal),
            _to_py_date(row.date_naissance),
            _to_py_datetime(row.updated_at),
            _to_py_datetime(row.date_traitement),
        )
        for row in df.itertuples(index=False)
    ]

    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.executemany(sql, rows)

    return len(rows)


def fetch_valid_ids(dsn: str, schema: str, table: str, id_column: str) -> set[int]:
    """Retourne l'ensemble des identifiants presents en base pour controle FK."""
    query = sql.SQL("SELECT {col} FROM {sch}.{tbl}").format(
        col=sql.Identifier(id_column),
        sch=sql.Identifier(schema),
        tbl=sql.Identifier(table),
    )
    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(query)
            return {int(row[0]) for row in cur.fetchall()}


def upsert_produits(df: pd.DataFrame, dsn: str) -> int:
    """Insere ou met a jour les produits valides dans oltp.produits."""
    if df.empty:
        return 0

    query = """
        INSERT INTO oltp.produits (
            produit_id,
            libelle,
            categorie_id,
            prix,
            updated_at,
            date_traitement
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (produit_id) DO UPDATE SET
            libelle = EXCLUDED.libelle,
            categorie_id = EXCLUDED.categorie_id,
            prix = EXCLUDED.prix,
            updated_at = EXCLUDED.updated_at,
            date_traitement = EXCLUDED.date_traitement
        WHERE EXCLUDED.updated_at >= oltp.produits.updated_at;
    """

    rows = [
        (
            int(row.produit_id),
            str(row.libelle),
            int(row.categorie_id),
            Decimal(f"{row.prix:.2f}"),
            _to_py_datetime(row.updated_at),
            _to_py_datetime(row.date_traitement),
        )
        for row in df.itertuples(index=False)
    ]

    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.executemany(query, rows)

    return len(rows)


def upsert_ventes(df: pd.DataFrame, dsn: str) -> int:
    """Insere ou met a jour les ventes valides dans oltp.ventes."""
    if df.empty:
        return 0

    query = """
        INSERT INTO oltp.ventes (
            vente_id,
            date_vente,
            client_id,
            produit_id,
            quantite,
            montant,
            date_traitement
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (vente_id) DO UPDATE SET
            date_vente = EXCLUDED.date_vente,
            client_id = EXCLUDED.client_id,
            produit_id = EXCLUDED.produit_id,
            quantite = EXCLUDED.quantite,
            montant = EXCLUDED.montant,
            date_traitement = EXCLUDED.date_traitement;
    """

    rows = [
        (
            int(row.vente_id),
            _to_py_datetime(row.date_vente),
            int(row.client_id),
            int(row.produit_id),
            int(row.quantite),
            Decimal(f"{row.montant:.2f}"),
            _to_py_datetime(row.date_traitement),
        )
        for row in df.itertuples(index=False)
    ]

    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.executemany(query, rows)

    return len(rows)
