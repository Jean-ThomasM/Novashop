import re
from datetime import datetime

import pandas as pd

EMAIL_REGEX = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$")
CP_REGEX = re.compile(r"^[0-9]{5}$")


def _strip_all(df: pd.DataFrame) -> pd.DataFrame:
    """Neutralise les NaN/None en chaine vide puis nettoie les espaces."""
    return df.astype(object).fillna("").astype(str).apply(lambda col: col.str.strip())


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


def transform_clients(df_raw: pd.DataFrame, now: datetime) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Nettoie, dedoublonne, normalise et valide le referentiel clients."""
    df = _strip_all(df_raw)

    # Etape 1 : validation minimale (PK + timestamp) avant dedoublonnage
    reasons_1 = pd.Series("", index=df.index)
    client_id = pd.to_numeric(df["client_id"], errors="coerce")
    updated_at = pd.to_datetime(df["updated_at"], errors="coerce")

    reasons_1 = reasons_1.mask(client_id.isna() | (client_id % 1 != 0), "client_id invalide")
    reasons_1 = reasons_1.mask((reasons_1 == "") & updated_at.isna(), "updated_at invalide")

    pre_valid, pre_rejected = _split_valid_rejected(df, reasons_1)
    if pre_valid.empty:
        return pre_valid, pre_rejected

    # Etape 2 : dedoublonnage chronologique sur client_id
    pre_valid["client_id"] = pd.to_numeric(pre_valid["client_id"]).astype(int)
    pre_valid["updated_at"] = pd.to_datetime(pre_valid["updated_at"])
    pre_valid = (
        pre_valid.sort_values("updated_at")
        .drop_duplicates("client_id", keep="last")
        .reset_index(drop=True)
    )

    # Etape 3 : normalisation des champs
    pre_valid["nom"] = pre_valid["nom"].str.upper()
    pre_valid["prenom"] = pre_valid["prenom"].str.title()
    pre_valid["email"] = pre_valid["email"].str.lower()
    pre_valid["telephone"] = pre_valid["telephone"].replace({"": None})

    # Etape 4 : controles des regles metier
    reasons_2 = pd.Series("", index=pre_valid.index)
    dob = pd.to_datetime(pre_valid["date_naissance"], format="%Y-%m-%d", errors="coerce")

    reasons_2 = reasons_2.mask(pre_valid["nom"] == "", "nom vide")
    reasons_2 = reasons_2.mask((reasons_2 == "") & (pre_valid["prenom"] == ""), "prenom vide")
    reasons_2 = reasons_2.mask(
        (reasons_2 == "") & ~pre_valid["email"].str.match(EMAIL_REGEX),
        "email invalide",
    )
    reasons_2 = reasons_2.mask(
        (reasons_2 == "") & ~pre_valid["code_postal"].str.match(CP_REGEX),
        "code_postal invalide",
    )
    reasons_2 = reasons_2.mask((reasons_2 == "") & (pre_valid["adresse"] == ""), "adresse vide")
    reasons_2 = reasons_2.mask((reasons_2 == "") & (pre_valid["ville"] == ""), "ville vide")
    reasons_2 = reasons_2.mask(
        (reasons_2 == "") & (dob.isna() | (dob > pd.Timestamp(now))),
        "date_naissance invalide",
    )

    df_valid, post_rejected = _split_valid_rejected(pre_valid, reasons_2)
    if not df_valid.empty:
        df_valid["date_naissance"] = pd.to_datetime(
            df_valid["date_naissance"], format="%Y-%m-%d"
        ).dt.date
        df_valid["date_traitement"] = now

    df_rejected = pd.concat([pre_rejected, post_rejected], ignore_index=True)
    return df_valid.reset_index(drop=True), df_rejected


def transform_produits(
    df_raw: pd.DataFrame,
    valid_category_ids: set[int],
    now: datetime,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Nettoie, dedoublonne et valide le catalogue produits (avec controle FK)."""
    df = _strip_all(df_raw)

    # Etape 1 : validation minimale (PK + timestamp) avant dedoublonnage
    reasons_1 = pd.Series("", index=df.index)
    prod_id = pd.to_numeric(df["produit_id"], errors="coerce")
    updated_at = pd.to_datetime(df["updated_at"], errors="coerce")

    reasons_1 = reasons_1.mask(prod_id.isna() | (prod_id % 1 != 0), "produit_id invalide")
    reasons_1 = reasons_1.mask((reasons_1 == "") & updated_at.isna(), "updated_at invalide")

    pre_valid, pre_rejected = _split_valid_rejected(df, reasons_1)
    if pre_valid.empty:
        return pre_valid, pre_rejected

    # Etape 2 : dedoublonnage chronologique sur produit_id
    pre_valid["produit_id"] = pd.to_numeric(pre_valid["produit_id"]).astype(int)
    pre_valid["updated_at"] = pd.to_datetime(pre_valid["updated_at"])
    pre_valid = (
        pre_valid.sort_values("updated_at")
        .drop_duplicates("produit_id", keep="last")
        .reset_index(drop=True)
    )

    # Etape 3 : controles des regles metier et integrite referentielle
    reasons_2 = pd.Series("", index=pre_valid.index)
    cat_id = pd.to_numeric(pre_valid["categorie_id"], errors="coerce")
    prix = pd.to_numeric(
        pre_valid["prix_unitaire"].str.replace(",", ".", regex=False),
        errors="coerce",
    )
    stock = pd.to_numeric(pre_valid["stock"], errors="coerce")

    reasons_2 = reasons_2.mask(pre_valid["nom"] == "", "nom vide")
    reasons_2 = reasons_2.mask(
        (reasons_2 == "") & (cat_id.isna() | (cat_id % 1 != 0) | ~cat_id.isin(valid_category_ids)),
        "categorie_id inconnue",
    )
    reasons_2 = reasons_2.mask(
        (reasons_2 == "") & (prix.isna() | (prix <= 0)),
        "prix_unitaire invalide",
    )
    reasons_2 = reasons_2.mask(
        (reasons_2 == "") & (stock.isna() | (stock % 1 != 0) | (stock < 0)),
        "stock invalide",
    )

    df_valid, post_rejected = _split_valid_rejected(pre_valid, reasons_2)
    if not df_valid.empty:
        df_valid["categorie_id"] = pd.to_numeric(df_valid["categorie_id"]).astype(int)
        df_valid["prix_unitaire"] = pd.to_numeric(
            df_valid["prix_unitaire"].str.replace(",", ".", regex=False)
        ).round(2)
        df_valid["stock"] = pd.to_numeric(df_valid["stock"]).astype(int)
        df_valid["date_traitement"] = now

    df_rejected = pd.concat([pre_rejected, post_rejected], ignore_index=True)
    return df_valid.reset_index(drop=True), df_rejected


def transform_ventes(
    df_raw: pd.DataFrame,
    valid_client_ids: set[int],
    valid_product_ids: set[int],
    now: datetime,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Nettoie, dedoublonne et valide les ventes (double controle FK)."""
    df = _strip_all(df_raw)

    # Etape 1 : validation minimale (PK + timestamp) avant dedoublonnage
    reasons_1 = pd.Series("", index=df.index)
    vente_id = pd.to_numeric(df["vente_id"], errors="coerce")
    updated_at = pd.to_datetime(df["updated_at"], errors="coerce")

    reasons_1 = reasons_1.mask(vente_id.isna() | (vente_id % 1 != 0), "vente_id invalide")
    reasons_1 = reasons_1.mask((reasons_1 == "") & updated_at.isna(), "updated_at invalide")

    pre_valid, pre_rejected = _split_valid_rejected(df, reasons_1)
    if pre_valid.empty:
        return pre_valid, pre_rejected

    # Etape 2 : dedoublonnage chronologique sur vente_id
    pre_valid["vente_id"] = pd.to_numeric(pre_valid["vente_id"]).astype(int)
    pre_valid["updated_at"] = pd.to_datetime(pre_valid["updated_at"])
    pre_valid = (
        pre_valid.sort_values("updated_at")
        .drop_duplicates("vente_id", keep="last")
        .reset_index(drop=True)
    )

    # Etape 3 : controles d'integrite referentielle et regles metier
    reasons_2 = pd.Series("", index=pre_valid.index)
    client_id = pd.to_numeric(pre_valid["client_id"], errors="coerce")
    produit_id = pd.to_numeric(pre_valid["produit_id"], errors="coerce")
    quantite = pd.to_numeric(pre_valid["quantite"], errors="coerce")
    montant = pd.to_numeric(
        pre_valid["montant_total"].str.replace(",", ".", regex=False),
        errors="coerce",
    )
    date_vente = pd.to_datetime(pre_valid["date_vente"], errors="coerce")

    reasons_2 = reasons_2.mask(
        client_id.isna() | (client_id % 1 != 0) | ~client_id.isin(valid_client_ids),
        "client_id inconnu",
    )
    reasons_2 = reasons_2.mask(
        (reasons_2 == "")
        & (produit_id.isna() | (produit_id % 1 != 0) | ~produit_id.isin(valid_product_ids)),
        "produit_id inconnu",
    )
    reasons_2 = reasons_2.mask(
        (reasons_2 == "") & (quantite.isna() | (quantite % 1 != 0) | (quantite <= 0)),
        "quantite invalide",
    )
    reasons_2 = reasons_2.mask(
        (reasons_2 == "") & (montant.isna() | (montant <= 0)),
        "montant_total invalide",
    )
    reasons_2 = reasons_2.mask(
        (reasons_2 == "") & (date_vente.isna() | (date_vente > pd.Timestamp(now))),
        "date_vente invalide",
    )

    df_valid, post_rejected = _split_valid_rejected(pre_valid, reasons_2)
    if not df_valid.empty:
        df_valid["client_id"] = pd.to_numeric(df_valid["client_id"]).astype(int)
        df_valid["produit_id"] = pd.to_numeric(df_valid["produit_id"]).astype(int)
        df_valid["quantite"] = pd.to_numeric(df_valid["quantite"]).astype(int)
        df_valid["montant_total"] = pd.to_numeric(
            df_valid["montant_total"].str.replace(",", ".", regex=False)
        ).round(2)
        df_valid["date_vente"] = pd.to_datetime(df_valid["date_vente"])
        df_valid["date_traitement"] = now

    df_rejected = pd.concat([pre_rejected, post_rejected], ignore_index=True)
    return df_valid.reset_index(drop=True), df_rejected
