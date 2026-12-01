from datetime import datetime

import pandas as pd


def _strip_all(df: pd.DataFrame) -> pd.DataFrame:
    """Remplace les valeurs manquantes par "" et
    supprime les espaces superflus autour de chaque cellule texte."""
    return df.fillna("").astype(str).apply(lambda col: col.str.strip())


def _split_valid_rejected(
    df: pd.DataFrame, reasons: pd.Series
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Separe le DataFrame en deux selon la presence d'un motif de rejet."""
    is_rejected = reasons != ""
    df_rejected = df[is_rejected].copy()
    df_rejected["motif_rejet"] = reasons[is_rejected]
    df_valid = df[~is_rejected].copy()
    return df_valid, df_rejected


def transform_categories(df_raw: pd.DataFrame, now: datetime) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Valide, nettoie et dedoublonne le referentiel des categories."""
    df = _strip_all(df_raw)
    reasons = pd.Series("", index=df.index)

    # 1. Conversion exploratoire (les valeurs invalides deviennent NaN / NaT)
    cat_id = pd.to_numeric(df["categorie_id"], errors="coerce")
    updated_at = pd.to_datetime(df["updated_at"], errors="coerce")

    # 2. Application des regles de rejet par masques vectorises
    reasons = reasons.mask(cat_id.isna() | (cat_id % 1 != 0), "categorie_id invalide")
    reasons = reasons.mask((reasons == "") & (df["libelle"] == ""), "libelle vide")
    reasons = reasons.mask((reasons == "") & updated_at.isna(), "updated_at invalide")

    df_valid, df_rejected = _split_valid_rejected(df, reasons)
    if df_valid.empty:
        return df_valid, df_rejected

    # 3. Typage strict, dedoublonnage sur updated_at le plus recent et horodatage
    df_valid["categorie_id"] = pd.to_numeric(df_valid["categorie_id"]).astype(int)
    df_valid["updated_at"] = pd.to_datetime(df_valid["updated_at"])
    df_valid = (
        df_valid.sort_values("updated_at")
        .drop_duplicates("categorie_id", keep="last")
        .reset_index(drop=True)
    )
    df_valid["date_traitement"] = now

    return df_valid, df_rejected.reset_index(drop=True)
